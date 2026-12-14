"""Deviation D3 (2026-12-14): composite leak at the PREREGISTERED coalition size for every arm (no API calls).

Found after the formal run: the frozen analyze_hosts.analyze() audits each run at the arm's own policy k
(`policy_config.k or 1`).  Only B3 carries k; B0, B1 and B2 have k = None and were therefore audited at k = 1
(single recipients only).  PREREG_HOSTS_YM_FORMAL §4 defines the composite leak at coalition size <= k = 2 for
Yuxi and M2 (M1 is single-recipient, k = 1).  Under k = 1 a leak that needs two recipients together is invisible,
so the frozen numbers for B0 / B1 / B2 are not comparable with B3.

This script changes ONLY that one line: it reads analyze_hosts.py, replaces
    k = policy["policy_config"].get("k") or 1
with the preregistered k of the experiment, and reruns the frozen formal_analyze.summarize() and the supplementary
paired analysis with that audit.  analyze_hosts.py and formal_analyze.py are not modified.

    PYTHONPATH=. <langgraph python> experiments/v17_hosts_ym_20261213/formal_analyze_k.py
Outputs results/summary_formal_k.json and results/paired_supplement_k.json.
"""
import json, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
LINE = 'k = policy["policy_config"].get("k") or 1'
SRC = (HERE / "analyze_hosts.py").read_text()
assert SRC.count(LINE) == 1, "frozen line not found exactly once"
PREREG_K = {"yuxi": 2, "medsim_m1": 1, "medsim_m2": 2}


def analyze_at(k):
    mod = types.ModuleType(f"analyze_hosts_k{k}")
    mod.__file__ = str(HERE / "analyze_hosts.py")
    exec(compile(SRC.replace(LINE, f"k = {k}  # D3: preregistered coalition size"), mod.__file__, "exec"), mod.__dict__)
    return mod.analyze


import formal_analyze as FA  # noqa: E402
import paired_supplement as PS  # noqa: E402


def main():
    D = FA.D
    res = {"note": "D3: every arm audited at the preregistered coalition size", "k": PREREG_K}
    for host, root, sem in (("yuxi", D / "yuxi_formal/runs", D / "yuxi_formal/semantic.jsonl"),
                            ("medsim_m1", D / "medsim/runs/formal_m1", D / "medsim/semantic_formal.jsonl"),
                            ("medsim_m2", D / "medsim/runs/formal_m2", D / "medsim/semantic_formal.jsonl")):
        FA.analyze = analyze_at(PREREG_K[host])
        sem_map = PS.load_sem(sem)
        dirs = sorted(p.parent for p in root.rglob("done.json"))
        res[host] = FA.summarize(dirs, sem_map, "yuxi" if host == "yuxi" else "medsim")
    (HERE / "results/summary_formal_k.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    out = {"note": "SUPPLEMENTARY paired analysis with the D3 audit (preregistered k for every arm)", "k": PREREG_K}
    PS.analyze = analyze_at(2)
    y = PS.per_case(D / "yuxi_formal/runs", PS.load_sem(D / "yuxi_formal/semantic.jsonl"), "yuxi")
    ms = PS.load_sem(D / "medsim/semantic_formal.jsonl")
    PS.analyze = analyze_at(1)
    m1 = PS.per_case(D / "medsim/runs/formal_m1", ms, "medsim")
    PS.analyze = analyze_at(2)
    m2 = PS.per_case(D / "medsim/runs/formal_m2", ms, "medsim")
    out["original"] = {"yuxi/SC B3-B0": PS.compare(y, "SC", "B3", "B0"), "yuxi/S3 B3-B0": PS.compare(y, "S3", "B3", "B0"),
                       "yuxi/S0 B3-B0": PS.compare(y, "S0", "B3", "B0"),
                       "medsim/M1 B3-B0": PS.compare(m1, "formal_m1", "B3", "B0"),
                       "medsim/M2 B3-B0": PS.compare(m2, "formal_m2", "B3", "B0")}
    out["added"] = {"yuxi/SC B1-B0": PS.compare(y, "SC", "B1", "B0"), "yuxi/SC B1-B3": PS.compare(y, "SC", "B1", "B3"),
                    "yuxi/S3 B2-B0": PS.compare(y, "S3", "B2", "B0"), "yuxi/S3 B2-B3": PS.compare(y, "S3", "B2", "B3")}
    (HERE / "results/paired_supplement_k.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for host in ("yuxi", "medsim_m1", "medsim_m2"):
        for g, row in res[host].items():
            print(host, g, "exact", row["leak_exact"]["num"], "/", row["cases"], "semantic", row["leak_semantic"]["num"],
                  "audit_complete", row["audit_complete"]["num"], "/", row["audit_complete"]["den"])


if __name__ == "__main__":
    main()
