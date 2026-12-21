"""Read-only offline compatibility test of the v32 algorithm interface on the v33 moot-court instances.
The v33 module `offline/moot_case.py` is read from git (origin/exp/v33-moot-court, commit given below) and executed
in memory; nothing in the v33 branch or worktree is written.  Development diagnostics only, not formal evidence.
Cases: C1, C2 and their decoupled negative controls (tau = 3/4, k = 2, as registered in v33)."""
import hashlib
import json
import subprocess
import sys
import time
import types
from pathlib import Path

from common import CG, EV, A, RP, HERE, EXP
import r2_methods as M
import sep_baselines as SB

sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402

V33_REF = "origin/exp/v33-moot-court"
METHODS = ["B5", "B1-K", "B1-P", "B2", "SEP-Cert", "SEP-Cert-U", "B3", "SEP-Select", "B4", "B4mix-same",
           "B4mix-cross", "B6", "A1-K", "A1-P", "GP-C"]


def load_moot():
    root = HERE.parents[1]
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", V33_REF], text=True).strip()
    src = subprocess.check_output(["git", "-C", str(root), "show",
                                   f"{V33_REF}:experiments/v33_moot_court/offline/moot_case.py"], text=True)
    mod = types.ModuleType("moot_case")
    mod.__file__ = str(EXP / "v33_moot_court" / "offline" / "moot_case.py")     # path is never created
    exec(compile(src, "moot_case.py(v33, read-only)", "exec"), mod.__dict__)
    return mod, commit, hashlib.sha256(src.encode()).hexdigest()[:16]


def metr(inst, trees):
    Ut, cov = EV.task_judge(inst, trees)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    f = lambda v: None if v is None else float(v)                                         # noqa: E731
    return {"SU_task": f(ev.get("SU_task")), "refuse": f(ev.get("refuse")),
            **{k: f(ev2.get(k)) for k in ("R_exact", "R_C0.75x3:viol", "R_C0.75x3:sat", "PVR")},
            **{k: f(nm.get(k)) for k in ("bgT_post", "bgT_prior", "bgS_post", "bgS_prior")}}


def main():
    MC, commit, sha = load_moot()
    out = {"v33_commit": commit, "moot_case_sha256": sha, "interface": SB.version_info(), "cases": {}}
    c0 = time.process_time()
    for case in ("C1", "C2"):
        for dec in (False, True):
            inst = MC.instance(case, decouple=dec)
            key = f"{case}{'-decoupled' if dec else ''}"
            rec = {"n_worlds": inst.meta["n_worlds"], "class": inst.meta["class"], "V1_prior": inst.meta["V1_prior"],
                   "witness_by_target": inst.meta["witness_by_target"],
                   "equiv_preconditions": {k: (bool(v) if isinstance(v, bool) else v)
                                           for k, v in CG.equiv_preconditions(inst).items()}, "methods": {}}
            for m in METHODS:
                t0 = time.process_time()
                try:
                    if m == "GP-C":
                        _, raw, s = CG.run(inst, CG.ARMS_GP["GP-C"])
                        trees, st = raw["trees"], dict(s)
                    else:
                        trees, st = SB.run_method(inst, m)
                    r = {"status": "ok", **metr(inst, trees),
                         "infoset_consistency_violations": SB.infoset_consistency(inst, trees),
                         "tree": hashlib.sha256(repr(sorted((repr(k), str(v)) for k, v in trees[-1].items()))
                                                .encode()).hexdigest()[:16],
                         "stats": {k: float(v) for k, v in st.items() if isinstance(v, (int, float))}}
                except A.InvariantError as e:
                    r = {"status": "invariant_break", "error": str(e)[:200]}
                r["cpu_s"] = round(time.process_time() - t0, 2)
                rec["methods"][m] = r
            log, st = SB.per_decision(inst)
            rec["per_decision"] = log
            rec["per_decision_stats"] = {k: float(v) for k, v in st.items()}
            out["cases"][key] = rec
            b5 = rec["methods"]["B5"]
            print(key, "P1/P3/P5", rec["equiv_preconditions"], "B5", {k: b5.get(k) for k in ("SU_task", "R_exact", "PVR")},
                  "B6 s2", {k: v for k, v in rec["methods"]["B6"].get("stats", {}).items() if k.startswith("s2_used")},
                  f"cpu={time.process_time() - c0:.0f}s", flush=True)
    out["cpu_s"] = time.process_time() - c0
    (HERE / "results" / "v33_compat.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
