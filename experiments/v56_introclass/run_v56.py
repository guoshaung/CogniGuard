"""V56 runner: PREREG_V56.md.  One unit = (problem, instance, tau_P).  All methods, metrics and layers are the
unchanged V49B code (run_v49b.run_unit -> run_v49.run_unit); this file only binds the IntroClass bank and the v56
streams (gen_v56.bind), fixes the robust parameters to ROBUST_FROZEN_V49B.json (never re-selected) and schedules units.
Usage: run_v56.py <dev|formal> <worker>        env: V56_BANK, V49_RUN_DIR (outside the repository)
"""
import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_v56 as G6  # noqa: E402

GV = G6.bind()
import run_v49b as R  # noqa: E402

assert R.GV is GV and R.R1.GV is GV
R.random = G6.STREAMS                                       # strata(): "v49/<layer>/<q>/<i>" -> "v56/<layer>/<q>/<i>"
R.STREAM = {"dev": "dev", "formal": "formal"}
CH = json.loads((G6.V49 / "ROBUST_FROZEN_V49B.json").read_text())["chosen"]
ROB = [(CH[0], F(CH[1]))]
assert ROB == [(5, F(1, 10))]


def sha(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def frozen_ok():
    pre, ps, man = HERE / "PREREG_V56.md", HERE / "PREREG_V56.sha256", HERE / "FREEZE_MANIFEST_V56.json"
    if not (pre.exists() and ps.exists() and man.exists()) or sha(pre) != ps.read_text().split()[0]:
        return False
    m = json.loads(man.read_text())
    return sha(os.environ["V56_BANK"]) == m["bank_sha256"] and all(
        (ROOT / f).exists() and sha(ROOT / f) == h for f, h in m["files"].items())


def units(layer):
    out, info = [], {}
    for q in GV.QUESTIONS:
        sel, n, nat = R.strata(q, layer)
        info[q] = {"draws": n, "natural": nat}
        for i, L, v0 in sel:
            for tag, tau in (("1/2", F(1, 2)), ("3/4", F(3, 4)), ("rel", (1 + v0) / 2)):
                out.append((q, i, tag, tau, L, v0))
    return out, info


def main():
    layer, worker = sys.argv[1], int(sys.argv[2])
    assert layer in ("dev", "formal")
    if layer == "formal" and not frozen_ok():
        sys.exit("formal run refused: PREREG_V56 / FREEZE_MANIFEST_V56 / bank missing or changed")
    us, info = units(layer)
    out = R.RUN_DIR / layer
    cdir = out / "claims"
    cdir.mkdir(parents=True, exist_ok=True)
    if worker == 0:
        (out / "draws.json").write_text(json.dumps(info))
    done = set()
    for f in out.glob("rows_w*.jsonl"):
        for line in open(f):
            r = json.loads(line)
            done.add((r["q"], r["seed"], r["tau"]))
    with open(out / f"rows_w{worker}.jsonl", "a") as fh:
        for q, i, tag, tau, L, v0 in us:
            if (q, i, tag) in done:
                continue
            try:
                fd = os.open(cdir / f"{q}_{i}_{tag.replace('/', '-')}", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
            except FileExistsError:
                continue
            c0 = time.process_time()
            try:
                row = R.run_unit(layer, q, i, tau, tag, ROB, L, v0)
                row["error"] = None
            except Exception as e:  # noqa: BLE001
                row = {"layer": layer, "q": q, "seed": i, "tau": tag, "stratum": L, "V0": float(v0),
                       "error": repr(e)[:400], "tb": traceback.format_exc()[-2000:]}
            row["unit_cpu_s"] = time.process_time() - c0
            fh.write(json.dumps(row, default=str) + "\n")
            fh.flush()
            print(layer, q, i, tag, L, row.get("error"), round(row["unit_cpu_s"], 1), flush=True)


if __name__ == "__main__":
    main()
