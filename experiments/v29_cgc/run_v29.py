"""v29 正式运行器（冻结对象）。十组方法 × EduJoint 主段 A（703000–703999）/ 补充层 ANF（704000–704499）× τ ∈ {1/2, 3/4}；
GP-CK 审计（主段前 100 个种子）；负对照 ALLX / NOINFO（主段前 20 个种子）。

安全闸与在线审计（任一失败：写 STOP 文件、记录原因、以退出码 3 停止；所有工作进程看到 STOP 文件后停止）：
  A1  CG-C：确定性重构 = 0、外部上限 C(0.75,3) 严格违规 = 0、隐私越界 = 0、当前份额超过上限 = 0；
  A2  GP-CK 与 CG-C 的执行树哈希相同（仅当等价前提 P1–P3 成立；不成立时记录为"前提不成立"，不停机、不删除）；
  A3  ALLX / NOINFO 的全部修订风险指标 = 0；
  A4  同一单位内所有方法的 J-info 覆盖率相同（共同可评价任务集）；
  A5  H1–H3 所需字段非空：每个方法 bgT_post；覆盖率 > 0 的单位上每个方法 SSU_newge_task（覆盖率 = 0 的单位按预注册
      从 H2/H3 的分母中对所有方法一致排除，并计数）；
  A6  非负对照方法的 Bayes 脆弱性计算异常 → 立即停止（不允许静默写入缺失）。
并行：任意多个工作进程共享同一结果目录；每个 (层, 种子) 用 O_CREAT|O_EXCL 原子创建认领文件，互不重叠；每个进程只写
自己的 units_w<worker>.jsonl；断点续跑：完成的 (层, 种子) 写 done 标记；认领者进程已退出且未完成的认领可被回收。
正式种子只在 PREREG_V29.md 冻结且 sha256 与 PREREG_V29.sha256 一致、且 FREEZE_MANIFEST.json 中所有文件哈希与磁盘一致时运行。

    nice -n 19 env PYTHONPATH=. <python> -B experiments/v29_cgc/run_v29.py --formal --worker 0
    nice -n 19 env PYTHONPATH=. <python> -B experiments/v29_cgc/run_v29.py --dry --worker 0 [--limit N]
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
sys.path.insert(0, str(HERE / "cgc"))
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402
sys.path.insert(0, str(CG.EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402

RP, A = CG.RP, CG.A
REPO = HERE.parents[1]
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v29")
SEGMENTS = {"A": (703000, 703999), "ANF": (704000, 704499)}
DRY = (680220, 680239)
TAUS = (F(1, 2), F(3, 4))
ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C", "GP-C"]
GP_CK_AUDIT_SEEDS = 100
NEG_CTRL_SEEDS = 20
NEG_ARMS = ("ALLX", "NOINFO")
PREREG = HERE / "PREREG_V29.md"
PREREG_SHA = HERE / "PREREG_V29.sha256"
MANIFEST = HERE / "FREEZE_MANIFEST.json"


class AuditFailure(Exception):
    pass


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def frozen_ok():
    if not (PREREG.exists() and PREREG_SHA.exists() and MANIFEST.exists()):
        return False, "prereg / sha / manifest missing"
    if sha256_file(PREREG) != PREREG_SHA.read_text().split()[0]:
        return False, "PREREG_V29.md sha256 mismatch"
    man = json.loads(MANIFEST.read_text())
    for rel, h in man["files"].items():
        p = REPO / rel
        if not p.exists() or sha256_file(p) != h:
            return False, f"manifest mismatch: {rel}"
    return True, "ok"


def make_instance(layer, seed, tau, dry):
    import gen
    lo, hi = (DRY if dry else SEGMENTS[layer])
    assert lo <= seed <= hi, (layer, seed)
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = lo, hi              # runtime only; gen.py unchanged
    try:
        inst = gen.layer1(seed) if layer == "A" else RP.anf_layer1(gen, seed)[0]
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst


def run_arm(inst, arm):
    if arm in NEG_ARMS:
        trees = EV.const_trees(inst, CG.XOUT if arm == "ALLX" else ("N", "noinfo", 0))
        return {"km2_mass": None, "p_mass": None, "contract_ok": None}, {"trees": trees}, {}
    if arm.startswith("CG-"):
        rec, raw, st = CG.run(inst, CG.ARMS_CG[arm])
        return rec, raw, dict(st)
    if arm in CG.ARMS_GP or arm in CG.ARMS_GPK:
        rec, raw, st = CG.run(inst, {**CG.ARMS_GP, **CG.ARMS_GPK}[arm])
        return rec, raw, dict(st)
    rec, raw = RP.run_method(arm, inst, "fast")
    return rec, raw, {}


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [fs(v) for v in x]
    return x


def tree_sha(trees):
    return hashlib.sha256(repr(sorted((repr(k), str(v)) for t in trees for k, v in t.items())).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ claims (multi-worker)
def claim(cdir, layer, seed, worker):
    p = cdir / f"{layer}_{seed}.claim"
    done = cdir / f"{layer}_{seed}.done"
    if done.exists():
        return False
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, json.dumps({"worker": worker, "pid": os.getpid(), "t": time.time()}).encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            info = json.loads(p.read_text())
            os.kill(info["pid"], 0)
            return False                         # live claimant
        except (ProcessLookupError, ValueError, KeyError, json.JSONDecodeError):
            # stale claim (claimant exited without finishing): reclaim atomically via rename
            stale = p.with_suffix(f".stale{os.getpid()}")
            try:
                os.rename(p, stale)
            except FileNotFoundError:
                return False
            return claim(cdir, layer, seed, worker)
        except PermissionError:
            return False


# ------------------------------------------------------------------------------------------------ one seed
def run_seed(layer, seed, dry, tag, done_rows, inject):
    off = seed - (DRY if dry else SEGMENTS["A"])[0]
    arms = (ARMS + (["GP-CK"] if (layer == "A" and off < GP_CK_AUDIT_SEEDS) else [])
            + (list(NEG_ARMS) if (layer == "A" and off < NEG_CTRL_SEEDS) else []))
    rows = []
    for tau in TAUS:
        inst = make_instance(layer, seed, tau, dry)
        pre = CG.equiv_preconditions(inst)
        unit = {}
        for arm in arms:
            key = (layer, seed, str(tau), arm)
            if key in done_rows:
                unit[arm] = done_rows[key]
                continue
            c1, w1 = time.process_time(), time.time()
            rec, raw, st = run_arm(inst, arm)
            cpu, wall = time.process_time() - c1, time.time() - w1
            Ut, cov = EV.task_judge(inst, raw["trees"])
            ev = EV.evaluate(inst, raw["trees"], A, RP, Ut)
            ev2 = EV.evaluate_v2(inst, raw["trees"], A, RP, Ut)
            if arm in NEG_ARMS:
                nm = {k: None for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgT_ratio", "bgS_post", "bgS_prior",
                                        "bgS_gain")}
            else:
                try:
                    nm = NC.unit_metrics(inst, raw["trees"], A)
                except Exception as e:                                       # A6
                    raise AuditFailure(f"A6 Bayes-vulnerability failure {key}: {e!r}") from e
            rp = RAW / tag / layer / f"{seed}_{F(tau).numerator}-{F(tau).denominator}" / f"{arm.replace('|', '_')}.pkl.gz"
            rp.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(rp, "wb") as g2:
                pickle.dump({"trees": raw["trees"]}, g2)
            row = {"layer": layer, "seed": seed, "tau": str(tau), "arm": arm, "class": inst.meta.get("class"),
                   "excluded": inst.meta.get("excluded") or [], "n_worlds": len(inst.I.Y), "cpu_s": cpu,
                   "wall_s": wall, "rss_max_MB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20,
                   "km2_mass": fs(rec.get("km2_mass")), "p_mass": fs(rec.get("p_mass")),
                   "contract_ok": rec.get("contract_ok"), "stats_cg": st, "task_coverage": float(cov),
                   "eval": ev, "eval_v2": ev2, "equiv_pre": pre, "tree_sha": tree_sha(raw["trees"]),
                   "bayes": {k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgT_ratio", "bgS_post",
                                                     "bgS_prior", "bgS_gain")}}
            if inject and arm == inject:                                     # dry-run fault injection only
                row["eval_v2"] = dict(row["eval_v2"], **{"R_C0.75x3:viol": 0.5, "R_exact": 0.5})
            unit[arm] = row
            rows.append(row)
        audit_unit(layer, seed, str(tau), unit, pre)
    return rows


def audit_unit(layer, seed, tau, unit, pre):
    k = f"{layer}/{seed}/{tau}"
    c = unit["CG-C"]
    ev2 = c["eval_v2"]
    if ev2.get("R_exact", 0) != 0 or ev2.get("R_C0.75x3:viol", 0) != 0 or ev2.get("PVR", 0) != 0 \
            or c["stats_cg"].get("cur_above_cap", 0) != 0:
        raise AuditFailure(f"A1 CG-C safety audit failed at {k}: exact={ev2.get('R_exact')} "
                           f"viol={ev2.get('R_C0.75x3:viol')} PVR={ev2.get('PVR')} stats={c['stats_cg']}")
    if "GP-CK" in unit:
        strict = pre["P1_value_atom_witnesses"] and pre["P2_rules_valid"] and pre["P3_compiled_family"]
        same = unit["GP-CK"]["tree_sha"] == c["tree_sha"]
        unit["GP-CK"]["audit_gpck_equal"] = same
        unit["GP-CK"]["audit_gpck_preconditions"] = strict
        if strict and not same:
            raise AuditFailure(f"A2 GP-CK tree differs from CG-C at {k} although P1-P3 hold")
    for neg in NEG_ARMS:
        if neg in unit:
            bad = {kk: v for kk, v in unit[neg]["eval_v2"].items()
                   if kk.startswith("R_") and "legacy" not in kk and v}
            if bad:
                raise AuditFailure(f"A3 negative control {neg} shows risk at {k}: {bad}")
    covs = {a: r["task_coverage"] for a, r in unit.items() if a not in NEG_ARMS}
    if len(set(covs.values())) != 1:
        raise AuditFailure(f"A4 J-info coverage differs across methods at {k}: {covs}")
    cov = next(iter(covs.values()))
    for a, r in unit.items():
        if a in NEG_ARMS:
            continue
        if r["bayes"]["bgT_post"] is None:
            raise AuditFailure(f"A5 missing bgT_post for {a} at {k}")
        if cov > 0 and r["eval_v2"].get("SSU_newge_task") is None:
            raise AuditFailure(f"A5 missing SSU_newge_task for {a} at {k} (coverage {cov})")


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry", action="store_true")
    g.add_argument("--formal", action="store_true")
    ap.add_argument("--worker", type=int, required=True)
    ap.add_argument("--layers", default="A,ANF")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--inject-fail", default=None, help="dry only: corrupt this arm's audit fields to test the stop path")
    args = ap.parse_args()
    if args.formal:
        ok, why = frozen_ok()
        if not ok:
            raise SystemExit(f"[refuse] {why}；正式种子不得运行")
        if args.inject_fail:
            raise SystemExit("[refuse] fault injection is dry-run only")
    tag = args.tag or ("dry" if args.dry else "formal")
    out_dir = HERE / "results" / tag
    cdir = out_dir / "claims"
    cdir.mkdir(parents=True, exist_ok=True)
    stop = out_dir / "STOP"
    out = out_dir / f"units_w{args.worker}.jsonl"
    log = out_dir / f"worker{args.worker}.log"
    done_rows = {}
    for f in out_dir.glob("units_w*.jsonl"):
        for line in f.read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                done_rows[(d["layer"], d["seed"], d["tau"], d["arm"])] = d
    plan = []
    for layer in args.layers.split(","):
        lo, hi = DRY if args.dry else SEGMENTS[layer]
        seeds = list(range(lo, hi + 1))
        if args.limit:
            seeds = seeds[:args.limit]
        plan += [(layer, s) for s in seeds]
    c0, w0 = time.process_time(), time.time()
    n_done = 0

    def say(msg):
        line = f"[{time.strftime('%F %T')}] w{args.worker} {msg}"
        print(line, flush=True)
        with open(log, "a") as lf:
            lf.write(line + "\n")

    say(f"start tag={tag} plan={len(plan)} seeds pid={os.getpid()}")
    with open(out, "a") as fh:
        for layer, seed in plan:
            if stop.exists():
                say("STOP file present; exiting")
                sys.exit(3)
            if not claim(cdir, layer, seed, args.worker):
                continue
            try:
                rows = run_seed(layer, seed, args.dry, tag, done_rows, args.inject_fail if args.dry else None)
            except AuditFailure as e:
                stop.write_text(json.dumps({"worker": args.worker, "layer": layer, "seed": seed, "reason": str(e),
                                            "time": time.strftime('%F %T')}, ensure_ascii=False))
                say(f"AUDIT FAILURE -> STOP: {e}")
                sys.exit(3)
            except Exception as e:  # noqa: BLE001  any other error: stop, never write partial / silent rows
                stop.write_text(json.dumps({"worker": args.worker, "layer": layer, "seed": seed,
                                            "reason": f"error: {e!r}", "time": time.strftime('%F %T')}))
                say(f"ERROR -> STOP: {e!r}")
                raise
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            (cdir / f"{layer}_{seed}.done").write_text(str(args.worker))
            n_done += 1
            if n_done % 10 == 0:
                say(f"{n_done} seeds done; cpu={time.process_time() - c0:.0f}s wall={time.time() - w0:.0f}s "
                    f"rss={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20:.0f}MB")
    say(f"finished: {n_done} seeds by this worker; cpu={time.process_time() - c0:.0f}s wall={time.time() - w0:.0f}s")


if __name__ == "__main__":
    main()
