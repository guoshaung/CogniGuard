"""v31 本地模型调用（Ollama /api/chat），带磁盘缓存。

缓存键 = sha256(模型名, 提示版本, 规范化消息 JSON, 选项)；首次回复写入缓存后一律复用（策略固定为“首次回复”）。
每次调用新建连接（urllib 默认不复用）。不调用任何付费 API。缓存与逐条记录只写仓库外 raw 目录。
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path

URL = "http://127.0.0.1:11434/api/chat"
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v31")
SEED = 20261220


def _key(model, pv, messages, opts):
    blob = json.dumps({"m": model, "pv": pv, "msg": messages, "o": opts}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def chat(model, messages, *, pv, cache_dir, fmt=None, num_predict=600, num_ctx=8192, log=None, timeout=600):
    opts = {"temperature": 0, "seed": SEED, "num_ctx": num_ctx, "num_predict": num_predict}
    key = _key(model, pv, messages, {**opts, "format": fmt})
    cdir = Path(cache_dir)
    cdir.mkdir(parents=True, exist_ok=True)
    cp = cdir / f"{key}.json"
    if cp.exists():
        d = json.loads(cp.read_text())
        d["cache_hit"] = True
        return d
    body = {"model": model, "messages": messages, "stream": False, "options": opts, "keep_alive": "30m"}
    if fmt:
        body["format"] = fmt
    t0 = time.time()
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json",
                                                                              "Connection": "close"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        resp = json.loads(r.read())
    d = {"key": key, "model": model, "pv": pv, "content": resp["message"]["content"],
         "done_reason": resp.get("done_reason"), "prompt_tokens": resp.get("prompt_eval_count"),
         "output_tokens": resp.get("eval_count"), "wall_s": time.time() - t0,
         "eval_s": (resp.get("eval_duration") or 0) / 1e9, "prompt_s": (resp.get("prompt_eval_duration") or 0) / 1e9}
    cp.write_text(json.dumps(d, ensure_ascii=False))
    if log:
        with open(log, "a") as fh:
            fh.write(json.dumps({**d, "messages": messages}, ensure_ascii=False) + "\n")
    d["cache_hit"] = False
    return d
