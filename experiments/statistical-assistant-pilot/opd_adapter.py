"""Adapter: run the FROZEN CGC4 look-ahead engine (experiments/cogniguard_cgc4/a_engine.py, unmodified) on the
frozen OULAD pilot instances (same 3 module-presentations, same roles, same 5 query orders).

Mapping (instance construction only, no engine change):
  unit         = one published cell (query) of the pilot's role query set
  type         = (agent = role index, options = (that single cell,))   -> each query has exactly one option
  witness W    = minimal subsets of <= 3 cells whose joint answers FAIL the pilot's safety check (individual count
                 derivable via row-space projection, or a nested cell pair differing by 1..K-1 students)
                 -> family is incomplete for derivations needing >= 4 cells; every final answered set is therefore
                 re-audited with the pilot's full check on all cells (violations reported)
  pooled=True  = all roles one coalition view (pilot "coalition");  pooled=False = per-role views (k = 1)
  q_hat        = uniform over types (each query arrives once in the real stream; the engine assumes i.i.d. q)
  H            = stream length; sequences = the pilot's 5 orders.
Policies (frozen names): CAPD_FIRST (= IMMEDIATE), A1 (gamma 0.5), MPC(d=2) [default: no deferral],
  OPT (exact DP under q_hat, defers) and exact hindsight DFS for the realised order — both only on a small
  sub-instance (16 most witness-involved queries per module-presentation).
Output: results/statistical-assistant-pilot/opd_adapter.json
"""
import importlib.util
import itertools
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_cgc4 import a_engine as AE   # noqa: E402  (frozen, unmodified)

spec = importlib.util.spec_from_file_location("pilot", HERE / "pilot.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
OUT = ROOT / "results" / "statistical-assistant-pilot"
SUB = 16


def unsafe(g, cellmap, keys):
    v = P.View(g)
    for k in keys[:-1]:
        v.add(k, cellmap[k])
    return not v.safe_with(keys[-1], cellmap[keys[-1]], cellmap)


def witnesses(g, cellmap, keys):
    idx = {k: i for i, k in enumerate(keys)}
    stud = {k: set(cellmap[k]) for k in keys}
    W, bad2 = [], set()
    for a, b in itertools.combinations(keys, 2):
        if stud[a] & stud[b] and unsafe(g, cellmap, [a, b]):
            W.append((1 << idx[a]) | (1 << idx[b]))
            bad2.add(frozenset((a, b)))
    for a, b, c in itertools.combinations(keys, 3):
        if any(frozenset(p) in bad2 for p in ((a, b), (a, c), (b, c))):
            continue
        if not (stud[a] & stud[b] or stud[a] & stud[c]) or not (stud[c] & (stud[a] | stud[b])):
            continue
        if unsafe(g, cellmap, [a, b, c]):
            W.append((1 << idx[a]) | (1 << idx[b]) | (1 << idx[c]))
    return W


def full_audit(g, cellmap, keys, mask):
    chosen = [k for i, k in enumerate(keys) if mask >> i & 1]
    v = P.View(g)
    for k in chosen:
        if not v.safe_with(k, cellmap[k], cellmap):
            return False
        v.add(k, cellmap[k])
    return True


def episode(inst, pol_kind, seq, seed, **kw):
    pol = AE.Policy(pol_kind, inst, inst.q, **kw)
    served, secs, state = AE.run_episode(inst, pol, seq, seed)
    return served, secs, state


def main():
    s = P.load()
    counts = s.groupby(["code_module", "code_presentation"]).apply(lambda g: len(P.tracker_pairs(g)))
    chosen = list(counts.sort_values(ascending=False).index[:3])
    rows, sub_rows, wstats = [], [], {}
    for m, p in chosen:
        g = s[(s.code_module == m) & (s.code_presentation == p)]
        cellmap = P.cells(g)
        R = P.roles_for(g, cellmap)
        roles = list(R)
        base = [(r, k) for r, ks in R.items() for k in ks]
        keys = sorted({k for _, k in base}, key=repr)
        t0 = time.perf_counter()
        W = witnesses(g, cellmap, keys)
        wstats[f"{m}-{p}"] = {"units": len(keys), "witnesses_le3": len(W), "secs": round(time.perf_counter() - t0, 1)}
        kidx = {k: i for i, k in enumerate(keys)}
        types = [(roles.index(r), (1 << kidx[k],)) for r, k in base]
        tidx = {(r, k): i for i, (r, k) in enumerate(base)}
        for pooled in (True, False):
            inst = AE.Instance(len(keys), W, types, [1 / len(types)] * len(types), len(types), N=len(roles), pooled=pooled)
            for seed in P.SEEDS:
                stream = base[:]
                random.Random(f"oulad-pilot/{m}{p}/{seed}").shuffle(stream)
                seq = [tidx[x] for x in stream]
                row = {"mp": f"{m}-{p}", "seed": seed, "view": "coalition" if pooled else "single"}
                for name, kind, kw in (("IMMEDIATE", "CAPD_FIRST", {}), ("A1", "A1", {"gamma": 0.5}),
                                       ("MPC2", "MPC", {"d": 2})):
                    served, secs, state = episode(inst, kind, seq, seed, **kw)
                    row[f"{name}_served"] = served
                    row[f"{name}_secs"] = round(secs, 2)
                    row[f"{name}_full_audit_ok"] = all(full_audit(g, cellmap, keys, K) for K in state)
                rows.append(row)
        # exact references on a small sub-instance (coalition view)
        deg = {k: sum(1 for w in W if w >> kidx[k] & 1) for k in keys}
        subk = sorted(keys, key=lambda k: -deg[k])[:SUB]
        sidx = {k: i for i, k in enumerate(subk)}
        subW = [sum(1 << sidx[keys[i]] for i in range(len(keys)) if w >> i & 1) for w in W
                if all(keys[i] in sidx for i in range(len(keys)) if w >> i & 1)]
        sbase = [(r, k) for r, k in base if k in sidx]
        stypes = [(roles.index(r), (1 << sidx[k],)) for r, k in sbase]
        st_idx = {(r, k): i for i, (r, k) in enumerate(sbase)}
        inst = AE.Instance(len(subk), subW, stypes, [1 / len(stypes)] * len(stypes), len(stypes), N=len(roles), pooled=True)
        for seed in P.SEEDS:
            stream = [x for x in base if x[1] in sidx]
            random.Random(f"oulad-pilot/{m}{p}/{seed}").shuffle(stream)
            seq = [st_idx[x] for x in stream]
            r = {"mp": f"{m}-{p}", "seed": seed, "sub_units": len(subk), "sub_witnesses": len(subW), "H": len(seq)}
            for name, kind, kw in (("IMMEDIATE", "CAPD_FIRST", {}), ("A1", "A1", {"gamma": 0.5}),
                                   ("MPC2", "MPC", {"d": 2}), ("OPT_qhat", "OPT", {})):
                served, secs, _ = episode(inst, kind, seq, seed, **kw)
                r[f"{name}_served"] = served
                r[f"{name}_secs"] = round(secs, 2)
            pol = AE.Policy("CAPD_FIRST", inst, inst.q)
            r["HINDSIGHT_exact_for_order"] = int(pol._dfs(inst.K0, seq, 0))
            sub_rows.append(r)
            print(r, flush=True)
    res = {"witness_family": wstats, "full_runs": rows, "sub_instance_exact": sub_rows}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "opd_adapter.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(wstats, indent=1))


if __name__ == "__main__":
    main()
