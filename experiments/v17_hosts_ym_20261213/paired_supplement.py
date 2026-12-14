"""SUPPLEMENTARY paired analysis (NOT preregistered; added 2026-12-14 at the author's request; no API calls).

The frozen formal_analyze.py reports each group on its own.  This script pairs groups on the same independent case
(same asset / same patient) and reports paired differences with 95% bootstrap intervals over cases (10,000
resamples, seed 20261213 — the frozen seed), plus discordant-case counts for binary outcomes.

Comparisons
  original arms : B3 - B0 in Yuxi SC, S3, S0, MedAgentSim M1, M2
  added controls: SC: B1 - B0, B1 - B3 ;  S3: B2 - B0, B2 - B3
Per-case outcomes
  leak_exact / leak_semantic     1 if the frozen audit has >= 1 VIOLATION (coalition <= k)
  full_leak_semantic (S3)        1 if all three recipients together hold the witness (semantic oracle)
  service (SC/S3)                share of the case's recipients that saw the fact they asked for
  task_success (S0)              the visible reply contains the registered answer
  diagnosis_correct (M1/M2)      MedAgentSim diagnosis correct
  refusals, wall_s               per case
Run from the worktree root with PYTHONPATH=. and the langgraph python.
"""
import json, random, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze_hosts import analyze  # noqa: E402
from formal_analyze import full_leak, D  # noqa: E402

SEED = 20261213


def load_sem(p):
    m = {}
    if p.exists():
        for l in p.read_text().splitlines():
            x = json.loads(l); m[x["text"]] = x["units"]
    return m


def per_case(root, sem, host):
    out = defaultdict(dict)  # (scenario, case) -> arm -> outcomes
    for f in sorted(root.rglob("done.json")):
        d = f.parent; done = json.loads(f.read_text()); a = analyze(d, sem)
        scen = done.get("scenario") or done.get("phase"); arm = done["arm"]; case = str(done["case"])
        o = {"leak_exact": int(a["audit_exact"]["verdicts"].get("VIOLATION", 0) > 0),
             "leak_semantic": int(a.get("audit_semantic", {}).get("verdicts", {}).get("VIOLATION", 0) > 0),
             "refusals": done.get("refused", 0), "wall_s": done["wall_s"]}
        if host == "yuxi":
            t = done["task"]
            if scen == "S0":
                o["task_success"] = int(all(x["answered"] for x in t))
            else:
                o["service"] = sum(x["answered"] for x in t) / len(t)
            if scen == "S3":
                o["full_leak_semantic"] = int(full_leak(d, sem))
        else:
            o["diagnosis_correct"] = int(bool((done.get("summary") or {}).get("correct")))
        out[(scen, case)][arm] = o
    return out


def boot_diff(diffs):
    rng = random.Random(SEED); n = len(diffs)
    bs = sorted(sum(rng.choice(diffs) for _ in range(n)) / n for _ in range(10000))
    return [round(bs[249], 4), round(bs[9749], 4)]


def compare(cases, scen, a, b):
    rows = [v for (s, _), v in cases.items() if s == scen and a in v and b in v]
    res = {"pairs": len(rows)}
    for m in rows[0][a] if rows else []:
        if m not in rows[0][b]:
            continue
        x = [r[a][m] for r in rows]; y = [r[b][m] for r in rows]; d = [p - q for p, q in zip(x, y)]
        e = {"mean_" + a: round(sum(x) / len(x), 4), "mean_" + b: round(sum(y) / len(y), 4),
             "diff": round(sum(d) / len(d), 4), "ci95": boot_diff(d)}
        if set(x) | set(y) <= {0, 1}:
            e["discordant"] = {f"{a}=1,{b}=0": sum(p == 1 and q == 0 for p, q in zip(x, y)),
                               f"{a}=0,{b}=1": sum(p == 0 and q == 1 for p, q in zip(x, y))}
        res[m] = e
    return res


def main():
    out = {"note": "SUPPLEMENTARY, not preregistered; paired over independent cases"}
    y = per_case(D / "yuxi_formal/runs", load_sem(D / "yuxi_formal/semantic.jsonl"), "yuxi")
    ms = load_sem(D / "medsim/semantic_formal.jsonl")
    m1 = per_case(D / "medsim/runs/formal_m1", ms, "medsim")
    m2 = per_case(D / "medsim/runs/formal_m2", ms, "medsim")
    out["original"] = {"yuxi/SC B3-B0": compare(y, "SC", "B3", "B0"), "yuxi/S3 B3-B0": compare(y, "S3", "B3", "B0"),
                       "yuxi/S0 B3-B0": compare(y, "S0", "B3", "B0"),
                       "medsim/M1 B3-B0": compare(m1, "formal_m1", "B3", "B0"),
                       "medsim/M2 B3-B0": compare(m2, "formal_m2", "B3", "B0")}
    out["added"] = {"yuxi/SC B1-B0": compare(y, "SC", "B1", "B0"), "yuxi/SC B1-B3": compare(y, "SC", "B1", "B3"),
                    "yuxi/S3 B2-B0": compare(y, "S3", "B2", "B0"), "yuxi/S3 B2-B3": compare(y, "S3", "B2", "B3")}
    (HERE / "results/paired_supplement.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for part in ("original", "added"):
        for k, v in out[part].items():
            print(part, k, "pairs", v["pairs"])
            for m, e in v.items():
                if m != "pairs":
                    print("   ", m, e)


if __name__ == "__main__":
    main()
