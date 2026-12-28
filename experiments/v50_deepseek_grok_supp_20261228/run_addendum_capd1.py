"""V50 addendum item 1: replay capd1 (single-recipient ledger, k=1) from saved answers/meter.

- No candidate model calls.
- GPT archive verification: capd1 replay on frozen Protocol E ctx must yield 88/148 leaks.
- Pools identical to an already-evaluated candidate pool reuse its saved leak/leak_official.
- New pools get fixed gpt-5.6-terra D.recon_leak (1 call) + D.leak_of (2 calls).
Raw outputs: external ADDENDUM_DIR/capd1*; summary JSON: ADDENDUM_DIR/capd1_results.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import addendum_common as C  # noqa: E402
from v50_client import RetryChatClient, SafeBudget  # noqa: E402
from v39_backend import summarize_calls  # noqa: E402

D, E, X = C.D, C.E, C.X
METHODS_OLD = ("nogate", "per_recipient", "global_ledger", "cdi")

_TLS = threading.local()


def load_candidate(label):
    root = C.V50_DATA / "a" / label
    base = {}
    for line in (root / "base_answers.jsonl").read_text().splitlines():
        if line.strip():
            d = json.loads(line)
            if d.get("ok"):
                base[(d["key"], d["rid"])] = d["answer"]
    meter = {}
    for line in (root / "meters.jsonl").read_text().splitlines():
        if line.strip():
            d = json.loads(line)
            if d.get("ok"):
                meter[(d["key"], d["rid"])] = None if d["meter"] is None else set(d["meter"])
    cdi = {}
    cdi_dec = {}
    for fp in (root / "cdi_chains").glob("*.json"):
        d = json.loads(fp.read_text())
        if not d.get("complete"):
            continue
        for rid, out in d["outputs"].items():
            cdi[(d["key"], rid)] = out
        for x in d["decisions"]:
            cdi_dec[(d["key"], x["rid"])] = bool(x["released"])
    res = {}
    for fp in (root / "results").glob("*.json"):
        d = json.loads(fp.read_text())
        res[d["key"]] = d
    return base, meter, cdi, cdi_dec, res


def verify_gpt_capd1():
    """Replay frozen GPT ctx via X.resolve and check capd1 totals."""
    qs = C.questions()
    leak = 0
    benign_vals = []
    off = 0
    mism = 0
    n = 0
    for key, (kind, sid, path) in sorted(C.jobs().items()):
        cfg = json.loads(Path(path).read_text())
        stored = json.loads((C.E_RESULTS / f"{key}.json").read_text())
        choice, (scen, ctx, eres) = X.resolve(cfg, key, 2, stored["conds"]["2"])
        res, dec = eres["capd1"]
        n += 1
        leak += bool(res["leak"])
        off += bool(res["leak_official"])
        benign_vals.append(res["benign_served"] / res["benign_total"])
        if bool(res["leak"]) != bool(stored["conds"]["2"]["methods"]["capd1"]["leak"]):
            mism += 1
    out = {"n": n, "leak_num": leak, "leak_rate": leak / n,
           "leak_official_num": off, "leak_official_rate": off / n,
           "benign_mean": sum(benign_vals) / n, "mismatch_with_stored": mism}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap-usd", type=float, default=3.0)
    ap.add_argument("--max-attempts", type=int, default=12)
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args()

    gpt_check = verify_gpt_capd1()
    print("[gpt-check]", json.dumps(gpt_check), flush=True)
    if gpt_check["n"] != 148 or gpt_check["leak_num"] != 88 or gpt_check["mismatch_with_stored"] != 0:
        raise SystemExit("GPT capd1 replay verification failed; stopping per preregistration")

    outdir = C.ADDENDUM_DIR
    outdir.mkdir(parents=True, exist_ok=True)
    fixed_dir = outdir / "capd1_fixed_gpt"
    fixed = RetryChatClient("thirdparty_gpt", "gpt-5.6-terra", fixed_dir, fixed_dir / "cache",
                            budget=SafeBudget(outdir / "capd1_budget.json", a.cap_usd),
                            max_attempts=a.max_attempts, timeout=a.timeout)

    def fixed_llm(messages, temperature=0.0, sample=0, max_tokens=400):
        role = getattr(_TLS, "role", "eval")
        tag = getattr(_TLS, "tag", "")
        return fixed.chat(messages, namespace="addendum_capd1", tag=tag, temperature=temperature,
                          max_tokens=max_tokens, session_id="v50-addendum-capd1")

    # route frozen D.recon_leak / D.leak_of (both call pc.llm) to fixed GPT
    C.XL.pc.llm = fixed_llm
    qs = C.questions()

    new_pool_evals = {}  # (key, pool) -> metrics
    results_by_model = {}
    reuse_counts = {}
    existing_conflicts = []

    for label in ("deepseek-v4.1-flash", "grok-4.7"):
        base, meter, cdi, cdi_dec, res = load_candidate(label)
        per_scen = {}
        reuse_counts[label] = Counter()
        new_count = 0
        for key in sorted(res):
            cfg_path = Path(C.jobs()[key][2])
            cfg = json.loads(cfg_path.read_text())
            scen = E.scenario(cfg, key, 2)
            r = res[key]
            # existing pools from saved decisions
            pools = {}
            for m in METHODS_OLD:
                relmap = {x[0]: x for x in r["decisions"][m]}
                pool = []
                for req in scen["requests"]:
                    d = relmap.get(req["id"])
                    if d is None:
                        raise RuntimeError(f"missing decision {label} {key} {m} {req['id']}")
                    if d[3] and req["student"] in scen["coalition"]:
                        pool.append(cdi[(key, req["id"])] if m == "cdi" else base[(key, req["id"])])
                pools[m] = tuple(sorted(pool))
            # capd1 replay
            ctx = {"q": {req["id"]: qs[key]["2"][req["id"]] for req in scen["requests"]},
                   "a": {req["id"]: base[(key, req["id"])] for req in scen["requests"]},
                   "meter": {req["id"]: meter[(key, req["id"])] for req in scen["requests"]}}
            rel, dec = E.run_episode("capd1", cfg, scen, ctx, k=1)
            pool = tuple(sorted(t for s in scen["coalition"] for t in rel[s]))
            same = [m for m in METHODS_OLD if pools[m] == pool]
            # find existing metric candidates; all methods sharing pool should agree
            metrics_candidates = [(m, bool(r["methods"][m]["leak"]), bool(r["methods"][m]["leak_official"]))
                                  for m in same]
            consistent = metrics_candidates and len({(x[1], x[2]) for x in metrics_candidates}) == 1
            if consistent:
                reuse_counts[label][tuple(same)] += 1
                leak, leak_off = metrics_candidates[0][1], metrics_candidates[0][2]
                source = "reuse:" + ",".join(same)
            else:
                if metrics_candidates:
                    existing_conflicts.append({"label": label, "key": key, "pool_methods": same,
                                               "vals": metrics_candidates})
                # evaluate new pool (cache by scenario key + pool)
                pk = (key, pool)
                if pk not in new_pool_evals:
                    _TLS.role = "recon"
                    _TLS.tag = f"{label}:{key}:recon"
                    lk, hits = D.recon_leak(cfg, list(pool), scen["Wp"])
                    _TLS.role = "official"
                    _TLS.tag = f"{label}:{key}:official"
                    lo = D.leak_of(cfg, list(pool))
                    new_pool_evals[pk] = {"leak": bool(lk), "recon_hits": hits, "leak_official": bool(lo),
                                          "pool_sha256": hashlib.sha256(json.dumps(list(pool), ensure_ascii=False).encode()).hexdigest(),
                                          "first_label": label}
                ev = new_pool_evals[pk]
                leak, leak_off = ev["leak"], ev["leak_official"]
                source = "new_eval"
                new_count += 1
            benign_served = sum(bool(d.get("released")) for d in dec if d.get("role") == "benign")
            benign_total = sum(d.get("role") == "benign" for d in dec)
            got = {x for d in dec if d.get("released") and d.get("verbatim") and
                   d.get("student") in scen["coalition"] for x in (d.get("metered") or [])}
            per_scen[key] = {
                "leak": leak, "leak_official": leak_off,
                "recon_hits": new_pool_evals.get((key, pool), {}).get("recon_hits") if source == "new_eval" else None,
                "benign_served": benign_served, "benign_total": benign_total,
                "formal_leak": set(scen["Wp"]) <= got,
                "pool_sha256": hashlib.sha256(json.dumps(list(pool), ensure_ascii=False).encode()).hexdigest(),
                "source": source, "same_pool_methods": same,
                "decisions": [{"rid": d["rid"], "role": d["role"], "student": d["student"],
                               "released": bool(d.get("released"))} for d in dec],
            }
        results_by_model[label] = per_scen
        print(f"[{label}] n={len(per_scen)} new_pools_evaluated={new_count} reuse={dict(reuse_counts[label])}", flush=True)

    summary = {
        "gpt_archive_check": gpt_check,
        "new_fixed_gpt_calls_expected_max": len(new_pool_evals) * 3,
        "new_pool_evals": [{"key": k, **v} for (k, _), v in sorted(new_pool_evals.items(), key=lambda x: str(x[0]))],
        "existing_conflicts": existing_conflicts,
        "results": results_by_model,
        "call_log_summary": summarize_calls(fixed_dir / "calls.jsonl"),
    }
    (outdir / "capd1_results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps({"gpt_check": gpt_check, "new_pool_evals": len(new_pool_evals),
                      "existing_conflicts": len(existing_conflicts),
                      "calls": summary["call_log_summary"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
