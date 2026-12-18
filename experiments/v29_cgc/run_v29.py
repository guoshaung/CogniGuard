"""v29 正式运行器（待冻结）。九组臂 × EduJoint 主段 A（703000–703999）/ 补充层 ANF（704000–704499）× τ ∈ {1/2, 3/4}。

安全闸：
  * 正式种子只在 `--formal` 且 PREREG_V29.sha256 存在、且与 PREREG_V29.md 的当前 sha256 一致时才允许运行；
  * 开发 dry run 只能用 680220–680239（--dry）。
  * 断点续跑：已写入 units.jsonl 的 (layer, seed, tau, arm) 跳过。
输出：仓库内 results/<tag>/units.jsonl（逐单位 × 臂的汇总与统一评价，不含原始轨迹）；
      仓库外 /Users/MBP/Exp/CogniGuard/.project/raw_v29/<tag>/... 的执行树（pickle.gz）。
单进程，建议 nice -n 19。

    nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v29_cgc/run_v29.py --dry [--limit N]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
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
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v29")
SEGMENTS = {"A": (703000, 703999), "ANF": (704000, 704499)}
DRY = (680220, 680239)
TAUS = (F(1, 2), F(3, 4))
ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C", "GP-C"]
GP_CK_AUDIT_SEEDS = 100          # GP-CK runs on the first 100 main-segment seeds (tree-equality audit vs CG-C)
NEG_CTRL_SEEDS = 20              # ALLX / NOINFO negative controls on the first 20 main-segment seeds (metric audit)
PREREG = HERE / "PREREG_V29.md"
PREREG_SHA = HERE / "PREREG_V29.sha256"


def prereg_ok():
    if not (PREREG.exists() and PREREG_SHA.exists()):
        return False
    want = PREREG_SHA.read_text().split()[0]
    return hashlib.sha256(PREREG.read_bytes()).hexdigest() == want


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
    if arm in ("ALLX", "NOINFO"):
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


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry", action="store_true")
    g.add_argument("--formal", action="store_true")
    ap.add_argument("--layers", default="A,ANF")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()
    if args.formal and not prereg_ok():
        raise SystemExit("[refuse] PREREG_V29.md 未冻结或 sha256 不一致；正式种子不得运行")
    tag = args.tag or ("dry" if args.dry else "formal")
    out_dir = HERE / "results" / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "units.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            d = json.loads(line)
            done.add((d["layer"], d["seed"], d["tau"], d["arm"]))
    plan = []
    for layer in args.layers.split(","):
        lo, hi = DRY if args.dry else SEGMENTS[layer]
        seeds = list(range(lo, hi + 1))
        if args.limit:
            seeds = seeds[:args.limit]
        plan += [(layer, s, t) for s in seeds for t in TAUS]
    c0 = time.process_time()
    with open(out, "a") as fh:
        for i, (layer, seed, tau) in enumerate(plan):
            inst = None
            off = seed - (DRY if args.dry else SEGMENTS["A"])[0]
            arms = (ARMS + (["GP-CK"] if (layer == "A" and off < GP_CK_AUDIT_SEEDS) else [])
                    + (["ALLX", "NOINFO"] if (layer == "A" and off < NEG_CTRL_SEEDS) else []))
            for arm in arms:
                if (layer, seed, str(tau), arm) in done:
                    continue
                if inst is None:
                    inst = make_instance(layer, seed, tau, args.dry)
                    pre = CG.equiv_preconditions(inst)
                c1 = time.process_time()
                rec, raw, st = run_arm(inst, arm)
                cpu = time.process_time() - c1
                Ut, cov = EV.task_judge(inst, raw["trees"])
                ev = EV.evaluate(inst, raw["trees"], A, RP, Ut)
                ev2 = EV.evaluate_v2(inst, raw["trees"], A, RP, Ut)
                try:
                    nm = NC.unit_metrics(inst, raw["trees"], A)
                except Exception:  # noqa: BLE001  (negative-control trees)
                    nm = {k: None for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgT_ratio", "bgS_post", "bgS_prior",
                                            "bgS_gain")}
                rp = RAW / tag / layer / f"{seed}_{F(tau).numerator}-{F(tau).denominator}" / f"{arm.replace('|', '_')}.pkl.gz"
                rp.parent.mkdir(parents=True, exist_ok=True)
                with gzip.open(rp, "wb") as g2:
                    pickle.dump({"trees": raw["trees"]}, g2)
                row = {"layer": layer, "seed": seed, "tau": str(tau), "arm": arm, "class": inst.meta.get("class"),
                       "excluded": inst.meta.get("excluded") or [], "n_worlds": len(inst.I.Y), "cpu_s": cpu,
                       "km2_mass": fs(rec["km2_mass"]), "p_mass": fs(rec["p_mass"]), "contract_ok": rec["contract_ok"],
                       "stats_cg": st, "task_coverage": float(cov), "eval": ev, "eval_v2": ev2, "equiv_pre": pre,
                       "tree_sha": hashlib.sha256(repr(sorted((repr(k), str(v)) for t in raw["trees"]
                                                               for k, v in t.items())).encode()).hexdigest(),
                       "bayes": {k: nm[k] for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgT_ratio", "bgS_post",
                                                     "bgS_prior", "bgS_gain")}}
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
            if (i + 1) % 20 == 0 or i + 1 == len(plan):
                print(f"{i + 1}/{len(plan)} units cpu={time.process_time() - c0:.0f}s", flush=True)
    print("done", tag, f"cpu={time.process_time() - c0:.0f}s")


if __name__ == "__main__":
    main()
