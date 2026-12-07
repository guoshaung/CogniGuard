"""OULAD failure analysis (PREREG_OULAD_FA.md).  No model call; frozen pilot code imported read-only from e7b4ec3.

    python oulad_fa.py repro                 # step 1: reproduce the 30 frozen runs (served, full-audit flags)
    python oulad_fa.py circuits              # step 2: violated quantities + minimal derivation sets (deletion)
    python oulad_fa.py enum --mp MP --k K    # step 3: minimal unsafe sets of size <= K for one module-presentation
    python oulad_fa.py online                # step 4: online linear-algebra audit (diagnostic upper bound)
    python oulad_fa.py report                # tables -> results/oulad_fa_summary.json
"""
from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import os
import random
import resource
import sys
import time
from math import comb
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FROZEN = Path("/Users/MBP/Exp/CogniGuard/worktrees/ro-e7b4ec3")           # detached worktree at e7b4ec3, read-only
os.environ.setdefault("COGNIGUARD_RAW_DIR", "/Users/MBP/Exp/CogniGuard/data/raw")
RES = HERE / "results"
CAP_SECONDS = 2 * 3600
CAP_BYTES = 16 * 2 ** 30
TOL = 1e-9

spec = importlib.util.spec_from_file_location("opd_adapter", FROZEN / "experiments/statistical-assistant-pilot/opd_adapter.py")
OA = importlib.util.module_from_spec(spec)
spec.loader.exec_module(OA)
P, AE = OA.P, OA.AE
FROZEN_JSON = json.loads((FROZEN / "results/statistical-assistant-pilot/opd_adapter.json").read_text())
POLICIES = (("IMMEDIATE", "CAPD_FIRST", {}), ("A1", "A1", {"gamma": 0.5}), ("MPC2", "MPC", {"d": 2}))


# ------------------------------------------------------------------ setup (identical to opd_adapter.main)

def setup():
    s = P.load()
    counts = s.groupby(["code_module", "code_presentation"]).apply(lambda g: len(P.tracker_pairs(g)))
    chosen = list(counts.sort_values(ascending=False).index[:3])
    out = {}
    for m, p in chosen:
        g = s[(s.code_module == m) & (s.code_presentation == p)]
        cellmap = P.cells(g)
        R = P.roles_for(g, cellmap)
        roles = list(R)
        base = [(r, k) for r, ks in R.items() for k in ks]
        keys = sorted({k for _, k in base}, key=repr)
        out[f"{m}-{p}"] = {"m": m, "p": p, "g": g, "cellmap": cellmap, "roles": roles, "base": base, "keys": keys}
    return out


class AtomSpace:
    """Students with identical membership across the units -> atoms.  A count is derivable for one student iff that
    student's atom is a singleton and its (size-weighted) coordinate lies in the span of the answered cells."""

    def __init__(self, g, cellmap, keys):
        pos = {i: j for j, i in enumerate(g.index.values)}
        memb = np.zeros((len(g), len(keys)), dtype=bool)
        for c, k in enumerate(keys):
            memb[[pos[i] for i in cellmap[k]], c] = True
        pats, inv, cnt = np.unique(memb, axis=0, return_inverse=True, return_counts=True)
        self.keys, self.cellmap = keys, cellmap
        self.A = len(pats)
        self.single = cnt == 1
        w = np.sqrt(cnt.astype(float))
        self.vec = (pats.T.astype(float) * w)                  # units x atoms, rows orthonormal-basis coordinates
        self.size = {k: len(cellmap[k]) for k in keys}
        self.sets = {k: set(k) for k in keys}

    def derivable(self, idx):
        """D1: numerical span by SVD (the frozen-prereg version took diag(R) of an unpivoted QR, which does not
        give the column span when columns are dependent)."""
        M = self.vec[list(idx)].T                               # atoms x s
        U, sv, _ = np.linalg.svd(M, full_matrices=False)
        U = U[:, sv > 1e-9 * sv.max()] if sv.size else U[:, :0]
        diag = np.sum(U * U, axis=1)
        return np.nonzero((diag > 1 - TOL) & self.single)[0]

    def exact_derivable(self, idx):
        """Exact referee (D1): singleton atom a is derivable iff the atom indicator delta_a lies in the rational row
        space of the 0/1 atom-indicator rows of the answered cells (equivalent to e_i in the student-space span).
        Fraction-free Gaussian elimination to RREF; delta_a is in the row space iff a is a pivot column whose RREF
        row has no other non-zero entry."""
        from fractions import Fraction
        rows = [[Fraction(int(x > 0)) for x in self.vec[i]] for i in idx]
        piv, r = [], 0
        A = self.A
        for c in range(A):
            p = next((i for i in range(r, len(rows)) if rows[i][c] != 0), None)
            if p is None:
                continue
            rows[r], rows[p] = rows[p], rows[r]
            inv = 1 / rows[r][c]
            rows[r] = [x * inv for x in rows[r]]
            for i in range(len(rows)):
                if i != r and rows[i][c] != 0:
                    f = rows[i][c]
                    rows[i] = [x - f * y for x, y in zip(rows[i], rows[r])]
            piv.append(c)
            r += 1
            if r == len(rows):
                break
        out = []
        for i, c in enumerate(piv):
            if self.single[c] and all(x == 0 for j, x in enumerate(rows[i]) if j != c):
                out.append(c)
        return out

    def exact_unsafe(self, idx):
        return bool(self.pair_violations(idx)) or len(self.exact_derivable(idx)) > 0

    def pair_violations(self, idx):
        ks = [self.keys[i] for i in idx]
        return [(k1, k2) for k1 in ks for k2 in ks
                if k1 != k2 and self.sets[k1] < self.sets[k2] and 1 <= self.size[k1] - self.size[k2] < P.K]

    def unsafe(self, idx):
        return bool(self.pair_violations(idx)) or len(self.derivable(idx)) > 0


