"""REGRESS_PROTOCOL 阶段 S1–S4 的运行器：DS / D1 / G5 冻结族上的新版方法组（加速版求解器）。

**未经主会话确认"加速版已验证"之前，不得以 run 模式启动正式族（g5 / ds / d1）。** dev 模式只用冻结空跑种子
300000–300019，用于管线与适配器检查（REGRESS_PROTOCOL §3.3、§6 S1），其数值不报告。

方法组（REGRESS_PROTOCOL §3）：J2|IMM（主）、J2|OPD（附）、K2|IMM、P|IMM、J1|IMM、J1|OPD（框架内 KM-v1 锚定）；
G5 另加 J2|IMM 的 κ 敏感性（99/100、1 − 10⁻⁶）。κ 主值 999/1000，η = β，ρ = 0。

适配器（§3.3）：
  DS / G5：Y = π0 的支撑（K0 格），prior = π0 的二进制浮点值按 Fraction 精确归一化，N = 1，k = 1，
           sec = T.sidx，held0 = K0 单元（在格上取值唯一），K0 平凡（Y 已是格）。
  D1：     Y = 全部正先验世界，prior = T.prior 精确归一化，N = 3，k = 2，K0_m(y) = T.gid[K0_m, y]，
           held0_m = K0_m 的单元，types = [(req[ti], opts)]。
  q：每项 Fraction(float).limit_denominator(10**9)，再精确归一化（只影响 OPD 的 φ 权重）。
  **粗化类按请求者当前信息集的支撑重算**（与冻结 coarse_map 相同：取值按 repr 排序、按奇偶分类）。实现：
  I.cls 换成 DynCls；algos.menu、algos.best_single、algos_fast.menu 在调用期间把当前 G（或前瞻态）的支撑压栈。
  D 输出标签是"类内取值的元组"（自描述），审计时（无栈）content_ok 用成员关系比较。
  效用：M2 主口径 = 真实世界 x 下的精确期望效用（每步平均）；另报 algos.utility（先验加权）。

断点续跑：结果按单位逐行追加到 results/s1_<family>.jsonl，键 (family, seed, tau, method)；重启时跳过已完成的键。
每个单位跑完 12 条冻结序列后才写一行（单位是最小保存粒度）。≤ 4 个工作进程（maxtasksperchild=1）。

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. <venv>/bin/python -B experiments/v27/regress/s1_runner.py dev [procs] [solver]
    ... s1_runner.py run g5|ds|d1 [procs] [solver]       # solver: fast（默认）| exact
    ... s1_runner.py status                               # 进度
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import random  # noqa: E402
import resource  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments" / "v26_algo" / "impl"))
sys.path.insert(0, str(ROOT / "experiments" / "v27" / "scale"))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402
from experiments.cogniguard_dual_followup_20261130 import md  # noqa: E402
import algos as A  # noqa: E402
import algos_fast as FA  # noqa: E402
from fengine import Inst  # noqa: E402

MAX_PROCS = 4
KAPPA = F(999, 1000)
METHODS = {                                    # name -> (km, sel, mode, kappa)
    "J2|IMM": ("v2", "IMMEDIATE", "joint", KAPPA),
    "J2|OPD": ("v2", "OPD", "joint", KAPPA),
    "K2|IMM": ("v2", "IMMEDIATE", "comb", KAPPA),
    "P|IMM": ("v2", "IMMEDIATE", "prob", KAPPA),
    "J1|IMM": ("v1", "IMMEDIATE", "joint", KAPPA),
    "J1|OPD": ("v1", "OPD", "joint", KAPPA),
}
KAPPA_SENS = {"J2|IMM@k0.99": ("v2", "IMMEDIATE", "joint", F(99, 100)),
              "J2|IMM@k1-1e-6": ("v2", "IMMEDIATE", "joint", 1 - F(1, 10 ** 6))}


# ------------------------------------------------------------------------------ support-dependent coarse class
class _Member:
    """audit-time stand-in: equals a D label (tuple of class values) iff the world's value is in it."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        return isinstance(other, tuple) and self.v in other

    def __hash__(self):
        return hash(("member", repr(self.v)))


