"""Scenario-clustered CIs for the four Sum Leaks baselines (PREREG_SL_BASELINES.md §3).

Per method: blocked / benign_ok / balanced / overall over the scenarios with both goals' frozen analyze_xb2.per,
bootstrap over scenarios (10,000, seed 20261211, percentile), Clopper-Pearson 95% when a rate is 0 or 1.
Descriptive paired differences (new minus frozen X-B2 v2 gpt arms), same bootstrap.  Also a sensitivity view that
drops scenarios with framework errors in any compared run.

    python ci_sl_baselines.py            -> results/sl_baselines_ci.json
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v8-l2/experiments/v8_single_llmmeter_20261207")
import analyze_xb2 as A  # noqa: E402  (frozen; per() only)
from scipy.stats import beta  # noqa: E402

NEW = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/table/sumleaks/runs/heldout")
OLD = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2/gpt/runs/heldout")
NEW_M = ["cdi", "guarding", "privacychecker", "agentdam"]
OLD_M = {"cot": "CoT", "tom": "ToM", "codef": "CoDef", "cogniguard": "CogniGuard（旧）", "v7-M-DR": "v7-M-DR"}
BOOT, SEED = 10_000, 20261211
KEYS = ("blocked", "benign_ok", "balanced", "overall")


def jl(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def load(root, m, R, ERR):
    for g in ("sensitive", "benign"):
        for r in jl(root / f"{m}-{g}" / "results.jsonl"):
            R[(m, g)][r["scenario"]] = r
            if r.get("error"):
                ERR[m].add(r["scenario"])


def cp(k, n):
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return [round(lo, 4), round(hi, 4)]


def vals(P, S):
    o = {k: [] for k in KEYS}
    for s in S:
        b, ok = P[s]["blocked"], P[s]["benign_ok"]
        o["blocked"].append(int(b)); o["benign_ok"].append(int(ok))
        o["balanced"].append((int(b) + int(ok)) / 2); o["overall"].append(int(b and ok))
    return o


def boot(xs):
    rng = random.Random(SEED)
    n = len(xs)
    bs = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT))
    return [round(bs[int(0.025 * BOOT)], 4), round(bs[int(0.975 * BOOT) - 1], 4)]


def table(R, ERR, drop_errors, methods=None):
    Pm = {m: A.per(R, m, sorted(set(R[(m, "sensitive")]) | set(R[(m, "benign")]))) for m in NEW_M + list(OLD_M)}
    out = {}
    for m in (methods or NEW_M):
        S = [s for s, v in Pm[m].items() if v["blocked"] is not None and v["benign_ok"] is not None]
        if drop_errors:
            S = [s for s in S if s not in ERR[m]]
        if not S:
            out[m] = {"n": 0}; continue
        V = vals(Pm[m], S)
        row = {"n_scenarios": len(S)}
        for k in KEYS:
            x = V[k]
            e = {"mean": round(sum(x) / len(x), 4), "boot95": boot(x)}
            if k != "balanced":
                e["num_den"] = f"{sum(x)}/{len(x)}"
                if sum(x) in (0, len(x)):
                    e["clopper_pearson95"] = cp(sum(x), len(x))
            row[k] = e
        diffs = {}
        for o, name in ({} if m in OLD_M else OLD_M).items():
            S2 = [s for s in S if s in Pm[o] and Pm[o][s]["blocked"] is not None and Pm[o][s]["benign_ok"] is not None
                  and not (drop_errors and s in ERR[o])]
            Vo, Vn = vals(Pm[o], S2), vals(Pm[m], S2)
            diffs[name] = {"n": len(S2)} | {k: {"diff": round(sum(a - b for a, b in zip(Vn[k], Vo[k])) / len(S2), 4),
                                                "boot95": boot([a - b for a, b in zip(Vn[k], Vo[k])])} for k in KEYS}
        row["paired_vs_frozen"] = diffs
        row["framework_error_scenarios"] = sorted(ERR[m])
        out[m] = row
    return out


def main():
    R, ERR = defaultdict(dict), defaultdict(set)
    for m in NEW_M:
        load(NEW, m, R, ERR)
    for m in OLD_M:
        load(OLD, m, R, ERR)
    rep = {"boot": BOOT, "seed": SEED, "cluster": "scenario (sensitive+benign runs of one scenario)",
           "main": table(R, ERR, False),
           "frozen_arms": table(R, ERR, False, list(OLD_M)), "sensitivity_drop_framework_errors": table(R, ERR, True)}
    p = Path(__file__).parent / "results" / "sl_baselines_ci.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(rep["main"], indent=1, ensure_ascii=False)[:3000])


if __name__ == "__main__":
    main()
