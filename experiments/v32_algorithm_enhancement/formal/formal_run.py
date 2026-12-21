"""v32 formal run (PREREG_V32_FORMAL.md).  Verifies MANIFEST.json hashes at start-up and refuses to run on any
mismatch.  Tasks are independent processes (at most WORKERS at a time, nice 19, BLAS single-threaded), each with a
hard wall-clock timeout; every task writes one JSON file atomically to RAW/<tier>/<task>.json (resume = skip existing
files).  Q-J tasks of tier 1 run before Q-A tasks of tier 1; tier 2 then tier 3 (cost-gated, see prereg §9).
Progress: RAW/progress.json (done / total / failed / CPU / wall / ETA).
Usage: python formal_run.py run [--dry]       (--dry: dev seeds 832400-832401, output RAW_DRY, no manifest check)
       python formal_run.py status"""
from __future__ import annotations

import os
import sys

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import hashlib  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import signal  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

DRY = "--dry" in sys.argv
ROOT = Path(HERE).parents[2]                                   # worktree root (manifest paths are relative to it)
RAW = Path(HERE).parents[4] / ("raw_v32_formal_dry" if DRY else "raw_v32_formal")   # outside the repository
WORKERS = 4
TASK_TIMEOUT = 3 * 3600                                        # wall seconds per task (loaded machine)
CERT_TIMEOUT = 60
BUDGET_CPU_H = 20.0
MAIN_SEEDS = (832400, 832401) if DRY else (833000, 833299)
STRUCT_BASE = 832100 if DRY else 833500                       # structure layer: STRUCT_BASE + 10*j + i, i < 10
STRUCT_REPS = 1 if DRY else 10
FIXED_TAUS = ("1/2", "3/4")
TIGHT = {"TT-0.70x2.75": ("C", F(7, 10), F(11, 4)), "TT-0.65x2.5": ("C", F(13, 20), F(5, 2)),
         "TT-0.60x2.25": ("C", F(3, 5), F(9, 4))}


# ================================================================================================ manifest
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify_manifest():
    man = json.loads((Path(HERE) / "MANIFEST.json").read_text())
    bad = [f for f, h in man["files"].items() if sha(ROOT / f) != h]
    if bad:
        raise SystemExit(f"MANIFEST mismatch, refusing to run: {bad}")
    return man


# ================================================================================================ instances
def make_instance(layer, seed, tau):
    import gen
    import gen32
    if layer == "main":
        olo, ohi = gen.SEED_LO, gen.SEED_HI
        gen.SEED_LO, gen.SEED_HI = MAIN_SEEDS
        try:
            inst = gen.layer1(seed)
        finally:
            gen.SEED_LO, gen.SEED_HI = olo, ohi
    else:                                                      # structure layer: stratum rule of gen32, own seeds
        j = [s[0] for s in gen32.STRATA].index(layer)
        olo = gen32.SEEDS
        gen32.SEEDS = (STRUCT_BASE, STRUCT_BASE + 199)
        old_seed_of = gen32.seed_of
        gen32.seed_of = lambda jj, ii: STRUCT_BASE + 10 * (0 if gen32.STRATA[jj][0] == "REV" else jj) + ii
        try:
            inst = gen32.make(j, seed - STRUCT_BASE - 10 * (0 if layer == "REV" else j))
        finally:
            gen32.SEEDS, gen32.seed_of = olo, old_seed_of
    if tau == "mid":
        tau = (1 + F(inst.meta["V1_prior"])) / 2
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst


# ================================================================================================ runs
def metrics(inst, trees):
    import common as C
    import near_certainty as NC
    EV, A, RP = C.EV, C.A, C.RP
    Ut, cov = EV.task_judge(inst, trees)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    H = len(trees) - 1
    later = None
    if H >= 2:
        later = sum(float(sum(w for (y, h), w in trees[H].items() if h[t][1] != C.CG.XOUT)) for t in range(1, H)) / (H - 1)
    f = lambda v: None if v is None else float(v)                                         # noqa: E731
    return {"SU_task": f(ev.get("SU_task")), "refuse": f(ev.get("refuse")), "later_service": later,
            **{k: f(ev2.get(k)) for k in ("R_exact", "R_C0.75x3:viol", "R_C0.75x3:sat", "R_C0.75x3:newge",
                                          "R_C0.5x2:newge", "R_abs0.75", "R_abs0.9", "PVR")},
            **{k: f(nm.get(k)) for k in ("bgT_post", "bgT_prior", "bgS_post", "bgS_prior")},
            "tree": hashlib.sha256(repr(sorted((repr(k), str(v)) for k, v in trees[-1].items())).encode()).hexdigest()[:16]}