class _UnitCls:
    __slots__ = ("dc", "u")

    def __init__(self, dc, u):
        self.dc, self.u = dc, u

    def __getitem__(self, y):
        dc, u = self.dc, self.u
        v = dc.val[u][y]
        if not dc.stack:
            return _Member(v)
        cm = dc.stack[-1][1]
        if u not in cm:
            vals = sorted({dc.val[u][z] for z in dc.stack[-1][0]}, key=repr)
            par = {w: i % 2 for i, w in enumerate(vals)}
            cm[u] = {w: tuple(x for x in vals if par[x] == par[w]) for w in vals}
        return cm[u][v]


class DynCls:
    def __init__(self, val):
        self.val, self.stack = val, []

    def __getitem__(self, u):
        return _UnitCls(self, u)

    def __contains__(self, u):
        return u in self.val

    def push(self, worlds):
        self.stack.append((frozenset(worlds), {}))

    def pop(self):
        self.stack.pop()


def _with_support(fn):
    def wrapped(ctx, nodes, *a, **k):
        dc = ctx.I.cls
        if not isinstance(dc, DynCls):
            return fn(ctx, nodes, *a, **k)
        dc.push(ctx.I.agg(nodes).keys())
        try:
            return fn(ctx, nodes, *a, **k)
        finally:
            dc.pop()
    wrapped.__wrapped__ = fn
    return wrapped


if not hasattr(A.menu, "__wrapped__"):       # process-local patch (does not touch any file)
    A.menu = _with_support(A.menu)
    A.best_single = _with_support(A.best_single)
    FA.menu = _with_support(FA.menu)


# ------------------------------------------------------------------------------ adapters
def _q(q):
    fq = [F(float(p)).limit_denominator(10 ** 9) for p in q]
    z = sum(fq)
    return [p / z for p in fq]


def _finish(Y, prior, T, N, k, tau, W, units, types, held0, K0, q):
    val = {u: {y: AB.val(T, u, y) for y in Y} for u in units}
    static = {u: {y: 0 for y in Y} for u in units}                 # only for Inst.__init__ (cls_vals, x1 unused)
    I = Inst(Y, prior, {y: int(T.sidx[y]) for y in Y}, N, k, F(str(tau)), [frozenset(w) for w in W], val, static,
             types, beta=F(1, 2), held0=held0, K0=K0, q=_q(q), metering="frozen")
    I.cls = DynCls(val)
    return I


def ds_unit(seed, tau):
    T, x, pi, types, q, W, held0 = D.make(seed)
    Y = sorted(pi)
    z = sum(F(pi[y]) for y in Y)
    units = sorted({u for ty in types for u in ty} | set().union(*W) | set(held0))
    I = _finish(Y, {y: F(pi[y]) / z for y in Y}, T, 1, 1, tau, W, units, [(0, list(ty)) for ty in types],
                {0: frozenset(held0)}, None, q)
    return I, x, q


def d1_unit(seed, tau):
    inst = md.make(seed, 3, 2)
    T = inst["T"]
    Y = [y for y in range(len(T.prior)) if T.prior[y] > 0]
    z = sum(F(float(T.prior[y])) for y in Y)
    units = sorted({u for ty in inst["types"] for u in ty} | set().union(*inst["W"])
                   | set().union(*inst["held0"]))
    K0 = {m: {y: int(T.gid[inst["K0"][m], y]) for y in Y} for m in range(3)}
    I = _finish(Y, {y: F(float(T.prior[y])) / z for y in Y}, T, 3, 2, tau, inst["W"], units,
                [(inst["req"][ti], list(ty)) for ti, ty in enumerate(inst["types"])],
                {m: frozenset(inst["held0"][m]) for m in range(3)}, K0, inst["q"])
    return I, inst["x"], inst["q"]


def seqs_of(seed, q):
    out = []
    for e in range(D.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        out.append([srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)])
    return out


