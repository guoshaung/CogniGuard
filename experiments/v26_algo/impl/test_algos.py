"""v26 回归测试（精确 Fraction，容差 0）。只用构造例、v24/v25 已有开发实例；不用任何正式种子。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v26_algo/impl/test_algos.py
输出 experiments/v26_algo/impl/results/tests_results.json；退出码 = 失败条数（0 为全部通过）。

覆盖（任务 3）：
  T0  KM-v1 两个方法与 v23 fengine 的 joint/comb/prob × IMMEDIATE/OPD_UNI 逐树相同（框架等价性）
  T1  多隐藏状态：ZERO_COST §5 反例（k_comb=1,k_prob=2；代价 100% 但必须安全）+ 既有重构变体
  T2  单点降级 X1（P2a，frozen 计量）
  T3  N1 决策诱导钉死：P2b（3/7 -> 0）与 composition 的 6 个 N1 种子
  T4  N2 标签预算释放：911488、913312
  T5  跨接收者知识闭包：分布式知识（SEMANTICS_V2 T4）、v21 式背景规则跨接收者闭包、逐人检查的反例、T3b
  T6  多条最小见证：单元级两条见证 + 规则编译的多条原子级见证；编译见证 = 闭包判定（逐子集穷举）
  T7  运行时：常量拒绝回退（rho>0）、采样后后过滤（认证版安全 / 朴素版越界）、采样运行器与账本
  T8  κ 敏感性与上确界（zerocost.exact_sup）；η>β 开关
  T9  每个方法与组件的契约零容差审计（以上全部实例）
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import itertools  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import algos as A  # noqa: E402
from km2 import Inst, Model, XOUT  # noqa: E402
from tests_km2 import p2b_inst  # noqa: E402
from zerocost import make_step  # noqa: E402
import methods as V25  # noqa: E402

RES, CHECKS = {}, []
CONTRACT_RUNS = []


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


ALL_CFGS = {**A.METHODS,
            "K1|IMM": A.Cfg("v1", "IMMEDIATE", "comb"), "K2|IMM": A.Cfg("v2", "IMMEDIATE", "comb"),
            "P|IMM": A.Cfg("v1", "IMMEDIATE", "prob"), "K1|OPD": A.Cfg("v1", "OPD", "comb"),
            "K2|OPD": A.Cfg("v2", "OPD", "comb"), "P|OPD": A.Cfg("v1", "OPD", "prob")}


def run_all(inst, cfgs=None, probe=False):
    ctx = A.Ctx(inst)
    out = {}
    for nm, cfg in (cfgs or ALL_CFGS).items():
        r = A.run(inst, cfg, ctx, probe=probe)
        out[nm] = r
        ok = A.contract(r, cfg)
        CONTRACT_RUNS.append((inst.name, nm, ok))
        check(f"T9.contract.{inst.name}.{nm}", ok,
              {k: r[k] for k in ("km1_mass", "km2_mass", "p_viol", "cert_fail", "invariant_breaks")})
    return out


def summary(runs):
    return {nm: {"U": r["U"], "km1": r["km1_mass"], "km2": r["km2_mass"], "p_viol": r["p_viol"],
                 "X": r["rates"]["X"]} for nm, r in runs.items()}


def root(I):
    return {(y, ()): I.prior[y] for y in I.Y}


# ================================================================================ T0 framework equivalence
def t0():
    out = {}
    insts = [A.wrap("P2b", p2b_inst(), [0]), A.v25_instance(("L3", "T3b")), A.v25_instance(("L3", "P4a")),
             A.composition_instance(913842), A.composition_instance(913312), A.composition_instance(911488),
             A.v25_instance(("L2", ("f1_substitution", 650102))), A.v25_instance(("L1", 650001))]
    pairs = [("IMMEDIATE", "joint", A.Cfg("v1", "IMMEDIATE", "joint")), ("OPD_UNI", "joint", A.Cfg("v1", "OPD")),
             ("IMMEDIATE", "comb", A.Cfg("v1", "IMMEDIATE", "comb")), ("IMMEDIATE", "prob", A.Cfg("v1", "IMMEDIATE", "prob")),
             ("OPD_UNI", "comb", A.Cfg("v1", "OPD", "comb")), ("OPD_UNI", "prob", A.Cfg("v1", "OPD", "prob"))]
    for inst in insts:
        ctx = A.Ctx(inst)
        for pol, mode, cfg in pairs:
            tr, _ = inst.I.build(inst.seq, pol, mode)
            mine, _, _ = A.build(ctx, inst.seq, cfg)
            same = all(a == b for a, b in zip(tr, mine))
            out[f"{inst.name}|{pol}|{mode}"] = same
            check(f"T0.fengine_identity.{inst.name}.{pol}.{mode}", same)
    return out


# ================================================================================ T1 multiple hidden states
def zc_inst(kc, kp, met):
    Y = ["a", "a2", "d", "w", "z"]
    prior = {y: F(1, 5) for y in Y}
    sec = {"a": 0, "a2": 1, "d": 0, "w": 0, "z": 1}
    uv = {"a": 1, "a2": 1, "d": 4, "w": 2, "z": 3}
    cls = {"a": "c", "a2": "c", "w": "c", "d": "c2", "z": "c2"}
    K0 = {0: {y: 0 for y in Y}, 1: {"a": 1, "a2": 1, "d": 1, "w": 2, "z": 2}}
    I = Inst(Y, prior, sec, 2, 2, F(3, 4), [{"b", "u"}], {"u": uv, "b": {y: "z" for y in Y}},
             {"u": cls, "b": {y: "k" for y in Y}}, [(0, ["u"])],
             held0={0: frozenset({"b"}), 1: frozenset()}, K0=K0, k_comb=kc, k_prob=kp, metering=met)
    return A.wrap(f"ZC/kc{kc}kp{kp}/{met}", I, [0])


def t1():
    out = {}
    for met in ("x1", "frozen"):
        inst = zc_inst(1, 2, met)
        runs = run_all(inst)
        out[inst.name] = summary(runs)
        j1 = runs["KM1-IMM"]
        check(f"T1.zc.{met}.KM1_leaks_1/3_U_1/6", j1["km2_mass"] == F(1, 3) and j1["U"] == F(1, 6), summary(runs))
        for m in ("KM2-IMM", "KM2-OPD"):
            r = runs[m]
            check(f"T1.zc.{met}.{m}.safe_and_cost100%", r["km2_mass"] == 0 and r["p_viol"] == 0 and r["U"] == 0,
                  summary(runs))
    # pre-existing reconstruction variant (k_comb = k_prob = 2, 4 worlds): LP_content 1/4, sup 0
    Y4 = ["a", "a2", "w", "z"]
    I = Inst(Y4, {y: F(1, 4) for y in Y4}, {"a": 0, "a2": 1, "w": 0, "z": 1}, 2, 2, F(3, 4), [{"b", "u"}],
             {"u": {"a": 1, "a2": 1, "w": 2, "z": 3}, "b": {y: "z" for y in Y4}},
             {"u": {"a": "c", "a2": "c", "w": "c", "z": "c2"}, "b": {y: "k" for y in Y4}}, [(0, ["u"])],
             held0={0: frozenset({"b"}), 1: frozenset()},
             K0={0: {y: 0 for y in Y4}, 1: {"a": 1, "a2": 1, "w": 2, "z": 2}}, metering="x1")
    inst = A.wrap("ZC/pre_existing", I, [0])
    runs = run_all(inst)
    out[inst.name] = summary(runs)
    for m in ("KM2-IMM", "KM2-OPD"):
        check(f"T1.pre_existing.{m}.safe_U0", runs[m]["km2_mass"] == 0 and runs[m]["U"] == 0, summary(runs))
    # same worlds, k_comb = k_prob = 1: no pinning, zero cost (control)
    inst = zc_inst(1, 1, "x1")
    runs = run_all(inst, {m: ALL_CFGS[m] for m in A.METHODS})
    out[inst.name] = summary(runs)
    check("T1.zc.k1k1.KM2_U=KM1_U", runs["KM2-IMM"]["U"] == runs["KM1-IMM"]["U"] == F(1, 2), summary(runs))
    return out


# ================================================================================ T2 single-point degrade
def t2():
    Y = [(s, n) for s in (0, 1) for n in (0, 1)]
    out = {}
    for met in ("frozen", "x1"):
        I = Inst(Y, {y: F(1, 4) for y in Y}, {y: y[0] for y in Y}, 1, 1, F(3, 4), [{"b", "u"}],
                 {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}},
                 {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}, [(0, ["u"])],
                 held0={0: frozenset({"b"})}, metering=met)
        inst = A.wrap(f"P2a/{met}", I, [0])
        runs = run_all(inst)
        out[inst.name] = summary(runs)
        if met == "frozen":
            check("T2.X1.frozen.KM1_full_leak", runs["KM1-IMM"]["km2_mass"] == 1 and runs["KM1-IMM"]["km1_mass"] == 0,
                  summary(runs))
            check("T2.X1.frozen.KM1_audit_blind", runs["KM1-IMM"]["blind_mass"] == 1)
        for m in ("KM2-IMM", "KM2-OPD"):
            check(f"T2.X1.{met}.{m}.safe", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
    return out


# ================================================================================ T3 N1 decision-induced pinning
def t3():
    out = {}
    for met in ("frozen", "x1"):
        inst = A.wrap(f"P2b/{met}", p2b_inst(met), [0])
        runs = run_all(inst)
        out[inst.name] = summary(runs)
        check(f"T3.P2b.{met}.KM1_IMM=3/7", runs["KM1-IMM"]["km2_mass"] == F(3, 7), summary(runs))
        for m in ("KM2-IMM", "KM2-OPD"):
            check(f"T3.P2b.{met}.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["U"] == F(3, 14), summary(runs))
    for sd in (911709, 912114, 912216, 913362, 913743, 913842):
        inst = A.composition_instance(sd)
        runs = run_all(inst)
        out[inst.name] = summary(runs)
        check(f"T3.N1.{sd}.KM1_IMM_leaks", runs["KM1-IMM"]["km2_mass"] > 0, summary(runs))
        for m in ("KM2-IMM", "KM2-OPD"):
            check(f"T3.N1.{sd}.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
    return out


# ================================================================================ T4 N2 label budget release
def t4():
    out = {}
    for sd in (911488, 913312):
        inst = A.composition_instance(sd)
        runs = run_all(inst)
        out[inst.name] = summary(runs)
        check(f"T4.N2.{sd}.KM1_IMM_leaks", runs["KM1-IMM"]["km2_mass"] > 0, summary(runs))
        check(f"T4.N2.{sd}.K1_only_KM2_safe", runs["K1|IMM"]["km2_mass"] == 0, summary(runs))
        for m in ("KM2-IMM", "KM2-OPD"):
            check(f"T4.N2.{sd}.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
    return out


# ================================================================================ T5 cross-recipient closure
def t5():
    out = {}
    # (a) distributed knowledge (SEMANTICS_V2 T4): A gets D-class {1,2}|{3}, B's initial cell {1}|{2,3}
    Y = [1, 2, 3]
    I = Inst(Y, {y: F(1, 3) for y in Y}, {1: 0, 2: 1, 3: 0}, 2, 2, F(1), [{"u"}], {"u": {y: y for y in Y}},
             {"u": {1: "p", 2: "p", 3: "q"}}, [(0, ["u"])], K0={0: {y: 0 for y in Y}, 1: {1: "x", 2: "y", 3: "y"}},
             metering="x1")
    inst = A.wrap("T5/distributed", I, [0])
    runs = run_all(inst)
    out[inst.name] = summary(runs)
    # KM-v1 x1: D(p) is not a single-valued class, R(u) completes {u} -> LP/D: the coalition {A,B} pins u=2
    check("T5.distributed.KM1_coalition_leak", runs["KM1-IMM"]["km2_mass"] > 0 and runs["KM1-IMM"]["km1_mass"] == 0,
          summary(runs))
    for m in ("KM2-IMM", "KM2-OPD"):
        check(f"T5.distributed.{m}=0", runs[m]["km2_mass"] == 0, summary(runs))
    # (b) v21-style background rule spread across recipients: a=1 & b=1 => t (t not observable; rule is attacker
    #     background knowledge, not valid in the world model).  KM-v1 has only the explicit witness {t}.
    Y = [(s, a, b) for s in (0, 1) for a in (0, 1) for b in (0, 1)]
    val = {"a": {y: y[1] for y in Y}, "b": {y: y[2] for y in Y}, "t": {y: "?" for y in Y}}
    cls = {"a": {y: 0 for y in Y}, "b": {y: 0 for y in Y}, "t": {y: 0 for y in Y}}
    res_b = {}
    for kc in (2, 1):
        I = Inst(Y, {y: F(1, 8) for y in Y}, {y: y[0] for y in Y}, 2, 2, F(3, 4), [{"t"}], val, cls,
                 [(0, ["a"]), (1, ["b"])], k_comb=kc, k_prob=2, metering="x1")
        M = Model(I, extra_witnesses=[("T", frozenset({("tt",)}))],
                  rules=[(frozenset({("=", "a", 1), ("=", "b", 1)}), ("tt",))], unit_witnesses=False)
        inst = A.wrap(f"T5/v21_rule_kcomb{kc}", I, [0, 1], M=M)
        ctx = A.Ctx(inst)
        check(f"T5.v21.compiled_family.kc{kc}", [s for s, _ in ctx.comp[0]] == [frozenset({("=", "a", 1), ("=", "b", 1)})],
              ctx.comp)
        runs = run_all(inst, {m: ALL_CFGS[m] for m in A.METHODS})
        res_b[kc] = summary(runs)
        if kc == 2:
            check("T5.v21.KM1_misses_rule", runs["KM1-IMM"]["km2_mass"] > 0 and runs["KM1-IMM"]["km1_mass"] == 0,
                  summary(runs))
            for m in ("KM2-IMM", "KM2-OPD"):
                check(f"T5.v21.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
        else:   # per-recipient protection only (k_comb = 1): audit the coalition {A,B} -> leak (v21 'wrong' arm)
            for m in ("KM2-IMM",):
                _, n2, _ = V25.km2_events(inst, runs[m]["final_tree"], [(0, 1)])
                lm = sum((runs[m]["final_tree"][n] for n in n2), F(0))
                res_b["kc1_coalition_audit_" + m] = lm
                check(f"T5.v21.per_recipient_only.{m}.coalition_leak>0", lm > 0, lm)
    out["v21_rule"] = res_b
    # (c) T3b (fusion-only AT-iii example, x1)
    inst = A.v25_instance(("L3", "T3b"))
    runs = run_all(inst)
    out[inst.name] = summary(runs)
    check("T5.T3b.KM1_IMM=3/7", runs["KM1-IMM"]["km2_mass"] == F(3, 7), summary(runs))
    for m in ("KM2-IMM", "KM2-OPD"):
        check(f"T5.T3b.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
    return out


# ================================================================================ T6 multiple minimal witnesses
def t6():
    out = {}
    # (a) unit level: a == b (perfect copy), witnesses {a,c} and {b,c}; requests A:[a], A:[b], A:[c]
    Y = [(s, a, c) for s in (0, 1) for a in (0, 1, 2) for c in (0, 1)]
    val = {"a": {y: y[1] for y in Y}, "b": {y: y[1] for y in Y}, "c": {y: y[2] for y in Y}}
    cls = {"a": {y: int(y[1] > 0) for y in Y}, "b": {y: int(y[1] > 0) for y in Y}, "c": {y: 0 for y in Y}}
    I = Inst(Y, {y: F(1, 12) for y in Y}, {y: y[0] for y in Y}, 1, 1, F(3, 4), [{"a", "c"}, {"b", "c"}], val, cls,
             [(0, ["a"]), (0, ["b"]), (0, ["c"])], metering="x1")
    inst = A.wrap("T6/two_unit_witnesses", I, [0, 1, 2])
    runs = run_all(inst)
    out[inst.name] = summary(runs)
    for m in ("KM2-IMM", "KM2-OPD"):
        check(f"T6.unit.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
    # (b) atom level with rules: target atom tt (not observable) with rules x=1 & y=1 => tt, z=1 => tt
    Y = [(s, x, yv, z) for s in (0, 1) for x in (0, 1) for yv in (0, 1) for z in (0, 1)]
    val = {"x": {w: w[1] for w in Y}, "y": {w: w[2] for w in Y}, "z": {w: w[3] for w in Y}}
    cls = {u: {w: 0 for w in Y} for u in val}
    I = Inst(Y, {w: F(1, 16) for w in Y}, {w: w[0] for w in Y}, 2, 2, F(3, 4), [{"x", "y"}, {"z"}], val, cls,
             [(0, ["x"]), (1, ["y"]), (1, ["z", "y"]), (0, ["z"])], metering="x1")
    rules = [(frozenset({("=", "x", 1), ("=", "y", 1)}), ("tt",)), (frozenset({("=", "z", 1)}), ("tt",))]
    M = Model(I, extra_witnesses=[("T", frozenset({("tt",)}))], rules=rules, unit_witnesses=False)
    inst = A.wrap("T6/rule_witnesses", I, [0, 1, 2, 3], M=M)
    ctx = A.Ctx(inst)
    fam = sorted([sorted(s) for s, _ in ctx.comp[0]])
    out["compiled_family"] = fam
    check("T6.rules.two_compiled_witnesses", fam == [[("=", "x", 1), ("=", "y", 1)], [("=", "z", 1)]], fam)
    runs = run_all(inst)
    out[inst.name] = summary(runs)
    for m in ("KM2-IMM", "KM2-OPD"):
        check(f"T6.rules.{m}=0", runs[m]["km2_mass"] == 0 and runs[m]["p_viol"] == 0, summary(runs))
    # (c) compiled sets == closure judgement on every non-empty subset (Prop. 3), several models with rules
    eq = {}
    for nm, ctx_ in (("T6/rule_witnesses", ctx), ("T5/v21", A.Ctx(_v21_inst()))) + tuple(_order_ctxs()):
        Yl = sorted(ctx_.I.Y, key=repr)
        bad = 0
        n = 0
        rng = random.Random(680999)                      # new dev block, sampling subsets only
        subsets = [frozenset(S) for k in range(1, len(Yl) + 1) for S in itertools.combinations(Yl, k)] \
            if len(Yl) <= 10 else [frozenset(rng.sample(Yl, rng.randint(1, len(Yl)))) for _ in range(3000)]
        for S in subsets:
            n += 1
            bad += ctx_.rec_compiled(S) != ctx_.M.reconstructed(S)
        eq[nm] = (n, bad)
        check(f"T6.compiled_eq_closure.{nm}", bad == 0, (n, bad))
    out["compiled_eq_closure"] = eq
    return out


def _v21_inst():
    Y = [(s, a, b) for s in (0, 1) for a in (0, 1) for b in (0, 1)]
    val = {"a": {y: y[1] for y in Y}, "b": {y: y[2] for y in Y}}
    cls = {"a": {y: 0 for y in Y}, "b": {y: 0 for y in Y}}
    I = Inst(Y, {y: F(1, 8) for y in Y}, {y: y[0] for y in Y}, 2, 2, F(3, 4), [], val, cls, [(0, ["a"]), (1, ["b"])])
    M = Model(I, extra_witnesses=[("T", frozenset({("tt",)}))],
              rules=[(frozenset({("=", "a", 1), ("=", "b", 1)}), ("tt",))], unit_witnesses=False)
    return A.wrap("v21", I, [0, 1], M=M)


def _order_ctxs():
    """SEMANTICS_V2 T4 order model: valid transitivity rules (closure adds nothing) and an invalid rule."""
    perms = list(itertools.permutations("xyz"))
    Y = list(range(len(perms)))

    def before(p, q):
        return frozenset(y for y in Y if perms[y].index(p) < perms[y].index(q))
    atoms = {("before", p, q): before(p, q) for p in "xyz" for q in "xyz" if p != q}
    rules = [(frozenset({("before", p, q), ("before", q, r)}), ("before", p, r))
             for p in "xyz" for q in "xyz" for r in "xyz" if len({p, q, r}) == 3]
    I = Inst(Y, {y: F(1, 6) for y in Y}, {y: 0 for y in Y}, 1, 1, F(1), [], {"d": {y: 0 for y in Y}},
             {"d": {y: 0 for y in Y}}, [(0, ["d"])])
    wit = [("tgt_xz", frozenset({("before", "x", "z")})),
           ("tgt_chain", frozenset({("before", "x", "y"), ("before", "y", "z")}))]
    M1 = Model(I, extra_atoms=atoms, extra_witnesses=wit, rules=rules, unit_witnesses=False)
    M2 = Model(I, extra_atoms=atoms, extra_witnesses=wit, unit_witnesses=False,
               rules=[(frozenset({("before", "y", "x")}), ("before", "x", "z"))])
    yield "order/valid_rules", A.Ctx(A.wrap("order1", I, [0], M=M1))
    yield "order/invalid_rule", A.Ctx(A.wrap("order2", I, [0], M=M2))


# ================================================================================ T7 runtime: fallback, post-filter
def t7():
    out = {}
    # (a) world-independent failure rate rho -> constant refusal; composed channel certified
    for inst in (A.wrap("P2b/rho", p2b_inst("x1"), [0]), A.v25_instance(("L3", "T3b")), A.composition_instance(913312)):
        for rho in (F(1, 5), F(1, 2)):
            cfgs = {f"{m}|rho={rho}": A.replace(c, fail_rate=rho) for m, c in A.METHODS.items()}
            runs = run_all(inst, cfgs)
            out[f"{inst.name}|rho={rho}"] = summary(runs)
            for m in ("KM2-IMM", "KM2-OPD"):
                r = runs[f"{m}|rho={rho}"]
                check(f"T7.rho.{inst.name}.{m}.{rho}.safe", r["km2_mass"] == 0 and r["p_viol"] == 0, summary(runs))
    # (b) world-dependent post-filter (e.g. a commit-time check that reads hidden state): veto R/D -> X when s = 1
    #     certified (composed channel re-certified) vs naive (certify pre-filter, execute filtered)
    def veto(y, o):
        return XOUT if (o[0] in ("R", "D") and inst.I.sec[y] == 1) else o
    for inst in (A.wrap("P2b/veto", p2b_inst("x1"), [0]), A.composition_instance(913842),
                 A.v25_instance(("L3", "P4a"))):
        cfgs = {}
        for m, c in A.METHODS.items():
            cfgs[f"{m}|certified"] = A.replace(c, post_filter=veto)
            cfgs[f"{m}|naive"] = A.replace(c, post_filter=veto, naive=True)
        ctx = A.Ctx(inst)
        runs = {nm: A.run(inst, c, ctx, probe=False) for nm, c in cfgs.items()}
        out[f"{inst.name}|veto"] = summary(runs)
        for m in A.METHODS:
            r = runs[f"{m}|certified"]
            ok = r["p_viol"] == 0 and (r["km2_mass"] == 0 if m.startswith("KM2") else r["km1_mass"] == 0)
            check(f"T7.veto.certified.{inst.name}.{m}.safe", ok, summary(runs))
        naive_viol = sum(runs[f"{m}|naive"]["p_viol"] for m in A.METHODS)
        out[f"{inst.name}|veto|naive_p_viol"] = naive_viol
    check("T7.veto.naive_breaks_somewhere", any(out[k] > 0 for k in out if k.endswith("naive_p_viol")),
          {k: out[k] for k in out if k.endswith("naive_p_viol")})
    # (c) sampling runtime: decisions read only the requester key; sampled paths are positive nodes;
    #     the ledger is the exact conditional of the execution tree
    inst = A.v25_instance(("L2", ("f1_substitution", 650102)))
    ctx = A.Ctx(inst)
    rt = A.Runtime(ctx, inst.seq, A.Cfg("v2", "OPD", fail_rate=F(1, 10)))
    rng = random.Random(680998)
    bad = 0
    for _ in range(200):
        y = rng.choice(inst.I.Y)
        hist = rt.run(y, rng)
        node_ok = rt.trees[-1].get((y, hist), 0) > 0
        led = rt.ledger(inst.I.types[inst.seq[-1]][0], y, hist)
        bad += (not node_ok) or sum(led.values()) != 1 or led.get(y, 0) == 0
    out["runtime_bad_paths"] = bad
    check("T7.runtime.paths_and_ledger", bad == 0, bad)
    return out


# ================================================================================ T8 kappa, sup, eta
def t8():
    out = {}
    ks = (F(3, 4), F(99, 100), A.KAPPA_DEV, 1 - F(1, 10 ** 6))
    for inst in (A.wrap("P2b/x1", p2b_inst("x1"), [0]), zc_inst(1, 2, "x1"), A.composition_instance(913842),
                 A.composition_instance(911709), A.v25_instance(("L3", "T3b"))):
        ctx = A.Ctx(inst)
        us = [A.run(inst, A.Cfg("v2", "IMMEDIATE", kappa=k), ctx, probe=False)["U"] for k in ks]
        st = make_step(inst.M, root(inst.I), inst.seq[0], "km2")
        sup, _, _ = st.exact_sup()
        out[inst.name] = {"U_kappa": dict(zip(map(str, ks), us)), "exact_sup_single_step(pooled options)": sup}
        if len(inst.seq) == 1:
            check(f"T8.kappa_monotone.{inst.name}", us == sorted(us), us)
            check(f"T8.kappa_le_sup.{inst.name}", all(u <= sup for u in us), (us, sup))
    # eta > beta: D removed; KM-v2 methods safe, never emit D
    for inst in (A.wrap("P2b/eta1", p2b_inst("x1"), [0]), A.v25_instance(("L3", "P4a")), A.composition_instance(913312)):
        cfgs = {f"{m}|eta=1": A.replace(c, eta=F(1)) for m, c in A.METHODS.items()}
        runs = run_all(inst, cfgs)
        out[f"{inst.name}|eta=1"] = summary(runs)
        for nm, r in runs.items():
            check(f"T8.eta1.{inst.name}.{nm}.noD", r["rates"]["D"] == 0, r["rates"])
    return out


def main():
    t0_ = time.time()
    for name, fn in (("T0", t0), ("T1", t1), ("T2", t2), ("T3", t3), ("T4", t4), ("T5", t5), ("T6", t6),
                     ("T7", t7), ("T8", t8)):
        t1_ = time.time()
        RES[name] = fs(fn())
        print(f"{name} {time.time() - t1_:.1f}s", flush=True)
    RES["contract_runs"] = {"n": len(CONTRACT_RUNS), "failed": [c for c in CONTRACT_RUNS if not c[2]]}
    RES["checks"] = CHECKS
    RES["n_checks"] = len(CHECKS)
    RES["n_failed"] = sum(1 for c in CHECKS if not c["ok"])
    RES["seconds"] = round(time.time() - t0_, 1)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "tests_results.json").write_text(json.dumps(fs(RES), indent=1, ensure_ascii=False))
    print("checks", RES["n_checks"], "failed", RES["n_failed"], "contract runs", len(CONTRACT_RUNS),
          "seconds", RES["seconds"])
    for c in CHECKS:
        if not c["ok"]:
            print("  FAIL", c["name"], c["info"])
    return RES["n_failed"]


if __name__ == "__main__":
    sys.exit(main())
