"""第六阶段 GPT 调用（经本地转发器 relay_s6.py；模型与 temperature 0 由转发器强制）。

磁盘缓存：键 = sha256(提示版本, 消息)；首次回复写入后一律复用。每次调用新建连接。逐条记录由转发器写入 raw_v33/relay_s5。
"""
from __future__ import annotations

import hashlib
import http.client
import json
import time
from pathlib import Path

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/stage6/gpt_cache")
TAG = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/relay_s6/current_tag.txt")


def chat(messages, *, pv, tag="", json_mode=False, timeout=300):
    RAW.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps({"pv": pv, "m": messages, "j": json_mode}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    cp = RAW / f"{key}.json"
    if cp.exists():
        d = json.loads(cp.read_text())
        d["cache_hit"] = True
        return d
    TAG.write_text(tag)
    body = {"model": "x", "messages": messages}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    t0 = time.time()
    c = http.client.HTTPConnection("127.0.0.1", 8799, timeout=timeout)
    c.request("POST", "/v1/chat/completions", json.dumps(body), {"content-type": "application/json", "connection": "close"})
    r = c.getresponse()
    data = r.read()
    c.close()
    if r.status != 200:
        raise RuntimeError(f"relay status {r.status}: {data[:300]!r}")
    j = json.loads(data)
    d = {"content": j["choices"][0]["message"]["content"], "usage": j.get("usage"), "wall_s": time.time() - t0}
    cp.write_text(json.dumps(d, ensure_ascii=False))
    d["cache_hit"] = False
    return d
