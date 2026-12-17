"""v26 开发集验证（任务 4）。不是正式实验；只用开发实例与构造例。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v26_algo/impl/dev_run.py
输出 experiments/v26_algo/impl/results/dev_results.jsonl（每实例一行，主进程逐行写入）。

**事先固定的设计（在看到任何结果之前写定，不按结果挑选）：**
实例集
  V25   v25 PILOT 的 50 个开发实例（L1 650000–650019；L2 8 模板 × 650100–650102；CTRL 650200–650203；L3 T3b、P4a）。
        其中 OPD 压力实例 = L2 的 f1/f2/f5/w_horn × 650102（4 个），另做标记。
  COMP  v24 composition_check 中 PREM_v2 ∧ J_viol_K2 的 8 个种子（911488 911709 912114 912216 913312 913362
        913743 913842），用原生成器 FAMS[seed mod 3](Random(seed)) 重建。
  CONS  构造例（无种子）：P2b（frozen、x1）、ZERO_COST §5 反例（k_comb=1,k_prob=2，x1）、既有重构变体、
        P2a（frozen，X1）、分布式知识例、v21 背景规则跨接收者例。
  NEW   新的独立开发种子 680000–680199（共 200 个；680000–680099 → layer1，680100–680199 → layer2 模板
        (seed−680100) mod 8）。680200–680999 未使用（测试里 680998/680999 只用作抽样种子）。
配置
  主配置（全部实例）：η = β，κ = 999/1000，ρ = 0；每个选择规则 sel ∈ {IMMEDIATE, OPD} 跑 5 个运行：
      K1-only、K2-only、P-only、J1（= KM-v1+sel）、J2（= KM-v2+sel）——S4/S5 严格配对用。
  敏感性（只在 V25 + COMP + CONS 上）：J2 × {κ = 99/100, κ = 1 − 10⁻⁶} × 两个 sel；η = 1 > β：J1、J2 × 两个 sel。
  KM-v1 等价核对（V25 + COMP）：J1|IMM、J1|OPD 的最终树与 v23 fengine joint IMMEDIATE / OPD_UNI 逐项相同。
计量
  每个运行：效用（U_η，合计与每步）、R/D/X 比例、KM-v1 / KM-v2 违规质量、审计盲区（KM-v2 有、KM-v1 无）、
  概率违规数与质量、逐步有效服务率与"后续请求"（第 2 步起）有效服务率、未来服务探针（KM-v2 联合确定性菜单，
  共同尺度）、LP 数与规模、认证删除、仅剩拒绝的信息集、建树耗时、单信息集最大决策耗时。
  每个实例：进程峰值 RSS（每实例一个新进程，maxtasksperchild=1）；3 个抽样实例另做 tracemalloc（J2|IMM）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import resource  # noqa: E402
import time  # noqa: E402
import tracemalloc  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import algos as A  # noqa: E402

OPD_STRESS = {"L2/A1/f1_substitution/650102", "L2/A3/f2_conditional_degrade/650102",
              "L2/A1/f5_multi_recipient/650102", "L2/A1/w_horn/650102"}
MEM_SAMPLE = {"L3/T3b", "L1/A1/L1/650000", "L2/A1/w_horn/650100"}
SELS = ("IMMEDIATE", "OPD")


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


# ------------------------------------------------------------------------------------------------ specs
def specs():
    import gen
    out = [("V25", ("L1", s)) for s in range(650000, 650020)]
    out += [("V25", ("L2", (tpl, s))) for tpl in gen.L2 for s in range(650100, 650103)]
    out += [("V25", ("CTRL", s)) for s in range(650200, 650204)]
    out += [("V25", ("L3", k)) for k in ("T3b", "P4a")]
    out += [("COMP", sd) for sd in A.COMP8]
    out += [("CONS", k) for k in ("P2b/frozen", "P2b/x1", "ZC/kc1kp2/x1", "ZC/pre_existing", "P2a/frozen",
                                  "T5/distributed", "T5/v21_rule")]
    out += [("NEW", sd) for sd in range(680000, 680200)]
    return out


def make(spec):
    kind, arg = spec
    if kind == "V25":
        return A.v25_instance(arg)
    if kind == "COMP":
        return A.composition_instance(arg)
    if kind == "NEW":
        return A.new_dev_instance(arg)
    import test_algos as T
    from tests_km2 import p2b_inst
    from km2 import Inst, Model
    if arg.startswith("P2b"):
        met = arg.split("/")[1]
        return A.wrap(arg, p2b_inst(met), [0])
    if arg == "ZC/kc1kp2/x1":
        return T.zc_inst(1, 2, "x1")
    if arg == "ZC/pre_existing":
        Y4 = ["a", "a2", "w", "z"]
        I = Inst(Y4, {y: F(1, 4) for y in Y4}, {"a": 0, "a2": 1, "w": 0, "z": 1}, 2, 2, F(3, 4), [{"b", "u"}],
                 {"u": {"a": 1, "a2": 1, "w": 2, "z": 3}, "b": {y: "z" for y in Y4}},
                 {"u": {"a": "c", "a2": "c", "w": "c", "z": "c2"}, "b": {y: "k" for y in Y4}}, [(0, ["u"])],
                 held0={0: frozenset({"b"}), 1: frozenset()},
                 K0={0: {y: 0 for y in Y4}, 1: {"a": 1, "a2": 1, "w": 2, "z": 2}}, metering="x1")
        return A.wrap(arg, I, [0])
    if arg == "P2a/frozen":
        Y = [(s, n) for s in (0, 1) for n in (0, 1)]
        I = Inst(Y, {y: F(1, 4) for y in Y}, {y: y[0] for y in Y}, 1, 1, F(3, 4), [{"b", "u"}],
                 {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}},
                 {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}, [(0, ["u"])],
                 held0={0: frozenset({"b"})}, metering="frozen")
        return A.wrap(arg, I, [0])
    if arg == "T5/distributed":
        Y = [1, 2, 3]
        I = Inst(Y, {y: F(1, 3) for y in Y}, {1: 0, 2: 1, 3: 0}, 2, 2, F(1), [{"u"}], {"u": {y: y for y in Y}},
                 {"u": {1: "p", 2: "p", 3: "q"}}, [(0, ["u"])],
                 K0={0: {y: 0 for y in Y}, 1: {1: "x", 2: "y", 3: "y"}}, metering="x1")
        return A.wrap(arg, I, [0])
    if arg == "T5/v21_rule":
        Y = [(s, a, b) for s in (0, 1) for a in (0, 1) for b in (0, 1)]
        val = {"a": {y: y[1] for y in Y}, "b": {y: y[2] for y in Y}, "t": {y: "?" for y in Y}}
        cls = {"a": {y: 0 for y in Y}, "b": {y: 0 for y in Y}, "t": {y: 0 for y in Y}}
        I = Inst(Y, {y: F(1, 8) for y in Y}, {y: y[0] for y in Y}, 2, 2, F(3, 4), [{"t"}], val, cls,
                 [(0, ["a"]), (1, ["b"])], metering="x1")
        M = Model(I, extra_witnesses=[("T", frozenset({("tt",)}))],
                  rules=[(frozenset({("=", "a", 1), ("=", "b", 1)}), ("tt",))], unit_witnesses=False)
        return A.wrap(arg, I, [0, 1], M=M)
    raise KeyError(arg)


def cfgs_for(kind):
    out = {}
    for sel in SELS:
        tag = sel[:3]
        out[f"K1|{tag}"] = A.Cfg("v1", sel, "comb")
        out[f"K2|{tag}"] = A.Cfg("v2", sel, "comb")
        out[f"P|{tag}"] = A.Cfg("v1", sel, "prob")
        out[f"J1|{tag}"] = A.Cfg("v1", sel, "joint")
        out[f"J2|{tag}"] = A.Cfg("v2", sel, "joint")
    if kind != "NEW":
        for sel in SELS:
            tag = sel[:3]
            for k in A.KAPPA_SENS:
                out[f"J2|{tag}|kappa={k}"] = A.Cfg("v2", sel, "joint", kappa=k)
            out[f"J1|{tag}|eta=1"] = A.Cfg("v1", sel, "joint", eta=F(1))
            out[f"J2|{tag}|eta=1"] = A.Cfg("v2", sel, "joint", eta=F(1))
    return out


DROP = ("final_tree", "km1_events", "km2_events", "p_events")


def worker(spec):
    t_wall = time.time()
    kind, arg = spec
    inst = make(spec)
    I = inst.I
    meta = {k: v for k, v in inst.meta.items() if k in ("layer", "template", "seed", "asset", "class", "family",
                                                          "metering", "n_worlds")}
    rec = {"set": kind, "spec": fs(spec), "name": inst.name, "meta": meta, "n_worlds": len(I.Y), "H": len(inst.seq),
           "N": I.N, "k_comb": I.k_comb, "k_prob": I.k_prob, "n_W": len(inst.M.wits), "n_rules": len(inst.M.rules),
           "opd_stress": inst.name in OPD_STRESS, "excluded": inst.meta.get("excluded") or []}
    if rec["excluded"]:
        rec["skipped"] = True
        return rec
    ctx = A.Ctx(inst)
    runs, err = {}, {}
    for nm, cfg in cfgs_for(kind).items():
        mem = inst.name in MEM_SAMPLE and nm == "J2|IMM"
        if mem:
            tracemalloc.start()
        try:
            r = A.run(inst, cfg, ctx)
        except A.InvariantError as e:            # never expected; recorded as a failure, never swallowed silently
            err[nm] = repr(e)
            continue
        if mem:
            r["tracemalloc_peak_MB"] = tracemalloc.get_traced_memory()[1] / 2 ** 20
            tracemalloc.stop()
        r["contract_ok"] = A.contract(r, cfg)
        runs[nm] = r
    rec["errors"] = err
    rec["s4s5"] = {}
    for sel in SELS:
        tag = sel[:3]
        need = [f"K1|{tag}", f"K2|{tag}", f"P|{tag}", f"J1|{tag}", f"J2|{tag}"]
        if all(n in runs for n in need):
            rec["s4s5"].update({f"{k[0]}|{k[1]}": v for k, v in A.s4_s5(runs, tag).items()})
    if kind in ("V25", "COMP"):
        ident = {}
        for pol, nm in (("IMMEDIATE", "J1|IMM"), ("OPD_UNI", "J1|OPD")):
            tr, _ = I.build(inst.seq, pol, "joint")
            ident[nm] = tr[-1] == runs[nm]["final_tree"]
        rec["fengine_identity"] = ident
    # paired descriptive quantities (same instance)
    J1i, J2i, J1o, J2o = (runs.get(n) for n in ("J1|IMM", "J2|IMM", "J1|OPD", "J2|OPD"))
    rec["same_tree_J2_IMM_vs_OPD"] = (J2i is not None and J2o is not None and J2i["final_tree"] == J2o["final_tree"])
    rec["same_tree_J1_IMM_vs_OPD"] = (J1i is not None and J1o is not None and J1i["final_tree"] == J1o["final_tree"])
    rec["runs"] = {nm: {k: v for k, v in r.items() if k not in DROP} for nm, r in runs.items()}
    rec["maxrss_MB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20   # macOS: bytes
    rec["wall_s"] = time.time() - t_wall
    return fs(rec)


def cost_key(spec):
    kind, arg = spec
    if kind == "V25" and arg[0] == "CTRL":
        return 0
    if kind == "V25" and arg[0] == "L2" and arg[1][0] == "w_horn":
        return 0
    if kind == "NEW" and arg >= 680100 and (arg - 680100) % 8 == list(__import__("gen").L2).index("w_horn"):
        return 0
    return 1


def main(procs=9, only=None):
    import multiprocessing as mp
    t0 = time.time()
    sp = sorted(specs(), key=cost_key)
    if only:
        sp = [s for s in sp if s[0] in only]
    out = HERE / "results" / "dev_results.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            done.add(json.dumps(json.loads(line)["spec"]))
    todo = [s for s in sp if json.dumps(fs(s)) not in done]
    print(f"{len(sp)} specs, {len(todo)} to run", flush=True)
    with mp.get_context("spawn").Pool(procs, maxtasksperchild=1) as pool, out.open("a") as fh:
        for rec in pool.imap_unordered(worker, todo):
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            bad = [n for n, r in rec.get("runs", {}).items() if not r["contract_ok"]]
            print(f"{rec['name']:42s} w={rec['n_worlds']:3d} {rec.get('wall_s', 0):7.1f}s "
                  f"rss={rec.get('maxrss_MB', 0):6.1f}MB contract_fail={bad} err={list(rec.get('errors', {}))}",
                  flush=True)
    print("total seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    only = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else None
    main(only=only)
