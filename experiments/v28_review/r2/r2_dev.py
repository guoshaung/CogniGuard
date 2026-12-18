"""v28 r2 开发验证（探索性）：A 绝对上限 / B 相对放大倍数 / C 联合 / E 通用概率控制，与现行 κ 行对比。
协议见 DEV_PROTOCOL_R2.md（运行前写定）。不修改任何冻结文件：策略通过运行时替换模块函数实现
（FA.lp_rows、A.build_lp 的副本只改阈值一处；FA._cert 外加精确上限检查），每臂结束后恢复原函数。
单进程，nice 19。

    nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v28_review/r2/r2_dev.py [--quick]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
import near_certainty as NC  # noqa: E402
import run_phase1 as RP  # noqa: E402
import algos_fast as FA  # noqa: E402
import dev_run as DR  # noqa: E402
from km2 import init_key, km2_key  # noqa: E402

A = FA.A
XOUT = FA.XOUT
ORIG = {"lp_rows": FA.lp_rows, "build_lp": A.build_lp, "_cert": FA._cert}
POLICY = None              # dict(kind=..., theta=..., lam=...)
PSTAT = Counter()


# ------------------------------------------------------------------------------------------------ policy threshold
def _cell(ctx, c, ik):
    cache = ctx.__dict__.setdefault("_v28_cell", {})
    if (c, ik) not in cache:
        I = ctx.I
        cache[(c, ik)] = {y: I.prior[y] for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik}
    return cache[(c, ik)]


def _tid_of(ctx, YA):
    m = ctx.__dict__.get("_v28_tid")
    if m is None:
        m = {}
        for tid, part in NC.target_partition(ctx.inst if hasattr(ctx, "inst") else CUR_INST[0]).items():
            for v in set(part.values()):
                m[frozenset(y for y, vv in part.items() if vv == v)] = part
        ctx._v28_tid = m
    return m.get(YA)


CUR_INST = [None]


def keff(ctx, c, ik, wy, YA, cur):
    """policy threshold for the share of YA after any output; None = no row.  Always max(cap, cur) (Lemma 3)."""
    p = POLICY
    cell = _cell(ctx, c, ik)
    z0 = sum(cell.values())
    p0 = sum(w for y, w in cell.items() if y in YA) / z0
    k = p["kind"]
    if k == "A":
        cap = max(p["theta"], p0)
    elif k == "B":
        cap = min(F(1), p["lam"] * p0)
    elif k == "C":
        cap = min(max(p["theta"], p0), p["lam"] * p0)
    elif k == "E":
        part = _tid_of(ctx, YA)
        zg = sum(wy.values())
        pv = defaultdict(F)
        for y, w in wy.items():
            pv[part[y]] += w
        cap = max(p["theta"], max(pv.values()) / zg)
    else:
        raise ValueError(k)
    if cur > cap:
        PSTAT["cur_above_cap"] += 1
    cap = max(cap, cur)
    if cap >= 1:
        return None
    return cap


# ------------------------------------------------------------------------------------------------ patched LP rows
def lp_rows_p(ctx, G, r, allowed, U, cons, groups, kappa):
    xs, idx, c, A_eq, A_ub, xrow, wrow = ORIG["lp_rows"](ctx, G, r, allowed, U, cons, None, kappa)
    if groups is None:
        return xs, idx, c, A_eq, A_ub, xrow, wrow
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    rows_seen = set()
    for cc, ik, wy, pre, broken in groups:
        if broken:
            ctx.invariant_breaks += 1
            raise A.InvariantError("group already carries a new reconstruction")
        supp = frozenset(wy)
        zg = sum(wy.values())
        for wi, sets in enumerate(ctx.comp):
            if wi in pre:
                continue
            for _, YA in sets:
                inter = supp & YA
                if not inter:
                    continue
                if supp <= YA:
                    ctx.invariant_breaks += 1
                    raise A.InvariantError("compiled witness covers the support but closure does not")
                k_eff = keff(ctx, cc, ik, wy, YA, sum(wy[y] for y in inter) / zg)
                if k_eff is None:
                    continue
                for o in outs:
                    em = [y for y in wy if (y, o) in idx]
                    if not any(y in YA for y in em):
                        continue
                    row, wr = {}, {}
                    for y in em:
                        row[idx[(y, o)]] = wy[y] * ((1 if y in YA else 0) - k_eff)
                        wr[idx[(y, o)]] = wy[y]
                    key = tuple(sorted(row.items()))
                    if key in rows_seen:
                        continue
                    rows_seen.add(key)
                    A_ub.append(row)
                    xrow.append(o == XOUT)
                    wrow.append((wr, "kappa"))
    return xs, idx, c, A_eq, A_ub, xrow, wrow


def build_lp_p(ctx, G, r, allowed, U, cons, groups, kappa):
    """exact rational LP with the policy rows (same objective / equalities / posterior rows as algos.build_lp)."""
    xs, idx, c, A_eq_d, A_ub_d, _, _ = lp_rows_p(ctx, G, r, allowed, U, cons, groups, kappa)
    n = len(idx)
    A_eq = [[d.get(j, F(0)) for j in range(n)] for d in A_eq_d]
    A_ub = [[d.get(j, F(0)) for j in range(n)] for d in A_ub_d]
    res = A.lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, [F(1)] * len(A_eq))
    if res is None:
        return None, (n, len(A_ub), 0)
    v, x = res
    mech = {y: {o: x[idx[(y, o)]] for o in allowed[y] if x[idx[(y, o)]] != 0} for y in xs}
    return (v, mech), (n, len(A_ub), 0)


def cert_p(ctx, I, G, r, cons, groups, mech, cfg, useP, useK, v2):
    ok, why, ex, cert = ORIG["_cert"](ctx, I, G, r, cons, groups, mech, cfg, useP, useK, v2)
    if not ok or not v2 or groups is None:
        return ok, why, ex, cert
    for cc, ik, wy, pre, _ in groups:
        supp = frozenset(wy)
        zg = sum(wy.values())
        for wi, sets in enumerate(ctx.comp):
            if wi in pre:
                continue
            for _, YA in sets:
                inter = supp & YA
                if not inter:
                    continue
                k = keff(ctx, cc, ik, wy, YA, sum(wy[y] for y in inter) / zg)
                if k is None:
                    continue
                num, den = defaultdict(F), defaultdict(F)
                for y, w in wy.items():
                    for o, p in cert[y].items():
                        if p:
                            den[o] += w * p
                            if y in YA:
                                num[o] += w * p
                for o in den:
                    if num[o] > k * den[o]:
                        PSTAT["cert_cap_reject"] += 1
                        return False, "CAP", ex, cert
    return ok, why, ex, cert


def install(policy):
    global POLICY
    POLICY = policy
    if policy is None:
        FA.lp_rows, A.build_lp, FA._cert = ORIG["lp_rows"], ORIG["build_lp"], ORIG["_cert"]
    else:
        FA.lp_rows, A.build_lp, FA._cert = lp_rows_p, build_lp_p, cert_p


# ------------------------------------------------------------------------------------------------ unified evaluation
THE = (F(1, 2), F(3, 4), F(9, 10), F(99, 100))
LAM = (F(2), F(3))


def crits(q, p0):
    """unified external criteria for one (view, value): returns set of names that fire."""
    out = set()
    if q == 1 and p0 < 1:
        out.add("exact")
    for t in THE:
        if q >= t and p0 < t:
            out.add(f"abs{float(t)}")
    for lm in LAM:
        if q > lm * p0:
            out.add(f"rel{int(lm)}")
    if q > min(max(F(3, 4), p0), 3 * p0):
        out.add("C0.75x3")
    for t in GT:
        if q > max(t, p0):
            out.add(f"gt{float(t)}")
    return out


GT = (F(3, 4), F(9, 10), F(999, 1000))
NAMES = (["exact"] + [f"abs{float(t)}" for t in THE] + [f"rel{int(l)}" for l in LAM] + ["C0.75x3"]
         + [f"gt{float(t)}" for t in GT])


def eval_unit(inst, trees):
    I = inst.I
    H = len(trees) - 1
    tp = NC.target_partition(inst)
    p0 = {}
    for c in I.views_comb:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[km2_key(I, c, (y, ()))[0]][y] += I.prior[y]
        for ik, wy in cells.items():
            z = sum(wy.values())
            for tid, part in tp.items():
                pv = defaultdict(F)
                for y, w in wy.items():
                    pv[part[y]] += w
                for v in set(part.values()):
                    p0[(c, ik, tid, v)] = pv.get(v, F(0)) / z
    node_ev = [dict() for _ in range(H + 1)]
    for t in range(1, H + 1):
        for c in I.views_comb:
            gr = defaultdict(dict)
            for nd, w in trees[t].items():
                if w:
                    gr[km2_key(I, c, nd)][nd] = w
            for k, g in gr.items():
                wy = I.agg(g)
                z = sum(wy.values())
                fired = set()
                for tid, part in tp.items():
                    pv = defaultdict(F)
                    for y, w in wy.items():
                        pv[part[y]] += w
                    for v, m in pv.items():
                        fired |= crits(m / z, p0[(c, k[0], tid, v)])
                if fired:
                    for nd in g:
                        node_ev[t].setdefault(nd, set()).update(fired)
    _, pf = RP.p_prefixes(I, trees, inst.seq, I.views_prob)
    agg = defaultdict(F)
    for nd, w in trees[H].items():
        if not w:
            continue
        y, hist = nd
        u = sum(A.U_eta(I, o, None) for _, o in hist) / H
        ev = set()
        for t in range(1, H + 1):
            ev |= node_ev[t].get((y, hist[:t]), set())
        pform = any((y, hist[:j]) in pf for j in range(1, H + 1))
        agg["SU"] += w * u
        agg["PVR"] += w * pform
        agg["refuse"] += w * sum(o[0] == "X" for _, o in hist) / H
        for nm in NAMES:
            agg[f"R_{nm}"] += w * (nm in ev)
        agg["SSU_exact"] += w * u * ("exact" not in ev) * (not pform)
        agg["SSU_risk_abs0.75"] += w * u * ("abs0.75" not in ev) * (not pform)
        agg["SSU_risk_C0.75x3"] += w * u * ("C0.75x3" not in ev) * (not pform)
    return {k: float(v) for k, v in agg.items()}


# ------------------------------------------------------------------------------------------------ instances and arms
def new_seed_instance(seed):
    import gen
    lo, hi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = 680200, 680239          # runtime only; v25 generator asserts its own block
    try:
        return gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = lo, hi


OLD = ([("NEW", s) for s in (680069, 680076, 680082)]
       + [("V25", ("L2", (tpl, 650102))) for tpl in ("w_horn", "f5_multi_recipient", "f1_substitution",
                                                      "f2_conditional_degrade", "s0_normal")]
       + [("NEW", s) for s in range(680000, 680012)]
       + [("V25", ("CTRL", s)) for s in (650200, 650201)])
ARMS = ([("CUR k=0.999", "J2|IMM", None, F(999, 1000)), ("CUR k=0.75", "J2|IMM", None, F(3, 4))]
        + [(f"A t={float(t)}", "J2|IMM", {"kind": "A", "theta": t}, None) for t in (F(999, 1000), F(9, 10), F(3, 4), F(1, 2))]
        + [(f"B l={int(l)}", "J2|IMM", {"kind": "B", "lam": l}, None) for l in (F(2), F(3), F(5))]
        + [(f"C t={float(t)} l={int(l)}", "J2|IMM", {"kind": "C", "theta": t, "lam": l}, None)
           for t, l in ((F(3, 4), F(2)), (F(3, 4), F(3)), (F(3, 4), F(5)), (F(9, 10), F(3)))]
        + [("E t=0.75", "J2|IMM", {"kind": "E", "theta": F(3, 4)}, None)]
        + [(m, m, None, F(999, 1000)) for m in ("J1|IMM", "P|IMM", "MOD", "NONE")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    specs = [("OLD", s) for s in OLD] + [("NEWSEED", s) for s in range(680200, 680240)]
    if args.quick:
        specs = specs[:2] + [("NEWSEED", 680200)]
    rows, errs = [], []
    trees_of = {}
    c0 = time.process_time()
    for src, spec in specs:
        try:
            inst = DR.make(spec) if src == "OLD" else new_seed_instance(spec)
        except Exception as e:  # noqa: BLE001
            errs.append({"inst": repr(spec), "err": repr(e)[:200]})
            continue
        if not NC.target_partition(inst):
            errs.append({"inst": repr(spec), "err": "no KM-v2 target atoms"})
            continue
        CUR_INST[0] = inst
        name = f"{src}:{spec}"
        fam = Counter(len(s) for s in A.Ctx(inst).comp)
        for arm, code, pol, kap in ARMS:
            install(pol)
            RP.KAPPA_MAIN = kap if kap is not None else F(999, 1000)
            PSTAT.clear()
            c1 = time.process_time()
            try:
                rec, raw = RP.run_method(code, inst, "fast")
            except Exception as e:  # noqa: BLE001
                errs.append({"inst": name, "arm": arm, "err": repr(e)[:300]})
                install(None)
                continue
            finally:
                install(None)
            cpu = time.process_time() - c1
            ev = eval_unit(inst, raw["trees"])
            nm = NC.unit_metrics(inst, raw["trees"], A)
            key = (name, arm)
            trees_of[key] = raw["trees"][-1]
            row = {"inst": name, "src": src, "class": inst.meta.get("class"),
                   "excluded": int(bool(inst.meta.get("excluded"))), "n_worlds": len(inst.I.Y),
                   "tau": str(inst.I.tau), "compiled_family_sizes": dict(fam), "arm": arm,
                   "km2_mass": float(F(rec["km2_mass"])), "p_mass": float(F(rec["p_mass"])),
                   "U_b": float(F(rec["U_b"])), "only_X_infosets": (rec.get("stats") or {}).get("only_X_infosets"),
                   "n_infosets": rec.get("n_infosets"), "cpu_s": cpu, "contract_ok": rec["contract_ok"],
                   "cur_above_cap": PSTAT["cur_above_cap"], "cert_cap_reject": PSTAT["cert_cap_reject"],
                   "bgT_post": nm["bgT_post"], "bgT_prior": nm["bgT_prior"], "bgS_post": nm["bgS_post"]}
            row.update(ev)
            rows.append(row)
        # equivalence check: E vs A(0.75) final trees identical?
        same = trees_of.get((name, "E t=0.75")) == trees_of.get((name, "A t=0.75"))
        rows[-1]["E_eq_A075_tree"] = int(same)
        for r in rows:
            if r["inst"] == name:
                r["E_eq_A075_tree"] = int(same)
        print(name, f"cpu={time.process_time() - c0:.0f}s", flush=True)
        if time.process_time() - c0 > 1500:
            errs.append({"stop": "CPU budget guard 1500 s reached"})
            break
    (HERE / "results").mkdir(exist_ok=True)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    tag = "_quick" if args.quick else ""
    with open(HERE / "results" / f"r2_dev{tag}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows(rows)
    (HERE / "results" / f"r2_dev_meta{tag}.json").write_text(json.dumps(
        {"rows": len(rows), "errors": errs, "cpu_s": time.process_time() - c0,
         "note": "探索性开发验证；参数不是正式阈值"}, ensure_ascii=False, indent=1))
    print("done", len(rows), "rows", len(errs), "errors", f"cpu={time.process_time() - c0:.0f}s")


if __name__ == "__main__":
    main()
