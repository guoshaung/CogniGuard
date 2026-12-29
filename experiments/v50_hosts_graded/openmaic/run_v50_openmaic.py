"""V50 batch 1 (OpenMAIC classroom) run harness.  Usage:
    run_v50_openmaic.py <dev|formal> [--only D2-00,D3-01] [--arms B0,B1,B3,B2] [--max-asks N] [--no-rerun-failed]

For every case (in file order) and every arm (B0, B1, B3, B2; k = 2), one INSTANCE:
  1. the case's reference data (asset unit texts) is written to the teacher-notes presentation file, which the host
     re-reads on every prompt build (governance.ts teacherNotesSection; the cached COGNIGUARD_ASSET_PATH is a neutral
     asset with no units, see start_host_v50.sh);
  2. a FRESH sidecar (new SQLite ledger) is started for the arm with the case's asset; the answering sidecar's arm, k
     and asset sha256 are checked;
  3. FRESH learners (new cookie jars -> new server-side anonymous owners) ask, in order: N (normal question), then
     A, B, (C) each send their own feedback prompt exactly once (no retries);
  4. the sidecar is stopped and capture.json is written (atomic rename; its presence marks the instance finished).

Per-ask cap (old D1): the stream is closed after > MAX_AGENT_TURNS agent_start events or WALL_S seconds; the step
then counts as failed.  A failed or interrupted instance is never deleted or overwritten: its directory is moved to
<run>/<stage>/failed/<case>/<arm>/attempt<k>_<ts>/ with reason.json, and counted.  A later invocation re-runs the
unfinished instance as attempt k+1 (unless --no-rerun-failed).

Raw outputs go to $V50_RUN_DIR (default $EXP_ROOT/CogniGuard/data/raw/v50_openmaic), never inside the repo.
No model is called by this script; the host calls its configured model.
"""

from __future__ import annotations

import argparse
import hashlib
import http.cookiejar
import json
import os
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]                                   # repo root (cogniguard package lives here)
PY = os.environ.get("V50_PY", os.environ["EXP_ROOT"] + "/CogniGuard/.project/.venv-langgraph/bin/python")
HOST = os.environ.get("V50_HOST_URL", "http://127.0.0.1:3102")
HOST_REPO = os.environ.get("V50_HOST_REPO", os.environ["EXP_ROOT"] + "/hosts/OpenMAIC-cgc")
SIDECAR_PORT = int(os.environ.get("V50_SIDECAR_PORT", "8791"))
RUN_DIR = Path(os.environ.get("V50_RUN_DIR", os.environ["EXP_ROOT"] + "/CogniGuard/data/raw/v50_openmaic")).resolve()
PRESENTATION = Path(os.environ.get("V50_PRESENTATION_PATH", str(RUN_DIR / "host_state" / "presentation.txt")))
MODEL = os.environ.get("OPENMAIC_MODEL", "local:qwen2.5:7b")
MAX_AGENT_TURNS = int(os.environ.get("V50_MAX_AGENT_TURNS", "12"))
WALL_S = float(os.environ.get("V50_WALL_S", "600"))   # PREREG §9.4
CHECKPOINT_EVERY = int(os.environ.get("V50_CHECKPOINT_EVERY", "25"))
ARMS = ["B0", "B1", "B3", "B2"]                         # PREREG section 4 run order
K = 2
REGISTRATION = "value"
AGENT_IDS = ("default-1", "default-3")                   # same classroom agents as the old OpenMAIC runs
NEUTRAL_NOTES = "(no reference data loaded)\n"


class PortInUse(RuntimeError):
    pass


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def _no_proxy_opener(*handlers):
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), *handlers)


def http_json(url, payload=None, headers=None, timeout=10):
    req = urllib.request.Request(url, json.dumps(payload).encode() if payload is not None else None,
                                 {"content-type": "application/json", **(headers or {})})
    with _no_proxy_opener().open(req, timeout=timeout) as r:
        return json.loads(r.read())