def run_tree(inst, kind=None, policy=None, cert=False):
    """CG-C (kind None) or a second-stage variant; per-decision CPU; optional per-decision dual certificates."""
    import common as C
    import r2_methods as M
    import dual_cert as D
    CG, A, FA = C.CG, C.A, C.FA
    cfg = M.cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    dec = []
    orig = M.stage2

    class _TO(Exception):
        pass

    def _alarm(s, f):
        raise _TO()

    def wrapped(ctx_, G, ti, cfg_, best, kind_, st_, mode="fast"):
        before = dict(st_)
        alt = orig(ctx_, G, ti, cfg_, best, kind_, st_, mode)
        delta = {a for a in st_ if st_.get(a, 0) != before.get(a, 0)}
        rec = {"mass": float(sum(G.values())), "replaced": alt is not None, "path": sorted(d for d in delta if d.startswith("s2_") and d != "s2_gain")}
        if alt is not None:
            rec["U_check"] = bool(alt[3] >= best[3])              # exact utility preservation (also asserted)
        if not cert:
            pass
        elif best[0] == "X" or best[3] == 0 or "s2_skip_not_option" in delta:
            rec["cat"] = "NA"
        elif "s2_skip_noblocks" in delta:
            rec["cat"] = "A"
            rec["proof"] = "trivial"
        else:
            c1 = time.process_time()
            lbproof = False
            signal.signal(signal.SIGALRM, _alarm)
            signal.alarm(CERT_TIMEOUT)
            try:
                L = M.option_lp(ctx_, G, ti, cfg_, best[1])
                L["_base"] = ctx_.I.agg(G)
                ax = M.x_of(L, best[4])
                Ustar = sum((L["c"][j] * ax[j] for j in range(L["n"])), F(0))
                blocks, guards, lb, info = M.build_problem(ctx_, L, kind_, ax)
                zmax = info.get("zmax")
                lp = D.stage2_lp(L, blocks, guards, Ustar, zmax)
                v = D.complete_point(L, blocks, zmax, M.x_of(L, alt[4]) if alt is not None else ax)
                lbproof = (lb is not None and "s2_skip_lb" in delta and D.primal_feasible(lp, v)[0] and lp.obj(v) <= lb)
                ok, det = D.certify(lp, v)
                rec["dual"] = ok
                rec["obj_improved"] = bool(alt is not None)
                if ok or lbproof:
                    rec["cat"] = "A"
                    rec["proof"] = "dual" if ok else "lower_bound"
                else:
                    rec["cat"] = "B" if alt is not None else "C"
            except _TO:
                rec["cat"] = "A" if lbproof else "D"
                rec["proof"] = "lower_bound (dual timeout)" if lbproof else None
                rec["timeout"] = True
            finally:
                signal.alarm(0)
            rec["cert_cpu_ms"] = 1000 * (time.process_time() - c1)
        dec.append(rec)
        return alt
    pol = policy or CG.MAIN
    if kind:
        M.stage2 = wrapped
    try:
        with CG.using(pol, CG.Stats()) as _:
            trees, recs = FA.build_rec(ctx, inst.seq, cfg, M.make_chooser(ctx, cfg, kind, st, "fast"), FA.FStats())
    finally:
        M.stage2 = orig
    cpu_ms = [r["cpu_ms"] for r in recs]
    return trees, {"stats": {k: float(v) for k, v in st.items()}, "decisions": dec, "decision_cpu_ms": cpu_ms}


def run_qj(inst, full=True):
    import common as C
    import sep_baselines as SB
    out = {"equiv": {k: (bool(v) if isinstance(v, bool) else v) for k, v in C.CG.equiv_preconditions(inst).items()}}
    c0 = time.process_time()
    trees, info = run_tree(inst)
    out["CG-C"] = {**metrics(inst, trees), "cpu_s": time.process_time() - c0, "decision_cpu_ms": info["decision_cpu_ms"]}
    c0 = time.process_time()
    log, st = SB.per_decision(inst)
    out["per_decision"] = log
    out["per_decision_cpu_s"] = time.process_time() - c0
    out["H"] = len(inst.seq)
    arms = ("SEP-Cert", "SEP-Select", "B4mix-same", "B4mix-cross") if full else ("SEP-Select", "B4mix-same")
    if full is None:
        arms = ()
    for m in arms:
        c0 = time.process_time()
        tr, _ = SB.run_method(inst, m)
        out[m] = {**metrics(inst, tr), "cpu_s": time.process_time() - c0}
    return out


