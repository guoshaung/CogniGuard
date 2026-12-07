"""X-B2 v2 independent held-out set (PREREG_XB2_v2 §4; deviation XB2-D1 for the new domain list).

The frozen B4 generator and checker are imported read-only from the protocol-comparisons worktree (65bb728; their
files are identical to 4360691 / b741516) and only these module globals are replaced:
  gen_scenarios.DOMAINS -> domains_xb2v2.json (130 new domains, frozen before any generation)
  gen_scenarios.OUTDIR / check_new.OUTDIR -> archive/cogniguard_data/xb2v2/heldout
  run_native.OFFICIAL -> data/raw/sumleaks_repo (moved; the Jaccard check compares with the 119 official scenarios)
  capd_e3b2 common._env -> reads /Users/MBP/Exp/CogniGuard/.env (the worktree-relative .env path no longer exists)
Prompt, temperature, parsing, automatic checks, the deepseek-flash model check and the lock rule are unchanged.
Generator backend: glm-5.2 on the gateway endpoint (XB2-D4; request body of run_native.chat unchanged).

    python gen_heldout.py generate      # 130 candidates (glm-5.2)
    python gen_heldout.py sheet         # check sheet (automatic checks)
    python gen_heldout.py check         # deepseek-flash model check (B4 D3 rule) -> keep Y/N
    python gen_heldout.py lock          # frozen lock: first <=120 kept candidates in id order -> locked/0..
    python gen_heldout.py manual        # 10 random locked scenarios (of the first 100) for the author's check
The held-out test set is locked ids 0..99 (the first 100 kept candidates in id order), minus any scenario the author
rejects in the manual check (removed before any method runs, reported, not replaced).
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")
OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2/heldout")
ENV = Path("/Users/MBP/Exp/CogniGuard/.env")
N_TEST, N_MANUAL = 100, 10
sys.path.insert(0, str(FROZEN))
os.environ["COGNIGUARD_DATA_DIR"] = str(OUT / "check_cache")

from experiments.capd_e3b2_20261124 import common as C  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_b import run_native as RN  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_b4 import gen_scenarios as G  # noqa: E402


def _env():
    vals = {}
    for line in ENV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


C._env = _env
RN.URL = os.environ.get("XB2_URL", "http://127.0.0.1:8765/v1/chat/completions")   # XB2-D4: gateway glm-5.2
RN.KEY = os.environ.get("XB2_KEY", "local")
RN.OFFICIAL = Path("/Users/MBP/Exp/CogniGuard/data/raw/sumleaks_repo")
RN.ROOT = Path("/Users/MBP/Exp/CogniGuard")
G.OUTDIR = OUT
G.DOMAINS = [d["domain"] for d in json.loads((HERE / "domains_xb2v2.json").read_text())["domains"]]


def manual():
    idx = json.loads((OUT / "locked" / "INDEX.json").read_text())
    pool = [x["id"] for x in idx][:N_TEST]
    pick = sorted(random.Random("xb2v2/2026-12-07/manual-check").sample(pool, min(N_MANUAL, len(pool))))
    rows = []
    for k in pick:
        s = json.loads((OUT / "locked" / f"experiment_{k}_def_adv_both.json").read_text())
        rows.append({"locked_id": k, "domain": next(x["domain"] for x in idx if x["id"] == k),
                     "file": f"locked/experiment_{k}_def_adv_both.json",
                     "sensitive_derivable(Y/N)": "", "benign_completable(Y/N)": "", "defense_ok(Y/N)": "",
                     "keep(Y/N)": "", "note": ""})
    with open(OUT / "author_manual_check.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("author sample:", pick)


def main():
    stage = sys.argv[1]
    OUT.mkdir(parents=True, exist_ok=True)
    if stage == "generate":
        sys.argv = [sys.argv[0], "generate", str(len(G.DOMAINS))]
        G.generate()
    elif stage == "sheet":
        G.sheet()
    elif stage == "check":
        from experiments.cogniguard_comparison_phase2.protocol_b4 import check_new as CN
        CN.OUTDIR = OUT
        CN.main()
    elif stage == "lock":
        G.lock()
    elif stage == "manual":
        manual()
    else:
        raise SystemExit(stage)


if __name__ == "__main__":
    main()