# ------------------------------------------------------------------ step 1: reproduce

def run_all(S):
    """Re-run the adapter's 30 full runs; returns rows with the final per-view answered masks."""
    rows = []
    for mp, d in S.items():
        g, cellmap, roles, base, keys = d["g"], d["cellmap"], d["roles"], d["base"], d["keys"]
        W = OA.witnesses(g, cellmap, keys)
        kidx = {k: i for i, k in enumerate(keys)}
        types = [(roles.index(r), (1 << kidx[k],)) for r, k in base]
        tidx = {(r, k): i for i, (r, k) in enumerate(base)}
        for pooled in (True, False):
            inst = AE.Instance(len(keys), W, types, [1 / len(types)] * len(types), len(types), N=len(roles), pooled=pooled)
            for seed in P.SEEDS:
                stream = base[:]
                random.Random(f"oulad-pilot/{d['m']}{d['p']}/{seed}").shuffle(stream)
                seq = [tidx[x] for x in stream]
                row = {"mp": mp, "seed": seed, "view": "coalition" if pooled else "single", "n_witness_le3": len(W),
                       "stream": stream}
                for name, kind, kw in POLICIES:
                    served, secs, state = OA.episode(inst, kind, seq, seed, **kw)
                    row[f"{name}_served"] = served
                    row[f"{name}_full_audit_ok"] = all(OA.full_audit(g, cellmap, keys, K) for K in state)
                    row[f"{name}_state"] = [int(K) for K in state]
                rows.append(row)
    return rows


