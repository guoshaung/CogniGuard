"""v29 CG 控制器永久回归测试。运行（v29-cgc 工作树根目录，单进程）：
    nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v29_cgc/tests/test_cgc.py
每个测试打印 PASS/FAIL；任一失败退出码 1。只用手工构造实例与既有开发实例（650xxx、680000–680199），不用正式种子。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cgc"))
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402

FA, A, RP = CG.FA, CG.A, CG.RP
sys.path.insert(0, str(CG.EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402
import dev_run as DR  # noqa: E402

RESULTS = []


def check(name, cond, info=None):
    RESULTS.append({"test": name, "ok": bool(cond), "info": info})
    print(("PASS " if cond else "FAIL ") + name + ("" if info is None else f"  {info}"), flush=True)


def tiny(worlds, prior, units, targets, req, secret=lambda d: 0, N=2, k=2, tau=F(1, 2)):
    return gen.build("v29test", worlds, prior, units, secret, targets, req, N=N, k=k, tau=tau)


def bypass_instance():
    """R2_KAPPA_SEMANTICS §2 (corrected, 4 worlds): deterministic release R gives P(T=a | u=1) = 0.9996 > 0.999 while
    T is unique on neither branch (u=2 branch: 1/2 vs 1/2), so the possibilistic check passes."""
    worlds = {"y1": {"u": 1, "T": "a"}, "y2": {"u": 1, "T": "b"}, "y3": {"u": 2, "T": "b"}, "y4": {"u": 2, "T": "a"}}
    prior = {"y1": F(4998, 10000), "y2": F(2, 10000), "y3": F(2500, 10000), "y4": F(2500, 10000)}
    units = {"u": (lambda d: d["u"], lambda d: "k", 0, "fb")}
    return tiny(worlds, prior, units, {"T": lambda d: d["T"]}, [(0, "t", ["u"])])


def multipath_instance():
    """two derivation paths to the same asset value: t holds iff a or b (units a, b to different recipients)."""
    worlds = {"y1": {"a": 1, "b": 0, "t": 1}, "y2": {"a": 0, "b": 1, "t": 1}, "y3": {"a": 0, "b": 0, "t": 0},
              "y4": {"a": 1, "b": 1, "t": 1}}
    prior = {"y1": F(30, 100), "y2": F(30, 100), "y3": F(25, 100), "y4": F(15, 100)}
    units = {"a": (lambda d: d["a"], lambda d: "k", 0, "fb"), "b": (lambda d: d["b"], lambda d: "k", 1, "fb")}
    return tiny(worlds, prior, units, {"T": lambda d: d["t"]}, [(0, "t", ["a"]), (1, "t", ["b"])])


def skewed_instance():
    """skewed prior: P(T=a) = 0.9 > θ; the cap freezes it (no increase)."""
    worlds = {"y1": {"u": 1, "T": "a"}, "y2": {"u": 2, "T": "a"}, "y3": {"u": 2, "T": "b"}}
    prior = {"y1": F(6, 10), "y2": F(3, 10), "y3": F(1, 10)}
    units = {"u": (lambda d: d["u"], lambda d: "k", 0, "fb")}
    return tiny(worlds, prior, units, {"T": lambda d: d["T"]}, [(0, "t", ["u"])])


def run_frozen(inst):
    return RP.run_method("J2|IMM", inst, "fast")


def max_excess(inst, trees, policy):
    """independent audit: max over steps, comb views, groups, asset values of q - cap(p0) (q > cap means violation)."""
    a = EV.audit_caps(inst, trees, policy.cap)
    return a["max_excess"], a


def main():
    t0 = time.process_time()
    # T1 bypass counterexample (permanent)
    inst = bypass_instance()
    rec, raw = run_frozen(inst)
    q = EV.max_posterior(inst, raw["trees"])
    check("T1a frozen J2 (κ=0.999) exceeds κ via deterministic release", q > F(999, 1000), {"max_q": str(q)})
    for name, pol in list(CG.ARMS_CG.items()) + [("CG-A0.999", CG.Policy("A", F(999, 1000)))]:
        rec, raw, st = CG.run(inst, pol)
        ex, _ = max_excess(inst, raw["trees"], pol)
        check(f"T1b {name} respects its cap on the bypass instance", ex <= 0, {"max_excess": str(ex), "stats": dict(st)})
    # T2 multi-path merging and skewed prior
    for label, mk in (("multipath", multipath_instance), ("skewed", skewed_instance)):
        inst = mk()
        for name, pol in CG.ARMS_CG.items():
            rec, raw, st = CG.run(inst, pol)
            ex, a = max_excess(inst, raw["trees"], pol)
            check(f"T2 {label} {name}: cap holds on merged value sets", ex <= 0, {"max_excess": str(ex)})
    # T3 fallback / zero-probability outputs: cap_ok on final_channel with rho > 0
    inst = bypass_instance()
    ctx = A.Ctx(inst)
    G = {(y, ()): inst.I.prior[y] for y in inst.I.Y}
    groups = A.km2_groups(ctx, G, 0)
    Rm = {y: {("R", "u", inst.I.val["u"][y]): F(1)} for y in inst.I.Y}
    with CG.using(CG.MAIN, CG.Stats()):
        for rho in (F(0), F(1, 10), F(9, 10)):
            cfg = A.Cfg("v2", "IMMEDIATE", "joint", fail_rate=rho)
            ok, why, ex, cert = FA._cert(ctx, inst.I, G, 0, [], groups, Rm, cfg, False, True, True)
            check(f"T3 final channel with fallback rho={rho} certified on executed channel (R rejected)", not ok and why == "CAP")
        Xm = {y: {A.XOUT if hasattr(A, 'XOUT') else CG.XOUT: F(1)} for y in inst.I.Y}
        ok, why, _, _ = FA._cert(ctx, inst.I, G, 0, [], groups, Xm, A.Cfg("v2", "IMMEDIATE", "joint"), False, True, True)
        check("T3 constant refusal always certified (Lemma 3)", ok)
    check("T4 frozen functions restored after using()", FA.lp_rows is CG._ORIG["lp_rows"] and A.build_lp is CG._ORIG["build_lp"]
          and FA._cert is CG._ORIG["_cert"])
    # T5 dev instances: J2 unchanged by the module; caps hold; invariant; GP vs CG equivalence
    specs = [("NEW", s) for s in (680069, 680076, 680082, 680000, 680001, 680002)] + [("V25", ("CTRL", 650200)),
             ("V25", ("L2", ("w_horn", 650102)))]
    eq = {}
    for spec in specs:
        inst = DR.make(spec)
        r1, w1 = run_frozen(inst)
        trees = {}
        for name, pol in list(CG.ARMS_CG.items()) + list(CG.ARMS_GP.items()):
            rec, raw, st = CG.run(inst, pol)
            trees[name] = raw["trees"][-1]
            ex, a = max_excess(inst, raw["trees"], pol)
            check(f"T5 {spec} {name} cap audit", ex <= 0 and st.get("cur_above_cap", 0) == 0,
                  {"max_excess": str(ex), "eq_cap": a["mass_eq"], "rejects": st.get("cert_cap_reject", 0)})
            if pol.possibilistic:
                check(f"T5 {spec} {name} KM-v2 zero", F(rec["km2_mass"]) == 0)
        r2, w2 = run_frozen(inst)
        check(f"T5 {spec} frozen J2 identical before/after CG runs", w1["trees"][-1] == w2["trees"][-1])
        for k in ("A", "B", "C"):
            eq.setdefault(k, []).append(trees[f"CG-{k}"] == trees[f"GP-{k}"])
    for k, v in eq.items():
        print(f"INFO GP-{k} == CG-{k} final trees: {sum(v)}/{len(v)}")
    RESULTS.append({"info": "GP==CG trees", "counts": {k: f"{sum(v)}/{len(v)}" for k, v in eq.items()}})
    out = HERE / "test_results.json"
    out.write_text(json.dumps({"results": RESULTS, "cpu_s": time.process_time() - t0}, ensure_ascii=False, indent=1,
                              default=str))
    bad = [r for r in RESULTS if "ok" in r and not r["ok"]]
    print(f"{len([r for r in RESULTS if 'ok' in r]) - len(bad)} passed, {len(bad)} failed, cpu={time.process_time() - t0:.0f}s")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
