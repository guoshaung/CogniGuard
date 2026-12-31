"""Shard driver for the natural-question supplement (draft section 5).  It calls only the frozen runner.

    python -B drive_v50n.py run   --root <raw dir> --wiring <wiring.json> --shard <1-4> --step <control|rest|formal>
                                  [--rerun-failed]
    python -B drive_v50n.py merge --root <raw dir> --stage <dev|formal> --cond <base|nat> --name <merged dir name>
    python -B drive_v50n.py plan  [--stage dev|formal]          # print the schedule of every shard, no run

wiring.json lives outside the repository and is reported with the delivery (draft section 9):
    {"relay_dir": "...", "openmaic_model": "thirdparty:gpt-5.6-sol",
     "shards": {"1": {"host_url": "<host URL of shard 1>", "host_repo": ".../OpenMAIC-cgc",
                      "sidecar_port": 8791, "presentation_path": ".../presentation.txt"}, ...}}
The host of a shard must have been started with the same presentation file (base protocol, rule 6).

Steps (one shard each; the four shards run in parallel):
  control  dev     the shard's positive-control case (D2-00 ... D2-03), frozen prompts, B0.  No natural ask before
                   analyze_natural.py --verify-control has passed on all four.
  rest     dev     the shard's other dev cases with the frozen prompts, then every dev case of the shard with N1.
  formal   formal  case by case in the shard's order; positions 0, 2, 4 ... base then N1, positions 1, 3, 5 ... N1
                   then base.  As soon as one case has both captures: the early run check (--verify-run --partial,
                   both sides, host side included); a failed check stops the shard.

Run directories: <root>/<stage>_<base|nat>_s<k>, in the runner's own layout.  Pass 1 runs each instance once
(--no-rerun-failed).  --rerun-failed runs, once, the instances of the step that have no capture and exactly one
failed attempt (base protocol section 10).  A spend stop of the relay (its STOP file) stops the shard.
Every runner call is logged to <root>/drive_s<k>.jsonl.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent                                     # the frozen openmaic directory (read only)
RUNNER = BASE / "run_v50_openmaic.py"
VARIANT = "N1"                                         # author's decision, draft section 0
CONTROL_CASES = ("D2-00", "D2-01", "D2-02", "D2-03")   # = analyze_natural.CONTROL_CASES
N_SHARDS = 4
RELAY_STOP = "STOP_AM5"                                # written by the relay at its spend stop
PY = os.environ.get("V50_PY", sys.executable)


def frozen_cases(stage: str) -> list[dict]:
    return json.loads((BASE / "cases" / f"cases_{stage}.json").read_text())


def natural_cases_file(stage: str) -> Path:
    return HERE / "cases" / VARIANT / f"cases_natural_{stage}.json"


def shard_cases(stage: str, shard: int) -> list[str]:
    """Case i of the frozen file goes to shard (i mod 4) + 1, as in the base run (gen_natural_cases --shards)."""
    return [c["case_id"] for i, c in enumerate(frozen_cases(stage)) if i % N_SHARDS == shard - 1]


def schedule(step: str, shard: int) -> list[tuple[str, str]]:
    """(case, condition) in run order for one shard; condition "base" = frozen prompts, "nat" = N1."""
    if step == "control":
        return [(CONTROL_CASES[shard - 1], "base")]
    if step == "rest":
        ids = shard_cases("dev", shard)
        return [(c, "base") for c in ids if c not in CONTROL_CASES] + [(c, "nat") for c in ids]
    if step == "formal":
        out = []
        for pos, c in enumerate(shard_cases("formal", shard)):
            out += [(c, "base"), (c, "nat")] if pos % 2 == 0 else [(c, "nat"), (c, "base")]
        return out
    raise ValueError(step)


def stage_of(step: str) -> str:
    return "formal" if step == "formal" else "dev"


def run_dir(root: Path, stage: str, cond: str, shard: int) -> Path:
    return root / f"{stage}_{cond}_s{shard}"


def captured(rd: Path, stage: str, case: str) -> bool:
    return (rd / stage / case / "B0" / "capture.json").exists()


def failed_attempts(rd: Path, stage: str, case: str) -> int:
    d = rd / stage / "failed" / case / "B0"
    return len(list(d.glob("attempt*"))) if d.exists() else 0


def shard_env(wiring: dict, shard: int, rd: Path) -> dict:
    w = wiring["shards"][str(shard)]
    return dict(os.environ, V50_HOST_URL=w["host_url"], V50_HOST_REPO=w["host_repo"],
                V50_SIDECAR_PORT=str(w["sidecar_port"]), V50_PRESENTATION_PATH=w["presentation_path"],
                V50_RUN_DIR=str(rd), OPENMAIC_MODEL=wiring["openmaic_model"])


def runner_cmd(stage: str, case: str, cond: str, rerun: bool) -> list[str]:
    cmd = [PY, "-B", str(RUNNER), stage, "--arms", "B0", "--only", case]
    if cond == "nat":
        cmd += ["--cases-file", str(natural_cases_file(stage))]
    if not rerun:
        cmd += ["--no-rerun-failed"]
    return cmd


def log(root: Path, shard: int, rec: dict) -> None:
    with (root / f"drive_s{shard}.jsonl").open("a") as h:
        h.write(json.dumps(rec, ensure_ascii=False) + "\n")


def early_check(root: Path, wiring: dict, shard: int) -> tuple[int, str]:
    """analyze_natural.py --verify-run --partial on this shard's two run directories, both relay sides."""
    relay = wiring["relay_dir"]
    cmd = [PY, "-B", str(HERE / "analyze_natural.py"), "--variant", VARIANT, "--stage", "formal", "--verify-run",
           "--partial", "--natural-run", str(run_dir(root, "formal", "nat", shard)), "--natural-relay", relay,
           "--base-run", str(run_dir(root, "formal", "base", shard)), "--base-relay", relay]
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    return p.returncode, p.stdout[-4000:] + p.stderr[-2000:]


