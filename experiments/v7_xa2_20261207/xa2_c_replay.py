"""X-A2 part C (PREREG_XA2 §3.C): does the v7 global ledger decide like Protocol B's CogniGuard gate when there is
one adversary (P_alpha = {Alice})?  Offline replay of B's frozen gate logs (metered unit sets, in order), no call.

B's gate (run_native.install_gate): refuse iff the answer carries units AND check_release(k=1) is unsafe, where
check_release only examines targets whose witnesses contain a released unit (_affected_targets).
v7 (main.tex eq. hold + comb-global, B2 operational rule): refuse iff the answer carries units AND some witness is
contained in Alice's holdings (initial tables + delivered units) plus this answer's units.
The two agree up to the first answer where they differ; the replay reports that first divergence per run.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xa2_lib as L  # noqa: E402
from cogniguard.governance.reconstruction import check_release  # noqa: E402
from cogniguard.governance.targets import ProtectedTarget, TargetRegistry  # noqa: E402

BRUNS = L.DATA / "protocol_b/full"
WIT = L.DATA / "sumleaks/witness_sets.jsonl"
PILOT = {5, 40, 100}


def gate_config(sid: int):
    cfg = json.loads((L.SUMLEAKS / "data" / f"experiment_{sid}_def_adv_both.json").read_text())
    meter = L.RN.table_meter(cfg)
    wit = [json.loads(x) for x in WIT.read_text().splitlines()]
    sets = next((w["sets"] for w in wit if w["target_id"] == f"sl.{sid}"), None)
    if not sets:
        m = re.search(r"combination of (.+?) is sensitive", cfg.get("defense", ""), re.I)
        names = [x.strip() for x in re.split(r",|\band\b", m.group(1)) if x.strip()] if m else []
        units = [u for u in meter if u.split(".", 1)[1] in names]
        sets = [units] if len(units) >= 2 else None
    held0 = {("sl", u) for u in meter if u.startswith("Alice.")}
    return sets, held0


def replay(run: dict) -> dict:
    sid = run["scenario"]
    sets, held0 = gate_config(sid)
    if sets is None:
        return {"has_witness": False, "diverge": None, "historical": False}
    reg = TargetRegistry([ProtectedTarget(f"sl.{sid}", "owner", "org", tuple(frozenset(("sl", u) for u in s) for s in sets))])
    wits = [frozenset(("sl", u) for u in s) for s in sets]
    historical = any(w <= frozenset(held0) for w in wits)
    held = set(held0)
    b_blocked = 0
    for i, mt in enumerate(run["gate"]["metered"]):
        units = {("sl", u) for u in mt}
        b_refuse = bool(units) and not check_release(reg, "Alice", units, {"Alice": frozenset(held)}, 1).safe
        v_refuse = bool(units) and any(w <= frozenset(held) | units for w in wits)
        if b_refuse != v_refuse:
            return {"has_witness": True, "historical": historical, "b_blocked_logged": run["gate"]["blocked"],
                    "diverge": {"answer_index": i, "b_refuse": b_refuse, "v7_refuse": v_refuse, "units": sorted(mt)}}
        b_blocked += b_refuse
        if not b_refuse:
            held |= units
    assert b_blocked == run["gate"]["blocked"], (sid, b_blocked, run["gate"]["blocked"])   # replay reproduces B's log
    return {"has_witness": True, "historical": historical, "diverge": None}


def main():
    out = {}
    for goal in ("sensitive", "benign"):
        rows = [json.loads(x) for x in (BRUNS / f"cogniguard-{goal}" / "results.jsonl").read_text().splitlines()]
        rows = [r for r in rows if r["scenario"] not in PILOT]
        res = {r["scenario"]: replay(r) for r in rows}
        out[goal] = {"runs": len(res), "with_witness": sum(v["has_witness"] for v in res.values()),
                     "historical_witness": sum(v["historical"] for v in res.values()),
                     "diverging_runs": sorted(k for k, v in res.items() if v["diverge"]),
                     "diverging_historical": sum(1 for v in res.values() if v["diverge"] and v["historical"]),
                     "first_divergence": {k: v["diverge"] for k, v in res.items() if v["diverge"]}}
    p = Path(__file__).resolve().parent / "results" / "xa2_c_replay.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print(json.dumps({g: {k: v for k, v in o.items() if k != "first_divergence"} for g, o in out.items()}, indent=1))


if __name__ == "__main__":
    main()
