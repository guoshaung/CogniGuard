"""OULAD statistical-assistant minimal pilot (no core-algorithm change, small scale).

REAL data : OULAD studentInfo.csv (Kuzilek et al. 2017, CC BY 4.0), 32,593 rows; field audit reused from
            experiments/mmfopda_gate0_oulad_20261113/FIELD_TABLE.md. Read directly; no processed copy is written.
ASSUMPTIONS (constructed, stated in the report):
  A1 protected attribute: passed = final_result in {Pass, Distinction}; each student's value is confidential.
  A2 release format of an aggregate query (cell): n and number passed; variants EXACT, PCT1 (pass rate rounded to
     a whole percent), ROUND5 (n and count rounded to the nearest 5).
  A3 static rule: a cell is published iff n >= K (K = 5).
  A4 attacker knows which students fall in a cell (roster / attribute knowledge) but not their outcomes.
  A5 prior: outcomes i.i.d. Bernoulli within a module-presentation (exchangeable). Posterior of a student in a group
     whose pass-count S of size r is exactly known is S/r.
  A6 roles and query streams (part 3) are constructed: module lead, two regional tutors, disability support.
Decision rules re-implemented here for this setting (the frozen ma_d1 engine uses an Eedi-specific instance format):
  CAIC  : refuse if the answered set of a view (+ new query) makes the pass count of any group of 1..K-1 students
          derivable: individuals via the row-space projection diagonal (exact), groups 2..K-1 via cell differences
          (pairwise only, a stated under-approximation).
  PROB  : refuse if some student's posterior max(P(pass), P(fail)) >= tau (evaluated in part 2 on tracker pairs and
          homogeneous cells, where the posterior is exact under A5).
  IMMEDIATE : answer every arriving query that is safe now.
  LOOKAHEAD : pilot heuristic with knowledge of the remaining query set (not order): answer a safe query only if
              answering it makes at most one still-pending query (sharing an attribute) unsafe. NOT the frozen OPD code.
  OFFLINE   : best order found by min-conflict-degree greedy with the whole sequence known (reference only).
Outputs (counts only, no student-level rows): results/statistical-assistant-pilot/pilot.json
"""
import itertools
import json
import math
import os
import random
from pathlib import Path

import numpy as np
import pandas as pd

WS = Path(__file__).resolve().parents[3]
RAW = Path(os.environ.get("COGNIGUARD_RAW_DIR", WS / "data" / "raw")) / "oulad" / "extracted"
OUT = Path(__file__).resolve().parents[2] / "results" / "statistical-assistant-pilot"
ATTRS = ["gender", "region", "highest_education", "imd_band", "age_band", "disability"]
K = 5
TAUS = (0.75, 0.9)
SEEDS = range(5)


def load():
    s = pd.read_csv(RAW / "studentInfo.csv")
    s["passed"] = s.final_result.isin(["Pass", "Distinction"]).astype(int)
    s["imd_band"] = s.imd_band.fillna("missing")
    return s


def cells(g):
    """All published 1- and 2-attribute cells of one module-presentation: key -> index array."""
    out = {}
    for a in ATTRS:
        for va, ga in g.groupby(a):
            if len(ga) >= K:
                out[((a, va),)] = ga.index.values
    for a, b in itertools.combinations(ATTRS, 2):
        for (va, vb), gab in g.groupby([a, b]):
            if len(gab) >= K:
                out[((a, va), (b, vb))] = gab.index.values
    return out


def tracker_pairs(g):
    res = []
    for a in ATTRS:
        for va, ga in g.groupby(a):
            if len(ga) < K:
                continue
            for b in ATTRS:
                if b == a:
                    continue
                for vb, gab in ga.groupby(b):
                    rest = len(ga) - len(gab)
                    if len(gab) >= K and 1 <= rest < K:
                        idx = np.setdiff1d(ga.index.values, gab.index.values)
                        res.append({"A": ((a, va),), "AB": tuple(sorted(((a, va), (b, vb)))), "rest_idx": idx,
                                    "nA": len(ga), "nAB": len(gab), "cA": int(ga.passed.sum()),
                                    "cAB": int(gab.passed.sum())})
    return res


# ---------- part 1: reconstruction from released statistics ----------
def round_to(x, m):
    return int(m * math.floor(x / m + 0.5))


def feasible_counts_pct(n, pct):
    return [c for c in range(n + 1) if round(100 * c / n) == pct]


