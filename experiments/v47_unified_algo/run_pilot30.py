"""Pre-registered 30-seed V38 pilot (739000-739029), max 2 single-thread workers."""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEEDS = list(range(739000, 739030))
OUT = HERE / "results" / "pilot30"


def run_seed(seed):
    outp = OUT / f"seed_{seed}.json"
    if outp.exists():
        return seed, 0
    p = subprocess.run([sys.executable, "-B", str(HERE / "pilot30_worker.py"),
                        str(seed), str(outp)], cwd=str(ROOT), check=False)
    return seed, p.returncode


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as ex:
        for seed, rc in ex.map(run_seed, SEEDS):
            print("done", seed, "rc", rc, flush=True)
    print("all seeds done")


if __name__ == "__main__":
    main()