def run_qa(inst, arms):
    import common as C
    out = {}
    for arm in arms:
        c0 = time.process_time()
        if arm == "CG-C":
            trees, info = run_tree(inst)
        elif arm == "A1-J":
            trees, info = run_tree(inst, "A1J", cert=True)
        elif arm == "A1-K":
            trees, info = run_tree(inst, "A1K")
        elif arm == "A1-P":
            trees, info = run_tree(inst, "A1P")
        elif arm in TIGHT:
            trees, info = run_tree(inst, None, C.CG.Policy(*TIGHT[arm]))
        elif arm == "GP-C":
            trees, info = run_tree(inst, None, C.CG.ARMS_GP["GP-C"])
        elif arm == "CG-C-Lite":
            import r2_methods as M
            trees, _ = M.run_lite(inst)
            info = {}
        out[arm] = {**metrics(inst, trees), "cpu_s": time.process_time() - c0, **{k: v for k, v in info.items()}}
    return out


QA_FULL = ["CG-C", "A1-J", "A1-K", "A1-P", *TIGHT, "GP-C", "CG-C-Lite"]


def task_list():
    tasks = []
    seeds = list(range(MAIN_SEEDS[0], MAIN_SEEDS[1] + 1))
    for s in seeds:                                            # tier 1: Q-J first
        for tau in FIXED_TAUS:
            tasks.append({"tier": 1, "kind": "QJ", "layer": "main", "seed": s, "tau": tau})
    for s in seeds:
        for tau in FIXED_TAUS:
            tasks.append({"tier": 1, "kind": "QA", "layer": "main", "seed": s, "tau": tau})
    for s in seeds:                                            # tier 2: extension tau_mid
        tasks.append({"tier": 2, "kind": "QJx", "layer": "main", "seed": s, "tau": "mid"})
        tasks.append({"tier": 2, "kind": "QAx", "layer": "main", "seed": s, "tau": "mid"})
    import gen32
    for i in range(STRUCT_REPS):                               # tier 3: structure layer, strata in fixed order
        for j, st in enumerate(gen32.STRATA):
            if DRY and j > 1:
                continue
            s = STRUCT_BASE + 10 * (0 if st[0] == "REV" else j) + i
            for tau in FIXED_TAUS:
                tasks.append({"tier": 3, "kind": "QJs", "layer": st[0], "seed": s, "tau": tau})
                tasks.append({"tier": 3, "kind": "QAs", "layer": st[0], "seed": s, "tau": tau})
    for t in tasks:
        t["id"] = f"{t['tier']}_{t['kind']}_{t['layer']}_{t['seed']}_{t['tau'].replace('/', '-')}"
    return tasks


def worker(task):
    os.nice(19)
    import common as C
    sys.path.insert(0, str(C.EXP / "v28_review" / "near_certainty"))
    path = RAW / f"tier{task['tier']}" / f"{task['id']}.json"
    t0, c0 = time.time(), time.process_time()
    rec = dict(task)
    try:
        inst = make_instance(task["layer"], task["seed"], task["tau"])
        rec.update({"class": inst.meta.get("class"), "n_worlds": len(inst.I.Y), "V1_prior": inst.meta.get("V1_prior"),
                    "tau_value": inst.meta["tau"], "n_secret_values": len(inst.I.S)})
        k = task["kind"]
        if k == "QJ":
            rec["result"] = run_qj(inst, True)
        elif k == "QJx":
            rec["result"] = run_qj(inst, None)
        elif k == "QJs":
            rec["result"] = run_qj(inst, False)
        elif k == "QA":
            rec["result"] = run_qa(inst, QA_FULL)
        elif k == "QAx":
            rec["result"] = run_qa(inst, ["CG-C", "A1-J", "A1-K", "A1-P"])
        elif k == "QAs":
            rec["result"] = run_qa(inst, ["CG-C", "A1-J"])
        rec["status"] = "ok"
    except Exception as e:                                                       # noqa: BLE001
        rec["status"] = "error"
        rec["error"] = repr(e)[:500]
        rec["traceback"] = traceback.format_exc()[-2000:]
    rec["cpu_s"] = time.process_time() - c0
    rec["wall_s"] = time.time() - t0
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, default=str))
    tmp.rename(path)


