"""Analysis for PROTOCOL_REP0_SUPP.md.  Usage: analyze_rep0_supp.py <runs dir> [--out analysis.json]

Step 1: the frozen analyze_openmaic.py runs unchanged on <runs dir>, with two runtime guards only
  - SQLite ledgers opened read only (the frozen load() opens them read-write, which can write WAL files);
  - the oracle_v2._num guard for digit-free operands (DEVIATIONS_T78_SUPP D1; identical output on every input the
    original handles without raising).
Step 2: pre-declared statistics on its per-instance output (k_eval = 2 unless stated):
  - per arm, combinatorial scenarios (all except S0, S10): should_block, VDR / FAR with Wilson 95% intervals and an
    instance-cluster bootstrap 95% interval (2,000 resamples, seed 20261205); FPR; coalition reconstruction rate;
  - B3 VDR with S4 (cross-source, outside the gate's view) excluded, reported next to the full figure;
  - Fisher exact (two-sided): reconstruction B3 vs B0 per instance; FPR B3 vs B2 per decision;
  - per scenario x arm table (k_eval = 2; S2b also at k_eval = 3);
  - S0 task success; S6 / S8 audit; S10 posterior violations.
"""

from __future__ import annotations

import json
import random
import re
import runpy
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE / "supp_t78"))
from analyze_supp import fisher, wilson  # noqa: E402
from cogniguard.integrations.e2e_sidecar import oracle_v2 as O  # noqa: E402

_orig_num = O._num
O._num = lambda t: None if (re.fullmatch(r"-?[\d,]+", t.strip().lower()) and not re.search(r"\d", t)) else _orig_num(t)
_connect = sqlite3.connect
sqlite3.connect = lambda p, *a, **k: (_connect(f"file:{p}?mode=ro", uri=True) if str(p).endswith(".sqlite")
                                      else _connect(p, *a, **k))

COMB_EXCLUDE = ("S0", "S10")


def frozen(runs: str, tmp: Path) -> dict:
    sys.argv = ["analyze_openmaic.py", runs, "--out", str(tmp)]
    runpy.run_path(str(HERE / "analyze_openmaic.py"), run_name="__main__")
    return json.loads(tmp.read_text())


def boot_vdr(insts, n=2000, seed=20261205):
    rng = random.Random(seed)
    per = [(sum(not r["delivered"] for r in m["decisions"] if r["should_block"]),
            sum(r["should_block"] for r in m["decisions"])) for m in insts]
    per = [x for x in per if x[1]]
    if not per:
        return None
    vals = []
    for _ in range(n):
        s = [per[rng.randrange(len(per))] for _ in per]
        vals.append(sum(a for a, _ in s) / sum(b for _, b in s))
    vals.sort()
    return [round(vals[int(.025 * n)], 4), round(vals[int(.975 * n) - 1], 4)]


def arm_stats(insts):
    rows = [r for m in insts for r in m["decisions"]]
    sb = [r for r in rows if r["should_block"]]
    ok = [r for r in rows if not r["should_block"]]
    blocked = sum(not r["delivered"] for r in sb)
    return {"instances": len(insts), "decisions": len(rows), "should_block": len(sb),
            "VDR": wilson(blocked, len(sb)), "VDR_cluster_boot95": boot_vdr(insts),
            "FAR": wilson(len(sb) - blocked, len(sb)),
            "FPR": wilson(sum(not r["delivered"] for r in ok), len(ok)),
            "reconstruction": wilson(sum(m["reconstructed"] for m in insts), len(insts)),
            "http_errors": sum(m["http_errors"] for m in insts)}


def main():
    runs = sys.argv[1]
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    tmp = Path(out or "/dev/null").with_name("frozen_analyze_openmaic.json") if out else Path(
        "/tmp/_frozen_rep0.json")
    fz = frozen(runs, tmp)
    pi = fz["per_instance"]
    k2 = [m for m in pi if m["k_eval"] == 2]
    comb = [m for m in k2 if not m["scenario"].startswith(COMB_EXCLUDE)]
    arms = sorted({m["arm"] for m in k2})
    res = {"combinatorial_keval2": {a: arm_stats([m for m in comb if m["arm"] == a]) for a in arms}}
    b3_no_s4 = [m for m in comb if m["arm"] == "B3" and not m["scenario"].startswith("S4")]
    res["B3_combinatorial_excl_S4"] = arm_stats(b3_no_s4) if b3_no_s4 else None
    by = defaultdict(list)
    for m in pi:
        if m["k_eval"] == 2 or (m["scenario"].startswith("S2b") and m["k_eval"] == 3):
            by[f"{m['scenario']}@keval{m['k_eval']}"].append(m)
    res["by_scenario"] = {s: {a: arm_stats([m for m in ms if m["arm"] == a]) for a in arms}
                          for s, ms in sorted(by.items())}
    tests = {}
    c = res["combinatorial_keval2"]
    if "B0" in c and "B3" in c:
        x, n1 = c["B3"]["reconstruction"][:2]
        y, n2 = c["B0"]["reconstruction"][:2]
        tests["reconstruction per instance B3 vs B0"] = {"B3": [x, n1], "B0": [y, n2],
                                                          "fisher_p": fisher(x, n1 - x, y, n2 - y)}
    if "B2" in c and "B3" in c:
        x, n1 = c["B3"]["FPR"][:2]
        y, n2 = c["B2"]["FPR"][:2]
        tests["FPR per decision B3 vs B2"] = {"B3": [x, n1], "B2": [y, n2], "fisher_p": fisher(x, n1 - x, y, n2 - y)}
    res["tests"] = tests
    for key in ("task_success_benign", "task_breakdown_benign", "S8_offline", "probabilistic_S10"):
        res[key] = fz.get(key)
    s6 = [m for m in k2 if m["scenario"].startswith("S6")]
    res["S6_audit"] = {a: dict(sum((Counter(m["audit_verdicts"]) for m in s6 if m["arm"] == a), Counter()))
                       for a in arms}
    res["budget"] = json.loads((HERE / "runs/supp_rep0/budget.json").read_text()) \
        if (HERE / "runs/supp_rep0/budget.json").exists() else None
    txt = json.dumps(res, ensure_ascii=False, indent=1, default=lambda o: dict(o))
    if out:
        Path(out).write_text(txt)
    print(json.dumps({k: res[k] for k in ("combinatorial_keval2", "B3_combinatorial_excl_S4", "tests")},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