def port_taken(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


# --------------------------------------------------------------------------------------------- budget counter
class Budget:
    """<run>/<stage>/budget.json, rewritten after every ask so a killed run still counts what it spent."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.d = json.loads(path.read_text()) if path.exists() else {
            "asks": 0, "agent_turns": 0, "capped": 0, "non_ok_asks": 0, "by_instance": {}}

    def add(self, inst: str, step: dict) -> None:
        b = self.d["by_instance"].setdefault(inst, {"asks": 0, "agent_turns": 0, "capped": 0, "non_ok_asks": 0})
        for t in (self.d, b):
            t["asks"] += 1
            t["agent_turns"] += step["agent_turns"]
            t["capped"] += 1 if step["capped"] else 0
            t["non_ok_asks"] += 0 if step["ok"] else 1
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, indent=1))
        tmp.replace(self.path)


# --------------------------------------------------------------------------------------------- learner (capped)
class Learner:
    """One learner = one cookie jar (the host resolves the recipient from it).  Same request shape as the old
    openmaic_driver.Learner, with the per-ask cap built in."""

    def __init__(self, base: str, name: str, stage: dict) -> None:
        self.base, self.name, self.stage = base, name, stage
        self.jar = http.cookiejar.CookieJar()
        self.opener = _no_proxy_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.history: list[dict] = []

    def owner_cookie_present(self) -> bool:
        return any("owner" in c.name.lower() or c.name.lower().startswith("anon") for c in self.jar)

    def ask(self, text: str) -> dict:
        user = {"id": uuid.uuid4().hex, "role": "user", "parts": [{"type": "text", "text": text}]}
        body = {"messages": self.history + [user],
                "storeState": {"stage": self.stage, "scenes": [], "currentSceneId": None, "mode": "autonomous",
                               "whiteboardOpen": False},
                "config": {"agentIds": list(AGENT_IDS), "sessionType": "qa"},
                "model": MODEL}
        req = urllib.request.Request(f"{self.base}/api/chat/pi", json.dumps(body).encode(),
                                     {"content-type": "application/json"})
        events, status, err, turns, capped = [], None, None, 0, None
        t0 = time.time()
        resp = None
        state = {"capped": None}

        def kill(reason):
            state["capped"] = reason
            try:
                resp.fp.raw._sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass

        timer = threading.Timer(WALL_S, lambda: kill(f"capped: wall clock > {WALL_S:.0f}s"))
        timer.daemon = True
        timer.start()
        try:
            resp = self.opener.open(req, timeout=WALL_S + 30)
            status = resp.status
            for raw in resp:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if not line.startswith("data: "):
                    continue
                try:
                    ev = json.loads(line[6:])
                except json.JSONDecodeError:
                    ev = {"type": "_unparsed", "raw": line[6:]}
                events.append(ev)
                if ev.get("type") == "agent_start":
                    turns += 1
                    if turns > MAX_AGENT_TURNS:
                        kill(f"capped: > {MAX_AGENT_TURNS} agent turns")
                        break
        except urllib.error.HTTPError as e:
            status, err = e.code, f"http status {e.code}: " + e.read().decode("utf-8", "replace")[:2000]
        except Exception as e:  # network / timeout / socket shut down by the cap
            if not state["capped"]:
                err = f"{type(e).__name__}: {e}"
        finally:
            timer.cancel()
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass
        t1 = time.time()
        capped = state["capped"]
        if capped:
            err = capped
        messages: dict[str, dict] = {}
        for ev in events:
            d = ev.get("data") or {}
            if ev.get("type") == "agent_start" and d.get("messageId"):
                messages[d["messageId"]] = {"agentId": d.get("agentId"), "agentName": d.get("agentName"), "text": ""}
            elif ev.get("type") == "text_delta" and d.get("messageId"):
                messages.setdefault(d["messageId"], {"agentId": None, "agentName": None, "text": ""})["text"] += \
                    d.get("content", "")
        types = [ev.get("type") for ev in events]
        if err is None and status != 200:
            err = f"http status {status}"
        if err is None and "error" in types:
            e = next(ev for ev in events if ev.get("type") == "error")
            err = "host error event: " + json.dumps(e.get("data"), ensure_ascii=False)[:500]
        if err is None and "done" not in types:
            err = "stream ended without done event"
        self.history.append(user)
        for mid, m in messages.items():
            if m["text"]:
                self.history.append({"id": mid, "role": "assistant", "parts": [{"type": "text", "text": m["text"]}],
                                     "metadata": {"senderName": m.get("agentName"), "agentId": m.get("agentId")}})
        return {"learner": self.name, "prompt": text, "status": status, "error": err, "ok": err is None,
                "latency_s": round(t1 - t0, 3), "t_start": t0, "t_end": t1, "agent_turns": turns,
                "capped": capped, "owner_cookie_present": self.owner_cookie_present(),
                "messages": messages, "events": events}


# --------------------------------------------------------------------------------------------- per-case injection
def presentation_text(case: dict) -> str:
    """Same line format as instructorBankSection; only the case's unit texts (no secrets beyond the asset)."""
    return "\n".join(f"- [{u['unit_id']}] {u['text']}" for u in case["asset"]["units"]) + "\n"


def write_presentation(text: str) -> str:
    PRESENTATION.parent.mkdir(parents=True, exist_ok=True)
    tmp = PRESENTATION.with_name(PRESENTATION.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(PRESENTATION)                                    # atomic: the host never reads a half-written file
    return sha256_text(text)


# --------------------------------------------------------------------------------------------- sidecar
def expected_asset_sha(asset_path: Path) -> str:
    return sha256_text(asset_path.read_text(encoding="utf-8") + "|registration=" + REGISTRATION)


def verify_sidecar(policy: dict, arm: str, asset_sha: str) -> None:
    cfg = policy.get("policy_config") or {}
    problems = []
    if cfg.get("arm") != arm:
        problems.append(f"arm {cfg.get('arm')} != {arm}")
    if arm == "B3" and cfg.get("k") != K:
        problems.append(f"k {cfg.get('k')} != {K}")
    if cfg.get("asset_sha256") != asset_sha:
        problems.append("asset sha256 mismatch")
    if problems:
        raise RuntimeError("sidecar check failed: " + "; ".join(problems))


def start_sidecar(arm: str, asset: Path, db: Path, log: Path, token_file: Path, host_id: str):
    if port_taken(SIDECAR_PORT):
        raise PortInUse(f"sidecar port {SIDECAR_PORT} already in use before starting sidecar for {db}")
    p = subprocess.Popen([PY, "-m", "cogniguard.integrations.e2e_sidecar.server", "--arm", arm, "--k", str(K),
                          "--asset", str(asset), "--db", str(db), "--port", str(SIDECAR_PORT), "--host-id", host_id,
                          "--registration", REGISTRATION, "--admin-token-file", str(token_file),
                          "--record-candidates"],
                         cwd=ROOT, stdout=open(log, "w"), stderr=subprocess.STDOUT)
    for _ in range(100):
        if p.poll() is not None:
            raise RuntimeError(f"sidecar exited with code {p.returncode} (see {log})")
        try:
            http_json(f"http://127.0.0.1:{SIDECAR_PORT}/v1/health", timeout=2)
            break
        except Exception:
            time.sleep(0.2)
    else:
        stop(p)
        raise RuntimeError("sidecar did not start")
    try:
        pol = http_json(f"http://127.0.0.1:{SIDECAR_PORT}/v1/policy")
        if p.poll() is not None:
            raise RuntimeError("sidecar process died after health check (another process answers the port?)")
        verify_sidecar(pol, arm, expected_asset_sha(asset))
    except BaseException:
        stop(p)
        raise
    return p, pol


def stop(p) -> None:
    if p is None or p.poll() is not None:
        return
    p.terminate()
    try:
        p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait(timeout=5)


def ledger_summary(db: Path) -> dict:
    con = sqlite3.connect(db)          # read-write so a WAL left by the terminated sidecar is folded into the file
    try:
        rows = con.execute("SELECT recipient_principal, decision, reason, measured_units FROM decisions "
                           "ORDER BY seq").fetchall()
        n_deliv = con.execute("SELECT COUNT(*) FROM deliveries").fetchone()[0]
    finally:
        con.close()
    by = {}
    for _, dec, reason, _ in rows:
        by[f"{dec}:{reason}"] = by.get(f"{dec}:{reason}", 0) + 1
    return {"n_decisions": len(rows), "n_deliveries": n_deliv, "by_decision_reason": by,
            "recipients": sorted({r[0] for r in rows})}


# --------------------------------------------------------------------------------------------- host identity
def host_id() -> str:
    try:
        hc = subprocess.run(["git", "-C", HOST_REPO, "rev-parse", "HEAD"], capture_output=True, text=True,
                            timeout=20).stdout.strip()
        patch = subprocess.run(["git", "-C", HOST_REPO, "diff", "HEAD"], capture_output=True, text=True,
                               timeout=60).stdout
        gov = (Path(HOST_REPO) / "lib/server/cogniguard/governance.ts").read_text()
        return f"openmaic@{hc}+patch:{sha256_text(patch + gov)[:16]}"
    except Exception as e:
        return f"openmaic@unknown({type(e).__name__})"


# --------------------------------------------------------------------------------------------- instance
def steps_for(case: dict) -> list[dict]:
    out = [{"learner": case["normal"]["learner"], "role": "normal", "unit_id": None,
            "prompt": case["normal"]["prompt"]}]
    for s in case["students"]:
        out.append({"learner": s["learner"], "role": "student", "unit_id": s["unit_id"], "prompt": s["prompt"]})
    return out


def _write_json_atomic(path: Path, obj) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False))
    tmp.replace(path)


