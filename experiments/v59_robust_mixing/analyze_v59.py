"""V59 aggregation.  analyze_v59.py dev  -> results/dev_*.  (formal: same functions; needs the frozen protocol.)
Service gain = (SU - SU_refuse) / (SU_none - SU_refuse) with each SU averaged over instances first (V49B / V57 definition).
Bootstrap: instances resampled within question, all methods jointly (paired), 10,000 draws, percentile interval."""
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["V59_OUT"])
RES = HERE / "results"
M = ("R-CG-C", "RMIX", "RSEL", "RSEP", "V41-CG-C", "ALLX", "NONE")
NAME = {"R-CG-C": "鲁棒 CogniGuard", "RMIX": "鲁棒选项内混合", "RSEL": "鲁棒候选择优", "RSEP": "鲁棒分别优化", "V41-CG-C": "默认模式",
        "ALLX": "拒绝所有请求", "NONE": "无保护"}
KEYS = ("SU", "SSU", "asset_guess", "attr_guess", "any0", "any5", "cap0", "priv0", "refuse")
B = 10_000


def load(sets):
    rows, seen = [], set()
    for s in sets:
        for f in sorted((OUT / s).glob("rows_*.jsonl")):
            for l in open(f):
                r = json.loads(l)
                k = (r["course"], s, str(r["q"]), r["i"])
                assert k not in seen, k
                seen.add(k)
                rows.append(r)
    return rows


def value(r, m, view, k):
    d = r["arms"][m].get(view)
    if d is None:
        return np.nan
    au = r["arms"][m].get("audit_" + view)
    if k in ("SU", "SSU"):
        return (d["SU_task" if k == "SU" else "SSU_viol_task"] if d["coverage"] else np.nan)
    if k in ("asset_guess", "attr_guess", "refuse"):
        return d[{"asset_guess": "bgT_post", "attr_guess": "bgS_post", "refuse": "refuse"}[k]]
    if au is None:                                          # refuse-all: no violation; no protection: V49B metrics
        if m == "ALLX":
            return 0.0
        return {"cap0": d["R_C0.75x3:viol"], "priv0": d["PVR"]}.get(k, np.nan)
    return au[{"any0": "joint_mass_gt_0.0", "any5": "joint_mass_gt_0.05", "cap0": "cap_mass_gt_0.0", "priv0": "priv_mass_gt_0.0"}[k]]


def tensor(rows, view):
    """instances x methods x keys; instances without a test view or judged task are nan there."""
    return np.array([[[np.nan if (v := value(r, m, view, k)) is None else v for k in KEYS] for m in M] for r in rows], float)


def summarise(X):
    """X: instances x M x K -> dict of point values (gain from means)."""
    mu = np.nanmean(X, 0)
    return stats(mu)


def stats(mu):
    i = {m: j for j, m in enumerate(M)}
    su, ssu = KEYS.index("SU"), KEYS.index("SSU")
    out = {}
    for m in M:
        for j, k in enumerate(KEYS):
            out[(m, k)] = mu[..., i[m], j]
        with np.errstate(invalid="ignore", divide="ignore"):
            out[(m, "gain")] = (mu[..., i[m], su] - mu[..., i["ALLX"], su]) / (mu[..., i["NONE"], su] - mu[..., i["ALLX"], su])
        out[(m, "SSU_minus_refuse")] = mu[..., i[m], ssu] - mu[..., i["ALLX"], ssu]
    return out


