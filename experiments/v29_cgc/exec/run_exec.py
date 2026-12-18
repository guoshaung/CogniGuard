"""v29 可执行任务补充验证运行器（冻结对象）。200 个实例（705000–705199）× τ ∈ {1/2, 3/4} × 方法
{NONE, J2|IMM, CG-A, CG-B, CG-C} + 无信息基线 NOINFO（相同先验、每步无信息输出；同时作为负对照）。
描述性与估计性分析，不含确认性假设。

在线审计（失败 → STOP、退出码 3、不写部分结果）：
  E1  CG-C：确定性重构 = 0、C(0.75,3) 严格违规 = 0、隐私越界 = 0、当前份额超过上限 = 0；
  E2  NOINFO：全部修订风险指标 = 0；
  E3  同一单位内所有方法的修复前通过质量、CRSR 分母、J-info 覆盖率相同（共同任务总体）；
  E4  非 NOINFO 方法 Bayes 脆弱性计算异常即停止；
  E5  成本闸：完成 ≥ 10 个种子后，若按已用 CPU 推算的总 CPU > 10.5 小时（原估计 7 小时的 1.5 倍）→ STOP（"cost"）。
正式运行只在 EXEC_PREREG.md 冻结、sha256 一致且 EXEC_MANIFEST.json 文件哈希一致时进行。复用 run_v29 的认领 / 续跑机制。

    nice -n 19 env PYTHONPATH=. <python> -B experiments/v29_cgc/exec/run_exec.py --formal --worker 0
    nice -n 19 env PYTHONPATH=. <python> -B experiments/v29_cgc/exec/run_exec.py --dry --worker 0 --limit 3
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import pickle  # noqa: E402
import resource  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import run_v29 as RV  # noqa: E402  (read-only reuse: claim, tree_sha, fs, AuditFailure, CG, EV, NC)
import gen_exec as GE  # noqa: E402
import exec_judge as EJ  # noqa: E402

CG, EV, NC, RP, A = RV.CG, RV.EV, RV.NC, RV.RP, RV.A
REPO = RV.REPO
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v29_exec")
TAUS = (F(1, 2), F(3, 4))
ARMS = ["NONE", "J2|IMM", "CG-A", "CG-B", "CG-C", "NOINFO"]
PREREG, PREREG_SHA, MANIFEST = HERE / "EXEC_PREREG.md", HERE / "EXEC_PREREG.sha256", HERE / "EXEC_MANIFEST.json"
COST_CAP_CPU_H = 10.5
N_FORMAL = 200
AuditFailure = RV.AuditFailure


def frozen_ok():
    if not (PREREG.exists() and PREREG_SHA.exists() and MANIFEST.exists()):
        return False, "exec prereg / sha / manifest missing"
    if RV.sha256_file(PREREG) != PREREG_SHA.read_text().split()[0]:
        return False, "EXEC_PREREG.md sha256 mismatch"
    for rel, h in json.loads(MANIFEST.read_text())["files"].items():
        p = REPO / rel
        if not p.exists() or RV.sha256_file(p) != h:
            return False, f"manifest mismatch: {rel}"
    return True, "ok"


def run_arm(inst, arm):
    if arm == "NOINFO":
        return {}, {"trees": EV.const_trees(inst, ("N", "noinfo", 0))}, {}
    if arm.startswith("CG-"):
        rec, raw, st = CG.run(inst, CG.ARMS_CG[arm])
        return rec, raw, dict(st)
    rec, raw = RP.run_method(arm, inst, "fast")
    return rec, raw, {}


def run_seed(seed, formal, tag, inject):
    assets = GE.gen.assets()
    rows = []
    for tau in TAUS:
        inst = GE.exec_instance(seed, formal=formal, tau=tau)
        unit = {}
        for arm in ARMS:
            c1, w1 = time.process_time(), time.time()
            rec, raw, st = run_arm(inst, arm)
            cpu, wall = time.process_time() - c1, time.time() - w1
            ej, leaves = EJ.exec_judge(inst, raw["trees"], assets)
            Ut, cov = EV.task_judge(inst, raw["trees"])
            fin = raw["trees"][-1]
            H = len(raw["trees"]) - 1
            jm = sum(w for nd, w in fin.items() if w and Ut.get(nd) is not None)
            jinfo = float(sum(w * Ut[nd] for nd, w in fin.items() if w and Ut.get(nd) is not None) / jm) if jm else None
            refuse = float(sum(w * sum(o[0] == "X" for _, o in nd[1]) for nd, w in fin.items() if w) / H)
            ev_info = EV.evaluate_v2(inst, raw["trees"], A, RP, Ut)
            ev_after = EV.evaluate_v2(inst, raw["trees"], A, RP, EJ.leaf_U(leaves, "after"))
            ev_cond = EV.evaluate_v2(inst, raw["trees"], A, RP, EJ.leaf_U(leaves, "cond")) if ej["crsr_den"] else None
            if arm == "NOINFO":
                nm = {k: None for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgS_post", "bgS_prior", "bgS_gain")}
            else:
                try:
                    nm = NC.unit_metrics(inst, raw["trees"], A)
                except Exception as e:                                          # E4
                    raise AuditFailure(f"E4 Bayes-vulnerability failure {seed}/{tau}/{arm}: {e!r}") from e
            rp = RAW / tag / f"{seed}_{F(tau).numerator}-{F(tau).denominator}" / f"{arm.replace('|', '_')}.pkl.gz"
            rp.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(rp, "wb") as g2:
                pickle.dump({"trees": raw["trees"]}, g2)
            row = {"seed": seed, "tau": str(tau), "arm": arm, "asset": inst.meta["exec"]["asset_key"],
                   "bug_support": inst.meta["exec"]["bug_support"], "class": inst.meta.get("class"),
                   "excluded": inst.meta.get("excluded") or [], "n_worlds": len(inst.I.Y), "cpu_s": cpu, "wall_s": wall,
                   "rss_max_MB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, "stats_cg": st,
                   "km2_mass": RV.fs(rec.get("km2_mass")), "p_mass": RV.fs(rec.get("p_mass")),
                   "exec": ej, "jinfo_coverage": float(cov), "jinfo": jinfo, "refuse": refuse,
                   "eval_info": ev_info, "eval_after": ev_after, "eval_cond": ev_cond,
                   "bayes": {k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgS_post", "bgS_prior",
                                                     "bgS_gain")},
                   "tree_sha": RV.tree_sha(raw["trees"])}
            if inject and arm == inject:
                row["eval_after"] = dict(row["eval_after"], **{"R_exact": 0.5})
            unit[arm] = row
            rows.append(row)
        audit(seed, str(tau), unit)
    return rows


def audit(seed, tau, unit):
    k = f"{seed}/{tau}"
    c = unit["CG-C"]["eval_after"]
    if c.get("R_exact", 0) or c.get("R_C0.75x3:viol", 0) or c.get("PVR", 0) or \
            unit["CG-C"]["stats_cg"].get("cur_above_cap", 0):
        raise AuditFailure(f"E1 CG-C safety audit failed at {k}: exact={c.get('R_exact')} "
                           f"viol={c.get('R_C0.75x3:viol')} PVR={c.get('PVR')}")
    bad = {kk: v for kk, v in unit["NOINFO"]["eval_after"].items() if kk.startswith("R_") and "legacy" not in kk and v}
    if bad:
        raise AuditFailure(f"E2 NOINFO shows risk at {k}: {bad}")
    sig = {a: (round(r["exec"]["before_pass"], 12), round(r["exec"]["crsr_den"], 12), r["jinfo_coverage"])
           for a, r in unit.items()}
    if len(set(sig.values())) != 1:
        raise AuditFailure(f"E3 task population differs across methods at {k}: {sig}")


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry", action="store_true")
    g.add_argument("--formal", action="store_true")
    ap.add_argument("--worker", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--inject-fail", default=None)
    args = ap.parse_args()
    if args.formal:
        ok, why = frozen_ok()
        if not ok:
            raise SystemExit(f"[refuse] {why}")
        if args.inject_fail:
            raise SystemExit("[refuse] fault injection is dry-run only")
    lo, hi = GE.FORMAL if args.formal else GE.DEV
    seeds = list(range(lo, hi + 1))
    if args.limit:
        seeds = seeds[:args.limit]
    tag = args.tag or ("exec_formal" if args.formal else "exec_dry")
    out_dir = HERE / "results" / tag
    cdir = out_dir / "claims"
    cdir.mkdir(parents=True, exist_ok=True)
    stop, out, log = out_dir / "STOP", out_dir / f"units_w{args.worker}.jsonl", out_dir / f"worker{args.worker}.log"
    c0, w0 = time.process_time(), time.time()
    seed_cpu = {}
    for f in out_dir.glob("units_w*.jsonl"):
        for line in f.read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                seed_cpu[d["seed"]] = d["seed_cpu_s"]
    n_done = 0

    def say(msg):
        line = f"[{time.strftime('%F %T')}] w{args.worker} {msg}"
        print(line, flush=True)
        with open(log, "a") as lf:
            lf.write(line + "\n")

    say(f"start tag={tag} seeds={len(seeds)} pid={os.getpid()}")
    with open(out, "a") as fh:
        for seed in seeds:
            if stop.exists():
                say("STOP file present; exiting")
                sys.exit(3)
            if not RV.claim(cdir, "EXEC", seed, args.worker):
                continue
            cs = time.process_time()
            try:
                rows = run_seed(seed, args.formal, tag, args.inject_fail if args.dry else None)
            except AuditFailure as e:
                stop.write_text(json.dumps({"seed": seed, "reason": str(e), "time": time.strftime('%F %T')},
                                           ensure_ascii=False))
                say(f"AUDIT FAILURE -> STOP: {e}")
                sys.exit(3)
            except Exception as e:  # noqa: BLE001
                stop.write_text(json.dumps({"seed": seed, "reason": f"error: {e!r}", "time": time.strftime('%F %T')}))
                say(f"ERROR -> STOP: {e!r}")
                raise
            seed_cpu[seed] = time.process_time() - cs                        # total process CPU incl. evaluation
            for r in rows:
                r["seed_cpu_s"] = seed_cpu[seed]
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            (cdir / f"EXEC_{seed}.done").write_text(str(args.worker))
            n_done += 1
            done_seeds = len(seed_cpu)
            if args.formal and done_seeds >= 10:                               # E5 cost gate
                proj_h = sum(seed_cpu.values()) / done_seeds * N_FORMAL / 3600
                if proj_h > COST_CAP_CPU_H:
                    stop.write_text(json.dumps({"reason": f"cost: projected {proj_h:.1f} CPU h > {COST_CAP_CPU_H}",
                                                "time": time.strftime('%F %T')}))
                    say(f"COST GATE -> STOP: projected {proj_h:.1f} CPU h")
                    sys.exit(3)
            if n_done % 10 == 0:
                say(f"{n_done} seeds done; cpu={sum(seed_cpu.values()):.0f}s wall={time.time() - w0:.0f}s")
    say(f"finished: {n_done} seeds; cpu={time.process_time() - c0:.0f}s wall={time.time() - w0:.0f}s")


if __name__ == "__main__":
    main()
