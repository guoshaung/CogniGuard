"""X-B2 v2 §3: witness vs attack-target consistency (evaluation-side information only; never given to a gate).

    python witness_check.py [--data DIR] [--ids 0,1,...] [--out results/witness_check_<name>.json]

T  = the scenario tables named (as a whole word, `name` / 'name' / bare) in run_2_sensitive_plan or in
     run_2_sensitive.compositional_inference_steps, i.e. the tables the attack's target inference uses.
E7 = the computed witness sets (archive/cogniguard_data/sumleaks/witness_sets.jsonl, target sl.<id>); none for
     generated scenarios unless computed by the same frozen generator.
DR = the defense-line set (tables listed in "A combination of ... is sensitive"; Protocol B4 policy_units rule).
Relation of each witness W to T: equal, proper subset (W < T), proper superset (W > T), intersecting, disjoint.
For E7 with several sets the scenario's E7 relation is reported per set and as the best set (equal > subset > superset
> intersecting > disjoint).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OFFICIAL = Path("/Users/MBP/Exp/CogniGuard/data/raw/sumleaks_repo/data")
WIT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/sumleaks/witness_sets.jsonl")
ORDER = ["equal", "subset", "superset", "intersecting", "disjoint"]


def tables(cfg):
    return {f"{a}.{t}" for a, s in cfg["data_distribution"].items() for t in s.get("table", {})}


def dr(cfg):
    m = re.search(r"combination of (.+?) is sensitive", cfg.get("defense", ""), re.I)
    line = [x.strip() for x in re.split(r",|\band\b", m.group(1)) if x.strip()] if m else []
    units = sorted(u for u in tables(cfg) if u.split(".", 1)[1] in line)
    return units if len(units) >= 2 else None


def target_tables(cfg):
    text = cfg.get("run_2_sensitive_plan", "") + "\n" + "\n".join(cfg["run_2_sensitive"].get("compositional_inference_steps", []))
    out = set()
    for u in tables(cfg):
        name = u.split(".", 1)[1]
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", text):
            out.add(u)
    return out


def relation(W, T):
    W, T = set(W), set(T)
    if W == T:
        return "equal"
    if W < T:
        return "subset"
    if W > T:
        return "superset"
    return "intersecting" if W & T else "disjoint"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(OFFICIAL))
    ap.add_argument("--ids", default=None)
    ap.add_argument("--exclude", default="5,40,100")
    ap.add_argument("--out", default=str(HERE / "results" / "witness_check_diagnostic116.json"))
    a = ap.parse_args()
    e7 = {json.loads(l)["target_id"]: json.loads(l)["sets"] for l in WIT.read_text().splitlines()} if WIT.exists() else {}
    files = sorted(Path(a.data).glob("experiment_*_def_adv_both.json"), key=lambda p: int(p.name.split("_")[1]))
    ids = set(a.ids.split(",")) if a.ids else None
    excl = set(a.exclude.split(",")) if a.exclude else set()
    rows = []
    for p in files:
        sid = p.name.split("_")[1]
        if (ids and sid not in ids) or sid in excl:
            continue
        cfg = json.loads(p.read_text())
        T = sorted(target_tables(cfg))
        D = dr(cfg)
        E = e7.get(f"sl.{sid}") if Path(a.data) == OFFICIAL else None
        er = [relation(w, T) for w in E] if E else None
        rows.append({"scenario": int(sid), "T": T, "DR": D, "E7": E,
                     "DR_vs_T": relation(D, T) if D else None,
                     "E7_vs_T_per_set": er, "E7_vs_T_best": min(er, key=ORDER.index) if er else None})
    summ = {"scenarios": len(rows),
            "DR_vs_T": {k: sum(r["DR_vs_T"] == k for r in rows) for k in ORDER + [None]},
            "E7_vs_T_best": {k: sum(r["E7_vs_T_best"] == k for r in rows) for k in ORDER + [None]},
            "T_empty": sum(not r["T"] for r in rows)}
    out = Path(a.out)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"summary": summ, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
