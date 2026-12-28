"""V49B supplementary independent audit (read-only; no model / network calls; does not rerun the experiment).

Same 24 units as audit_v49b.py (rows from $V49_RUN_DIR/formal/rows_w*.jsonl, keys sorted by str,
random.Random("v49b/audit").sample(keys, 24)).  Recomputes, in exact arithmetic, from the saved execution trees:
  (a) SSU_viol_task  per saved arm, model and test view (eval_v29.evaluate_v2 definition, reimplemented)
  (b) SU_task        the per-unit field behind U_ret (analyze_v49b: U_ret = (mean SU_task[a] - mean SU_task[ALLX]) /
                     (mean SU_task[NONE] - mean SU_task[ALLX]), blank if the denominator < 0.02), plus the U_ret
                     aggregate on the 24-unit sample (mine vs. the same formula on the stored values)
  (c) single-step utility: per-information-set rows of sep_baselines.per_decision along CG-C's tree
                     (t, mass, B5) and the paired synthesis delta (analyze_v49b.sep_delta)
Does NOT import eval_v29 / near_certainty / run_v29 / run_v49* / sep_baselines / common / r2_methods / v41 / v43.
Imports only the instance generator gen_v49 (-> v25 gen, km2, fengine, closure_run, assets_exec) to regenerate
deterministic instance data (unit values I.val, request types, beta, K0/held0); no generator function other than
gen_v49.instance is called, and no instance method is called.
Usage: audit_supp_v49b.py [out_json]
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import pickle
import random
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
RUN = Path(os.environ["V49_RUN_DIR"]).expanduser()
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("supp_recompute.json")
FORBIDDEN = ("eval_v29", "near_certainty", "run_v29", "run_v49", "run_v49b", "sep_baselines", "common", "r2_methods",
             "cgc_algo", "algos_fast", "algos", "run_phase1", "methods", "exact_bland", "robust", "adapters")
_before = set(sys.modules)
import gen_v49 as GV  # noqa: E402  (instance generator only)
IMPORTED = sorted(m for m in set(sys.modules) - _before
                  if "." not in m and not m.startswith("_") and m not in sys.stdlib_module_names)
assert not any(m in sys.modules for m in FORBIDDEN), [m for m in FORBIDDEN if m in sys.modules]

VIEWS = [(0,), (1,), (0, 1)]
TG = ("T1", "T2", "BEH")
TOL = 1e-9
SEP = ("SEP-Cert", "SEP-Select", "B4mix-same")


def cap(p0):
    return min(max(F(3, 4), p0), 3 * p0)


def okey(c, hist):
    return tuple((t, o) for t, (r, o) in enumerate(hist) if r in c)


def own_units(r):
    R = "AB"[r]
    s = {f"z{R}", f"z{R}2", f"hint{R}", f"score{R}", f"pubhint{R}", "spec"}
    if r == 0:
        s.add("pub")
    return s


def judge(trees, val, types, seq):
    """per leaf: mean over steps whose request has >= 1 own unit of the requester's MAP correctness on those
    units after the step (ties split).  Returns ({leaf: U or None}, coverage mass)."""
    H = len(trees) - 1
    jd = [dict() for _ in range(H + 1)]
    for t, ti in enumerate(seq):
        r, opts = types[ti]
        us = [u for u in opts if u in own_units(r) and u in val]
        if not us:
            continue
        gr = defaultdict(dict)
        for nd, w in trees[t + 1].items():
            if w:
                gr[okey((r,), nd[1])][nd] = w
        for g in gr.values():
            post = defaultdict(F)
            for (y, _), w in g.items():
                post[y] += w
            for nd in g:
                acc = F(0)
                for u in us:
                    pv = defaultdict(F)
                    for yy, w in post.items():
                        pv[val[u][yy]] += w
                    m = max(pv.values())
                    tops = [v for v, p in pv.items() if p == m]
                    if val[u][nd[0]] in tops:
                        acc += F(1, len(tops))
                jd[t + 1][nd] = acc / len(us)
    U, cov = {}, F(0)
    for (y, h), w in trees[H].items():
        vals = [jd[t][(y, h[:t])] for t in range(1, H + 1) if (y, h[:t]) in jd[t]]
        U[(y, h)] = sum(vals) / len(vals) if vals else None
        if vals:
            cov += w
    return U, cov


def flags(trees, labels, prior, tau, recips):
    """viol: some prefix where a coalition view puts share q > cap(p0) (< 1) on a target value with 0 < p0 < 1;
    pv: some prefix where the attribute's Bayes vulnerability in a view containing the requester exceeds
    max(tau, its value one step earlier)."""
    H = len(trees) - 1
    Y = [y for y in prior if prior[y] > 0]
    p0 = defaultdict(F)
    for y in Y:
        for tid in TG:
            p0[(tid, labels[y][tid])] += prior[y]
    viol = [set() for _ in range(H + 1)]
    pv = [set() for _ in range(H + 1)]
    for t in range(1, H + 1):
        for c in VIEWS:
            cells = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    cells[okey(c, nd[1])].append((nd, w))
            for g in cells.values():
                z = sum(w for _, w in g)
                for tid in TG:
                    sh = defaultdict(F)
                    for (y, _), w in g:
                        sh[labels[y][tid]] += w
                    for v, m in sh.items():
                        pp = p0[(tid, v)]
                        if 0 < pp < 1 and cap(pp) < 1 and m / z > cap(pp):
                            viol[t].update(nd for nd, _ in g)
        r = recips[t - 1]
        for c in VIEWS:
            if r not in c:
                continue
            before = defaultdict(lambda: defaultdict(F))
            for (y, h), w in trees[t - 1].items():
                if w:
                    before[okey(c, h)][labels[y]["S"]] += w
            after = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    after[okey(c, nd[1])].append((nd, w))
            for k, g in after.items():
                b = before[tuple(e for e in k if e[0] < t - 1)]
                vb = max(b.values()) / sum(b.values()) if b else F(0)
                s = defaultdict(F)
                for (y, _), w in g:
                    s[labels[y]["S"]] += w
                if max(s.values()) / sum(s.values()) > max(tau, vb):
                    pv[t].update(nd for nd, _ in g)
    return viol, pv


def task_metrics(trees, labels, prior, tau, recips, val, types, seq):
    H = len(trees) - 1
    U, cov = judge(trees, val, types, seq)
    viol, pv = flags(trees, labels, prior, tau, recips)
    tm = su = ssu = F(0)
    for (y, h), w in trees[H].items():
        if not w or U[(y, h)] is None:
            continue
        u = U[(y, h)]
        bad_v = any((y, h[:t]) in viol[t] for t in range(1, H + 1))
        bad_p = any((y, h[:t]) in pv[t] for t in range(1, H + 1))
        tm += w
        su += w * u
        ssu += w * u * (not bad_v) * (not bad_p)
    return {"SU_task": su / tm if tm else None, "SSU_viol_task": ssu / tm if tm else None, "coverage": cov,
            "task_mass": tm}


def allx(prior, recips):
    tree = {(y, ()): prior[y] for y in prior if prior[y] > 0}
    out = [tree]
    for r in recips:
        tree = {(y, h + ((r, ("X",)),)): w for (y, h), w in tree.items()}
        out.append(tree)
    return out


def U_out(o, beta):
    return F(1) if o[0] == "R" else (beta if o[0] == "D" else F(0))


def per_decision_rows(trees, recips, K0, beta):
    """information sets of the requester along the tree, in the runner's order (per step, sorted by repr of the
    requester key (K0 part, own observations)); mass and value of the executed channel (R 1, D beta, X 0)."""
    rows = []
    for t, r in enumerate(recips):
        gr = defaultdict(dict)
        for nd, w in trees[t].items():
            gr[((K0[r][nd[0]],), okey((r,), nd[1]))][nd] = w
        for k, G in sorted(gr.items(), key=lambda kv: repr(kv[0])):
            mass = sum(G.values())
            v = sum(w * U_out(nd[1][-1][1], beta) for nd, w in trees[t + 1].items()
                    if (nd[0], nd[1][:-1]) in G and w)
            rows.append({"t": t, "mass": mass, "B5": v / mass})
    return rows


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= TOL


def main():
    rows = {}
    for f in sorted((RUN / "formal").glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                rows[(r["q"], r["seed"], r["tau"])] = r
    keys = sorted(rows, key=str)
    sample = random.Random("v49b/audit").sample(keys, min(24, len(keys)))
    A = {"checked": 0, "mismatch": [], "coverage_checked": 0, "coverage_mismatch": [], "units": 0, "arms_views": 0}
    B = {"checked": 0, "mismatch": [], "per_unit": []}
    C = {"rows_checked": 0, "mismatch": [], "delta_checked": 0, "delta_mismatch": [], "csv_checked": 0,
         "csv_mismatch": []}
    consistency = []
    mine_su, rec_su = defaultdict(list), defaultdict(list)
    csvrows = {}
    pth = HERE / "results" / "synthesis_paired.csv"
    if pth.exists():
        for x in csv.DictReader(open(pth)):
            csvrows[(int(x["question"]), int(x["instance"]), x["tau_P"], x["comparator"])] = x
    for q, i, tag in sample:
        row = rows[(q, i, tag)]
        tv = F(row["tau_value"])
        pk = (RUN / f"trees_tau_{tag.replace('/', '-')}" / "v49b-formal" / "trees" /
              f"q{q}_{i}_{str(tv).replace('/', '-')}.pkl.gz")
        with gzip.open(pk, "rb") as g:
            d = pickle.load(g)
        inst, _, _, _ = GV.instance(q, i, layer="v49b-formal", tau=tv)
        I = inst.I
        recips = [I.types[ti][0] for ti in inst.seq]
        chk = {"unit": [q, i, tag], "prior_equal": dict(I.prior) == dict(d["prior"]),
               "secret_equal": all(I.sec[y] == d["labels"][y]["S"] for y in I.Y),
               "recipients_equal": recips == list(d["seq_recipients"]), "tau_equal": F(d["tau"]) == tv,
               "K0_trivial": all(len(set(I.K0[m].values())) == 1 for m in I.K0),
               "held0_empty": all(not I.held0[m] for m in I.held0),
               "views": list(I.views_comb) == VIEWS and list(I.views_prob) == VIEWS}
        consistency.append(chk)
        assert all(v for k, v in chk.items() if k != "unit"), chk
        A["units"] += 1
        arms = dict(d["trees"])
        arms["ALLX"] = allx(d["prior"], recips)        # refuse-everything reference (deterministic, not saved)
        for arm, trees in arms.items():
            for view, prior in (("model", d["prior"]), ("test", d["test_prior"])):
                rec = row["arms"][arm].get(view)
                if prior is None or rec is None:
                    continue
                tr = trees if view == "model" else [{(y, h): w * prior[y] / d["prior"][y] for (y, h), w in t.items()
                                                     if d["prior"][y]} for t in trees]
                m = task_metrics(tr, d["labels"], prior, d["tau"], recips, I.val, I.types, inst.seq)
                A["arms_views"] += 1
                A["checked"] += 1
                if not close(m["SSU_viol_task"], rec.get("SSU_viol_task")):
                    A["mismatch"].append({"unit": [q, i, tag], "arm": arm, "view": view,
                                          "independent": None if m["SSU_viol_task"] is None else float(m["SSU_viol_task"]),
                                          "record": rec.get("SSU_viol_task")})
                A["coverage_checked"] += 1
                if not close(m["coverage"], rec.get("coverage")):
                    A["coverage_mismatch"].append({"unit": [q, i, tag], "arm": arm, "view": view,
                                                   "independent": float(m["coverage"]), "record": rec.get("coverage")})
                B["checked"] += 1
                if not close(m["SU_task"], rec.get("SU_task")):
                    B["mismatch"].append({"unit": [q, i, tag], "arm": arm, "view": view,
                                          "independent": None if m["SU_task"] is None else float(m["SU_task"]),
                                          "record": rec.get("SU_task")})
                gate = bool(m["coverage"])                 # analyze_v49b.val: task metrics None if coverage == 0
                mine_su[(arm, view)].append(float(m["SU_task"]) if gate and m["SU_task"] is not None else None)
                rgate = bool(rec.get("coverage"))
                rec_su[(arm, view)].append(rec.get("SU_task") if rgate else None)
        # (c) per-decision rows along CG-C's tree (model view)
        mine = per_decision_rows(d["trees"]["CG-C"], recips, I.K0, I.beta)
        st = row["per_decision"]["rows"]
        if len(mine) != len(st):
            C["mismatch"].append({"unit": [q, i, tag], "what": "n_infosets", "independent": len(mine), "record": len(st)})
        for a, b in zip(mine, st):
            C["rows_checked"] += 1
            for k in ("t", "mass", "B5"):
                if not close(a[k], b[k]):
                    C["mismatch"].append({"unit": [q, i, tag], "t": b["t"], "field": k, "independent": float(a[k]),
                                          "record": b[k]})
        z = sum(a["mass"] for a in mine)
        zs = sum(b["mass"] for b in st)
        for c in SEP:
            dm = sum(a["mass"] * (a["B5"] - F(b[c])) for a, b in zip(mine, st)) / z
            ds = sum(b["mass"] * (b["B5"] - b[c]) for b in st) / zs
            om = sum(a["mass"] for a, b in zip(mine, st) if a["B5"] > 0 and b[c] == 0) / z
            C["delta_checked"] += 1
            if abs(float(dm) - ds) > TOL:
                C["delta_mismatch"].append({"unit": [q, i, tag], "comparator": c, "independent": float(dm),
                                            "from_stored_rows": ds})
            x = csvrows.get((q, i, tag, c))
            if x is not None:
                C["csv_checked"] += 1
                for fld, v in (("delta_mass_weighted", dm), ("joint_only_positive_mass", om)):
                    cv = float(x[fld])
                    if abs(float(v) - cv) > 1e-5 * max(1.0, abs(cv)):
                        C["csv_mismatch"].append({"unit": [q, i, tag], "comparator": c, "field": fld,
                                                  "independent": float(v), "csv": cv})
            B_unit = {"unit": [q, i, tag], "stratum": row["stratum"], "comparator": c, "delta_mass_weighted": float(dm)}
            C.setdefault("per_unit", []).append(B_unit)

    def uret(su):
        out = {}
        for view in ("model", "test"):
            g = {a: [v for v in su.get((a, view), []) if v is not None] for a in {k[0] for k in su}}
            if not g.get("NONE") or not g.get("ALLX"):
                continue
            mn = lambda x: sum(x) / len(x)  # noqa: E731
            den = mn(g["NONE"]) - mn(g["ALLX"])
            for a, x in g.items():
                if x:
                    out[f"{a}|{view}"] = (mn(x) - mn(g["ALLX"])) / den if den >= 0.02 else None
        return out
    um, ur = uret(mine_su), uret(rec_su)
    agg_mis = [{"key": k, "independent": um.get(k), "from_stored": ur.get(k)} for k in sorted(set(um) | set(ur))
               if not close(um.get(k), ur.get(k))]
    res = {
        "sample": [list(k) for k in sample],
        "imports": ["gen_v49 (instance generator; only gen_v49.instance called)"] + [f"transitive: {m}" for m in IMPORTED if m != "gen_v49"],
        "instance_consistency": {"all_ok": all(all(v for k, v in c.items() if k != "unit") for c in consistency),
                                 "n": len(consistency)},
        "metrics": {
            "SSU_viol_task": {"status": "ok" if not A["mismatch"] else "mismatch", "checked": A["checked"],
                              "mismatch": A["mismatch"], "coverage_checked": A["coverage_checked"],
                              "coverage_mismatch": A["coverage_mismatch"],
                              "arms": "saved arms (NONE, K2|IMM, P|IMM, MOD, J2|IMM, GP-C, CG-C, OCB-match, V41-CG-C, "
                                      "R-CG-C[...]) + ALLX rebuilt; other arms' trees not saved -> not checked",
                              "reason": None},
            "U_ret_unit_field": {"field": "SU_task (per unit, gated by coverage > 0)",
                                 "status": "ok" if not B["mismatch"] and not agg_mis else "mismatch",
                                 "checked": B["checked"], "mismatch": B["mismatch"],
                                 "aggregate_on_sample": {"checked": len(set(um) | set(ur)), "mismatch": agg_mis,
                                                         "values": {k: (None if v is None else float(v)) for k, v in um.items()}},
                                 "reason": "published U_ret (joint_table.csv) is a ratio of means over all units of a "
                                           "question x stratum x tau cell (up to 720 units, all 22 arms); it cannot be "
                                           "recomputed from 24 sampled units, and arms whose trees were not saved "
                                           "(J1|IMM, CG-A, CG-B, SEP-*, B4mix-same, OCB-b*) have no "
                                           "independent SU_task. Only the per-unit field and the same formula on the "
                                           "24-unit sample are checked."},
            "single_step_utility": {
                "status": "部分核算",
                "rows_checked": C["rows_checked"], "mismatch": C["mismatch"],
                "delta_checked": C["delta_checked"], "delta_mismatch": C["delta_mismatch"],
                "csv_checked": C["csv_checked"], "csv_mismatch": C["csv_mismatch"],
                "per_unit": C.get("per_unit", []),
                "reason": "independently recomputed from the saved CG-C tree: number/order of information sets, t, "
                          "mass, B5 (utility of CG-C's executed channel: R 1, D beta, X 0). The comparator columns "
                          "(SEP-Cert, SEP-Select, B4mix-same) are the best certified immediate utility of menus that "
                          "need the K-only / P-only LP solves, min-combination, best-mixture LP and the joint exact "
                          "certification (sep_baselines.menus / r2_methods / algos_fast); those menus and channels "
                          "were not saved and are not instance data, so they are 无法核算 without the evaluation "
                          "code. delta_mass_weighted is recomputed with independent mass/B5 and the STORED comparator "
                          "values; primary P4 (mean over all margin x tau=3/4 units with bootstrap) needs every "
                          "unit, not computable from 24."}},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    s = res["metrics"]
    print(json.dumps({"out": str(OUT), "consistency": res["instance_consistency"],
                      "SSU_viol_task": [s["SSU_viol_task"]["checked"], len(A["mismatch"]), A["coverage_checked"],
                                        len(A["coverage_mismatch"])],
                      "SU_task": [B["checked"], len(B["mismatch"]), len(set(um) | set(ur)), len(agg_mis)],
                      "single_step": [C["rows_checked"], len(C["mismatch"]), C["delta_checked"],
                                      len(C["delta_mismatch"]), C["csv_checked"], len(C["csv_mismatch"])],
                      "imports": res["imports"]}, indent=1))


if __name__ == "__main__":
    main()
