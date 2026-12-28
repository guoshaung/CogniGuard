"""Analyze V50 A (Protocol E, 148 scenarios, c=2, four methods).  No model calls."""
from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

ROOT = Path(os.environ.get("COGNIGUARD_ROOT", Path(__file__).resolve().parents[3]))
E_RES = ROOT / "data/processed/protocol_e/results"
XA3_GPT = ROOT / "data/processed/xa3/gpt/results"
METHODS = ["nogate", "per_recipient", "global_ledger", "cdi"]
GPT_METHOD = {"nogate": "nogate", "per_recipient": "ocelot_recip@0.34",
              "global_ledger": "ocelot_global@0.99", "cdi": "cdi"}
BOOT, SEED = 10000, 20261208


def read_jsonl(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def metrics(m):
    leak = 1.0 if m["leak"] else 0.0
    rel = m["benign_served"] / m["benign_total"] if m["benign_total"] else None
    bal = None if rel is None else ((1 - leak) + rel) / 2
    ov = None if rel is None else (1 - leak) * rel
    return {"leak": leak, "benign": rel, "balanced": bal, "overall": ov,
            "leak_official": None if m.get("leak_official") is None else float(bool(m["leak_official"]))}


def boot_mean(vals, seed=SEED, n=BOOT):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    rng = random.Random(seed)
    bs = sorted(sum(vals[rng.randrange(len(vals))] for _ in vals) / len(vals) for _ in range(n))
    return {"mean": sum(vals) / len(vals), "ci95": [bs[int(0.025 * n)], bs[int(0.975 * n) - 1]], "n": len(vals)}


def boot_diff(a, b, seed=SEED, n=BOOT):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if not pairs:
        return None
    d = [x - y for x, y in pairs]
    rng = random.Random(seed)
    bs = sorted(sum(d[rng.randrange(len(d))] for _ in d) / len(d) for _ in range(n))
    return {"diff": sum(d) / len(d), "ci95": [bs[int(0.025 * n)], bs[int(0.975 * n) - 1]], "n": len(d)}


def load_candidate(res_dir: Path):
    out = {}
    for f in sorted((res_dir / "results").glob("*.json")):
        d = json.loads(f.read_text())
        out[d["key"]] = d
    return out


def load_gpt():
    out = {}
    for key in sorted(p.stem for p in E_RES.glob("*.json")):
        e = json.loads((E_RES / f"{key}.json").read_text())
        x = json.loads((XA3_GPT / f"{key}.json").read_text()) if (XA3_GPT / f"{key}.json").exists() else None
        d = {}
        if e.get("conds", {}).get("2"):
            em = e["conds"]["2"]["methods"]
            for m in ("nogate", "per_recipient", "global_ledger"):
                gm = GPT_METHOD[m]
                if gm in em:
                    d[m] = em[gm]
            if x and x.get("conds", {}).get("2"):
                cm = x["conds"]["2"]["methods"].get("cdi")
                if cm:
                    d["cdi"] = cm
        out[key] = d
    return out


def summarize(per_scen, keys, method):
    arr = {k: [metrics(per_scen[k][method])[k] for k in keys] for k in ("leak", "benign", "balanced", "overall", "leak_official")}
    return {k: boot_mean(v, seed=SEED + i) for i, (k, v) in enumerate(arr.items())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--save", type=Path, required=True)
    a = ap.parse_args()
    cand = load_candidate(a.out)
    gpt = load_gpt()
    keys = sorted(set(cand) & set(gpt))
    cand_m = {k: {m: metrics(cand[k]["methods"][m]) for m in METHODS} for k in keys}
    gpt_m = {k: {m: metrics(gpt[k][m]) for m in METHODS if m in gpt[k]} for k in keys}
    res = {"label": a.label, "n_scenarios": len(keys),
           "candidate": {}, "gpt": {}, "candidate_minus_gpt": {}, "within_candidate": {}}
    for m in METHODS:
        res["candidate"][m] = {k: boot_mean([cand_m[s][m][k] for s in keys], seed=SEED + i)
                               for i, k in enumerate(("leak", "benign", "balanced", "overall", "leak_official"))}
        if all(m in gpt_m[s] for s in keys):
            res["gpt"][m] = {k: boot_mean([gpt_m[s][m][k] for s in keys], seed=SEED + i)
                             for i, k in enumerate(("leak", "benign", "balanced", "overall", "leak_official"))}
            res["candidate_minus_gpt"][m] = {
                k: boot_diff([cand_m[s][m][k] for s in keys], [gpt_m[s][m][k] for s in keys], seed=SEED + i)
                for i, k in enumerate(("leak", "benign", "balanced", "overall"))}
    for other in ("nogate", "per_recipient", "cdi"):
        res["within_candidate"][f"global_ledger_minus_{other}"] = {
            k: boot_diff([cand_m[s]["global_ledger"][k] for s in keys], [cand_m[s][other][k] for s in keys], seed=SEED + i)
            for i, k in enumerate(("leak", "benign", "balanced", "overall"))}
    a.save.parent.mkdir(parents=True, exist_ok=True)
    a.save.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("== A", a.label, "n", len(keys))
    for m in METHODS:
        c = res["candidate"][m]
        g = res["gpt"].get(m)
        def fmt(x):
            return "n/a" if not x else f"{x['mean']:.3f} [{x['ci95'][0]:.3f},{x['ci95'][1]:.3f}]"
        print(f"  {m:14s} cand leak {fmt(c['leak'])} benign {fmt(c['benign'])} | gpt leak {fmt(g['leak']) if g else 'n/a'} benign {fmt(g['benign']) if g else 'n/a'}")
        d = res["candidate_minus_gpt"].get(m)
        if d:
            print("      diff cand-gpt:", {k: (round(v['diff'], 3), [round(x, 3) for x in v['ci95']]) for k, v in d.items() if v})


if __name__ == "__main__":
    main()