def units_of(family, lo=200000, hi=200400):
    out = []
    if family in ("ds", "g5", "ds_dev"):
        n = 0
        for seed in range(lo, hi):
            g = D.make(seed)
            if g is None:
                continue
            T, x, pi, *_ = g
            taus = [t for t in D.TAUS if not AB.vmax(T, pi) > t - 1e-9]
            if not taus:
                continue
            n += 1
            out += [(seed, t, len(pi)) for t in taus]
            if family == "g5" and n >= 60:
                break
    else:
        for seed in range(lo, hi):
            inst = md.make(seed, 3, 2)
            if inst is None:
                continue
            T = inst["T"]
            nw = int((T.prior > 0).sum())
            out += [(seed, t, nw) for t in D.TAUS
                    if not any(AB.vmax(T, b) > t - 1e-9 for b in inst["beta0"].values())]
    return out


# ------------------------------------------------------------------------------ one unit
def u_at_x(I, trees, x, eta):
    tot = F(0)
    for tr in trees[1:]:
        zx = sum((w for (y, _), w in tr.items() if y == x), F(0))
        tot += sum((w * A.U_eta(I, h[-1][1], eta) for (y, h), w in tr.items() if y == x), F(0)) / zx
    return tot / (len(trees) - 1)


def run_unit(job):
    family, seed, tau, method, solver = job
    t0, c0 = time.perf_counter(), time.process_time()
    try:
        build = d1_unit if family.startswith("d1") else ds_unit
        I, x, q = build(seed, tau)
        km, sel, mode, kappa = {**METHODS, **KAPPA_SENS}[method]
        cfg = A.Cfg(km=km, sel=sel, mode=mode, kappa=kappa)
        per = []
        agg = {"km1_mass": F(0), "km2_mass": F(0), "p_viol": 0, "contract_fail": 0, "invariant_breaks": 0,
               "cert_fail": 0, "n_lp": 0}
        fast_stats = {}
        for e, seq in enumerate(seqs_of(seed, q)):
            inst = A.wrap(f"{family}/{seed}/{tau}/{e}", I, seq, seed=seed)
            I.cls.stack.clear()
            res = FA.run(inst, cfg, version="fast" if solver == "fast" else "orig")
            ux = u_at_x(I, res["trees"], x, cfg.eta)
            per.append({"e": e, "U_x": str(ux), "U_bayes": str(res["U"]), "km1_mass": str(res["km1_mass"]),
                        "km2_mass": str(res["km2_mass"]), "p_viol": res["p_viol"], "contract_ok": res["contract_ok"],
                        "cpu_s": round(res["cpu_build_s"], 3)})
            agg["km1_mass"] += res["km1_mass"]
            agg["km2_mass"] += res["km2_mass"]
            agg["p_viol"] += res["p_viol"]
            agg["contract_fail"] += not res["contract_ok"]
            agg["invariant_breaks"] += res["invariant_breaks"]
            agg["cert_fail"] += sum(res["cert_fail"].values())
            agg["n_lp"] += res["n_lp"]
            for key in ("level", "recheck_fail", "numeric", "float_status"):
                for kk, vv in (res.get(key) or {}).items():
                    fast_stats.setdefault(key, {}).setdefault(str(kk), 0)
                    fast_stats[key][str(kk)] += vv
        rec = {"family": family, "seed": seed, "tau": tau, "method": method, "solver": solver,
               "n_worlds": len(I.Y), "U_x_mean": str(sum(F(p["U_x"]) for p in per) / len(per)),
               "U_x_mean_f": float(sum(F(p["U_x"]) for p in per) / len(per)),
               **{k: (str(v) if isinstance(v, F) else v) for k, v in agg.items()},
               "fast_stats": fast_stats, "per_episode": per, "ok": True}
    except Exception as ex:                       # recorded, never swallowed; the unit is retried on restart
        rec = {"family": family, "seed": seed, "tau": tau, "method": method, "solver": solver, "ok": False,
               "error": repr(ex)[:300], "tb": traceback.format_exc()[-2000:]}
    rec["cpu_s"] = round(time.process_time() - c0, 2)
    rec["wall_s"] = round(time.perf_counter() - t0, 2)
    rec["rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, 1)
    rec["loadavg"] = os.getloadavg()[0]
    rec["t_end"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return rec


# ------------------------------------------------------------------------------ driver with checkpoint / resume
def done_keys(path):
    keys = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:              # a torn last line from a kill: ignored, unit re-run
                continue
            if r.get("ok"):
                keys.add((r["family"], r["seed"], r["tau"], r["method"]))
    return keys


def jobs_for(family, solver):
    fam = {"g5": "g5", "ds": "ds", "d1": "d1", "dev": "ds_dev", "dev_d1": "d1_dev"}[family]
    if fam == "ds_dev":
        units = units_of("ds_dev", 300000, 300020)
    elif fam == "d1_dev":
        units = units_of("d1", 300000, 300020)
    else:
        units = units_of(fam)
    methods = list(METHODS) + (list(KAPPA_SENS) if fam == "g5" else [])
    units.sort(key=lambda u: (u[2], u[0], u[1]))      # small models first: early, steady progress
    return fam, [(fam, s, t, m, solver) for s, t, _ in units for m in methods]


def drive(family, procs, solver):
    procs = max(1, min(int(procs), MAX_PROCS))
    fam, jobs = jobs_for(family, solver)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"s1_{fam}.jsonl"
    done = done_keys(path)
    todo = [j for j in jobs if j[:4] not in done]
    print(f"[{time.strftime('%H:%M:%S')}] {fam}: {len(jobs)} jobs, {len(jobs) - len(todo)} done, {len(todo)} to run, "
          f"procs={procs}, solver={solver}", flush=True)
    n_ok = n_err = 0
    with Pool(procs, maxtasksperchild=1) as pool, open(path, "a") as h:
        for rec in pool.imap_unordered(run_unit, todo, chunksize=1):
            h.write(json.dumps(rec) + "\n")
            h.flush()
            os.fsync(h.fileno())
            n_ok += rec["ok"]
            n_err += not rec["ok"]
            if rec["ok"] and (rec["km2_mass"] != "0" and rec["method"].startswith(("J2", "K2"))
                              or rec["p_viol"] and not rec["method"].startswith("K") or rec["contract_fail"]):
                print(f"!! J1 SAFETY FLAG {rec['seed']} {rec['tau']} {rec['method']}: km2={rec['km2_mass']} "
                      f"p_viol={rec['p_viol']} contract_fail={rec['contract_fail']}", flush=True)
            print(f"[{time.strftime('%H:%M:%S')}] {fam} {rec['seed']} {rec['tau']} {rec['method']} "
                  f"ok={rec['ok']} cpu={rec['cpu_s']}s ({n_ok + n_err}/{len(todo)}, err={n_err})", flush=True)
    print(f"[{time.strftime('%H:%M:%S')}] {fam} finished: ok={n_ok} err={n_err}", flush=True)


def status():
    for fam in ("ds_dev", "d1_dev", "g5", "ds", "d1"):
        path = OUT / f"s1_{fam}.jsonl"
        if not path.exists():
            continue
        _, jobs = jobs_for({"ds_dev": "dev", "d1_dev": "dev_d1"}.get(fam, fam), "fast")
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip().startswith("{")]
        ok = [r for r in rows if r.get("ok")]
        keys = {(r["family"], r["seed"], r["tau"], r["method"]) for r in ok}
        flags = [r for r in ok if (r["km2_mass"] != "0" and r["method"].startswith(("J2", "K2")))
                 or (r["p_viol"] and not r["method"].startswith("K")) or r["contract_fail"]]
        cpu = sum(r["cpu_s"] for r in ok)
        print(f"{fam}: {len(keys)}/{len(jobs)} units done, errors logged={len(rows) - len(ok)}, "
              f"J1 flags={len(flags)}, CPU so far={cpu / 3600:.2f} h")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "status":
        status()
    elif mode in ("dev", "dev_d1"):
        drive(mode, sys.argv[2] if len(sys.argv) > 2 else 2, sys.argv[3] if len(sys.argv) > 3 else "exact")
    elif mode == "run":
        drive(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else MAX_PROCS, sys.argv[4] if len(sys.argv) > 4 else "fast")
    else:
        raise SystemExit("mode: dev | dev_d1 | run <g5|ds|d1> | status")