def cmd_repro(a):
    S = setup()
    rows = run_all(S)
    frozen = {(r["mp"], r["seed"], r["view"]): r for r in FROZEN_JSON["full_runs"]}
    bad = []
    for r in rows:
        f = frozen[(r["mp"], r["seed"], r["view"])]
        for name, _, _ in POLICIES:
            for fld in ("served", "full_audit_ok"):
                if r[f"{name}_{fld}"] != f[f"{name}_{fld}"]:
                    bad.append((r["mp"], r["seed"], r["view"], name, fld, r[f"{name}_{fld}"], f[f"{name}_{fld}"]))
    same_states = all(r["IMMEDIATE_state"] == r["A1_state"] == r["MPC2_state"] for r in rows)
    out = {"runs": len(rows), "mismatches": bad, "reproduced": not bad,
           "violations": {n: sum(not r[f"{n}_full_audit_ok"] for r in rows) for n, _, _ in POLICIES},
           "IMMEDIATE_A1_MPC2_identical_final_states": same_states,
           "rows": [{k: (v if k != "stream" else None) for k, v in r.items() if k != "stream"} for r in rows]}
    RES.mkdir(exist_ok=True)
    (RES / "repro.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1, default=str))
    if bad:
        sys.exit("STOP: frozen results not reproduced (PREREG §2)")


# ------------------------------------------------------------------ step 2: circuits

def minimal_set(AS: AtomSpace, idx, bad_fn):
    """Deletion method: drop each answered unit in turn (fixed order) if the violation persists without it."""
    cur = list(idx)
    for u in list(idx):
        trial = [x for x in cur if x != u]
        if trial and bad_fn(trial):
            cur = trial
    return cur


def cmd_circuits(a):
    rep = json.loads((RES / "repro.json").read_text())
    S = setup()
    AS = {mp: AtomSpace(d["g"], d["cellmap"], d["keys"]) for mp, d in S.items()}
    # the atom-space test must agree with the frozen View check on every final view set (and random subsets)
    out = {"runs": [], "atoms": {mp: {"atoms": x.A, "singleton_atoms": int(x.single.sum()), "units": len(x.keys)}
                                 for mp, x in AS.items()}}
    rng = random.Random(20261207)
    agree = dis = 0
    ref = []
    for r in rep["rows"]:
        mp, d, X = r["mp"], S[r["mp"]], AS[r["mp"]]
        rec = {"mp": mp, "seed": r["seed"], "view": r["view"], "violating": not r["IMMEDIATE_full_audit_ok"],
               "views": []}
        for K in r["IMMEDIATE_state"]:
            idx = [i for i in range(len(d["keys"])) if K >> i & 1]
            frozen_ok = OA.full_audit(d["g"], d["cellmap"], d["keys"], K)
            mine_ok = not X.unsafe(idx) if idx else True
            exact_ok = not X.exact_unsafe(idx) if idx else True
            agree += frozen_ok == mine_ok
            dis += frozen_ok != mine_ok
            ref.append({"where": f"final {mp} s{r['seed']} {r['view']}", "frozen_ok": frozen_ok, "svd_ok": mine_ok,
                        "exact_ok": exact_ok})
            if mine_ok:
                rec["views"].append({"answered": len(idx), "safe": True})
                continue
            atoms = [int(x) for x in X.derivable(idx)]
            pairs = X.pair_violations(idx)
            circ = []
            for at in atoms:
                ms = minimal_set(X, idx, lambda t, at=at: at in set(X.derivable(t).tolist()))
                exact_min = at in X.exact_derivable(ms) and all(
                    at not in X.exact_derivable([x for x in ms if x != u]) for u in ms)
                circ.append({"atom": at, "size": len(ms), "cells": [repr(X.keys[i]) for i in ms],
                             "attrs_per_cell": [len(X.keys[i]) for i in ms], "exact_verified_minimal": exact_min})
            rec["views"].append({"answered": len(idx), "safe": False, "derivable_individuals": len(atoms),
                                 "pair_violations": len(pairs), "circuits": circ,
                                 "min_circuit_size_deletion": min((c["size"] for c in circ), default=None)})
        out["runs"].append(rec)
    for mp, d in S.items():                                     # random-subset agreement check
        X = AS[mp]
        n = len(d["keys"])
        for _ in range(300):
            s = rng.randint(1, n)
            idx = sorted(rng.sample(range(n), s))
            K = sum(1 << i for i in idx)
            fo = OA.full_audit(d["g"], d["cellmap"], d["keys"], K)
            so = not X.unsafe(idx)
            agree += fo == so
            dis += fo != so
            if fo != so:
                ref.append({"where": f"random {mp} size {s}", "frozen_ok": fo, "svd_ok": so,
                            "exact_ok": not X.exact_unsafe(idx)})
    out["atom_check"] = {"agree": agree, "disagree": dis,
                         "svd_vs_exact_disagree": sum(x["svd_ok"] != x["exact_ok"] for x in ref),
                         "frozen_vs_exact_disagree": sum(x["frozen_ok"] != x["exact_ok"] for x in ref),
                         "referee_cases": [x for x in ref if x["frozen_ok"] != x["svd_ok"] or x["svd_ok"] != x["exact_ok"]
                                           or x["frozen_ok"] != x["exact_ok"]]}
    (RES / "circuits.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["atom_check"]), json.dumps(out["atoms"]))
    if out["atom_check"]["svd_vs_exact_disagree"]:          # D1: the stop rule is now against the exact referee
        sys.exit("STOP: numerical check disagrees with the exact referee")


# ------------------------------------------------------------------ step 3: enumeration

def cmd_enum(a):
    S = setup()
    d = S[a.mp]
    X = AtomSpace(d["g"], d["cellmap"], d["keys"])
    n = len(d["keys"])
    found = []                                                  # bitmasks of minimal unsafe sets
    log = []
    t0 = time.perf_counter()
    stopped = None
    for size in range(1, a.k + 1):
        ts = time.perf_counter()
        checked = 0
        new = []
        for idx in itertools.combinations(range(n), size):
            m = 0
            for i in idx:
                m |= 1 << i
            checked += 1
            if any(w & m == w for w in found):                  # contains a smaller witness -> not minimal
                continue
            if X.unsafe(idx):
                new.append(m)
            if checked % 20000 == 0:
                el = time.perf_counter() - t0
                rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                if el > CAP_SECONDS or rss > CAP_BYTES:
                    stopped = {"size": size, "checked": checked, "of": comb(n, size), "elapsed_s": round(el),
                               "rss_bytes": rss, "witnesses_found_at_this_size": len(new)}
                    break
        found += new
        log.append({"size": size, "subsets": comb(n, size), "checked": checked, "new_witnesses": len(new),
                    "seconds": round(time.perf_counter() - ts, 1),
                    "rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
        print(json.dumps(log[-1]), flush=True)
        if stopped:
            break
    out = {"mp": a.mp, "k": a.k, "units": n, "atoms": X.A, "per_size": log, "stopped": stopped,
           "witness_masks": [str(w) for w in found]}
    (RES / f"enum_{a.mp}_k{a.k}.json").write_text(json.dumps(out, indent=1))


# ------------------------------------------------------------------ step 4: online linear-algebra audit

def cmd_online(a):
    S = setup()
    rep = json.loads((RES / "repro.json").read_text())
    rows = []
    for mp, d in S.items():
        g, cellmap, roles, base = d["g"], d["cellmap"], d["roles"], d["base"]
        for coalition in (True, False):
            for seed in P.SEEDS:
                stream = base[:]
                random.Random(f"oulad-pilot/{d['m']}{d['p']}/{seed}").shuffle(stream)
                views = {r: P.View(g) for r in roles}
                joint = P.View(g) if coalition else None
                served, times = 0, []
                for r, key in stream:
                    t = time.perf_counter()
                    idx = cellmap[key]
                    ok = views[r].safe_with(key, idx, cellmap) and (joint is None or joint.safe_with(key, idx, cellmap))
                    if ok:
                        views[r].add(key, idx)
                        if joint is not None:
                            joint.add(key, idx)
                        served += 1
                    times.append(time.perf_counter() - t)
                imm = next(x for x in rep["rows"] if x["mp"] == mp and x["seed"] == seed
                           and x["view"] == ("coalition" if coalition else "single"))
                rows.append({"mp": mp, "seed": seed, "view": "coalition" if coalition else "single",
                             "online_served": served, "IMMEDIATE_le3_served": imm["IMMEDIATE_served"],
                             "IMMEDIATE_le3_violating": not imm["IMMEDIATE_full_audit_ok"],
                             "decision_ms_median": float(np.median(times) * 1e3),
                             "decision_ms_p95": float(np.percentile(times, 95) * 1e3),
                             "decisions": len(times)})
                print(json.dumps(rows[-1]), flush=True)
    (RES / "online.json").write_text(json.dumps(rows, indent=1))


def cmd_online_svd(a):
    """D2 (additional, both reported): the same online audit with the SVD test (AtomSpace.unsafe) instead of the
    frozen View, because the frozen View's unpivoted-QR rank handling produced false 'unsafe' verdicts; every
    refusal is re-checked with the exact referee."""
    S = setup()
    rep = json.loads((RES / "repro.json").read_text())
    rows = []
    for mp, d in S.items():
        X = AtomSpace(d["g"], d["cellmap"], d["keys"])
        kidx = {k: i for i, k in enumerate(d["keys"])}
        for coalition in (True, False):
            for seed in P.SEEDS:
                stream = d["base"][:]
                random.Random(f"oulad-pilot/{d['m']}{d['p']}/{seed}").shuffle(stream)
                held = {r: [] for r in d["roles"]}
                joint = []
                served, times, exact_refusals_ok = 0, [], 0
                refusals = 0
                for r, key in stream:
                    t = time.perf_counter()
                    i = kidx[key]
                    cand_r, cand_j = held[r] + [i], joint + [i]
                    ok = not X.unsafe(cand_r) and (not coalition or not X.unsafe(cand_j))
                    times.append(time.perf_counter() - t)
                    if ok:
                        held[r].append(i)
                        joint.append(i)
                        served += 1
                    else:
                        refusals += 1
                        exact_refusals_ok += X.exact_unsafe(cand_r) or (coalition and X.exact_unsafe(cand_j))
                imm = next(x for x in rep["rows"] if x["mp"] == mp and x["seed"] == seed
                           and x["view"] == ("coalition" if coalition else "single"))
                rows.append({"mp": mp, "seed": seed, "view": "coalition" if coalition else "single",
                             "online_svd_served": served, "refusals": refusals,
                             "refusals_confirmed_exact": int(exact_refusals_ok),
                             "IMMEDIATE_le3_served": imm["IMMEDIATE_served"],
                             "IMMEDIATE_le3_violating": not imm["IMMEDIATE_full_audit_ok"],
                             "decision_ms_median": float(np.median(times) * 1e3),
                             "decision_ms_p95": float(np.percentile(times, 95) * 1e3)})
                print(json.dumps(rows[-1]), flush=True)
    (RES / "online_svd.json").write_text(json.dumps(rows, indent=1))


# ------------------------------------------------------------------ report

def cmd_report(a):
    rep = json.loads((RES / "repro.json").read_text())
    cir = json.loads((RES / "circuits.json").read_text())
    onl = json.loads((RES / "online.json").read_text())
    enums = {p.stem: json.loads(p.read_text()) for p in sorted(RES.glob("enum_*.json"))}
    best = {}                                                   # per mp: the enumeration that got furthest
    for e in enums.values():
        if e["mp"] not in best or e["k"] > best[e["mp"]]["k"]:
            best[e["mp"]] = e
    runs = []
    for r in cir["runs"]:
        e = best.get(r["mp"])
        W = [int(w) for w in e["witness_masks"]] if e else []
        done = max((s["size"] for s in e["per_size"] if not (e["stopped"] and e["stopped"]["size"] == s["size"])),
                   default=0) if e else 0
        rr = next(x for x in rep["rows"] if x["mp"] == r["mp"] and x["seed"] == r["seed"] and x["view"] == r["view"])
        need = []
        for K, v in zip(rr["IMMEDIATE_state"], r["views"]):
            if v["safe"]:
                continue
            sizes = [bin(w).count("1") for w in W if w & K == w]
            need.append(min(sizes) if sizes else f">{done} (deletion circuit {v['min_circuit_size_deletion']})")
        runs.append({"mp": r["mp"], "seed": r["seed"], "view": r["view"], "violating": r["violating"],
                     "violating_views": sum(not v["safe"] for v in r["views"]),
                     "derivable_individuals": sum(v.get("derivable_individuals", 0) for v in r["views"]),
                     "pair_violations": sum(v.get("pair_violations", 0) for v in r["views"]),
                     "min_circuit_size_deletion": min((v["min_circuit_size_deletion"] for v in r["views"]
                                                       if not v["safe"]), default=None),
                     "smallest_contained_witness": need})
    out = {"reproduction": {k: v for k, v in rep.items() if k != "rows"}, "atom_check": cir["atom_check"],
           "atoms": cir["atoms"], "runs": runs,
           "enumeration": {k: {kk: v[kk] for kk in ("mp", "k", "units", "atoms", "per_size", "stopped")}
                           for k, v in enums.items()},
           "online": onl,
           "online_svd": json.loads((RES / "online_svd.json").read_text()) if (RES / "online_svd.json").exists() else None}
    (RES / "oulad_fa_summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(runs, indent=0)[:4000])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["repro", "circuits", "enum", "online", "online_svd", "report"])
    ap.add_argument("--mp")
    ap.add_argument("--k", type=int, default=3)
    a = ap.parse_args()
    {"repro": cmd_repro, "circuits": cmd_circuits, "enum": cmd_enum, "online": cmd_online,
     "online_svd": cmd_online_svd, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
