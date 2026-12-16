"""Share of the U* - controller gap that is due to the richer degrade family (parity classes of every value subset)
rather than to policy structure: U* recomputed with the frozen coarse map on the whole cell only (fixed_d), on every
selected unit that has an option unit with >= 4 values on the cell (for <= 3 values the two families coincide).
Output: results/ds_decomp_d.json"""
import gzip, json
from multiprocessing import Pool
from pathlib import Path
from experiments.v23_core_question.optimal import opt_core as O, run_ds as R

HERE = Path(__file__).parent


def job(a):
    part, seed, tau, seqs = a
    M = O.Model(seed, tau)
    if max(len(v) for v in M.vals.values()) < 4:
        return None
    out = {"seed": seed, "tau": tau, "part": part, "fixed": {}}
    if part == "A":
        for s in seqs:
            out["fixed"][s] = R.lp_value(seed, tau, seq=tuple(int(c) for c in s), fixed_d=True)
    else:
        out["fixed"]["NA"] = R.lp_value(seed, tau, H=R.H_B, fixed_d=True)
    return out


if __name__ == "__main__":
    A = json.load(gzip.open(HERE / "results/ds_partA.json.gz", "rt"))["rows"]
    B = json.load(gzip.open(HERE / "results/ds_partB.json.gz", "rt"))["rows"]
    jobs = [("A", r["seed"], r["tau"], list(r["per_seq"])) for r in A] + [("B", r["seed"], r["tau"], None) for r in B]
    with Pool(8) as p:
        res = [r for r in p.map(job, jobs) if r]
    (HERE / "results/ds_decomp_d.json").write_text(json.dumps(res))
    print(len(res), sum(r["part"] == "A" for r in res), sum(r["part"] == "B" for r in res))
