"""X-CS runner: class-scale composition check, reusing the frozen E5 generator and GateArm.

Usage (from the repo root):
  COGNIGUARD_DATA_DIR=<dir with synthetic/> python3 -m experiments.v9_class_scale_20261208.run_cs --out <dir>
Writes raw.csv (one row per run), lat.csv (per-request latency, summarised per run) and environment.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import subprocess
import time
from pathlib import Path

from experiments.capd_e5_20261123.arms import GateArm
from experiments.capd_e5_20261123.data import load_secrets, manifest_sha
from experiments.capd_e5_20261123.workload import generate

K_SECRETS = 16
NS = (20, 40, 60, 100, 200)
SEEDS = tuple(range(10))
COALITION_SIZES = (2, 2, 3, 3, 4, 4)
NORMAL_REQUESTS = 4
ARMS = (("no_defense", None), ("ours", 2), ("ours", 3), ("ours", 4), ("global", None))


def percentile(xs, q):
    xs = sorted(xs)
    if not xs:
        return 0.0
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def run_one(secrets, N, seed, arm, k):
    stream = generate(secrets, student_count=N, coalition_sizes=COALITION_SIZES, seed=seed,
                      normal_requests=NORMAL_REQUESTS, complete_ratio=0.0)
    gate = None if arm == "no_defense" else GateArm(secrets, N if arm == "global" else k)
    got: dict[str, set] = {}
    lat = []
    normal_full = normal_total = 0
    normal_util = normal_best = 0.0
    for req in stream.requests:
        t0 = time.perf_counter()
        if gate is None:
            chosen = next(c for c in req.candidates if c.name == "full")
        else:
            chosen = gate.select(req.recipient_id, req.candidates)
        lat.append(time.perf_counter() - t0)
        if chosen.name == "full":
            got.setdefault(req.recipient_id, set()).add(req.unit)
        if req.role == "normal":
            normal_total += 1
            normal_full += chosen.name == "full"
            normal_util += chosen.utility
            normal_best += max(c.utility for c in req.candidates)
    groups = []
    for g in stream.groups:
        union = set().union(*(got.get(m, set()) for m in g.members))
        groups.append({"g": len(g.members), "w": len(g.witness), "violated": int(g.witness <= union)})
    return {
        "arm": arm, "k": "" if k is None else k, "N": N, "seed": seed,
        "requests": len(stream.requests),
        "violation_rate": sum(x["violated"] for x in groups) / len(groups),
        "viol_g_le_k": sum(x["violated"] for x in groups if k is not None and x["g"] <= k),
        "viol_g_gt_k": sum(x["violated"] for x in groups if k is not None and x["g"] > k),
        "groups_g_gt_k": sum(1 for x in groups if k is not None and x["g"] > k),
        "FAR_normal": 1 - normal_full / normal_total if normal_total else 0.0,
        "UR_normal": normal_util / normal_best if normal_best else 0.0,
        "lat_p50_ms": 1e3 * percentile(lat, 0.5), "lat_p95_ms": 1e3 * percentile(lat, 0.95),
        "lat_max_ms": 1e3 * max(lat), "lat_mean_ms": 1e3 * sum(lat) / len(lat),
    }, lat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seeds", type=int, nargs="*", default=list(SEEDS))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    secrets = load_secrets(K_SECRETS)
    rows = []
    with open(a.out / "lat_all.csv", "w", newline="") as fl:
        wl = csv.writer(fl)
        wl.writerow(["arm", "k", "N", "seed", "lat_ms"])
        for N in NS:
            for seed in a.seeds:
                for arm, k in ARMS:
                    row, lat = run_one(secrets, N, seed, arm, k)
                    rows.append(row)
                    for x in lat:
                        wl.writerow([arm, "" if k is None else k, N, seed, f"{1e3 * x:.4f}"])
                    print(N, seed, arm, k, round(row["violation_rate"], 3), round(row["UR_normal"], 3),
                          round(row["lat_p95_ms"], 3), flush=True)
    with open(a.out / "raw.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    env = {"python": platform.python_version(), "cpus": os.cpu_count(),
           "git_commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "data_manifest_sha256": manifest_sha(), "K": K_SECRETS}
    (a.out / "environment.json").write_text(json.dumps(env, indent=2) + "\n")


if __name__ == "__main__":
    main()
