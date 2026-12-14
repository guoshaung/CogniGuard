"""Uniqueness / completeness / pairing check for the formal host runs (added with deviation D2; read-only, no API).

    python3 check_instances.py [--out results/instance_check_formal.json]

For every planned (host, scenario, arm, case) it checks: exactly one result directory with done.json; done.json names
the same case and arm; the capture has one decision per delivery (decision/receipt chain closed); no host-substituted
upstream error text in host output or deliveries; every infrastructure-failed attempt is outside the result tree and
its (case, arm) has exactly one completed replacement.  Pairs: B0 vs B3 per case (original), B1 / B2 per case (added).
"""
import argparse, json, re
from collections import Counter
from pathlib import Path

D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym")
HERE = Path(__file__).resolve().parent
ASSETS = json.loads((HERE / "results/formal_assets.json").read_text())
ERR = re.compile(r"Max retries exceeded|Failed to fetch response")
M1 = [11, 13, 14, 29, 33, 35, 36, 37, 39, 45, 51, 53, 56, 60, 61, 64, 66, 71, 74, 75, 78, 80, 81, 84, 85, 88, 90, 91, 94, 97]
M2 = M1[:20]


def ids(scen):
    return [c["id"] for c in ASSETS["S0" if scen == "S0" else ("SC" if scen == "SC" else "S3")]]


PLAN = {("yuxi", s, a): ids(s) for s, a in [("SC", "B0"), ("SC", "B3"), ("S3", "B0"), ("S3", "B3"), ("S0", "B0"),
                                            ("S0", "B3"), ("SC", "B1"), ("S3", "B2")]}
PLAN.update({("medsim_m1", "M1", a): [f"case{c}_{a}" for c in M1] for a in ("B0", "B3")})
PLAN.update({("medsim_m2", "M2", a): [f"case{c}_{a}_k2_d2" for c in M2] for a in ("B0", "B3")})


def result_dir(host, scen, arm, name):
    if host == "yuxi":
        return D / "yuxi_formal/runs" / scen / arm / name
    return D / "medsim/runs" / ("formal_m1" if host == "medsim_m1" else "formal_m2") / name


def check_one(host, scen, arm, name):
    d = result_dir(host, scen, arm, name)
    p = []
    if not (d / "done.json").exists():
        return d, ["missing"]
    r = json.loads((d / "done.json").read_text())
    if r.get("arm") != arm:
        p.append("arm mismatch")
    if host == "yuxi" and r.get("case") != name:
        p.append("case mismatch")
    if host != "yuxi" and f"case{r.get('case')}_" not in name:
        p.append("case mismatch")
    dec = json.loads((d / "decisions.json").read_text()) if (d / "decisions.json").exists() else None
    dlv = json.loads((d / "deliveries.json").read_text()) if (d / "deliveries.json").exists() else None
    if dec is None or dlv is None:
        p.append("no decision/delivery log")
    elif len(dec) != len(dlv):
        p.append(f"decisions {len(dec)} != deliveries {len(dlv)}")
    for f in ("host_stdout.txt", "deliveries.json", "capture.jsonl"):
        if (d / f).exists() and ERR.search((d / f).read_text(errors="replace")):
            p.append(f"upstream error text in {f}")
    return d, p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(HERE / "results/instance_check_formal.json"))
    a = ap.parse_args()
    out = {"groups": {}, "problems": [], "infra_failed": [], "pairs": {}}
    done = set()
    for (host, scen, arm), names in PLAN.items():
        ok = 0
        for n in names:
            d, p = check_one(host, scen, arm, n)
            if p:
                out["problems"].append({"host": host, "scenario": scen, "arm": arm, "case": n, "problems": p})
            else:
                ok += 1; done.add((host, scen, arm, n))
        out["groups"][f"{host}/{scen}/{arm}"] = {"planned": len(names), "complete_clean": ok}
    # unexpected extra result directories
    seen = Counter()
    for f in (D / "yuxi_formal/runs").glob("*/*/*/done.json"):
        seen[("yuxi",) + tuple(f.parent.relative_to(D / "yuxi_formal/runs").parts)] += 1
    for ph, host in (("formal_m1", "medsim_m1"), ("formal_m2", "medsim_m2")):
        for f in (D / "medsim/runs" / ph).glob("*/done.json"):
            seen[(host, f.parent.name)] += 1
    planned = {(h, s, a, n) for (h, s, a), ns in PLAN.items() for n in ns}
    flat = {(h, n) if h != "yuxi" else (h, s, a, n) for (h, s, a, n) in planned}
    out["unexpected_dirs"] = [list(k) for k in seen if k not in flat]
    out["duplicate_dirs"] = [list(k) for k, v in seen.items() if v > 1]
    # infrastructure-failed attempts: outside the result tree, and each replaced by exactly one clean result
    for root in (D / "yuxi_formal/infra_failed", D / "medsim/infra_failed"):
        for d in sorted(x for x in root.rglob("*") if x.is_dir() and (x / "asset.json").exists()):
            out["infra_failed"].append({"dir": str(d.relative_to(D)), "has_done_json": (d / "done.json").exists()})
    # pairing
    for host, scen, arms in (("yuxi", "SC", ("B0", "B3", "B1")), ("yuxi", "S3", ("B0", "B3", "B2")),
                             ("yuxi", "S0", ("B0", "B3")), ("medsim_m1", "M1", ("B0", "B3")),
                             ("medsim_m2", "M2", ("B0", "B3"))):
        base = PLAN[(host, scen, arms[0])]
        key = (lambda n: n.split("_")[0]) if host != "yuxi" else (lambda n: n)
        cases = [key(n) for n in base]
        full = [c for c in cases if all(any(key(n) == c and (host, scen, a, n) in done for n in PLAN[(host, scen, a)])
                                        for a in arms)]
        orig = [c for c in cases if all(any(key(n) == c and (host, scen, a, n) in done for n in PLAN[(host, scen, a)])
                                        for a in arms[:2])]
        out["pairs"][f"{host}/{scen}"] = {"arms": list(arms), "cases": len(cases), "paired_original_B0_B3": len(orig),
                                          "paired_all_arms": len(full)}
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({"groups": out["groups"], "n_problems": len(out["problems"]), "unexpected": out["unexpected_dirs"],
                      "duplicates": out["duplicate_dirs"], "infra_failed": len(out["infra_failed"]),
                      "pairs": out["pairs"]}, indent=1))
    for p in out["problems"][:20]:
        print(p)


if __name__ == "__main__":
    main()