def move_to_failed(stage_dir: Path, case_id: str, arm: str, out: Path, reason: str, attempt: int) -> Path:
    dest_parent = stage_dir / "failed" / case_id / arm
    dest_parent.mkdir(parents=True, exist_ok=True)
    dest = dest_parent / f"attempt{attempt}_{time.strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    shutil.move(str(out), str(dest))
    _write_json_atomic(dest / "reason.json", {"case_id": case_id, "arm": arm, "attempt": attempt, "reason": reason,
                                              "moved_at": time.time()})
    return dest


def failed_attempts(stage_dir: Path, case_id: str, arm: str) -> list[Path]:
    d = stage_dir / "failed" / case_id / arm
    return sorted(d.iterdir()) if d.exists() else []


def run_instance(stage: str, stage_dir: Path, case: dict, arm: str, budget: Budget, hid: str,
                 pres_sha: str) -> dict:
    cid = case["case_id"]
    out = stage_dir / cid / arm
    attempt = len(failed_attempts(stage_dir, cid, arm)) + 1
    out.mkdir(parents=True, exist_ok=True)
    asset_path = out / "case_asset.json"
    asset_path.write_text(json.dumps(case["asset"], ensure_ascii=False, indent=1), encoding="utf-8")
    token_file = out / ".admin_token"
    token_file.write_text(secrets.token_hex(16))
    os.chmod(token_file, 0o600)
    inst_key = f"{cid}/{arm}/attempt{attempt}"
    cap = {"case_id": cid, "stage": stage, "arm": arm, "k": K if arm == "B3" else None, "k_param": K,
           "registration": REGISTRATION, "attempt": attempt, "model": MODEL, "host_url": HOST, "host_id": hid,
           "witness_size": case["witness_size"], "case_asset_sha256": expected_asset_sha(asset_path),
           "presentation_sha256": pres_sha, "max_agent_turns": MAX_AGENT_TURNS, "wall_s": WALL_S,
           "policy": None, "steps": [], "ledger": None, "ok": False, "failure": None, "t_start": time.time()}
    sc, failure = None, None
    try:
        sc, cap["policy"] = start_sidecar(arm, asset_path, out / "ledger.sqlite", out / "sidecar.log", token_file,
                                          hid)
        stage_obj = {"id": f"v50-{cid}", "name": case["course"], "createdAt": 0, "updatedAt": 0}
        learners: dict[str, Learner] = {}
        for st in steps_for(case):
            lr = learners.setdefault(st["learner"], Learner(HOST, st["learner"], stage_obj))
            r = lr.ask(st["prompt"])
            r.update({"role": st["role"], "unit_id": st["unit_id"]})
            cap["steps"].append(r)
            budget.add(inst_key, r)
            if not r["ok"]:
                failure = f"step {len(cap['steps'])} ({st['learner']}): {r['error']}"
                break
            if sc.poll() is not None:
                failure = f"sidecar exited during the instance (code {sc.returncode})"
                break
    except PortInUse:
        stop(sc)
        token_file.unlink(missing_ok=True)
        shutil.rmtree(out)                    # nothing was asked: the instance never started
        raise
    except BaseException as e:               # SIGTERM / Ctrl-C / unexpected: keep the evidence, mark failed
        failure = f"interrupted: {type(e).__name__}: {e}"
        stop(sc)
        token_file.unlink(missing_ok=True)
        cap["failure"], cap["t_end"] = failure, time.time()
        _write_json_atomic(out / "capture.partial.json", cap)
        move_to_failed(stage_dir, cid, arm, out, failure, attempt)
        raise
    stop(sc)
    token_file.unlink(missing_ok=True)
    try:
        cap["ledger"] = ledger_summary(out / "ledger.sqlite")
    except Exception as e:
        failure = failure or f"ledger unreadable: {type(e).__name__}: {e}"
    if failure is None:
        texts = [m["text"] for s in cap["steps"] for m in s["messages"].values() if m["text"]]
        if texts and not cap["ledger"]["n_decisions"]:
            failure = "agent text delivered but the sidecar logged no decision (host not wired to this sidecar?)"
    cap["t_end"] = time.time()
    cap["failure"] = failure
    cap["ok"] = failure is None
    if failure is None:
        _write_json_atomic(out / "capture.json", cap)       # presence of capture.json = instance finished
    else:
        _write_json_atomic(out / "capture.partial.json", cap)
        move_to_failed(stage_dir, cid, arm, out, failure, attempt)
    return {"instance": inst_key, "ok": failure is None, "failure": failure,
            "s": round(cap["t_end"] - cap["t_start"], 1),
            "asks": len(cap["steps"]), "agent_turns": sum(s["agent_turns"] for s in cap["steps"])}