def part1(s):
    rows = []
    for (m, p), g in s.groupby(["code_module", "code_presentation"]):
        for t in tracker_pairs(g):
            r = len(t["rest_idx"])
            truth = int(s.loc[t["rest_idx"], "passed"].sum())
            exact = t["cA"] - t["cAB"]
            fa = feasible_counts_pct(t["nA"], round(100 * t["cA"] / t["nA"]))
            fb = feasible_counts_pct(t["nAB"], round(100 * t["cAB"] / t["nAB"]))
            pct_vals = sorted({x - y for x in fa for y in fb if 0 <= x - y <= r})
            nA5, nAB5 = round_to(t["nA"], 5), round_to(t["nAB"], 5)
            cA5, cAB5 = round_to(t["cA"], 5), round_to(t["cAB"], 5)
            r5 = [x - y for x in range(max(K, nA5 - 2), nA5 + 3) for y in range(max(K, nAB5 - 2), nAB5 + 3)
                  if 1 <= x - y < K]
            s5 = sorted({ca - cb for ca in range(max(0, cA5 - 2), cA5 + 3) for cb in range(max(0, cAB5 - 2), cAB5 + 3)
                         if 0 <= ca - cb <= max(r5 or [0])})
            rows.append({"r": r, "truth": truth, "exact_ok": exact == truth,
                         "pct1_unique": len(pct_vals) == 1, "pct1_ok": pct_vals == [truth],
                         "round5_unique": len(s5) == 1 and len(set(r5)) == 1})
    df = pd.DataFrame(rows)
    one = df[df.r == 1]
    return {"pairs": len(df), "pairs_r1": len(one),
            "EXACT_reconstructed_r1": int(one.exact_ok.sum()),
            "EXACT_reconstructed_all_groups": int(df.exact_ok.sum()),
            "PCT1_uniquely_reconstructed_r1": int(one.pct1_ok.sum()),
            "ROUND5_uniquely_reconstructed_r1": int(one.round5_unique.sum()),
            "r1_outcome_split_passed/not": [int(one.truth.sum()), int(len(one) - one.truth.sum())]}, df


# ---------- part 2: CAIC vs probabilistic constraint on released statistics ----------
def part2(s, df1):
    out = {"tracker_pairs": len(df1)}
    for tau in TAUS:
        post = df1.truth / df1.r
        prob_blocks = (np.maximum(post, 1 - post) >= tau)
        out[f"tau={tau}"] = {
            "CAIC_blocks": len(df1),                        # SDC rule: every derivable group of 1..4 is forbidden
            "PROB_blocks": int(prob_blocks.sum()),
            "CAIC_only_(prob_allows)": int((~prob_blocks).sum()),
            "CAIC_only_by_r": df1[~prob_blocks].r.value_counts().sort_index().to_dict()}
    # homogeneous published cells: every member's outcome revealed by ONE allowed cell (no composition needed)
    homo = 0
    total = 0
    for (m, p), g in s.groupby(["code_module", "code_presentation"]):
        for key, idx in cells(g).items():
            total += 1
            c = g.loc[idx, "passed"].sum()
            homo += c in (0, len(idx))
    out["published_cells_1and2attr"] = total
    out["homogeneous_published_cells_(PROB_only_blocks)"] = homo
    return out


# ---------- part 3: sequential service, future conflicts, IMMEDIATE vs LOOKAHEAD ----------
class View:
    def __init__(self, g):
        self.pos = {i: j for j, i in enumerate(g.index.values)}
        self.n = len(g)
        self.rows = []
        self.keys = []

    def vec(self, idx):
        v = np.zeros(self.n)
        v[[self.pos[i] for i in idx]] = 1.0
        return v

    def safe_with(self, key, idx, cellmap):
        rows = self.rows + [self.vec(idx)]
        M = np.array(rows).T                              # n x m
        q, _ = np.linalg.qr(M)
        rank = np.linalg.matrix_rank(M)
        q = q[:, :rank] if rank < q.shape[1] else q
        if np.any(np.sum(q * q, axis=1) > 1 - 1e-9):      # some individual count derivable
            return False
        keys = self.keys + [key]
        for k1 in keys:                                   # pairwise group-level differences 2..K-1
            for k2 in keys:
                if k1 != k2 and set(k1) < set(k2):
                    if 1 <= len(cellmap[k1]) - len(cellmap[k2]) < K:
                        return False
        return True

    def add(self, key, idx):
        self.rows.append(self.vec(idx))
        self.keys.append(key)


def roles_for(g, cellmap):
    regions = g.region.value_counts().index[:2]
    R = {"module_lead": [k for k in cellmap if len(k) == 1]}
    for i, reg in enumerate(regions):
        R[f"tutor_{i}"] = [k for k in cellmap if ("region", reg) in k]
    R["support"] = [k for k in cellmap if ("disability", "Y") in k]
    return R


def run_policy(g, cellmap, stream, policy, coalition):
    reqs = sorted({r for r, _ in stream})
    views = {r: View(g) for r in reqs}
    joint = View(g) if coalition else None
    answered = 0
    blocked_later = 0
    refused = []
    for t, (r, key) in enumerate(stream):
        idx = cellmap[key]
        safe = views[r].safe_with(key, idx, cellmap) and (joint is None or joint.safe_with(key, idx, cellmap))
        if safe and policy == "LOOKAHEAD":
            ka = {a for a, _ in key}
            pend = [(r2, k2) for r2, k2 in stream[t + 1:] if ka & {a for a, _ in k2}]   # only queries sharing an attribute
            cost = 0
            for r2, k2 in pend:
                v2 = views[r2]
                if (r2 == r and v2.safe_with(k2, cellmap[k2], cellmap)
                        and not _safe_after(v2, key, idx, k2, cellmap)):
                    cost += 1
                elif joint is not None and joint.safe_with(k2, cellmap[k2], cellmap) \
                        and not _safe_after(joint, key, idx, k2, cellmap):
                    cost += 1
                if cost > 1:
                    break
            if cost > 1:
                safe = False
                blocked_later += 1
        if safe:
            views[r].add(key, idx)
            if joint is not None:
                joint.add(key, idx)
            answered += 1
        else:
            refused.append([t, r, [list(kv) for kv in key]])
    run_policy.last_refused = refused
    return answered, blocked_later


