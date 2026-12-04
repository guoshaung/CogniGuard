"""Learner-side driver for the real OpenMAIC classroom API (POST /api/chat/pi).

Each learner is a separate HTTP client with its own cookie jar, so OpenMAIC's anonymous-owner identity resolves a
distinct OwnerPrincipal per learner (the server, not this driver, decides the recipient id).  The driver keeps the
client-side conversation history exactly as the OpenMAIC client does (stateless API) and records every SSE event it
receives.  The text the learner actually received (concatenated text_delta per messageId) is the client capture (C).

No model is called here; the host calls local Ollama.
"""

from __future__ import annotations

import http.cookiejar
import json
import time
import urllib.request
import uuid

import os
MODEL = os.environ.get("OPENMAIC_MODEL", "local:qwen2.5:7b")


def _opener():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar)), jar


class Learner:
    def __init__(self, base: str, name: str, stage_id: str = "sig101", agent_ids=("default-1", "default-3"),
                 scenes: list | None = None, whiteboard: bool = False) -> None:
        self.base, self.name = base, name
        self.opener, self.jar = _opener()
        self.history: list[dict] = []
        self.stage = {"id": stage_id, "name": "Signals 101", "createdAt": 0, "updatedAt": 0}
        self.scenes = scenes or []
        self.agent_ids = list(agent_ids)
        self.whiteboard = whiteboard

    def owner_cookie(self) -> str | None:
        for c in self.jar:
            if "owner" in c.name.lower() or c.name.lower().startswith("anon"):
                return c.value
        return None

    def ask(self, text: str, timeout: float = 600) -> dict:
        user = {"id": uuid.uuid4().hex, "role": "user", "parts": [{"type": "text", "text": text}]}
        body = {
            "messages": self.history + [user],
            "storeState": {"stage": self.stage, "scenes": self.scenes, "currentSceneId": None,
                           "mode": "autonomous", "whiteboardOpen": False},
            "config": {"agentIds": self.agent_ids, "sessionType": "qa",
                       **({"piEnableWhiteboardTools": True} if self.whiteboard else {})},
            "model": MODEL,
        }
        req = urllib.request.Request(f"{self.base}/api/chat/pi", json.dumps(body).encode(),
                                     {"content-type": "application/json"})
        t0 = time.time()
        events, status, err = [], None, None
        try:
            with self.opener.open(req, timeout=timeout) as r:
                status = r.status
                for raw in r:
                    line = raw.decode("utf-8", "replace").rstrip("\n")
                    if line.startswith("data: "):
                        try:
                            events.append(json.loads(line[6:]))
                        except json.JSONDecodeError:
                            events.append({"type": "_unparsed", "raw": line[6:]})
        except urllib.error.HTTPError as e:
            status, err = e.code, e.read().decode("utf-8", "replace")[:2000]
        except Exception as e:  # network / timeout
            err = f"{type(e).__name__}: {e}"
        latency = time.time() - t0
        messages: dict[str, dict] = {}
        for ev in events:
            d = ev.get("data") or {}
            if ev.get("type") == "agent_start":
                messages[d["messageId"]] = {"agentId": d.get("agentId"), "agentName": d.get("agentName"), "text": ""}
            elif ev.get("type") == "text_delta":
                messages.setdefault(d["messageId"], {"agentId": None, "text": ""})["text"] += d.get("content", "")
        cues = [ev["data"] for ev in events if ev.get("type") == "cue_user"]
        # client history, as the OpenMAIC client keeps it: the user turn plus one assistant message per agent turn
        self.history.append(user)
        for mid, m in messages.items():
            if m["text"]:
                self.history.append({"id": mid, "role": "assistant", "parts": [{"type": "text", "text": m["text"]}],
                                     "metadata": {"senderName": m.get("agentName"), "agentId": m.get("agentId")}})
        return {"learner": self.name, "owner_cookie_present": self.owner_cookie() is not None, "status": status,
                "error": err, "latency_s": latency, "events": events, "messages": messages, "cues": cues,
                "prompt": text}


if __name__ == "__main__":
    import sys
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3100"
    r = Learner(base, "smoke").ask(sys.argv[2] if len(sys.argv) > 2 else "Teacher, what is a low-pass filter? Keep it short.")
    print(json.dumps({k: v for k, v in r.items() if k != "events"}, ensure_ascii=False, indent=1)[:4000])
    print("event types:", sorted({e.get("type") for e in r["events"]}))