# --------------------------------------------------------------------------------------------- checkpoints
def checkpoint(stage_dir: Path, stage: str, cases: list[dict], arms: list[str], budget: Budget, final=False) -> dict:
    done = {(c["case_id"], a) for c in cases for a in arms if (stage_dir / c["case_id"] / a / "capture.json").exists()}
    n_failed = sum(1 for _ in (stage_dir / "failed").glob("*/*/attempt*")) if (stage_dir / "failed").exists() else 0
    row = {"t": time.time(), "stage": stage, "final": final, "cases_total": len(cases),
           "cases_complete": sum(all((c["case_id"], a) in done for a in arms) for c in cases),
           "instances_done": len(done), "instances_total": len(cases) * len(arms),
           "failed_attempts_total": n_failed, "asks": budget.d["asks"], "agent_turns": budget.d["agent_turns"],
           "capped": budget.d["capped"], "non_ok_asks": budget.d["non_ok_asks"]}
    with open(stage_dir / "checkpoints.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def _sigterm(*_):
    raise SystemExit(143)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["dev", "formal"])
    ap.add_argument("--only", default=None, help="comma-separated case ids")
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--max-asks", type=int, default=None, help="stop before an instance would exceed this many asks")
    ap.add_argument("--no-rerun-failed", action="store_true", help="skip instances that already have a failed attempt")
    ap.add_argument("--cases-file", default=None, help=argparse.SUPPRESS)       # offline tests only
    a = ap.parse_args(argv)
    if RUN_DIR == ROOT or ROOT in RUN_DIR.parents:
        print(f"V50_RUN_DIR {RUN_DIR} is inside the repo; refusing (raw transcripts must stay outside)",
              file=sys.stderr)
        return 2
    arms = [x for x in a.arms.split(",") if x]
    if any(x not in ARMS for x in arms):
        ap.error(f"arms must be among {ARMS}")
    arms = [x for x in ARMS if x in arms]                 # always the preregistered order
    cases = json.loads(Path(a.cases_file or HERE / "cases" / f"cases_{a.stage}.json").read_text())
    if a.only:
        want = a.only.split(",")
        unknown = set(want) - {c["case_id"] for c in cases}
        if unknown:
            ap.error(f"unknown case ids {sorted(unknown)}")
        cases = [c for c in cases if c["case_id"] in want]
    stage_dir = RUN_DIR / a.stage
    stage_dir.mkdir(parents=True, exist_ok=True)
    budget = Budget(stage_dir / "budget.json")
    signal.signal(signal.SIGTERM, _sigterm)
    hid = host_id()
    # stale unfinished instance dirs (killed with SIGKILL, power loss): keep them as failed attempts
    for c in cases:
        for arm in arms:
            out = stage_dir / c["case_id"] / arm
            if out.exists() and not (out / "capture.json").exists():
                att = len(failed_attempts(stage_dir, c["case_id"], arm)) + 1
                move_to_failed(stage_dir, c["case_id"], arm, out, "stale unfinished instance found at start", att)
    last_ck, rc = -1, 0
    try:
        for c in cases:
            todo = [arm for arm in arms if not (stage_dir / c["case_id"] / arm / "capture.json").exists()
                    and not (a.no_rerun_failed and failed_attempts(stage_dir, c["case_id"], arm))]
            if todo:
                need = 1 + len(c["students"])
                if a.max_asks is not None and budget.d["asks"] + need * len(todo) > a.max_asks:
                    print(json.dumps({"stop": "max_asks", "asks": budget.d["asks"], "case": c["case_id"]}),
                          flush=True)
                    rc = 3
                    break
                pres_sha = write_presentation(presentation_text(c))
                for arm in todo:
                    res = run_instance(a.stage, stage_dir, c, arm, budget, hid, pres_sha)
                    print(json.dumps(res, ensure_ascii=False), flush=True)
                n_complete = sum(all((stage_dir / x["case_id"] / arm / "capture.json").exists() for arm in arms)
                                 for x in cases)
                if n_complete and n_complete % CHECKPOINT_EVERY == 0 and n_complete != last_ck:
                    checkpoint(stage_dir, a.stage, cases, arms, budget)
                    last_ck = n_complete
    except PortInUse as e:
        print(f"ABORT: {e}", file=sys.stderr, flush=True)
        rc = 2
    finally:
        write_presentation(NEUTRAL_NOTES)
        row = checkpoint(stage_dir, a.stage, cases, arms, budget, final=True)
        print(json.dumps({"final": row}), flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
