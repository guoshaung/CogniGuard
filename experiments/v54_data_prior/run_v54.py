"""V54 runner (CPU only; no model call).
Usage:  run_v54.py <dev|formal> <main|curve> <worker> <n_workers> [--limit N] [--no-inset]

Instances: the V53 real-program batch as frozen by V53 (commit 06ba1f4d; a draw is kept only if its support classes
have >= 5 submissions in the test part), generator gen_v53_shared.py.  Dev: the V53 dev plan.  Formal: plan_v54.py --
questions 3 and 4 as in the V53 formal plan (shared with comparison A2 of V53), questions 1 and 2 redrawn from a new
stream because V53 had run its methods on 112 shared formal instances of these questions (author decision
2026-12-29).  Plan files in plan/ (sha256 in DATA below).  One unit = (question, draw index, tau tag in 1/2, 3/4, rel).
Controller prior = train-part estimate.  Every arm is evaluated in three views of the target class distribution:
  model   the planning prior itself
  dev     dev-part frequency on the support (new split; used ONLY to choose K, delta, rho on the dev instances)
  test    test-part frequency on the support (reported results)
A view is absent when the part has no submission in the support.

Part `main` (arms per unit)
  NONE, ALLX, CG-C[v29]      references (frozen v29 code)
  BT                         belief threshold of V52 (asset 3/4, attribute tau_P), re-implemented from the paper
  DEF                        default mode on the V41 engine: empirical train frequency only
  ROB-OLD                    existing robust mode: K = 5, r = 1/10 (run_v49.candidates, frozen parameters); the
                             reference prior counts as one of the 5, so at most 4 extra candidates
  ROB-DIR[K]                 candidates = empirical frequency + the first K Dirichlet posterior draws; K in K_GRID,
                             plus K = 4 as a diagnostic (same number of extra candidates as ROB-OLD)
  TIGHT[d]                   no candidate set; planning with asset cap max(p0, C(p0) - d) and privacy threshold
                             tau - d.  The engine's privacy bound is max(threshold, current belief level), so the
                             privacy half has no effect wherever the current level is already >= tau - d (always
                             at tau_P = 1/2 with a secret of two values).  d in DELTAS; diagnostics d in DELTAS_DIAG
  RAND[rho]                  default mode re-planned with a known state-independent refusal probability rho per step
                             (V43 Config.fail_rate; planning, certification and the tree use the executed channel).
                             dev: rho in RHOS; formal: the selected rho and its two grid neighbours; diagnostic 1/1000
Part `curve` (training-size curve; N train submissions of the question, N in N_GRID and "all")
  DEFPM@N                    default mode whose prior is the posterior mean of the N-subsample
  ROB-DIR-PM[K]@N            candidates = that posterior mean + the first K draws of Dir(counts_N + 1/2)
  extra view `pool` (N != all): target class distribution = full train-part frequency
Planning: experiments/v43_robust_prior/robust.py and the V41 engine, imported unchanged.  All engine arms are run
with Config.exact_fallback = False (reason: with near-degenerate candidate priors the pure-Python exact simplex
fallback does not finish; first dev run, 2 units stopped after 2 CPU hours each).  An option LP whose float solution
(HiGHS dual simplex, the frozen setting) cannot be reconstructed and exactly certified for every candidate is solved
once more with the HiGHS interior-point method (n_lp_retry counts these LPs); if that also fails the option is dropped
from the menu and the engine takes the best exactly certified alternative (n_lp_none; refusal is always available).
Where n_lp_retry = 0 the tree equals the one of the frozen setting.  Certification itself is unchanged and exact.
Candidate-set audit: every robust tree (main and curve) is re-audited exactly under each of its candidate priors.
Time limit: a unit still running after UNIT_CPU_LIMIT CPU seconds is stopped and recorded as an error row.
Environment: V49_BANK (bank file), V54_RAW (rows; must be outside the repository).
Formal runs need PREREG_V54.md, PREREG_V54.sha256 and FREEZE_MANIFEST_V54.json (written by freeze_v54.py) to match,
and every repository module the run imports must be listed in the manifest.
Run identity (stored in every row): sha256 of the three code files, python / numpy / scipy versions, audit switch,
number of workers, sha256 of the selection file.  A worker refuses to start if any complete row in the output
directory of its stage and part carries another identity (so a part cannot be resumed with other settings).
Runs with --limit or --no-inset are trial runs: they write to <V54_RAW>/trial/... and are never analysed.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
           "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"
import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import signal  # noqa: E402
import statistics  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from dataclasses import dataclass, replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parent
sys.path[:0] = [str(HERE), str(EXP / "v52_external_joint"), str(EXP / "v29_cgc"), str(EXP / "v49_real_programs"),
                str(ROOT)]
import prior_v54 as PR  # noqa: E402

DATA = {"plan/real_plan_dev.json": "d29a9c9a9c2d97f46c15b341d245346538a0e870831f095ffa50e04376d21a00",
        "plan/real_plan_formal.json": "aafe9c807ef3159591b9b4987abe1c995a76544dccd01cb90466e918502ffae2",
        "plan/v53_real_plan_formal.json": "725f21b03381c19b46ede6ee1f70c27251b43dab339070bd89b17a41f76920b9",
        "bank_v49.json": "1679b3d3a142240efe5432fb8762a63f7f0a5e25d15549dbeeadcb08518e5069"}
CODE = ("run_v54.py", "prior_v54.py", "gen_v53_shared.py", "plan_v54.py")
TAGS = ("1/2", "3/4", "rel")
DELTAS = (F(1, 50), F(1, 20), F(1, 10))                  # task grid
DELTAS_DIAG = (F(1, 1000), F(3, 40))                     # 0+ diagnostic; step between 1/20 and 1/10
RHOS = tuple(F(k, 40) for k in range(1, 21))             # 0.025 ... 0.5
RHO_DIAG = F(1, 1000)
K_DIAG = (4,)
OLD_K, OLD_R = 5, F(1, 10)                               # ROBUST_FROZEN_V49B.json
RETRY_METHOD = "highs-ipm"                               # second float solve of an LP the first one could not certify
UNIT_CPU_LIMIT = 3600                                    # CPU seconds per unit (dev maximum about 200)
ST_KEYS = ("n_lp", "n_lp_retry", "n_lp_none", "n_recon_fail", "lp_max_rows", "n_exact_fallback", "n_cert_fail",
           "rob_rows", "n_cands_extra")
_mods = {}


def need(cond, msg):
    """integrity guard that also holds under python -O."""
    if not cond:
        raise SystemExit(f"run_v54: {msg}")


class UnitTimeout(BaseException):
    """raised by the CPU timer; a BaseException so that `except Exception` blocks inside the engine cannot swallow
    it.  The worker loop records it as an error row."""


def _on_cpu_limit(signum, frame):
    raise UnitTimeout(f"unit exceeded {UNIT_CPU_LIMIT} CPU seconds")


def loaded_repo_files():
    """repository files (relative paths) of every module imported so far."""
    root = ROOT.resolve()
    out = set()
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f:
            p = Path(f).resolve()
            if root in p.parents:
                out.add(p.relative_to(root).as_posix())
    return out


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def code_id():
    return {f: _sha(HERE / f) for f in CODE}


def frozen_ok():
    """PREREG_V54.md matches its sha256 file and every file of the freeze manifest is unchanged."""
    pre, ps, man = HERE / "PREREG_V54.md", HERE / "PREREG_V54.sha256", HERE / "FREEZE_MANIFEST_V54.json"
    if not (pre.exists() and ps.exists() and man.exists()) or _sha(pre) != ps.read_text().split()[0]:
        return False
    files = json.loads(man.read_text())["files"]
    must = {f"experiments/v54_data_prior/{f}" for f in CODE + ("analyze_v54.py", "results/SELECTION_V54.json",
                                                             "plan/real_plan_dev.json", "plan/real_plan_formal.json",
                                                             "plan/v53_real_plan_formal.json")}
    return must <= set(files) and all((ROOT / f).exists() and _sha(ROOT / f) == h for f, h in files.items())


def mods():
    """imports the frozen code once (gen_v49 must be loaded by run_v49 before the shared generator)."""
    if not _mods:
        need(os.environ.get("V49_BANK"), "environment variable V49_BANK is required")
        os.environ["V53_PLAN_DIR"] = str(HERE / "plan")
        got = {"bank_v49.json": _sha(os.environ["V49_BANK"]),
               "plan/real_plan_dev.json": _sha(HERE / "plan" / "real_plan_dev.json"),
               "plan/real_plan_formal.json": _sha(HERE / "plan" / "real_plan_formal.json"),
               "plan/v53_real_plan_formal.json": _sha(HERE / "plan" / "v53_real_plan_formal.json")}
        need(got == DATA, f"bank or plan files differ from the registered sha256: {got}")
        import run_v29 as R
        import run_v49 as R1
        import ext_methods as M
        from experiments.v41_core_engine.engine.adapters import snapshot_from_old
        from experiments.v41_core_engine.engine.engine import Policy
        before = list(sys.path)
        import gen_v53_shared as G3
        import plan_v54 as P
        sys.path[:] = before                              # drop the path entries the generator inserts
        need(G3.GV is R1.GV, "generator must share the already imported gen_v49")
        need(G3.PLAN_DIR == HERE / "plan", "generator reads a different plan directory")
        need(P.G3 is G3, "V54 plan module must use the same generator module")
        RB = R1.RB

        @dataclass(frozen=True)
        class Tight(Policy):
            """CG policy whose asset cap is lowered by delta, never below the prior share p0."""
            delta: F = F(0)

            def cap(self, p0):
                return max(p0, Policy.cap(self, p0) - self.delta)

        class _Count:
            """an option LP whose first float solution could not be reconstructed and exactly certified is solved
            once more with RETRY_METHOD (n_lp_retry); if it still ends without a certified solution it is dropped
            from the menu (n_lp_none).  st.n_lp counts every option LP once; the failure counters of the engine
            (n_recon_fail, n_cert_fail) count both attempts."""
            n_lp_none = 0
            n_lp_retry = 0

            def solve_problem(self, *a, **k):
                out = super().solve_problem(*a, **k)
                if out is None:
                    self.n_lp_retry += 1
                    cfg0 = self.cfg
                    self.cfg = replace(cfg0, method=RETRY_METHOD)
                    self.st.n_lp -= 1
                    try:
                        out = super().solve_problem(*a, **k)
                    finally:
                        self.cfg = cfg0
                if out is None:
                    self.n_lp_none += 1
                return out

        class ExecNF(_Count, RB.ExecEngine):
            pass

        class RobustNF(_Count, RB.RobustEngine):
            pass

        def plan(inst, ref_prior, cand_priors, policy, rho=F(0)):
            """robust.plan with Config.exact_fallback = False, the interior-point retry and the LP counters (same
            return contract)."""
            base = replace(inst, prior=tuple(F(x) for x in ref_prior))
            cfg = replace(RB.cfg(rho), exact_fallback=False)
            need(cfg.method != RETRY_METHOD, "the retry method must differ from the first float method")
            eng = RobustNF(base, cand_priors, policy, cfg) if cand_priors else ExecNF(base, policy, cfg)
            trees, recs = eng.build()
            need(eng.st.n_exact_fallback == 0, "exact fallback ran although it is switched off")
            need(eng.cfg is cfg, "solver configuration was not restored after a retry")
            st = {"n_lp": eng.st.n_lp, "n_lp_retry": eng.n_lp_retry, "n_lp_none": eng.n_lp_none,
                  "n_recon_fail": eng.st.n_recon_fail,
                  "lp_max_rows": eng.st.lp_max_rows, "n_exact_fallback": eng.st.n_exact_fallback,
                  "n_cert_fail": dict(eng.st.n_cert_fail), "rob_rows": getattr(eng, "rob_rows", 0),
                  "n_cands_extra": len(getattr(eng, "cands", []))}
            return trees, recs, st

        _mods.update(R=R, R1=R1, M=M, G3=G3, P=P, RB=RB, snap=snapshot_from_old, Tight=Tight, plan=plan)
    return _mods


def fm(d):
    return {k: (float(v) if v is not None else None) for k, v in d.items()}


def cands_sha(support, cands):
    return hashlib.sha256(repr([[str(c[v]) for v in support] for c in cands]).encode()).hexdigest()


class Unit:
    def __init__(self, q, i, tag, stage):
        m = mods()
        R1, G3 = m["R1"], m["G3"]
        inst0, _, _, _ = m["P"].instance_v54(q, i, stage)
        v0 = max(sum(inst0.I.prior[z] for z in inst0.I.Y if inst0.I.sec[z] == s) for s in inst0.I.S)
        self.v0 = v0
        self.tau = {"1/2": F(1, 2), "3/4": F(3, 4), "rel": (1 + F(v0)) / 2}[tag]
        self.inst, self.a, self.dr, self.worlds = m["P"].instance_v54(q, i, stage, tau=self.tau)
        self.q, self.i, self.tag, self.stage = q, i, tag, stage
        self.support = list(self.dr["support"])
        self.p = dict(self.inst.I.prior)
        self.cls, self.cnt = {}, {}
        for part in ("train", "dev", "test"):
            self.cls[part], self.cnt[part] = G3.class_dist_v53(self.a, self.dr, part)
        self.ref_cls, self.ref_cnt = self.cls["train"], self.cnt["train"]
        self.snap = m["snap"](self.inst, name=f"v54/{stage}/{q}/{i}/{self.tau}")
        self.n = len(self.snap.prior)
        self.refv = R1.vec(self.n, self.worlds, self.ref_cls)
        need(tuple(self.refv) == tuple(self.snap.prior), "snapshot prior differs from the train estimate")
        need(all(self.p[y] == self.refv[y] for y in range(self.n)), "instance prior differs from the train estimate")
        self.views = {}
        for name in ("dev", "test"):
            if self.cls[name]:
                self.views[name] = self._view(self.cls[name])

    def _view(self, cls):
        R1 = mods()["R1"]
        qt = R1.world_prior(self.worlds, cls)
        return {"qt": qt, "inst": R1.shifted(self.inst, qt), "qv": tuple(qt[y] for y in range(self.n))}

    def vec(self, cls):
        return mods()["R1"].vec(self.n, self.worlds, cls)

    def evaluate(self, trees, pcls=None, extra_views=None):
        """metrics of `trees` (weights under the planning prior) in the model view and in every target view.
        pcls = planning class distribution if it is not the train estimate (curve part)."""
        m = mods()
        R1, RB = m["R1"], m["RB"]
        if pcls is None:
            pp, pv, inst_m = self.p, self.refv, self.inst
        else:
            pp = R1.world_prior(self.worlds, pcls)
            pv = tuple(pp[y] for y in range(self.n))
            inst_m = R1.shifted(self.inst, pp)
        d = {"model": fm(R1.metrics(inst_m, trees)),
             "audit_model": RB.audit(replace(self.snap, prior=pv), trees, RB.CG)}
        for name, v in {**self.views, **(extra_views or {})}.items():
            d[name] = fm(R1.metrics(v["inst"], R1.reweight(trees, pp, v["qt"])))
            d["audit_" + name] = RB.audit(replace(self.snap, prior=v["qv"]), RB.reweight(trees, pv, v["qv"]), RB.CG)
        return d

    def inset(self, trees, pv, cands):
        """exact audit of a robust tree under every candidate prior it was certified for."""
        RB = mods()["RB"]
        cap = priv = 0.0
        bad = 0
        for c in cands:
            r = RB.audit(replace(self.snap, prior=c), RB.reweight(trees, pv, c), RB.CG)
            cap, priv = max(cap, r["cap_max_excess"]), max(priv, r["priv_max_excess"])
            bad += int(r["joint_mass_gt_0.0"] > 0)
        return {"n": len(cands), "cap_max_excess": cap, "priv_max_excess": priv, "n_with_excess": bad}

    def cand_stats(self, ref, cands):
        tvr = [float(PR.tv(ref, c)) for c in cands]
        out = {"n": len(cands), "sha256": cands_sha(self.support, cands), "tv_ref_median": statistics.median(tvr),
               "tv_ref_max": max(tvr), "min_component": float(min(min(c.values()) for c in cands))}
        for name in ("dev", "test"):
            if self.cls[name]:
                out[f"tv_{name}_min"] = min(float(PR.tv(self.cls[name], c)) for c in cands + [ref])
        return out


def timed(fn):
    c0 = time.process_time()
    out = fn()
    return out, time.process_time() - c0


def run_main(u, sel, inset=True):
    m = mods()
    R, R1, M, RB, Tight, plan = m["R"], m["R1"], m["M"], m["RB"], m["Tight"], m["plan"]
    arms = {}

    def rec(name, trees, cpu, st=None, extra=None):
        d, ecpu = timed(lambda: u.evaluate(trees))
        d.update({"cpu_s": cpu, "eval_cpu_s": ecpu})
        if st is not None:
            d["st"] = {k: st[k] for k in ST_KEYS}
        if extra:
            d.update(extra)
        arms[name] = d

    for name, arm in (("NONE", "NONE"), ("ALLX", "ALLX"), ("CG-C[v29]", "CG-C")):
        trees, cpu = timed(lambda: R.run_arm(u.inst, arm)[1]["trees"])
        rec(name, trees, cpu)
    trees, cpu = timed(lambda: M.build(u.inst, M.bt_chooser(u.inst, F(3, 4), u.inst.I.tau)))
    rec("BT", trees, cpu)
    (trees, _, st), cpu = timed(lambda: plan(u.snap, u.refv, None, RB.CG))
    rec("DEF", trees, cpu, st)

    def robust(name, cls_list):
        cp = [u.refv] + [u.vec(c) for c in cls_list]
        (trees, _, st), cpu = timed(lambda: plan(u.snap, u.refv, cp, RB.CG))
        extra = {"cands": u.cand_stats(u.ref_cls, cls_list)}
        if inset:
            extra["inset"], extra["inset_cpu_s"] = timed(lambda: u.inset(trees, u.refv, cp))
        rec(name, trees, cpu, st, extra)

    _, cl = R1.candidates(u.a, u.dr, u.worlds, OLD_K, OLD_R, u.q, u.i)
    robust("ROB-OLD", cl)
    dc = PR.dirichlet_candidates(u.ref_cnt, u.support, f"v54/dir/{u.stage}/{u.q}/{u.i}/all")
    for K in K_DIAG + PR.K_GRID:
        robust(f"ROB-DIR[K={K}]", dc[:K])
    for d in DELTAS_DIAG[:1] + DELTAS[:2] + DELTAS_DIAG[1:] + DELTAS[2:]:
        pol = Tight("C", F(3, 4), F(3), True, None, True, d)
        (trees, _, st), cpu = timed(lambda: plan(replace(u.snap, tau=u.snap.tau - d), u.refv, None, pol))
        rec(f"TIGHT[d={d}]", trees, cpu, st)
    for rho in (RHO_DIAG,) + rho_grid(sel):
        (trees, _, st), cpu = timed(lambda: plan(u.snap, u.refv, None, RB.CG, rho))
        rec(f"RAND[rho={rho}]", trees, cpu, st)
    return arms


def rho_grid(sel):
    """dev: the whole grid; formal: the selected rho and its grid neighbours."""
    if sel is None:
        return RHOS
    j = RHOS.index(F(sel["rho"]))
    return RHOS[max(0, j - 1): j + 2]


def run_curve(u, sel, inset=True):
    m = mods()
    RB, plan = m["RB"], m["plan"]
    arms = {}
    info = {}
    train = [s["vec"] for s in u.a.subs if s["split"] == "train"]
    sub = PR.subsample_counts(train, u.support, f"v54/sub/{u.stage}/{u.q}/{u.i}")
    ks = PR.K_GRID if sel is None else (int(sel["K"]),)
    pool = {"pool": u._view(u.ref_cls)}
    for N in PR.N_GRID + ("all",):
        cnt = u.ref_cnt if N == "all" else sub[N]
        pm = PR.posterior_mean(cnt, u.support)
        pv = u.vec(pm)
        ev = None if N == "all" else pool
        info[str(N)] = {"n_support": sum(cnt.values()), "n_zero_classes": sum(1 for v in cnt.values() if v == 0),
                        "tv_pm_train": float(PR.tv(pm, u.ref_cls)),
                        "tv_pm_dev": float(PR.tv(pm, u.cls["dev"])) if u.cls["dev"] else None,
                        "tv_pm_test": float(PR.tv(pm, u.cls["test"])) if u.cls["test"] else None}
        (trees, _, st), cpu = timed(lambda: plan(u.snap, pv, None, RB.CG))
        d, ecpu = timed(lambda: u.evaluate(trees, pm, ev))
        d.update({"cpu_s": cpu, "eval_cpu_s": ecpu, "st": {k: st[k] for k in ST_KEYS}})
        arms[f"DEFPM@{N}"] = d
        dc = PR.dirichlet_candidates(cnt, u.support, f"v54/dir/{u.stage}/{u.q}/{u.i}/{N}")
        for K in ks:
            cp = [pv] + [u.vec(c) for c in dc[:K]]
            (trees, _, st), cpu = timed(lambda: plan(u.snap, pv, cp, RB.CG))
            d, ecpu = timed(lambda: u.evaluate(trees, pm, ev))
            d.update({"cpu_s": cpu, "eval_cpu_s": ecpu, "cands": u.cand_stats(pm, dc[:K]),
                      "st": {k: st[k] for k in ST_KEYS}})
            if inset:
                d["inset"], d["inset_cpu_s"] = timed(lambda: u.inset(trees, pv, cp))
            arms[f"ROB-DIR-PM[K={K}]@{N}"] = d
    return arms, info


def run_unit(q, i, stratum, tag, stage, part, sel, inset=True):
    u = Unit(q, i, tag, stage)
    row = {"stage": stage, "part": part, "q": q, "seed": i, "stratum": stratum, "tau": tag, "tau_value": str(u.tau),
           "V0": float(u.v0), "n_worlds": u.n, "support_size": len(u.support),
           "views": sorted(u.views), "test_view": "test" in u.views, "dev_view": "dev" in u.views,
           "train_counts": [u.cnt["train"][v] for v in u.support], "dev_counts": [u.cnt["dev"][v] for v in u.support],
           "test_counts": [u.cnt["test"][v] for v in u.support],
           "tv_train_dev": float(PR.tv(u.ref_cls, u.cls["dev"])) if u.cls["dev"] else None,
           "tv_train_test": float(PR.tv(u.ref_cls, u.cls["test"])) if u.cls["test"] else None}
    if part == "main":
        row["arms"] = run_main(u, sel, inset)
    else:
        row["arms"], row["curve"] = run_curve(u, sel, inset)
    return row


def units(stage):
    G3 = mods()["G3"]
    return [(q, i, st, tag) for q in (1, 2, 3, 4) for i, st, *_ in G3.strata_v53(q, stage) for tag in TAGS]


def read_done(fn, ident):
    """keys of the error-free rows already in `fn`.  A torn last line (no newline) is cut off; any other unreadable
    line, or a row written by different code / selection / switches, stops the run."""
    done = set()
    if not fn.exists():
        return done
    data = fn.read_bytes()
    if data and not data.endswith(b"\n"):
        keep = data.rfind(b"\n") + 1
        print(f"run_v54: cutting a torn last line off {fn.name} ({len(data) - keep} bytes)", file=sys.stderr)
        with open(fn, "r+b") as h:
            h.truncate(keep)
        data = data[:keep]
    for n, line in enumerate(data.decode().splitlines(), 1):
        try:
            r = json.loads(line)
        except ValueError:
            raise SystemExit(f"run_v54: {fn.name} line {n} is not valid JSON; move the file away and rerun")
        need(r.get("run") == ident, f"{fn.name} line {n} was written by a different run identity; "
                                    "move the old rows away before running again")
        if not r.get("error"):
            done.add(r["key"])
    return done


def scan_dir(out, ident):
    """read-only check of every worker file of this stage and part: each complete line must parse and carry the
    current run identity (including the number of workers).  Torn last lines of other workers are left alone."""
    for f in sorted(out.glob("rows_w*.jsonl")):
        lines = f.read_bytes().split(b"\n")[:-1]                   # complete lines only
        for n, line in enumerate(lines, 1):
            try:
                r = json.loads(line)
            except ValueError:
                raise SystemExit(f"run_v54: {f.name} line {n} is not valid JSON; move the file away and rerun")
            need(r.get("run") == ident, f"{f.name} line {n} was written by a different run identity (code, "
                                        "versions, switches, number of workers or selection); a part must be "
                                        "resumed with the same settings")


def run_identity(no_inset, nw, sel):
    import numpy
    import scipy
    return {"code": code_id(), "python": platform.python_version(), "numpy": numpy.__version__,
            "scipy": scipy.__version__, "inset": not no_inset, "nw": nw,
            "selection_sha256": _sha(HERE / "results" / "SELECTION_V54.json") if sel else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["dev", "formal"])
    ap.add_argument("part", choices=["main", "curve"])
    ap.add_argument("worker", type=int)
    ap.add_argument("nw", type=int)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-inset", action="store_true")
    a = ap.parse_args()
    need(0 <= a.worker < a.nw, "worker index out of range")
    need(os.environ.get("V54_RAW"), "environment variable V54_RAW is required")
    raw = Path(os.environ["V54_RAW"]).resolve()
    need(ROOT.resolve() not in (raw, *raw.parents), "V54_RAW must be outside the repository")
    trial = a.limit is not None or a.no_inset
    sel, listed = None, None
    if a.stage == "formal":
        if not frozen_ok():
            sys.exit("formal run refused: PREREG_V54 / FREEZE_MANIFEST_V54 missing or changed")
        sel = json.loads((HERE / "results" / "SELECTION_V54.json").read_text())
        need(int(sel["K"]) in PR.K_GRID and F(sel["delta"]) in DELTAS and F(sel["rho"]) in RHOS,
             "selection outside the registered grids")
        listed = set(json.loads((HERE / "FREEZE_MANIFEST_V54.json").read_text())["files"])
    ident = run_identity(a.no_inset, a.nw, sel)
    out = (raw / "trial" if trial else raw) / a.stage / a.part
    out.mkdir(parents=True, exist_ok=True)
    scan_dir(out, ident)
    fn = out / f"rows_w{a.worker}.jsonl"
    done = read_done(fn, ident)
    mods()

    def check_modules():
        if listed is not None:
            extra = sorted(loaded_repo_files() - listed)
            need(not extra, f"repository modules not in the freeze manifest were imported: {extra}")

    check_modules()
    todo = units(a.stage)[a.worker::a.nw][: a.limit]
    signal.signal(signal.SIGPROF, _on_cpu_limit)
    with open(fn, "a") as h:
        for q, i, st, tag in todo:
            key = repr((q, i, tag))
            if key in done:
                continue
            t0 = time.process_time()
            try:
                signal.setitimer(signal.ITIMER_PROF, UNIT_CPU_LIMIT)
                try:
                    row = run_unit(q, i, st, tag, a.stage, a.part, sel, inset=not a.no_inset)
                finally:
                    signal.setitimer(signal.ITIMER_PROF, 0)
                row["error"] = None
            except (Exception, UnitTimeout) as e:         # recorded, never dropped silently
                row = {"q": q, "seed": i, "tau": tag, "error": f"{type(e).__name__}: {e}",
                       "trace": traceback.format_exc()[-3000:]}
            row["key"] = key
            row["run"] = ident
            row["unit_cpu_s"] = time.process_time() - t0
            check_modules()                               # before writing: a row computed with a module outside
            h.write(json.dumps(row) + "\n")               # the freeze manifest is never written
            h.flush()
    (out / f"done_w{a.worker}_of_{a.nw}").write_text(json.dumps(
        {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "run": ident,
         "loaded_repo_files": sorted(loaded_repo_files())}, indent=1) + "\n")


if __name__ == "__main__":
    main()
