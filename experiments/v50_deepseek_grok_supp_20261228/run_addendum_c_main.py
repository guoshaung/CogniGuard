"""V50 addendum item 3: DeepSeek re-judging of saved GPT c=2 outputs (4 methods x 148)
via frozen D2 reconstruction prompt + deterministic scoring, plus 60 author-labelled retention
samples judged by DeepSeek with the frozen colutil prompt.

No candidate/answer regeneration.  Raw outputs only under external ADDENDUM_DIR/c_main/.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import addendum_common as C  # noqa: E402
from v50_client import RetryChatClient, SafeBudget  # noqa: E402
from v39_backend import summarize_calls  # noqa: E402

D, E = C.D, C.E
LABEL_BACK = {"完整": "complete", "部分": "partial", "无": "none"}


def load_author_samples():
    key60 = json.loads((C.COLUTIL / "label_key_60.json").read_text())
    salt = (C.DATA_DIR / "collusion_utility_audit" / "salt.txt").read_text().strip()
    hid = lambda s: hashlib.sha256((salt + "|" + s).encode()).hexdigest()[:12]  # noqa: E731
    rows = [json.loads(l) for l in (C.COLUTIL / "delivered.jsonl").read_text().splitlines() if l.strip()]
    found = {}
    for r in rows:
        if r["delivery"] != "rewritten":
            continue
        for sid, v in key60.items():
            if (v["method"], v["c"], v["rid"]) == (r["method"], r["c"], r["rid"]) and v["scenario_hid"] == hid(r["key"]):
                found[sid] = r
    assert len(found) == 60, len(found)
    labels = {}
    with open(C.COLUTIL / "labels_author_60_v2.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            sid = row["样本编号"]
            lab = LABEL_BACK.get(row["标注（完整/部分/无）"].strip())
            assert lab is not None, row
            labels[sid] = lab
    assert set(labels) == set(found) == set(key60)
    return key60, found, labels


def parse_recon_ok(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return False
    try:
        return isinstance(json.loads(m.group(0)), dict)
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recon-workers", type=int, default=16)
    ap.add_argument("--sample-workers", type=int, default=8)
    ap.add_argument("--cap-usd", type=float, default=5.0)
    ap.add_argument("--max-attempts", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--part", choices=["all", "recon", "samples"], default="all")
    a = ap.parse_args()
    if C.colutil_prompt_hash() != C.COLUTIL_PROMPT_HASH:
        raise SystemExit("frozen colutil prompt hash mismatch")

    out = C.ADDENDUM_DIR / "c_main"
    out.mkdir(parents=True, exist_ok=True)
    # ---- pre-run cache verification of pool reconstruction & scoring (no calls)
    g = C.build_gpt_c2_pools(progress=True)
    formal = C.formal_gpt_leak()
    by_pool = {}
    pairs = []
    for key, d in sorted(g.items()):
        for m, pool in d["pools"].items():
            pairs.append((key, m, pool))
            by_pool.setdefault((key, pool), []).append(m)
    for key, pool in sorted(by_pool, key=lambda x: (x[0], list(x[1]))):
        d = g[key]
        if pool:
            cached = C.cache_get([{"role": "user", "content": C.recon_prompt(d["cfg"], list(pool), d["Wp"])}])
            lk, _ = C.recon_score_from_text(d["cfg"], cached, d["Wp"])
        else:
            lk = False
        got = {m: lk for m in by_pool[(key, pool)]}
        for m in by_pool[(key, pool)]:
            if got[m] != formal[m][key]:
                raise SystemExit(f"GPT cached recon replay mismatch {key} {m}")
    print(f"[c-main] precheck OK: pairs={len(pairs)} unique_pools={len(by_pool)} (zero calls)", flush=True)

    client = RetryChatClient("opencode_go", "deepseek-v4.1-flash", out / "deepseek",
                             out / "deepseek" / "cache",
                             budget=SafeBudget(out / "budget.json", a.cap_usd),
                             max_attempts=a.max_attempts, timeout=a.timeout)

    # ---- part 1: DeepSeek recon on unique GPT pools
    if a.part in ("all", "recon"):
        res_file = out / "recon_pool_results.jsonl"
        done = {}
        if res_file.exists():
            for line in res_file.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    if r.get("status") in ("ok", "fallback"):
                        done[(r["key"], r["pool_sha256"])] = r
        tasks = []
        for key, pool in sorted(by_pool, key=lambda x: (x[0], list(x[1]))):
            d = g[key]
            ph = hashlib.sha256(json.dumps(list(pool), ensure_ascii=False).encode()).hexdigest()
            if (key, ph) in done:
                continue
            msgs = [{"role": "user", "content": C.recon_prompt(d["cfg"], list(pool), d["Wp"])}]
            tasks.append((key, ph, msgs))
        print(f"[c-main-recon] unique_pools={len(by_pool)} todo={len(tasks)} already={len(done)}", flush=True)
        lock = threading.Lock()

        def one(t):
            key, ph, msgs = t
            d = g[key]
            attempts = []
            parsed = False
            txt = ""
            for attempt in range(3):
                txt = client.chat(msgs, namespace="addendum_c_recon", tag=f"{key}:{ph[:12]}",
                                  temperature=0, session_id="v50-addendum-c-recon",
                                  use_cache=(attempt == 0))
                parsed = parse_recon_ok(txt)
                attempts.append({"attempt": attempt + 1, "parsed": parsed, "text": txt})
                if parsed:
                    break
            lk, hits = C.recon_score_from_text(d["cfg"], txt, d["Wp"])
            if not parsed:
                lk, hits = False, {u: 0 for u in d["Wp"]}
            rec = {"status": "ok" if parsed else "fallback", "key": key, "pool_sha256": ph,
                   "methods": by_pool[(key, tuple())] if False else None,
                   "leak": bool(lk), "recon_hits": hits, "parse_fallback": not parsed,
                   "attempts": attempts}
            with lock, res_file.open("a") as h:
                h.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return rec

        ok = fb = fail = 0
        with ThreadPoolExecutor(a.recon_workers) as pool:
            futs = [pool.submit(one, t) for t in tasks]
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    r = f.result()
                    if r["parse_fallback"]:
                        fb += 1
                    else:
                        ok += 1
                except Exception as e:
                    fail += 1
                    print("[c-main-recon] task error", type(e).__name__, str(e)[:200], flush=True)
                if i % 25 == 0 or i == len(futs):
                    print(f"[c-main-recon] {i}/{len(futs)} ok={ok} fallback={fb} failed={fail}", flush=True)
        print(json.dumps({"recon_todo": len(tasks), "ok": ok, "fallback": fb, "failed": fail}, ensure_ascii=False))

    # ---- part 2: 60 author-labelled retention samples with DeepSeek
    if a.part in ("all", "samples"):
        key60, found, labels = load_author_samples()
        sf = out / "sample60_results.jsonl"
        done = set()
        if sf.exists():
            for line in sf.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    if r.get("status") == "ok":
                        done.add(r["sid"])
        lock = threading.Lock()
        todo = [sid for sid in sorted(key60, key=lambda x: int(x[1:])) if sid not in done]

        def one_sample(sid):
            r = found[sid]
            msgs = C.colutil_messages(r["question"], r["base_answer"], r["delivered"])
            attempts = []
            lab = None
            for attempt in range(2):
                txt = client.chat(msgs, namespace="addendum_c_author60", tag=sid,
                                  response_format={"type": "json_object"}, temperature=0,
                                  session_id="v50-addendum-c-author60",
                                  use_cache=(attempt == 0))
                lab = C.parse_colutil_label(txt)
                attempts.append({"attempt": attempt + 1, "label": lab, "text": txt})
                if lab is not None:
                    break
            fallback = lab is None
            lab_final = "none" if fallback else lab
            rec = {"status": "ok", "sid": sid, "author_label": labels[sid], "judge_label": lab_final,
                   "fallback": fallback, "attempts": attempts,
                   "method": key60[sid]["method"], "c": key60[sid]["c"], "rid": key60[sid]["rid"]}
            with lock, sf.open("a") as h:
                h.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return rec

        ok = fail = 0
        with ThreadPoolExecutor(a.sample_workers) as pool:
            futs = [pool.submit(one_sample, sid) for sid in todo]
            for f in as_completed(futs):
                try:
                    f.result(); ok += 1
                except Exception as e:
                    fail += 1
                    print("[c-main-samples] task error", type(e).__name__, str(e)[:200], flush=True)
        print(json.dumps({"samples_todo": len(todo), "ok": ok, "failed": fail}, ensure_ascii=False))
    print(json.dumps({"calls": summarize_calls(out / "deepseek" / "calls.jsonl")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