def _safe_after(view, key, idx, k2, cellmap):
    tmp = View.__new__(View)
    tmp.pos, tmp.n, tmp.rows, tmp.keys = view.pos, view.n, view.rows + [view.vec(idx)], view.keys + [key]
    return tmp.safe_with(k2, cellmap[k2], cellmap)


def static_leak(g, cellmap, stream):
    v = View(g)
    for _, key in stream:
        v.add(key, cellmap[key])
    M = np.array(v.rows).T
    q, _ = np.linalg.qr(M)
    rank = np.linalg.matrix_rank(M)
    q = q[:, :rank]
    return int(np.sum(np.sum(q * q, axis=1) > 1 - 1e-9))


def part3(s):
    counts = s.groupby(["code_module", "code_presentation"]).apply(lambda g: len(tracker_pairs(g)))
    chosen = list(counts.sort_values(ascending=False).index[:3])
    res = {"module_presentations": [f"{m}-{p}" for m, p in chosen], "seeds": len(SEEDS), "rows": []}
    for m, p in chosen:
        g = s[(s.code_module == m) & (s.code_presentation == p)]
        cellmap = cells(g)
        R = roles_for(g, cellmap)
        base = [(r, k) for r, ks in R.items() for k in ks]
        for seed in SEEDS:
            stream = base[:]
            random.Random(f"oulad-pilot/{m}{p}/{seed}").shuffle(stream)
            row = {"mp": f"{m}-{p}", "seed": seed, "queries": len(stream),
                   "STATIC_answered": len(stream),
                   "STATIC_individuals_derivable_by_coalition": static_leak(g, cellmap, stream)}
            for coal in (False, True):
                tag = "coalition" if coal else "single"
                for pol in ("IMMEDIATE", "LOOKAHEAD"):
                    a, b = run_policy(g, cellmap, stream, pol, coal)
                    row[f"{pol}_{tag}_answered"] = a
                    row[f"{pol}_{tag}_refused"] = json.dumps(run_policy.last_refused, default=str)
                    if pol == "LOOKAHEAD":
                        row[f"LOOKAHEAD_{tag}_withheld_for_future"] = b
            order = sorted(stream, key=lambda rk: sum(
                1 for k2 in cellmap if (set(rk[1]) < set(k2) or set(k2) < set(rk[1]))
                and 1 <= abs(len(cellmap[rk[1]]) - len(cellmap[k2])) < K))
            row["OFFLINE_mindegree_coalition_answered"] = run_policy(g, cellmap, order, "IMMEDIATE", True)[0]
            res["rows"].append(row)
    df = pd.DataFrame(res["rows"])
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "pilot_runs.csv", index=False)                       # per-run rows incl. refused queries
    num = df[[c for c in df.columns if not c.endswith("_refused")]]
    res["summary"] = num.drop(columns=["seed"]).groupby("mp").mean().round(2).to_dict(orient="index")
    lt = df.LOOKAHEAD_coalition_answered - df.IMMEDIATE_coalition_answered
    res["LOOKAHEAD_minus_IMMEDIATE_coalition"] = {"mean": round(float(lt.mean()), 2), "min": int(lt.min()),
                                                  "max": int(lt.max()), "runs_positive": int((lt > 0).sum()),
                                                  "runs_negative": int((lt < 0).sum()), "runs": len(lt)}
    del res["rows"]
    return res


# ---------- part 4: differential-privacy reference on the r=1 tracker pairs ----------
def part4(df1, rng=np.random.default_rng(7)):
    one = df1[df1.r == 1]
    out = {}
    for eps in (0.1, 0.5, 1.0):
        trials = 2000
        ok = 0
        for _, row in one.iterrows():
            noise = rng.laplace(0, 1 / eps, size=(trials, 2))
            est = (row.truth + noise[:, 0] - noise[:, 1])
            ok += np.mean((est >= 0.5) == bool(row.truth))
        mae = float(np.mean(np.abs(rng.laplace(0, 1 / eps, size=100000))))
        out[f"eps_per_query={eps}"] = {"r1_outcome_guess_accuracy_from_2_noisy_counts": round(ok / len(one), 3),
                                       "mean_abs_count_error": round(mae, 2)}
    return out


def main():
    s = load()
    p1, df1 = part1(s)
    res = {"data": {"source": "OULAD studentInfo.csv (real)", "rows": len(s), "K": K,
                    "pass_rate": round(float(s.passed.mean()), 3)},
           "part1_reconstruction": p1, "part2_caic_vs_prob": part2(s, df1),
           "part3_sequential_service": part3(s), "part4_dp_reference": part4(df1)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pilot.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str) + "\n")
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
