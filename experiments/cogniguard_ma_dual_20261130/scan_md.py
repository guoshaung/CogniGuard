"""Pre-freeze positive control outside the formal seed range: does the old md.py logic (MD_IMM) produce real
violations in the exact audit? Seeds 300020-300199 (formal range is 200000-200399)."""
import json
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_ma_dual_20261130 import ma

HERE = Path(__file__).parent


def one(seed):
    r = ma.run(seed, arms=("MD_IMM",))
    if r is None:
        return None
    out = []
    for tau, a in r["res"].items():
        for e, p in enumerate(a["MD_IMM"]["per_episode"]):
            for v, s in p["audit"].items():
                if s["viol"]:
                    out.append({"seed": seed, "tau": tau, "episode": e, "view": v, "viol": s["viol"],
                                "max_excess": s["max_excess"], "structure": r["name"]})
    return {"seed": seed, "viol": out}


if __name__ == "__main__":
    with Pool(8) as pool:
        rows = [x for x in pool.imap_unordered(one, range(300020, 300200), chunksize=1) if x]
    v = [x for r in rows for x in r["viol"]]
    res = {"instances": len(rows), "instances_with_violation": len({x["seed"] for x in v}),
           "violating_view_episodes": len(v), "max_excess": max((x["max_excess"] for x in v), default=0.0),
           "examples": v[:10]}
    (HERE / "results" / "scan_md_control.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