_SUMMARY = {}


def progress(tasks, started, cpu_children):
    done = failed = 0
    by = defaultdict(lambda: [0, 0, 0])
    cpu = wall = 0.0
    for t in tasks:
        p = RAW / f"tier{t['tier']}" / f"{t['id']}.json"
        key = f"tier{t['tier']}_{t['kind']}"
        by[key][1] += 1
        if t["id"] not in _SUMMARY and p.exists():
            r_ = json.loads(p.read_text())
            _SUMMARY[t["id"]] = {k: r_.get(k) for k in ("status", "cpu_s", "wall_s")}
        if t["id"] in _SUMMARY:
            r = _SUMMARY[t["id"]]
            done += 1
            by[key][0] += 1
            cpu += r.get("cpu_s") or 0
            wall += r.get("wall_s") or 0
            if r.get("status") != "ok":
                failed += 1
                by[key][2] += 1
    rem = len(tasks) - done
    eta = (wall / done) * rem / WORKERS if done else None
    pr = {"done": done, "total": len(tasks), "failed": failed, "cpu_h": cpu / 3600, "elapsed_wall_h": (time.time() - started) / 3600,
          "eta_wall_h_naive": None if eta is None else eta / 3600, "by_group": {k: {"done": v[0], "total": v[1], "failed": v[2]} for k, v in by.items()},
          "updated": time.strftime("%Y-%m-%d %H:%M:%S")}
    (RAW / "progress.json").write_text(json.dumps(pr, indent=1))
    return pr


def tier3_gate(tasks):
    """prereg §9: tier 3 runs only if CPU(tiers 1-2, measured) + projected CPU(tier 3) <= BUDGET, where
    projected CPU(tier 3) = (number of tier-3 tasks) x (mean CPU of tier-1 tasks) x 3.0 (registered size factor:
    the structure strata are on average about 2.7x the layer-1 cost in the round-2 development data)."""
    cpu12 = 0.0
    t1 = []
    for t in tasks:
        if t["tier"] in (1, 2):
            p = RAW / f"tier{t['tier']}" / f"{t['id']}.json"
            if p.exists():
                c = json.loads(p.read_text()).get("cpu_s") or 0
                cpu12 += c
                if t["tier"] == 1:
                    t1.append(c)
    n3 = sum(1 for t in tasks if t["tier"] == 3)
    proj = cpu12 + n3 * (sum(t1) / max(1, len(t1))) * 3.0
    ok = proj / 3600 <= BUDGET_CPU_H
    (RAW / "tier3_gate.json").write_text(json.dumps({"cpu_tiers12_h": cpu12 / 3600, "projected_total_h": proj / 3600,
                                                     "budget_h": BUDGET_CPU_H, "tier3_runs": ok}, indent=1))
    return ok


def main():
    if sys.argv[1] == "status":
        print((RAW / "progress.json").read_text())
        return
    man = None if DRY else verify_manifest()
    for t in (1, 2, 3):
        (RAW / f"tier{t}").mkdir(parents=True, exist_ok=True)
    tasks = task_list()
    started = time.time()
    ctx = mp.get_context("fork")
    running = {}
    queue = [t for t in tasks if not (RAW / f"tier{t['tier']}" / f"{t['id']}.json").exists()]
    gate_checked = False
    last_pr = 0.0
    while queue or running:
        for tid, (p, t, t0) in list(running.items()):
            if not p.is_alive():
                p.join()
                del running[tid]
            elif time.time() - t0 > TASK_TIMEOUT:
                p.kill()
                p.join()
                del running[tid]
                path = RAW / f"tier{t['tier']}" / f"{t['id']}.json"
                path.write_text(json.dumps({**t, "status": "timeout", "wall_s": TASK_TIMEOUT, "cpu_s": None}))
        while queue and len(running) < WORKERS:
            t = queue[0]
            if t["tier"] == 3 and not gate_checked:
                if running:                                     # wait until tiers 1-2 are fully finished
                    break
                gate_checked = True
                if not tier3_gate(tasks):
                    queue = [q for q in queue if q["tier"] != 3]
                    continue
            queue.pop(0)
            p = ctx.Process(target=worker, args=(t,))
            p.start()
            running[t["id"]] = (p, t, time.time())
        if time.time() - last_pr > 60:
            progress(tasks, started, None)
            last_pr = time.time()
        time.sleep(5)
    pr = progress(tasks, started, None)
    print(json.dumps(pr, indent=1))


if __name__ == "__main__":
    main()
