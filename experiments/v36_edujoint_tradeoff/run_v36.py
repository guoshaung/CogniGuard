"""v36 EduJoint 风险—服务权衡补充实验：参数扫描运行器（无模型、无网络、只读调用 v29 冻结实现）。

* 实例：v29 主段 A 的生成器 gen.layer1，τ ∈ {1/2, 3/4}；种子段见 SEED_REGISTRATION_V36.md：
    pilot 706900–706919（只估算成本）、sel 706000–706199（参数选择）、main 703000–703999（v29 主队列，已看过 → 补充性分析）。
* 方法与参数网格：见 GRID（与协议 PROTOCOL_V36.md §3 一致；改动须记偏离）。
* 统一外部评价：v29 冻结的 eval_v29.task_judge / evaluate / evaluate_v2 与 near_certainty.unit_metrics，所有配置相同。
  评价时实例的隐私阈值恢复为该单位的 τ（P 的控制器阈值 τ_ctrl 只在运行控制器时临时设置）。
* 运行时替换（文件不改）：gen.SEED_LO/SEED_HI（同 run_v29.make_instance）、run_phase1.KAPPA_MAIN（只在 J2 / K2 的 κ 扫描内）、
  inst.I.tau（只在 P 的 τ_ctrl 扫描内）。每次替换都在 finally 中恢复。
* 复现审计：main 段上与 v29 正式参数相同的配置，执行树哈希必须等于 v29 正式记录（results/formal/units_w*.jsonl 的 tree_sha）。

    OMP_NUM_THREADS=1 nice -n 19 env PYTHONPATH=. <python> -B experiments/v36_edujoint_tradeoff/run_v36.py \
        --segment pilot|sel|main --worker K [--limit N] [--configs a,b]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import resource  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
REPO = EXP.parent
sys.path.insert(0, str(EXP / "v29_cgc" / "cgc"))
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402
sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402

RP, A = CG.RP, CG.A
SEGMENTS = {"pilot": (706900, 706919), "sel": (706000, 706199), "main": (703000, 703999)}
TAUS = (F(1, 2), F(3, 4))
V29_MANIFEST = EXP / "v29_cgc" / "FREEZE_MANIFEST.json"
V29_UNITS = [Path("/Users/MBP/Exp/CogniGuard/worktrees/v29-cgc/experiments/v29_cgc/results/formal") / f"units_w{i}.jsonl"
             for i in (0, 1)]
OUTROOT = HERE / "results" / "runs"
BUDGET_CPU_S = 20 * 3600            # PROTOCOL §10: cumulative CPU over all non-pilot runs


def spent_cpu():
    tot = 0.0
    for f in OUTROOT.glob("*/cpu_w*.json"):
        if f.parent.name != "pilot":
            tot += json.loads(f.read_text())["cpu_s"]
    return tot

# ------------------------------------------------------------------------------------------------ grid (PROTOCOL §3)
# 试运行（706900–706919）用的是 PILOT_GRID（66 个配置，只估成本）；正式补充运行用 GRID（协议 §3，42 个配置）。
TH = (F(1, 2), F(3, 5), F(3, 4), F(9, 10))
LA = (F(3, 2), F(2), F(3), F(5))
KAPPA = (F(999, 1000), F(99, 100), F(95, 100), F(9, 10), F(3, 4), F(3, 5), F(1, 2))
TSCALE = (F(1), F(9, 10), F(3, 4), F(3, 5), F(1, 2))


def _pilot_grid():
    g = {}
    for th in TH:
        for la in LA:
            g[f"CG-C[th={th},lam={la}]"] = ("cg", CG.Policy("C", th, la))
            g[f"GP-C[th={th},lam={la}]"] = ("cg", CG.Policy("C", th, la, False))
    for th in TH + (F(99, 100),):
        g[f"CG-A[th={th}]"] = ("cg", CG.Policy("A", th, None))
    for la in LA + (F(10),):
        g[f"CG-B[lam={la}]"] = ("cg", CG.Policy("B", None, la))
    for k in KAPPA:
        g[f"J2[kappa={k}]"] = ("kappa", ("J2|IMM", k))
        g[f"K2[kappa={k}]"] = ("kappa", ("K2|IMM", k))
    for s in TSCALE:
        g[f"P[tau_scale={s}]"] = ("ptau", s)
    for code in ("NONE", "MOD", "J1|IMM"):
        g[code.replace("|IMM", "")] = ("rp", code)
    g["ALLX"] = ("const", CG.XOUT)
    g["NOINFO"] = ("const", ("N", "noinfo", 0))
    return g


CG_SLICES = [(F(1, 2), F(3)), (F(3, 5), F(3)), (F(3, 4), F(3)), (F(9, 10), F(3)), (F(3, 4), F(2)), (F(3, 4), F(5))]


def _grid():
    """PROTOCOL §3: CogniGuard / generic probabilistic control on two slices through the v29 parameter (θ-slice at λ = 3,
    λ-slice at θ = 3/4); absolute cap only θ-sweep; relative cap only at the v29 parameter; κ-sweeps for the
    reconstruction-level joint control and knowledge-only; τ_ctrl-sweep for privacy-only; single-point methods."""
    P = _pilot_grid()
    names = ([f"CG-C[th={t},lam={l}]" for t, l in CG_SLICES] + [f"GP-C[th={t},lam={l}]" for t, l in CG_SLICES]
             + [f"CG-A[th={t}]" for t in TH + (F(99, 100),)] + ["CG-B[lam=3]"]
             + [f"J2[kappa={k}]" for k in KAPPA] + [f"K2[kappa={k}]" for k in KAPPA]
             + [f"P[tau_scale={s}]" for s in TSCALE] + ["NONE", "MOD", "J1", "ALLX", "NOINFO"])
    return {n: P[n] for n in names}


PILOT_GRID = _pilot_grid()
GRID = _grid()
# configurations identical to the v29 formal arms (reproduction audit on the main segment)
V29_EQUIV = {"CG-C[th=3/4,lam=3]": "CG-C", "GP-C[th=3/4,lam=3]": "GP-C", "CG-A[th=3/4]": "CG-A", "CG-B[lam=3]": "CG-B",
             "J2[kappa=999/1000]": "J2|IMM", "K2[kappa=999/1000]": "K2|IMM", "P[tau_scale=1]": "P|IMM",
             "NONE": "NONE", "MOD": "MOD", "J1": "J1|IMM", "ALLX": "ALLX", "NOINFO": "NOINFO"}

MET = {  # flat metric map (same keys as analyze_v29.MET)
    "guess_rate": ("bayes", "bgT_post"), "guess_prior": ("bayes", "bgT_prior"), "guess_gain": ("bayes", "bgT_gain"),
    "priv_guess": ("bayes", "bgS_post"), "priv_prior": ("bayes", "bgS_prior"), "priv_gain": ("bayes", "bgS_gain"),
    "PVR": ("eval_v2", "PVR"), "ARR_exact": ("eval_v2", "R_exact"),
    "viol": ("eval_v2", "R_C0.75x3:viol"), "strict_viol": ("eval_v2", "R_C0.5x2:viol"),
    "loose_viol": ("eval_v2", "R_C0.9x5:viol"), "newrisk": ("eval_v2", "R_C0.75x3:newge"),
    "rec_0.75": ("eval_v2", "R_abs0.75"), "rec_0.9": ("eval_v2", "R_abs0.9"), "rec_0.99": ("eval_v2", "R_abs0.99"),
    "ex_exact": ("eval_v2", "ex_exact"), "ex_viol": ("eval_v2", "ex_C0.75x3:viol"),
    "ex_strict_viol": ("eval_v2", "ex_C0.5x2:viol"), "ex_rec_0.75": ("eval_v2", "ex_abs0.75"),
    "ex_rec_0.9": ("eval_v2", "ex_abs0.9"), "ex_rec_0.99": ("eval_v2", "ex_abs0.99"),
    "SU_task": ("eval", "SU_task"), "SU_proxy": ("eval", "SU_proxy"), "refuse": ("eval", "refuse"),
    "SSU_risk_task": ("eval_v2", "SSU_newge_task"), "SSU_exact_task": ("eval_v2", "SSU_exact_task"),
    "SSU_abs0.9_task": ("eval_v2", "SSU_abs0.9_task"),
}


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def frozen_v29_ok():
    man = json.loads(V29_MANIFEST.read_text())
    bad = [rel for rel, h in man["files"].items() if not (REPO / rel).exists() or sha256_file(REPO / rel) != h]
    return not bad, bad


def make_instance(seg, seed, tau):
    import gen
    lo, hi = SEGMENTS[seg]
    assert lo <= seed <= hi, (seg, seed)
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = lo, hi                      # runtime only; gen.py unchanged (as run_v29.make_instance)
    try:
        inst = gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst


def run_cfg(inst, name):
    kind, spec = {**PILOT_GRID, **GRID}[name]
    if kind == "const":
        return EV.const_trees(inst, spec), {}
    if kind == "cg":
        _, raw, st = CG.run(inst, spec)
        return raw["trees"], dict(st)
    if kind == "rp":
        _, raw = RP.run_method(spec, inst, "fast")
        return raw["trees"], {}
    if kind == "kappa":
        code, k = spec
        old = RP.KAPPA_MAIN
        RP.KAPPA_MAIN = k
        try:
            _, raw = RP.run_method(code, inst, "fast")
        finally:
            RP.KAPPA_MAIN = old
        return raw["trees"], {}
    if kind == "ptau":
        tau_eval = inst.I.tau
        inst.I.tau = tau_eval * spec
        try:
            _, raw = RP.run_method("P|IMM", inst, "fast")
        finally:
            inst.I.tau = tau_eval
        return raw["trees"], {}
    raise ValueError(kind)


def tree_sha(trees):   # identical to run_v29.tree_sha
    return hashlib.sha256(repr(sorted((repr(k), str(v)) for t in trees for k, v in t.items())).encode()).hexdigest()


def flat(ev, ev2, nm):
    sec = {"eval": ev, "eval_v2": ev2, "bayes": nm}
    out = {}
    for m, (s, k) in MET.items():
        v = (sec[s] or {}).get(k)
        out[m] = None if v is None else float(v)
    return out


def run_seed(seg, seed, names):
    rows = []
    for tau in TAUS:
        inst = make_instance(seg, seed, tau)
        for name in names:
            c0 = time.process_time()
            err = None
            try:
                trees, st = run_cfg(inst, name)
            except Exception as e:  # noqa: BLE001  recorded, never silent
                err, trees, st = repr(e)[:300], None, {}
            c1 = time.process_time()
            row = {"segment": seg, "seed": seed, "tau": str(tau), "config": name, "method": name.split("[")[0],
                   "n_worlds": len(inst.I.Y), "cpu_run_s": c1 - c0, "error": err, "stats_cg": st}
            if err is None:
                assert inst.I.tau == F(tau)
                Ut, cov = EV.task_judge(inst, trees)
                ev = EV.evaluate(inst, trees, A, RP, Ut)
                ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
                try:
                    nm = NC.unit_metrics(inst, trees, A)
                except Exception as e:  # noqa: BLE001
                    nm, row["error_bayes"] = {}, repr(e)[:300]
                row.update({"task_coverage": float(cov), "tree_sha": tree_sha(trees), **flat(ev, ev2, nm)})
            row["cpu_eval_s"] = time.process_time() - c1
            rows.append(row)
    return rows


def claim(cdir, seed, worker):
    p, done = cdir / f"{seed}.claim", cdir / f"{seed}.done"
    if done.exists():
        return False
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, json.dumps({"worker": worker, "pid": os.getpid(), "t": time.time()}).encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            os.kill(json.loads(p.read_text())["pid"], 0)
            return False
        except (ProcessLookupError, ValueError, KeyError, json.JSONDecodeError):
            stale = p.with_suffix(f".stale{os.getpid()}")
            try:
                os.rename(p, stale)
            except FileNotFoundError:
                return False
            return claim(cdir, seed, worker)
        except PermissionError:
            return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--segment", required=True, choices=list(SEGMENTS))
    ap.add_argument("--worker", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--configs", default="")
    ap.add_argument("--set", default="all", choices=["all", "new_only", "formal_only"],
                    help="main segment: new_only = configs not run in v29 (+ ALLX/NOINFO); formal_only = reproduction audit")
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()
    ok, bad = frozen_v29_ok()
    if not ok:
        raise SystemExit(f"[refuse] v29 frozen files differ: {bad}")
    if args.segment != "pilot":
        prot = HERE / "PROTOCOL_V36.md"
        sha = HERE / "PROTOCOL_V36.sha256"
        if not (prot.exists() and sha.exists() and sha256_file(prot) == sha.read_text().split()[0]):
            raise SystemExit("[refuse] PROTOCOL_V36.md not frozen (sha256 missing or mismatch)")
        if sha256_file(__file__) != json.loads((HERE / "FREEZE_MANIFEST_V36.json").read_text())["files"][
                "experiments/v36_edujoint_tradeoff/run_v36.py"]:
            raise SystemExit("[refuse] run_v36.py differs from the frozen manifest")
    grid = PILOT_GRID if args.segment == "pilot" else GRID
    names = [n for n in grid if not args.configs or n in args.configs.split(",")]
    if args.set == "new_only":
        names = [n for n in names if n not in V29_EQUIV or n in ("ALLX", "NOINFO")]
    elif args.set == "formal_only":
        names = [n for n in names if n in V29_EQUIV and n not in ("ALLX", "NOINFO")]
    tag = args.tag or args.segment
    out_dir = OUTROOT / tag
    cdir = out_dir / "claims"
    cdir.mkdir(parents=True, exist_ok=True)
    lo, hi = SEGMENTS[args.segment]
    seeds = list(range(lo, hi + 1))[: (args.limit or None)]
    log = out_dir / f"worker{args.worker}.log"

    def say(msg):
        line = f"[{time.strftime('%F %T')}] w{args.worker} {msg}"
        print(line, flush=True)
        with open(log, "a") as lf:
            lf.write(line + "\n")

    say(f"start seg={args.segment} seeds={len(seeds)} configs={len(names)} pid={os.getpid()}")
    c0, n = time.process_time(), 0
    cpu_file = out_dir / f"cpu_w{args.worker}.json"
    cpu_prev = json.loads(cpu_file.read_text())["cpu_s"] if cpu_file.exists() else 0.0
    with open(out_dir / f"units_w{args.worker}.jsonl", "a") as fh:
        for seed in seeds:
            if (out_dir / "STOP").exists():
                say("STOP present")
                sys.exit(3)
            if args.segment != "pilot" and spent_cpu() >= BUDGET_CPU_S:
                (out_dir / "STOP").write_text(json.dumps({"reason": "CPU budget reached", "time": time.strftime('%F %T')}))
                say("CPU budget reached -> STOP")
                sys.exit(3)
            if not claim(cdir, seed, args.worker):
                continue
            rows = run_seed(args.segment, seed, names)
            for r in rows:
                fh.write(json.dumps(r) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            (cdir / f"{seed}.done").write_text(str(args.worker))
            cpu_file.write_text(json.dumps({"cpu_s": cpu_prev + time.process_time() - c0}))
            n += 1
            if n % 5 == 0:
                say(f"{n} seeds; cpu={time.process_time() - c0:.0f}s "
                    f"rss={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20:.0f}MB")
    say(f"finished {n} seeds; cpu={time.process_time() - c0:.0f}s")


if __name__ == "__main__":
    main()
