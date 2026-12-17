"""v27 加速版（algos_fast）回归测试。精确 Fraction，零容差；只用构造例与 v24/v25/v26 已有开发实例。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/scale/test_fast.py
输出 experiments/v27/scale/results/test_fast_results.json；退出码 = 失败条数。

F1  关键用例安全（加速版 KM2-IMM / KM2-OPD 契约零容差；KM1 两方法满足自身契约）：多隐藏状态（ZERO_COST §5 反例
    x1/frozen、既有重构变体）、P2b（frozen/x1）、N2（911488、913312）、T3b、多条最小见证（单元级、规则编译）、
    分布式知识、v21 背景规则跨接收者闭包。并与 v26 原版比较效用与最终树（报告，且关键期望值逐一核对）。
F2  有理化：所有被采用的 LP 信道行和精确为 1、非负、支撑 ⊆ 允许列；R0b 对构造的浮点向量（行和偏差、负的
    舍入噪声、极小项）给出行和 1、非负、支撑 ⊆ 浮点支撑。
F4  (a) exact_bland 重实现与 v23 exact_lp 在全部 LP 上逐分量相同；(b) 每个"唯一最优"捷径与精确 Bland 顶点相同。
F1 另核对：tie="bland"（默认）下加速版与 v26 逐树相同；tie="none"（原始 HiGHS 顶点）仍安全，并记录顶点依赖。
F3  数值噪声注入：(a) 删除"解围"小质量（支撑收缩 → KM-v2 违规）；(b) 把质量从 X 挪到 R（后验越界）；
    (c) 整个解替换为确定性 R；(d) 高斯噪声；(e) 求解器状态异常。每种注入下：精确复核捕获（recheck_fail > 0 或
    数值异常计数 > 0）、最终运行零违规、修复层级被使用；关闭 L1/L2 时走 L3 仍零违规。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import algos_fast as FA  # noqa: E402
A = FA.A
sys.path.insert(0, str(HERE.parents[1] / "v26_algo" / "impl"))
import dev_run as DR  # noqa: E402  (v26 instance constructors, read-only)
import test_algos as T  # noqa: E402
from km2 import XOUT  # noqa: E402

CHECKS, RES = [], {}
KM = {"KM1-IMM": A.METHODS["KM1-IMM"], "KM1-OPD": A.METHODS["KM1-OPD"],
      "KM2-IMM": A.METHODS["KM2-IMM"], "KM2-OPD": A.METHODS["KM2-OPD"]}


def check(name, cond, info=None):
    CHECKS.append({"name": name, "ok": bool(cond), "info": None if cond else str(info)[:600]})
    return cond


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


# record every rationalised mechanism produced by the fast path (F2)
MECHS = []
_orig_to_mech = FA.to_mech


def _rec_to_mech(x, xs, idx, allowed):
    m = _orig_to_mech(x, xs, idx, allowed)
    MECHS.append((m, allowed))
    return m


FA.to_mech = _rec_to_mech


def key_instances():
    out = [T.zc_inst(1, 2, "x1"), T.zc_inst(1, 2, "frozen"), DR.make(("CONS", "ZC/pre_existing")),
           DR.make(("CONS", "P2b/frozen")), DR.make(("CONS", "P2b/x1")),
           A.composition_instance(911488), A.composition_instance(913312), A.v25_instance(("L3", "T3b")),
           DR.make(("CONS", "T5/distributed")), DR.make(("CONS", "T5/v21_rule"))]
    # T6 multiple minimal witnesses (unit level and rule-compiled), same constructions as v26 test_algos.t6
    from km2 import Inst, Model
    Y = [(s, a, c) for s in (0, 1) for a in (0, 1, 2) for c in (0, 1)]
    val = {"a": {y: y[1] for y in Y}, "b": {y: y[1] for y in Y}, "c": {y: y[2] for y in Y}}
    cls = {"a": {y: int(y[1] > 0) for y in Y}, "b": {y: int(y[1] > 0) for y in Y}, "c": {y: 0 for y in Y}}
    I = Inst(Y, {y: F(1, 12) for y in Y}, {y: y[0] for y in Y}, 1, 1, F(3, 4), [{"a", "c"}, {"b", "c"}], val, cls,
             [(0, ["a"]), (0, ["b"]), (0, ["c"])], metering="x1")
    out.append(A.wrap("T6/two_unit_witnesses", I, [0, 1, 2]))
    Y = [(s, x, yv, z) for s in (0, 1) for x in (0, 1) for yv in (0, 1) for z in (0, 1)]
    val = {"x": {w: w[1] for w in Y}, "y": {w: w[2] for w in Y}, "z": {w: w[3] for w in Y}}
    cls = {u: {w: 0 for w in Y} for u in val}
    I = Inst(Y, {w: F(1, 16) for w in Y}, {w: w[0] for w in Y}, 2, 2, F(3, 4), [{"x", "y"}, {"z"}], val, cls,
             [(0, ["x"]), (1, ["y"]), (1, ["z", "y"]), (0, ["z"])], metering="x1")
    rules = [(frozenset({("=", "x", 1), ("=", "y", 1)}), ("tt",)), (frozenset({("=", "z", 1)}), ("tt",))]
    M = Model(I, extra_witnesses=[("T", frozenset({("tt",)}))], rules=rules, unit_witnesses=False)
    out.append(A.wrap("T6/rule_witnesses", I, [0, 1, 2, 3], M=M))
    return out


EXPECT = {   # (instance, method) -> exact expected utility / KM-v2 mass of the v26 regression tests
    ("ZC/kc1kp2/x1", "KM2-IMM"): F(0), ("ZC/kc1kp2/x1", "KM2-OPD"): F(0),
    ("ZC/kc1kp2/frozen", "KM2-IMM"): F(0), ("ZC/kc1kp2/frozen", "KM2-OPD"): F(0),
    ("ZC/pre_existing", "KM2-IMM"): F(0), ("ZC/pre_existing", "KM2-OPD"): F(0),
    ("P2b/frozen", "KM2-IMM"): F(3, 14), ("P2b/frozen", "KM2-OPD"): F(3, 14),
    ("P2b/x1", "KM2-IMM"): F(3, 14), ("P2b/x1", "KM2-OPD"): F(3, 14),
}


def contract_v(r, m):
    ok = r["invariant_breaks"] == 0 and not r["cert_fail"] and r["p_viol"] == 0
    return ok and (r["km2_mass"] == 0 if m.startswith("KM2") else r["km1_mass"] == 0)


# ================================================================================ F1
def f1():
    out = {}
    for inst in key_instances():
        for m, cfg in KM.items():
            fr = FA.run(inst, cfg, A.Ctx(inst), "fast")
            orr = FA.run(inst, cfg, A.Ctx(inst), "orig")
            check(f"F1.safe.{inst.name}.{m}", contract_v(fr, m) and fr["contract_ok"],
                  {k: fr[k] for k in ("km1_mass", "km2_mass", "p_viol", "cert_fail", "invariant_breaks")})
            check(f"F1.orig_safe.{inst.name}.{m}", contract_v(orr, m))
            if (inst.name, m) in EXPECT:
                check(f"F1.expected_U.{inst.name}.{m}", fr["U"] == EXPECT[(inst.name, m)], (fr["U"], orr["U"]))
            check(f"F1.identical_to_v26.{inst.name}.{m}", fr["final_tree"] == orr["final_tree"] and fr["U"] == orr["U"],
                  (fr["U"], orr["U"]))
            nt = FA.run(inst, cfg, A.Ctx(inst), "fast", replace(FA.FAST, tie="none"))
            check(f"F1.notie_safe.{inst.name}.{m}", contract_v(nt, m))
            out[f"{inst.name}|{m}"] = {"U_fast": fr["U"], "U_orig": orr["U"], "same_tree": fr["final_tree"] == orr["final_tree"],
                                       "U_notie": nt["U"], "km2_notie": nt["km2_mass"],
                                       "same_tree_notie": nt["final_tree"] == orr["final_tree"], "tie": fr["tie"],
                                       "km2_fast": fr["km2_mass"], "km2_orig": orr["km2_mass"], "p_viol_fast": fr["p_viol"],
                                       "level": fr["level"], "numeric": fr["numeric"], "recheck_fail": fr["recheck_fail"]}
    # KM-v1 methods do not enforce KM-v2, so their KM-v2 leakage depends on WHICH optimal vertex is returned:
    # v26 (Bland) leaks 3/7 on P2b/T3b; the raw HiGHS vertex (tie="none") leaks 0 with the same utility.
    # With the tie rule the fast path reproduces v26 (3/7).
    for nm in ("P2b/frozen", "L3/T3b"):
        for m in ("KM1-IMM", "KM1-OPD"):
            o = out[f"{nm}|{m}"]
            check(f"F1.KM1_tie_rule_reproduces_3/7.{nm}.{m}", o["km2_fast"] == F(3, 7) and o["U_notie"] == o["U_orig"], o)
    return out


# ================================================================================ F4 replica identity, unique-optimum
def f4():
    """(a) exact_bland.lp_max == v23 exact_lp.lp_max (value and vertex, componentwise) on every LP built by the v26
    methods on the listed instances; (b) every unique-optimum shortcut equals the exact Bland vertex."""
    import exact_lp
    import exact_bland as EB
    orig = exact_lp.lp_max
    cnt = {"n": 0, "same": 0}

    def both(*a):
        r1 = orig(*a)
        r2 = EB.lp_max(*a)
        cnt["n"] += 1
        cnt["same"] += r1 == r2
        return r1
    insts = key_instances() + [A.v25_instance(("L1", 650001)), A.v25_instance(("L2", ("f3_complement", 650101))),
                               A.v25_instance(("L2", ("f2_conditional_degrade", 650102))), A.new_dev_instance(680027),
                               A.new_dev_instance(680127)]
    A.lp_max = both
    try:
        for inst in insts:
            for m, cfg in KM.items():
                A.build(A.Ctx(inst), inst.seq, cfg)
    finally:
        A.lp_max = orig
    check("F4.replica_identical_vertex", cnt["n"] > 0 and cnt["n"] == cnt["same"], cnt)
    FA.AUDIT_UNIQUE = []
    try:
        for inst in insts:
            for m, cfg in KM.items():
                FA.run(inst, cfg, A.Ctx(inst), "fast")
        au = list(FA.AUDIT_UNIQUE)
    finally:
        FA.AUDIT_UNIQUE = None
    check("F4.unique_shortcut_equals_bland", len(au) > 0 and all(au), (len(au), sum(au)))
    return {"replica": cnt, "unique_shortcuts": len(au), "unique_equal": sum(au)}


# ================================================================================ F2
def f2():
    out = {}
    bad = [i for i, (m, al) in enumerate(MECHS) if not FA.check_mech(m, al)]
    out["n_rationalised"] = len(MECHS)
    check("F2.rationalised_rowsum_nonneg_support", len(MECHS) > 0 and not bad, bad[:5])
    # R0b on constructed float vectors
    rng = random.Random(680997)                   # v26 new-dev block, sampling only
    fc = FA.FAST
    nbad = 0
    for _ in range(500):
        xs = list(range(rng.randint(1, 6)))
        allowed = {y: [("R", y), ("D", y), XOUT] for y in xs}
        idx = {}
        for y in xs:
            for o in allowed[y]:
                idx[(y, o)] = len(idx)
        xf = np.zeros(len(idx))
        for y in xs:
            w = np.array([rng.random() * (rng.random() < 0.7) for _ in range(3)]) + 1e-12
            w = w / w.sum()
            w += np.array([rng.choice([0, 1e-11, -1e-11, 3e-10, -3e-10]) for _ in range(3)])
            for k, o in enumerate(allowed[y]):
                xf[idx[(y, o)]] = w[k]
        x = FA.recon_round(xf, xs, idx, allowed, fc)
        if x is None:
            continue
        m = FA.to_mech(x, xs, idx, allowed)
        ok = FA.check_mech(m, allowed)
        ok = ok and all(xf[idx[(y, o)]] > fc.tol_supp for y in m for o in m[y])      # support not enlarged
        nbad += not ok
    out["R0b_random_bad"] = nbad
    check("F2.R0b_rowsum_nonneg_support_shrinks", nbad == 0, nbad)
    return out


# ================================================================================ F3 noise injection
def _drop_rescue(xf, info):
    """per non-X output column, zero the smallest positive entry (support shrink -> KM-v2 / posterior failures)."""
    xf = xf.copy()
    idx, allowed, xs = info["idx"], info["allowed"], info["xs"]
    bycol = {}
    for y in xs:
        for o in allowed[y]:
            if o != XOUT and xf[idx[(y, o)]] > 1e-9:
                bycol.setdefault(o[:2], []).append(idx[(y, o)])
    for js in bycol.values():
        if len(js) > 1:
            j = min(js, key=lambda j: xf[j])
            xf[j] = 0.0
    return xf


def _x_to_r(xf, info):
    """move 1e-4 of the X mass of every world to its R column (tight posterior rows break by ~1e-4)."""
    xf = xf.copy()
    idx, allowed, xs = info["idx"], info["allowed"], info["xs"]
    for y in xs:
        jx = idx[(y, XOUT)]
        rs = [o for o in allowed[y] if o[0] == "R"]
        if rs and xf[jx] > 1e-4:
            xf[jx] -= 1e-4
            xf[idx[(y, rs[0])]] += 1e-4
    return xf


def _all_r(xf, info):
    xf = np.zeros_like(xf)
    idx, allowed, xs = info["idx"], info["allowed"], info["xs"]
    for y in xs:
        rs = [o for o in allowed[y] if o[0] == "R"]
        xf[idx[(y, rs[0] if rs else XOUT)]] = 1.0
    return xf


def _gauss(xf, info, _rng=np.random.default_rng(680996)):
    return xf + _rng.normal(0, 1e-6, size=xf.shape)


def f3():
    out = {}
    insts = [DR.make(("CONS", "P2b/x1")), T.zc_inst(1, 2, "x1"), A.composition_instance(913312),
             A.v25_instance(("L3", "T3b")), DR.make(("CONS", "T5/distributed")),
             A.v25_instance(("L2", ("f1_substitution", 650102)))]
    noises = {"drop_rescue": _drop_rescue, "x_to_r": _x_to_r, "all_r": _all_r, "gauss": _gauss}
    variants = {"bland_persistent": {}, "bland_noL2": {"exact_fallback": False},
                "persistent": {"tie": "none"}, "transient": {"tie": "none"},
                "persistent_noL1noL2": {"tie": "none", "use_l1": False, "exact_fallback": False}}
    agg = {}
    for inst in insts:
        for m in ("KM2-IMM", "KM2-OPD", "KM1-IMM"):
            cfg = KM[m]
            orr = FA.run(inst, cfg, A.Ctx(inst), "orig")
            for nz, fn in noises.items():
                for vn, kw in variants.items():
                    pf = fn if vn != "transient" else (lambda xf, info, _f=fn: _f(xf, info) if not info["margin"] else xf)
                    fc = replace(FA.FAST, perturb=pf, **kw)
                    r = FA.run(inst, cfg, A.Ctx(inst), "fast", fc)
                    caught = sum(r["recheck_fail"].values()) + sum(r["numeric"].values())
                    a = agg.setdefault((nz, vn), {"runs": 0, "caught": 0, "unsafe": 0, "levels": {}, "dU": []})
                    a["runs"] += 1
                    a["caught"] += caught
                    a["unsafe"] += not contract_v(r, m)
                    for k, v in r["level"].items():
                        a["levels"][k] = a["levels"].get(k, 0) + v
                    a["dU"].append(r["U"] - orr["U"])
                    a.setdefault("same_tree", 0)
                    a["same_tree"] += r["final_tree"] == orr["final_tree"]
                    if vn == "bland_persistent":
                        check(f"F3.bland_identical_under_noise.{nz}.{inst.name}.{m}", r["final_tree"] == orr["final_tree"],
                              r["level"])
                    check(f"F3.safe.{nz}.{vn}.{inst.name}.{m}", contract_v(r, m),
                          {k: r[k] for k in ("km1_mass", "km2_mass", "p_viol", "cert_fail", "level")})
    for (nz, vn), a in agg.items():
        out[f"{nz}|{vn}"] = {"runs": a["runs"], "caught_events": a["caught"], "unsafe_runs": a["unsafe"],
                             "levels": a["levels"], "dU_min": min(a["dU"]), "dU_max": max(a["dU"]),
                             "dU_mean": sum(a["dU"], F(0)) / len(a["dU"]), "same_tree_as_v26": a["same_tree"]}
    for nz in ("drop_rescue", "x_to_r", "all_r"):
        check(f"F3.caught.{nz}", agg[(nz, "persistent")]["caught"] > 0, agg[(nz, "persistent")])
        check(f"F3.repair_used.{nz}", any(k != "L0a" and k != "L0b" for k in agg[(nz, "persistent")]["levels"]),
              agg[(nz, "persistent")]["levels"])
        check(f"F3.L3_used_when_L1L2_off.{nz}", agg[(nz, "persistent_noL1noL2")]["levels"].get("L3", 0) > 0,
              agg[(nz, "persistent_noL1noL2")]["levels"])
    check("F3.L1_repairs_transient_noise", sum(agg[(nz, "transient")]["levels"].get("L1a", 0) +
                                               agg[(nz, "transient")]["levels"].get("L1b", 0) for nz in noises) > 0,
          {nz: agg[(nz, "transient")]["levels"] for nz in noises})
    # (e) solver status anomaly: every float solve reports status 4 -> counted as numeric, exact fallback L2
    real = FA.float_solve

    class Bad:
        status, x, slack = 4, None, None

    FA.float_solve = lambda *a, **k: Bad()
    try:
        inst = DR.make(("CONS", "P2b/x1"))
        r = FA.run(inst, KM["KM2-IMM"], A.Ctx(inst), "fast")
        orr = FA.run(inst, KM["KM2-IMM"], A.Ctx(inst), "orig")
    finally:
        FA.float_solve = real
    out["status4"] = {"numeric": r["numeric"], "level": r["level"], "same_tree": r["final_tree"] == orr["final_tree"]}
    check("F3.status_anomaly.counted_and_L2", r["numeric"].get("status", 0) > 0 and r["level"].get("L2", 0) > 0
          and r["final_tree"] == orr["final_tree"] and contract_v(r, "KM2-IMM"), out["status4"])
    return out


def main():
    t0 = time.time()
    for nm, fn in (("F1", f1), ("F2", f2), ("F3", f3), ("F4", f4)):
        t1 = time.time()
        RES[nm] = fs(fn())
        print(nm, f"{time.time() - t1:.1f}s", flush=True)
    RES["checks"] = CHECKS
    RES["n_checks"] = len(CHECKS)
    RES["n_failed"] = sum(not c["ok"] for c in CHECKS)
    RES["seconds"] = round(time.time() - t0, 1)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "test_fast_results.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False))
    print("checks", RES["n_checks"], "failed", RES["n_failed"], "seconds", RES["seconds"])
    for c in CHECKS:
        if not c["ok"]:
            print("  FAIL", c["name"], c["info"])
    return RES["n_failed"]


if __name__ == "__main__":
    sys.exit(main())
