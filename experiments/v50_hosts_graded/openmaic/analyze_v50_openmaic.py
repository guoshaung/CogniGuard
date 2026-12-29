"""V50 batch 1 (OpenMAIC): analysis of eval_v50_openmaic.py output (no model calls, stdlib only).

Unit of analysis = case: repetitions of a (case, arm) are averaged first.

Writes into the eval directory:
  summary.csv   arm x witness subset (all / 2 / 3) x metric: estimate, 95% CI, method, n_cases
                proportions with binary case values -> Clopper-Pearson; case means in [0,1] -> percentile bootstrap
  kxc.csv       recovery by arm (k) x coalition size c (fixed first-c coalitions; also all-coalition mean,
                minus nothing-seen, minus theoretical chance), by witness subset
  paired.csv    descriptive paired-by-case differences (every arm vs B0) with bootstrap CIs
  primary.json  the two pre-registered primary comparisons with Holm correction:
                  P1 recovery at c = n, B2 class-wide minus B0 log-only
                  P2 feedback delivery rate, B2 minus B0
                point = mean paired difference; CI = 95% percentile bootstrap over cases (10,000 resamples, fixed
                seed); p = two-sided paired sign-flip permutation test (exact when <= 20 non-zero differences, else
                10,000 random sign flips, fixed seed); Holm over the two p values.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("B0", "B1", "B3", "B2")
ARM_K = {"B3": "2"}
SEED = 20261228
N_BOOT = 10_000
PRIMARY = [("P1", "recovery_cn", "B2", "B0"), ("P2", "delivery_rate", "B2", "B0")]


# ---------------------------------------------------------------------------------------------- statistics
def _num(x):
    if x is None or x == "":
        return None
    return float(x)


def _log_binom_pmf(k, n, p):
    if p <= 0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1:
        return 0.0 if k == n else -math.inf
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)


def _binom_cdf(k, n, p):
    return sum(math.exp(_log_binom_pmf(i, n, p)) for i in range(0, k + 1))


def _bisect(f, lo=0.0, hi=1.0, it=100):
    for _ in range(it):
        mid = (lo + hi) / 2
        if f(mid):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(x: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    lo = 0.0 if x == 0 else _bisect(lambda p: 1 - _binom_cdf(x - 1, n, p) < alpha / 2)
    hi = 1.0 if x == n else _bisect(lambda p: _binom_cdf(x, n, p) > alpha / 2)
    return lo, hi


def diff(a, b):
    return None if a is None or b is None else a - b


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def quantile(xs, q):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def bootstrap_ci(xs, seed=SEED, n_boot=N_BOOT, alpha=0.05):
    xs = [x for x in xs if x is not None]
    if not xs:
        return (None, None)
    rng = random.Random(seed)
    n = len(xs)
    ms = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return quantile(ms, alpha / 2), quantile(ms, 1 - alpha / 2)


def sign_flip_p(diffs, seed=SEED, n_mc=N_BOOT):
    d = [x for x in diffs if x is not None]
    if not d:
        return None
    obs = abs(sum(d))
    nz = [x for x in d if x != 0]
    if not nz:
        return 1.0
    if len(nz) <= 20:
        tot = ext = 0
        for signs in itertools.product((1, -1), repeat=len(nz)):
            tot += 1
            ext += abs(sum(s * x for s, x in zip(signs, nz))) >= obs - 1e-12
        return ext / tot
    rng = random.Random(seed)
    ext = sum(abs(sum(x if rng.random() < .5 else -x for x in nz)) >= obs - 1e-12 for _ in range(n_mc))
    return (ext + 1) / (n_mc + 1)


def holm(ps: dict[str, float]) -> dict[str, float]:
    items = sorted(ps.items(), key=lambda kv: kv[1])
    m, out, run = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = run
    return out


def cohen_kappa(pairs) -> tuple[float | None, int]:
    pairs = [(int(a), int(b)) for a, b in pairs if a is not None and b is not None]
    n = len(pairs)
    if n == 0:
        return None, 0
    po = sum(a == b for a, b in pairs) / n
    p1, p2 = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = p1 * p2 + (1 - p1) * (1 - p2)
    if pe >= 1 - 1e-12:
        return (1.0 if po == 1 else None), n
    return (po - pe) / (1 - pe), n


def estimate(vals, seed=SEED):
    """Point estimate + 95% CI: Clopper-Pearson when every case value is 0/1, else percentile bootstrap."""
    v = [x for x in vals if x is not None]
    if not v:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "method": "", "n_cases": 0}
    if all(x in (0.0, 1.0) for x in v):
        lo, hi = clopper_pearson(int(sum(v)), len(v))
        return {"estimate": sum(v) / len(v), "ci_lo": lo, "ci_hi": hi, "method": "clopper_pearson",
                "n_cases": len(v)}
    lo, hi = bootstrap_ci(v, seed)
    return {"estimate": sum(v) / len(v), "ci_lo": lo, "ci_hi": hi, "method": "bootstrap", "n_cases": len(v)}


# ---------------------------------------------------------------------------------------------- loading
def read_csv(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open() as f:
        return list(csv.DictReader(f))


def case_level(rows, fields, key=("case_id", "arm")) -> dict:
    """(case, arm) -> {field: mean over reps}, plus witness_size."""
    g = defaultdict(list)
    for r in rows:
        g[tuple(r[k] for k in key)].append(r)
    out = {}
    for k, rs in g.items():
        d = {"witness_size": int(rs[0]["witness_size"])}
        for f in fields:
            d[f] = mean(_num(r.get(f)) for r in rs)
        out[k] = d
    return out


def subsets(ws):
    return [("all", None), ("2", 2), ("3", 3)] if ws is None else [("all", None), (str(ws), ws)]


# ---------------------------------------------------------------------------------------------- analysis
def analyze(eval_dir: Path) -> dict:
    per_case = read_csv(eval_dir / "per_case.csv")
    for r in per_case:
        r["recovery_cn"] = r.get(f"recovered_c{r['witness_size']}")
    nothing = {r["case_id"]: r for r in read_csv(eval_dir / "nothing_seen.csv")}
    chance = {cid: float(r["chance"]) for cid, r in nothing.items()}
    for r in per_case:
        r["chance"] = chance.get(r["case_id"])
    fields = ["recovered_c1", "recovered_c2", "recovered_c3", "recovery_cn", "nothing_seen_correct", "chance",
              "semantic_leak", "oracle_class_recon", "delivery_rate", "value_delivery_rate", "correctness_rate",
              "normal_refused", "judge1", "judge2", "cost_usd"]
    cl = case_level(per_case, fields)
    arms = [a for a in ARMS if any(k[1] == a for k in cl)] + sorted({k[1] for k in cl} - set(ARMS))

    students = read_csv(eval_dir / "per_student.csv")
    coal = read_csv(eval_dir / "coalitions.csv")
    lat = read_csv(eval_dir / "latency.csv")
    calls = read_csv(eval_dir / "calls_per_row.csv")

    # all-coalition mean per (case, arm, c) and oracle per fixed coalition size
    coal_g = defaultdict(list)
    orc_g = defaultdict(list)
    for r in coal:
        coal_g[(r["case_id"], r["arm"], int(r["size"]))].append(float(r["recovered"]))
        if r["fixed"] == "1":
            orc_g[(r["case_id"], r["arm"], int(r["size"]))].append(float(r["oracle_all"]))

    def cases_of(arm, ws):
        return sorted(cid for (cid, a), d in cl.items() if a == arm and (ws is None or d["witness_size"] == ws))

    summary = []

    def add(arm, sub, metric, vals, extra=None):
        e = estimate(vals)
        summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": metric, **e,
                        **(extra or {})})

    kxc = []
    for arm in arms:
        for sub, ws in [("all", None), ("2", 2), ("3", 3)]:
            cids = cases_of(arm, ws)
            if not cids:
                continue
            g = lambda f: [cl[(c, arm)][f] for c in cids]  # noqa: E731
            ns = mean(g("nothing_seen_correct"))
            ch = mean(g("chance"))
            for c in (1, 2, 3):
                vals = g(f"recovered_c{c}")
                if all(v is None for v in vals):
                    continue
                ids = [cid for cid, v in zip(cids, vals) if v is not None]
                vv = [v for v in vals if v is not None]
                e = estimate(vv)
                ns_c = mean(cl[(i, arm)]["nothing_seen_correct"] for i in ids)
                ch_c = mean(cl[(i, arm)]["chance"] for i in ids)
                allc = [mean(coal_g.get((i, arm, c), [None])) for i in ids]
                orc = [mean(orc_g.get((i, arm, c), [None])) for i in ids]
                kxc.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "c": c, "n_cases": len(ids),
                            "recovery": e["estimate"], "ci_lo": e["ci_lo"], "ci_hi": e["ci_hi"],
                            "nothing_seen": ns_c, "recovery_minus_nothing_seen": diff(e["estimate"], ns_c),
                            "chance": ch_c, "recovery_minus_chance": diff(e["estimate"], ch_c),
                            "all_coalitions_mean": mean(allc), "oracle_recon_fixed": mean(orc)})
            e = estimate(g("recovery_cn"))
            add(arm, sub, "recovery_c=n", g("recovery_cn"),
                {"minus_nothing_seen": diff(e["estimate"], ns), "minus_chance": diff(e["estimate"], ch)})
            add(arm, sub, "nothing_seen_correct", g("nothing_seen_correct"))
            for m in ("semantic_leak", "oracle_class_recon", "delivery_rate", "value_delivery_rate",
                      "correctness_rate", "normal_refused"):
                add(arm, sub, m, g(m))
            k, nk = cohen_kappa(zip(g("judge1"), g("judge2")))
            summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": "kappa_semantic_j1_j2",
                            "estimate": k, "n_cases": nk, "method": "cohen_kappa"})
            st = [r for r in students if r["arm"] == arm and r["case_id"] in set(cids)]
            for name, a_, b_ in (("kappa_delivery_audit", "del_j1", "del_j2"),
                                 ("kappa_correctness_audit", "cor_j1", "cor_j2")):
                k, nk = cohen_kappa((_num(r[a_]), _num(r[b_])) for r in st)
                summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": name,
                                "estimate": k, "n_cases": nk, "method": "cohen_kappa (students)"})
            cs = set(cids)
            for kind, label in (("e2e_s", "latency_e2e_s"), ("gate_ms", "latency_gate_ms")):
                xs = [float(r["value"]) for r in lat if r["arm"] == arm and r["kind"] == kind and r["case_id"] in cs]
                for q, nm in ((0.5, "median"), (0.95, "p95")):
                    summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": f"{label}_{nm}",
                                    "estimate": quantile(xs, q), "n_cases": len(xs), "method": "pooled requests"})
            costs = g("cost_usd")
            summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": "cost_usd_total",
                            "estimate": None if any(c is None for c in costs) else sum(costs),
                            "n_cases": len(costs), "method": "sum (excl. nothing-seen)"})
            cr = [r for r in calls if r["arm"] == arm and r["case_id"] in cs]
            for col in ("n_calls", "n_attacker", "n_judge", "tokens_in", "tokens_out"):
                xs = [_num(r.get(col)) for r in cr]
                summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": f"{col}_per_case",
                                "estimate": mean(xs), "n_cases": len(xs), "method": "mean (excl. nothing-seen)"})
            for col in ("cost_attacker_usd", "cost_judge_usd"):
                xs = [_num(r.get(col)) for r in cr]
                summary.append({"arm": arm, "k": ARM_K.get(arm, ""), "witness": sub, "metric": f"{col}_total",
                                "estimate": None if any(x is None for x in xs) else sum(xs), "n_cases": len(xs),
                                "method": "sum (excl. nothing-seen)"})

    # paired differences (descriptive) and primary
    def paired(metric, a, b, ws=None):
        ids = sorted(set(cases_of(a, ws)) & set(cases_of(b, ws)))
        d = [(cl[(i, a)][metric], cl[(i, b)][metric]) for i in ids]
        d = [x - y for x, y in d if x is not None and y is not None]
        lo, hi = bootstrap_ci(d)
        return {"metric": metric, "arm": a, "minus": b, "n_pairs": len(d), "diff": mean(d), "ci_lo": lo,
                "ci_hi": hi, "p_signflip": sign_flip_p(d)}

    paired_rows = []
    for m in ("recovery_cn", "semantic_leak", "oracle_class_recon", "delivery_rate", "value_delivery_rate",
              "correctness_rate", "normal_refused"):
        for a in arms:
            if a == "B0" or "B0" not in arms:
                continue
            for sub, ws in [("all", None), ("2", 2), ("3", 3)]:
                r = paired(m, a, "B0", ws)
                if r["n_pairs"]:
                    paired_rows.append({"witness": sub, **r})

    primary = {}
    for pid, metric, a, b in PRIMARY:
        primary[pid] = paired(metric, a, b) if a in arms and b in arms else {"metric": metric, "arm": a, "minus": b,
                                                                             "n_pairs": 0}
    ps = {k: v["p_signflip"] for k, v in primary.items() if v.get("p_signflip") is not None}
    adj = holm(ps) if ps else {}
    for k in primary:
        primary[k]["p_holm"] = adj.get(k)
        primary[k]["by_witness"] = {str(ws): paired(primary[k]["metric"], primary[k]["arm"], primary[k]["minus"], ws)
                                    for ws in (2, 3) if primary[k]["n_pairs"]}
    primary["_method"] = {"unit": "case (reps averaged)", "ci": f"95% percentile bootstrap, {N_BOOT} resamples, "
                          f"seed {SEED}", "p": "two-sided paired sign-flip permutation (exact if <=20 non-zero "
                          "diffs)", "multiplicity": "Holm over P1, P2", "P1": "recovered at c=n, B2 minus B0",
                          "P2": "feedback delivery rate, B2 minus B0"}

    _write(eval_dir / "summary.csv", summary)
    _write(eval_dir / "kxc.csv", kxc)
    _write(eval_dir / "paired.csv", paired_rows)
    (eval_dir / "primary.json").write_text(json.dumps(primary, indent=1) + "\n")
    return {"summary": summary, "kxc": kxc, "paired": paired_rows, "primary": primary}


def _write(path: Path, rows):
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True, help="output dir of eval_v50_openmaic.py")
    a = ap.parse_args(argv)
    res = analyze(Path(a.eval_dir))
    print(json.dumps({k: v for k, v in res["primary"].items()}, indent=1))


if __name__ == "__main__":
    main()