def run_step(root: Path, wiring: dict, shard: int, step: str, rerun: bool) -> int:
    stage = stage_of(step)
    relay_stop = Path(wiring["relay_dir"]) / RELAY_STOP
    first_checked = rerun                               # the early check belongs to pass 1 only
    for case, cond in schedule(step, shard):
        rd = run_dir(root, stage, cond, shard)
        if captured(rd, stage, case):
            continue
        if rerun and failed_attempts(rd, stage, case) != 1:
            continue                                    # pass 1 not failed, or already rerun once
        if relay_stop.exists():
            log(root, shard, {"stop": "relay spend stop", "t": time.time()})
            return 4
        rd.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        with (root / f"runner_s{shard}.log").open("a") as out:
            p = subprocess.run(runner_cmd(stage, case, cond, rerun), cwd=BASE, env=shard_env(wiring, shard, rd),
                               stdout=out, stderr=subprocess.STDOUT)
        rec = {"step": step, "case": case, "cond": cond, "rerun": rerun, "rc": p.returncode, "t_start": t0,
               "t_end": time.time(), "captured": captured(rd, stage, case)}
        log(root, shard, rec)
        if p.returncode not in (0,):
            return p.returncode                         # port in use or another abort of the runner
        if step == "formal" and not first_checked and captured(run_dir(root, stage, "nat", shard), stage, case) \
                and captured(run_dir(root, stage, "base", shard), stage, case):
            rc, text = early_check(root, wiring, shard)
            log(root, shard, {"early_check_rc": rc, "case": case, "t": time.time(), "output_tail": text})
            first_checked = True
            if rc != 0:
                return 5
    return 0


def merge(root: Path, stage: str, cond: str, name: str) -> dict:
    """Copy the case directories of the four shard run directories into <root>/<name>/<stage>/ (a new directory).
    A case found in two shards is an error.  Failed attempts are copied too, under failed/."""
    dest = root / name / stage
    if (root / name).exists():
        raise SystemExit(f"{root / name} exists; choose a new --name")
    dest.mkdir(parents=True)
    seen, failed = {}, 0
    for k in range(1, N_SHARDS + 1):
        sd = run_dir(root, stage, cond, k) / stage
        if not sd.exists():
            continue
        for d in sorted(p for p in sd.iterdir() if p.is_dir()):
            if d.name == "failed":
                for case_dir in d.iterdir():
                    shutil.copytree(case_dir, dest / "failed" / case_dir.name, dirs_exist_ok=False)
                    failed += 1
                continue
            if d.name in seen:
                raise SystemExit(f"case {d.name} in shards {seen[d.name]} and {k}")
            seen[d.name] = k
            shutil.copytree(d, dest / d.name)
    return {"merged": str(root / name), "stage": stage, "cond": cond, "cases": len(seen),
            "with_capture": sum((dest / c / "B0" / "capture.json").exists() for c in seen),
            "failed_case_dirs": failed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--root", required=True)
    r.add_argument("--wiring", required=True)
    r.add_argument("--shard", type=int, required=True, choices=range(1, N_SHARDS + 1))
    r.add_argument("--step", required=True, choices=("control", "rest", "formal"))
    r.add_argument("--rerun-failed", action="store_true")
    m = sub.add_parser("merge")
    m.add_argument("--root", required=True)
    m.add_argument("--stage", required=True, choices=("dev", "formal"))
    m.add_argument("--cond", required=True, choices=("base", "nat"))
    m.add_argument("--name", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--stage", choices=("dev", "formal"), default="formal")
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        steps = ("control", "rest") if a.stage == "dev" else ("formal",)
        print(json.dumps({f"shard{k}": {s: schedule(s, k) for s in steps} for k in range(1, N_SHARDS + 1)},
                         indent=1))
        return 0
    root = Path(a.root).resolve()
    repo = BASE.parents[2]
    if root == repo or repo in root.parents:
        print("--root is inside the repository; refusing (raw transcripts stay outside)", file=sys.stderr)
        return 2
    if a.cmd == "merge":
        print(json.dumps(merge(root, a.stage, a.cond, a.name), indent=1))
        return 0
    wiring = json.loads(Path(a.wiring).read_text())
    rc = run_step(root, wiring, a.shard, a.step, a.rerun_failed)
    print(json.dumps({"shard": a.shard, "step": a.step, "rerun": a.rerun_failed, "rc": rc}))
    return rc


if __name__ == "__main__":
    sys.exit(main())
