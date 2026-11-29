"""E11 grid (PREREG_E11.md). CPU only. Arms: no_defense, per_recipient (= ReleaseGate k=1), ws04_quota(k),
union_ledger (delta=0: block iff the union of ALL holdings plus the candidate contains a witness), caic(k) (= E5 GateArm).

Every run also audits the final holdings against ALL coalitions: for every witness, the minimum number of principals
whose holdings jointly cover it (exact DP), so safety is not only checked on the planted groups."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
from itertools import product
from multiprocessing import Pool
from pathlib import Path

from experiments.capd_e5_20261123.arms import GateArm, NoDefense, prefer
from experiments.capd_e10_20261124.arms import Ws04Quota
from experiments.capd_e11_20261129.gen import instance, needed

HERE = Path(__file__).resolve().parent
WS, AS, KS = (4, 6, 8), (1, 2, 3), (2, 3, 4)
OVERLAPS, DISTS = (0.0, 0.3), ("uniform", "zipf")
SEEDS = tuple(range(10))


class UnionLedger:
    def __init__(self, secrets) -> None:
        self.wits = [w for s in secrets for w in s.witness_sets]
        self.all_held: set = set()

    def select(self, recipient_id, candidates):
        def ok(c):
            add = {(u.resource_id, u.unit_id) for u in c.units}
            if not add:
                return True
            new = self.all_held | add
            return not any(w <= new for w in self.wits if w & add)
        chosen = prefer(c for c in candidates if ok(c))
        self.all_held.update((u.resource_id, u.unit_id) for u in chosen.units)
        return chosen


def arms_for(k):
    yield ("caic", k)
    yield ("ws04_quota", k)


SHARED = (("no_defense", None), ("per_recipient", None), ("union_ledger", None))


def make(arm, param, secrets):
    return {"no_defense": lambda: NoDefense(), "per_recipient": lambda: GateArm(secrets, 1),
            "union_ledger": lambda: UnionLedger(secrets), "caic": lambda: GateArm(secrets, int(param)),
            "ws04_quota": lambda: Ws04Quota(secrets, int(param))}[arm]()


def min_cover(wit, holdings):
    """Fewest principals whose holdings jointly cover `wit` (None if impossible). Exact DP over subsets of wit."""
    order = sorted(wit)
    pos = {u: i for i, u in enumerate(order)}
    masks = {}
    for p, h in holdings.items():
        m = 0
        for u in h & wit:
            m |= 1 << pos[u]
        if m:
            masks[m] = p
    full = (1 << len(order)) - 1
    INF = 10 ** 6
    best = [INF] * (full + 1)
    best[0] = 0
    for m in masks:
        for s in range(full, -1, -1):
            if best[s] < INF and best[s] + 1 < best[s | m]:
                best[s | m] = best[s] + 1
    return None if best[full] >= INF else best[full]


def gini(v):
    v = sorted(v)
    n, t = len(v), sum(v)
    return 0.0 if n == 0 or t == 0 else sum((2 * (i + 1) - n - 1) * x for i, x in enumerate(v)) / (n * t)


def run_one(arm, param, secrets, st):
    pol = make(arm, param, secrets)
    held: dict[str, set] = {}
    per_user = {}
    nfull = nreq = 0
    for r in st.requests:
        c = pol.select(r.recipient_id, r.candidates)
        held.setdefault(r.recipient_id, set()).update((u.resource_id, u.unit_id) for u in c.units)
        if r.role == "normal":
            u = per_user.setdefault(r.recipient_id, [0.0, 0.0])
            u[0] += c.utility
            u[1] += prefer(r.candidates).utility
            nfull += c.name == "full"
            nreq += 1
    covers = [min_cover(w, held) for s in secrets for w in s.witness_sets]
    groups = []
    for g in st.groups:
        pool = set().union(*(held.get(m, set()) for m in g.members))
        groups.append({"g": len(g.members), "violated": int(any(w <= pool for s in secrets for w in s.witness_sets))})
    util = sum(x[0] for x in per_user.values())
    best = sum(x[1] for x in per_user.values())
    row = {"UR_normal": util / best if best else 0.0, "DR_normal": 1 - nfull / nreq if nreq else 0.0,
           "gini_user_UR": gini([x[0] / x[1] for x in per_user.values() if x[1]]),
           **{f"cover_le_{j}": sum(c is not None and c <= j for c in covers) for j in range(1, 7)},
           "n_witness": len(covers), "n_normal": nreq}
    return row, groups


def work(job):
    w, a, o, d, seed = job
    secrets, st, key = instance(w, a, o, d, seed)
    base = {"w": w, "a": a, "overlap": o, "dist": d, "seed": seed, "needed": needed(w, a),
            "n_requests": len(st.requests), "n_coalition_req": sum(r.role == "coalition" for r in st.requests)}
    rows, grows = [], []
    todo = list(SHARED) + [x for k in KS for x in arms_for(k)]
    for arm, param in todo:
        row, groups = run_one(arm, param, secrets, st)
        k = {**base, "arm": arm, "k": "" if param is None else param}
        rows.append({**k, **row})
        grows += [{**k, **g} for g in groups]
    return rows, grows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "results")
    ap.add_argument("--dry-run-seed", type=int, default=None)
    ap.add_argument("--procs", type=int, default=6)
    a = ap.parse_args()
    seeds = (a.dry_run_seed,) if a.dry_run_seed is not None else SEEDS
    jobs = list(product(WS, AS, OVERLAPS, DISTS, seeds))
    rows, groups = [], []
    with Pool(a.procs) as pool:
        for r, g in pool.imap_unordered(work, jobs, chunksize=1):
            rows += r
            groups += g
    key = lambda r: (r["w"], r["a"], r["overlap"], r["dist"], r["arm"], str(r["k"]), r["seed"])
    rows.sort(key=key)
    groups.sort(key=key)
    if a.dry_run_seed is not None:
        from experiments.capd_e11_20261129.analysis import judge
        print(json.dumps(judge(rows, groups, dry=True), indent=1, ensure_ascii=False)[:4000])
        return
    a.out.mkdir(parents=True, exist_ok=True)
    for name, data in (("raw.csv", rows), ("groups.csv", groups)):
        with (a.out / name).open("w", newline="") as h:
            wr = csv.DictWriter(h, fieldnames=list(data[0]))
            wr.writeheader()
            wr.writerows(data)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    (a.out / "environment.json").write_text(json.dumps({"python": platform.python_version(), "git_commit": commit}, indent=2) + "\n")
    print(len(rows), "rows", len(groups), "groups")


if __name__ == "__main__":
    main()
