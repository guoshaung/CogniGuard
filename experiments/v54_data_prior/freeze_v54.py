"""Freeze the V54 protocol.  Run once, after the author confirmed PREREG_V54.md and after `analyze_v54.py dev` wrote
results/SELECTION_V54.json from the complete dev rows of the current code.
Writes PREREG_V54.sha256 and FREEZE_MANIFEST_V54.json: sha256 of the protocol, of this directory's code, plans, dev
results and dev report, and of every repository module the runner or the analysis imports (the modules loaded here
by run_v54.mods() and analyze_v54, plus those the dev workers recorded in their done markers), with the python /
numpy / scipy versions.  run_v54.py refuses the formal stage and analyze_v54.py the formal analysis unless every
listed file is unchanged; the formal runner also stops when it imports a repository module that is not listed.
Refuses to freeze while problems(), dev_problems() or the module and version checks report anything.
Usage: freeze_v54.py [--check]        (environment: V49_BANK, V54_RAW)
  --check   print the problems and the number of files that would be frozen; write nothing.
After freezing: commit the protocol, the two freeze files and the results, note the commit, then start the formal
run with launch_v54.sh (PREREG_V54.md section 11).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OWN = ["PREREG_V54.md", "REPORT_V54_DEV.md", "run_v54.py", "prior_v54.py", "analyze_v54.py", "gen_v53_shared.py",
       "plan_v54.py", "launch_v54.sh", "freeze_v54.py", "test_v54.py", "make_tables_v54.py", "plan/real_plan_dev.json",
       "plan/real_plan_formal.json", "plan/v53_real_plan_formal.json", "results/SELECTION_V54.json",
       "results/dev_summary.csv",
       "results/dev_curve.csv", "results/dev_report.json", "results/dev_secondary.json"]
FLOOR = ["experiments/v43_robust_prior/robust.py", "experiments/v41_core_engine/engine/engine.py",
         "experiments/v41_core_engine/engine/lp.py", "experiments/v41_core_engine/engine/instance.py",
         "experiments/v41_core_engine/engine/adapters.py", "experiments/v49_real_programs/run_v49.py",
         "experiments/v49_real_programs/gen_v49.py", "experiments/v52_external_joint/ext_methods.py",
         "experiments/v29_cgc/run_v29.py", "experiments/v29_cgc/cgc/eval_v29.py",
         "experiments/v29_cgc/cgc/cgc_algo.py"]       # must be among the collected modules
VERSIONS = ("python", "numpy", "scipy")


def sha(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def rows_sha(d):
    """the same digest analyze_v54.load computes over the worker files of one part."""
    h = hashlib.sha256()
    for f in sorted(Path(d).glob("rows_w*.jsonl")):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def _has_line(text, line, tail):
    """`line` starts a line of `text` and is not followed by a character of `tail` (1/4 must not match 1/40)."""
    return re.search("^" + re.escape(line) + f"(?![{tail}])", text, re.M) is not None


def prereg_problems(text, sel, primary_slice):
    out = []
    head = "\n".join(text.splitlines()[:5])
    if "草案" in head or "未冻结" in head:
        out.append("PREREG_V54.md: the status line still says draft / not frozen")
    if "〔" in text:
        out.append("PREREG_V54.md: unfilled placeholders (〔…〕)")
    if re.search(r"^## 13\.", text, re.M):
        out.append("PREREG_V54.md: the list of open decisions (section 13) is still there")
    line = f"选定值：K* = {sel.get('K')}，δ* = {sel.get('delta')}，ρ* = {sel.get('rho')}"
    if not _has_line(text, line, "0-9/"):
        out.append(f"PREREG_V54.md: missing the registered selection line '{line}'")
    if not _has_line(text, f"登记的主要切面：{primary_slice}", r"\w=<>/"):
        out.append(f"PREREG_V54.md: missing the line '登记的主要切面：{primary_slice}…' (analysis constant)")
    return out


def problems(here, code_now, primary_slice, analysis_sha=None):
    """reasons not to freeze that can be read from this directory (empty list = none)."""
    if (here / "FREEZE_MANIFEST_V54.json").exists() or (here / "PREREG_V54.sha256").exists():
        return ["already frozen; changes after the freeze are recorded as deviations"]
    sf, rf = here / "results" / "SELECTION_V54.json", here / "results" / "dev_report.json"
    if not sf.exists() or not rf.exists():
        return ["results/SELECTION_V54.json or results/dev_report.json missing: run analyze_v54.py dev first"]
    sel, rep = json.loads(sf.read_text()), json.loads(rf.read_text())
    out = []
    if (sel.get("run_identity") or {}).get("code") != code_now:
        out.append("SELECTION_V54.json was made from dev rows of other code (run_identity.code differs from the "
                   "current run_v54.py / prior_v54.py / gen_v53_shared.py / plan_v54.py)")
    if analysis_sha is not None and (sel.get("analysis_sha256") != analysis_sha
                                     or rep.get("analysis_sha256") != analysis_sha):
        out.append("SELECTION_V54.json / dev_report.json were not written by the current analyze_v54.py; rerun "
                   "`analyze_v54.py dev`")
    if sel.get("stage") != "dev" or sel.get("n_dev_units") != 120:
        out.append("SELECTION_V54.json is not from the 120 dev units")
    if rep.get("partial") or rep.get("main", {}).get("units") != 120 or rep.get("curve", {}).get("units") != 120:
        out.append("dev_report.json is from incomplete dev rows")
    for k in ("K", "delta", "rho", "dev_rows_sha256", "dev_curve_rows_sha256"):
        if (rep.get("selection") or {}).get(k) != sel.get(k):
            out.append(f"dev_report.json and SELECTION_V54.json differ in {k}")
    if rep.get("primary_slice") != primary_slice:
        out.append("dev_report.json was made with another primary slice than the analysis constant")
    out += prereg_problems((here / "PREREG_V54.md").read_text(), sel, primary_slice)
    return out


def dev_problems(raw, sel, code_now):
    """the dev rows on disk are the ones the selection was made from, and every dev worker finished with the
    current code; returns (problems, repository files the dev workers imported)."""
    out, files = [], set()
    for part, key in (("main", "dev_rows_sha256"), ("curve", "dev_curve_rows_sha256")):
        d = Path(raw) / "dev" / part
        if rows_sha(d) != sel.get(key):
            out.append(f"dev/{part}: rows on disk differ from those of SELECTION_V54.json")
        marks = sorted(d.glob("done_w*_of_*"))
        nws = {m.name.split("_of_")[1] for m in marks}
        if not marks or len(nws) != 1 or len(marks) != int(next(iter(nws))):
            out.append(f"dev/{part}: done markers missing or incomplete")
            continue
        for m in marks:
            try:
                doc = json.loads(m.read_text())
            except ValueError:
                out.append(f"dev/{part}/{m.name}: marker without the list of imported modules")
                continue
            if (doc.get("run") or {}).get("code") != code_now:
                out.append(f"dev/{part}/{m.name}: written by other code")
            files |= set(doc.get("loaded_repo_files") or [])
    return out, files


def version_problems(env, sel):
    dev = {k: (sel.get("run_identity") or {}).get(k) for k in VERSIONS}
    return [] if dev == env else [f"this interpreter {env} differs from the one of the dev rows {dev}"]


def build(here, root, raw, loaded, code_now, primary_slice, analysis_sha, env):
    """(problems, files to freeze, the selection) for the given state; writes nothing."""
    probs = problems(here, code_now, primary_slice, analysis_sha)
    sel_file = here / "results" / "SELECTION_V54.json"
    sel = json.loads(sel_file.read_text()) if sel_file.exists() else {}
    p2, marker_files = dev_problems(raw, sel, code_now)
    probs += p2 + version_problems(env, sel)
    own = [f"experiments/v54_data_prior/{f}" for f in OWN]
    modules = sorted((set(loaded) | marker_files) - set(own))
    probs += [f"module {f} was not imported (the collected list is incomplete)" for f in FLOOR if f not in modules]
    files = own + modules
    probs += [f"missing file {f}" for f in files if not (root / f).exists()]
    return probs, files, sel


def write(here, root, files, sel, env):
    pre = here / "PREREG_V54.md"
    (here / "PREREG_V54.sha256").write_text(f"{sha(pre)}  PREREG_V54.md\n")
    json.dump({"files": {f: sha(root / f) for f in files}, "env": env,
               "selection": {k: sel[k] for k in ("K", "delta", "rho", "dev_rows_sha256", "dev_curve_rows_sha256")},
               "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S %Z")},
              open(here / "FREEZE_MANIFEST_V54.json", "w"), indent=1)
    return sha(pre)


def main():
    check = "--check" in sys.argv[1:]
    if not os.environ.get("V54_RAW"):
        sys.exit("freeze_v54: V54_RAW is required (dev rows and worker markers)")
    sys.path.insert(0, str(HERE))
    import run_v54 as RV
    RV.mods()
    import analyze_v54 as A
    import numpy
    import scipy
    env = {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__}
    probs, files, sel = build(HERE, ROOT, os.environ["V54_RAW"], RV.loaded_repo_files(), RV.code_id(),
                              A.PRIMARY_SLICE, sha(HERE / "analyze_v54.py"), env)
    if check:
        print(json.dumps({"problems": probs, "files": len(files), "env": env}, indent=1, ensure_ascii=False))
        return
    if probs:
        sys.exit("freeze_v54: refused:\n  " + "\n  ".join(probs))
    h = write(HERE, ROOT, files, sel, env)
    print(f"frozen {len(files)} files; PREREG_V54.md sha256 {h}")


if __name__ == "__main__":
    main()