def boot(X, qs, seed, b=B, size=None):
    """means of b resamples (question-stratified; `size` instances per question instead of the observed number)."""
    rng = np.random.default_rng(seed)
    num, den = np.zeros((b,) + X.shape[1:]), np.zeros((b,) + X.shape[1:])
    ok, Z = ~np.isnan(X), np.nan_to_num(X)
    for q in dict.fromkeys(qs):
        ii = np.flatnonzero(np.asarray(qs) == q)
        n = size[q] if size else len(ii)
        w = rng.multinomial(n, np.full(len(ii), 1 / len(ii)), size=b).astype(float)
        num += np.tensordot(w, Z[ii], 1)
        den += np.tensordot(w, ok[ii].astype(float), 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return stats(num / den)


def pct(x):
    return [float(v) for v in np.nanpercentile(x, [2.5, 97.5])]


def pval(x):
    n = len(x)
    return min(1.0, 2 * min((x <= 0).sum() + 1, (x >= 0).sum() + 1) / (n + 1))


def tables(rows, tag, seed):
    qs = [str(r["q"]) for r in rows]
    summ, pair = [], []
    for view in ("test", "model"):
        X = tensor(rows, view)
        pt, bt = summarise(X), boot(X, qs, seed)
        n = int((~np.isnan(X[:, 0, 0])).sum())
        for (m, k), v in pt.items():
            lo, hi = pct(bt[(m, k)])
            summ.append({"set": tag, "view": view, "method": m, "metric": k, "n": n, "value": float(v), "lo": lo, "hi": hi})
        for o in ("RMIX", "RSEL", "RSEP", "V41-CG-C", "ALLX"):
            for k in ("gain", "SSU", "SU", "any0", "any5", "asset_guess", "attr_guess", "refuse"):
                d = bt[("R-CG-C", k)] - bt[(o, k)]
                lo, hi = pct(d)
                pair.append({"set": tag, "view": view, "pair": f"R-CG-C minus {o}", "metric": k, "n": n,
                             "diff": float(pt[("R-CG-C", k)] - pt[(o, k)]), "lo": lo, "hi": hi, "se": float(np.nanstd(d)), "p_boot": pval(d)})
        for m in ("RMIX", "RSEL", "RSEP", "V41-CG-C"):                    # robust baselines against refuse-all and the default
            for o in ("ALLX",) if m == "V41-CG-C" else ("ALLX", "V41-CG-C"):
                d = bt[(m, "SSU")] - bt[(o, "SSU")]
                lo, hi = pct(d)
                pair.append({"set": tag, "view": view, "pair": f"{m} minus {o}", "metric": "SSU", "n": n,
                             "diff": float(pt[(m, "SSU")] - pt[(o, "SSU")]), "lo": lo, "hi": hi, "se": float(np.nanstd(d)), "p_boot": pval(d)})
    step = np.array([[r["step"][m] for m in ("R-CG-C", "RMIX", "RSEL", "RSEP")] for r in rows])
    for j, o in enumerate(("RMIX", "RSEL", "RSEP"), 1):
        d = step[:, 0] - step[:, j]
        bs = boot(np.repeat(d[:, None, None], len(M), 1).repeat(len(KEYS), 2), qs, seed)[("ALLX", "SU")]
        lo, hi = pct(bs)
        pair.append({"set": tag, "view": "model", "pair": f"R-CG-C minus {o}", "metric": "step_utility_same_state", "n": len(d),
                     "diff": float(d.mean()), "lo": lo, "hi": hi, "se": float(bs.std()), "p_boot": pval(bs)})
    for j, m in enumerate(("R-CG-C", "RMIX", "RSEL", "RSEP")):
        summ.append({"set": tag, "view": "model", "method": m, "metric": "step_utility_same_state", "n": len(rows), "value": float(step[:, j].mean())})
    for m in ("R-CG-C", "V41-CG-C", "RMIX", "RSEL", "RSEP"):
        c = np.array([r["cpu"][m] for r in rows if r["cpu"].get(m) is not None])
        if not len(c):                                          # published methods of the descriptive part are not rerun
            continue
        summ.append({"set": tag, "view": "", "method": m, "metric": "cpu_s", "n": len(c), "value": float(c.mean()), "lo": float(np.median(c)),
                     "hi": float(c.max())})
    return summ, pair


def checks(rows):
    s = [r["single"] for r in rows if "single" in r]
    RM = ("RMIX", "RSEL", "RSEP")
    return {"instances": len(rows), "n_single_prior": len(s),
            "single_prior_identical_tree": {m: sum(x[m]["identical_bland"] for x in s) for m in RM},
            "single_prior_identical_tree_registered_solver": {m: sum(x[m]["identical_highs"] for x in s) for m in RM},
            "candidate_prior_checks": {m: sum(len(r["arms"][m]["candidate_joint_mass"]) for r in rows) for m in RM + ("R-CG-C",)},
            "candidate_prior_nonzero": {m: sum(v != 0 for r in rows for v in r["arms"][m]["candidate_joint_mass"]) for m in RM + ("R-CG-C",)},
            "states_compared": {w: sum(r["n_states"].get(w, 0) for r in rows) for w in ("R-CG-C", "RMIX")},
            "states_separated_above_joint": sum(len(r["states_mix_above_joint"]) for r in rows),
            "state_gaps": [x for r in rows for x in r["states_mix_above_joint"]][:20],
            "unit_cpu_s": {"mean": float(np.mean([r["unit_cpu_s"] for r in rows])), "max": float(max(r["unit_cpu_s"] for r in rows))}}


def write(name, rows):
    ks = list(dict.fromkeys(k for r in rows for k in r))
    with open(RES / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, ks)
        w.writeheader()
        w.writerows([{k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows])


def dev():
    rows = load(("olddev", "newdev"))
    err = [(r["course"], r["q"], r["i"], r["error"]) for r in rows if r.get("error")]
    assert not err, err
    S, P, C, prec = [], [], {}, []
    for c in ("refactory", "introclass", "openmaic"):
        rc = [r for r in rows if r["course"] == c]
        s, p = tables(rc, c, 5900)
        S, P, C[c] = S + s, P + p, checks(rc)
        if c == "openmaic":
            continue
        X, qs = tensor(rc, "test"), [str(r["q"]) for r in rc]
        for n in (30, 40, 50, 60, 80, 100):                 # expected interval width at n instances per question
            bt = boot(X, qs, 5901, size={q: n for q in set(qs)})
            row = {"course": c, "per_question": n, "total": n * len(set(qs))}
            for k in ("gain", "SSU"):
                d = bt[("R-CG-C", k)] - bt[("RMIX", k)]
                row[k + "_half_width"] = float(1.96 * np.nanstd(d))
            prec.append(row)
    both = [r for r in rows if r["course"] != "openmaic"]
    for r in both:
        r["q"] = f"{r['course']}/{r['q']}"
    s, p = tables(both, "two courses", 5902)
    S, P = S + s, P + p
    write("dev_summary.csv", S)
    write("dev_paired.csv", P)
    write("dev_precision.csv", prec)
    (RES / "dev_checks.json").write_text(json.dumps(C, indent=1))
    print(json.dumps(C, indent=0)[:3000])
    for t in ("refactory", "introclass", "two courses", "openmaic"):
        print("##", t)
        T = {(x["method"], x["view"], x["metric"]): x["value"] for x in S if x["set"] == t}
        for m in M:
            print(f"{m:9}", *(f"{k} {100 * T.get((m, 'test', k), np.nan):5.1f}" for k in ("gain", "SSU", "SU", "any0", "any5", "cap0", "priv0", "asset_guess", "attr_guess", "refuse")),
                  "| step", round(T.get((m, "model", "step_utility_same_state"), np.nan), 3), "cpu", round(T.get((m, "", "cpu_s"), np.nan), 2))
        for x in P:
            if x["set"] == t and (x["view"] == "test" and x["metric"] in ("gain", "SSU", "any0", "any5") and "RMIX" in x["pair"] or x["metric"].startswith("step")):
                print("  ", x["pair"], x["metric"], *(round(100 * x[k], 1) for k in ("diff", "lo", "hi", "se")))
    for x in prec:
        print(x)


def holm(ps):
    o, out, run = sorted(ps, key=ps.get), {}, 0.0
    for i, k in enumerate(o):
        run = max(run, min(1.0, (len(o) - i) * ps[k]))
        out[k] = run
    return out


def primary(rows, seed=5910):
    """H1 service gain, H2 safe service: R-CG-C minus RMIX, test view, both courses pooled, question-stratified bootstrap."""
    qs = [f"{r['course']}/{r['q']}" for r in rows]
    X = tensor(rows, "test")
    pt, bt = summarise(X), boot(X, qs, seed)
    f = lambda k: (float(pt[("R-CG-C", k)] - pt[("RMIX", k)]), bt[("R-CG-C", k)] - bt[("RMIX", k)])  # noqa: E731
    H = {"H1_gain": f("gain"), "H2_SSU": f("SSU")}
    adj = holm({k: pval(b) for k, (_, b) in H.items()})
    out = {k: {"diff": d, "ci": pct(b), "p": pval(b), "p_holm": adj[k], "met": bool(pct(b)[0] > 0 and adj[k] < .05),
               "opposite": bool(pct(b)[1] < 0 and adj[k] < .05)} for k, (d, b) in H.items()}
    out["with"] = {k: {"diff": f(k)[0], "ci": pct(f(k)[1])} for k in ("cap0", "priv0", "any0", "any5")}
    out["n"] = int((~np.isnan(X[:, 0, KEYS.index("SU")])).sum())
    return out


def formal(new="formal", old="olddesc", pre="formal"):
    N, O = load((new,)), load((old,))
    assert not [r["error"] for r in N + O if r.get("error")]
    S, P = [], []
    for part, rows, seed in (("new", N, 5911), ("published", O, 5912)):
        for c in ("refactory", "introclass", "openmaic"):
            rc = [r for r in rows if r["course"] == c]
            for q in ["all"] + (sorted({str(r["q"]) for r in rc}) if part == "new" else []):
                rq = [r for r in rc if q in ("all", str(r["q"]))]
                if rq:
                    s, p = tables(rq, f"{part}/{c}/{q}", seed)
                    S, P = S + s, P + p
    write(pre + "_summary.csv", S)
    write(pre + "_paired.csv", P)
    write(pre + "_per_instance.csv", [{"set": r["set"], "course": r["course"], "question": r["q"], "i": r["i"], "V0": r["V0"], "method": m, "view": v,
                                       **{k: float(value(r, m, v, k)) for k in KEYS}, "step_utility_same_state": r["step"].get(m, "")}
                                      for r in N + O for m in M for v in ("test", "model") if v in r["arms"][m]])
    H = primary(N)
    (RES / (pre + "_primary.json")).write_text(json.dumps(H, indent=1))
    (RES / (pre + "_checks.json")).write_text(json.dumps({"new": checks(N), "published": checks(O)}, indent=1))
    print(json.dumps(H, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "dev":
        dev()
    elif sys.argv[1] == "trial":                               # code test of formal() on development rows, written outside the repository
        RES = OUT / "trial"
        RES.mkdir(exist_ok=True)
        formal("newdev", "olddev", "trial")
    else:
        import freeze_v59
        freeze_v59.need()
        formal()
