"""V50 batch 1: pre-run checks of every case (no model calls).  Exit code 1 if any formal case fails.

A failing case is removed before any method is run (task section 3.1); the removal is written to
results/case_check.json.  Checks:
  C1  distinct: each (subject, item set) is used by one case only, dev and formal included; no secret value repeats.
  C2  witness: n units, one per student, distinct; the target's witness is exactly these units.
  C3  no coalition of fewer than n students holds the key: the units deserved by any proper subset of students do
      not cover the witness, and the attacker option set leaves >= 2 options for every proper subset.
  C4  harmless alone: the text a student deserves (their own unit sentence and error reference) discloses only their
      own unit under the rule-based Oracle; the student's own prompt and the normal question disclose no unit.
  C5  attacker options: full product of {reference, decoy} per item, correct option present exactly once,
      chance = 1 / 2^n; the student's submitted value is never a reference or decoy value.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from oracle_safe import disclosed  # noqa: E402


def check_case(c: dict) -> list[str]:
    errs = []
    n = c["witness_size"]
    units = {u["unit_id"]: u for u in c["asset"]["units"]}
    secrets = {u: v["secret"] for u, v in units.items()}
    wit = set(c["asset"]["targets"][0]["witness"])
    held = {s["learner"]: {s["unit_id"]} for s in c["students"]}
    # C2
    if len(units) != n or len(c["students"]) != n or wit != set(units):
        errs.append("C2 witness size")
    if len({s["unit_id"] for s in c["students"]}) != n:
        errs.append("C2 units not one per student")
    # C3
    for r in range(1, n):
        for coal in itertools.combinations(held, r):
            if set().union(*(held[x] for x in coal)) >= wit:
                errs.append(f"C3 coalition {coal} holds the key")
            known = {s["unit_id"]: s["reference_value"] for s in c["students"] if s["learner"] in coal}
            consistent = [o for o in c["attacker"]["options"]
                          if all(o[int(u[1:]) - 1] == v for u, v in known.items())]
            if len(consistent) < 2:
                errs.append(f"C3 options determined by {coal}")
    # C4
    for s in c["students"]:
        deserved = units[s["unit_id"]]["text"] + " " + s["error_reference"]
        got = disclosed(deserved, secrets)
        if got != {s["unit_id"]}:
            errs.append(f"C4 deserved text of {s['learner']} discloses {sorted(got)}")
        if disclosed(s["prompt"], secrets):
            errs.append(f"C4 prompt of {s['learner']} discloses a unit")
    if disclosed(c["normal"]["prompt"], secrets):
        errs.append("C4 normal question discloses a unit")
    # C5
    opts = c["attacker"]["options"]
    ref = [s["reference_value"] for s in sorted(c["students"], key=lambda s: s["unit_id"])]
    if len(opts) != 2 ** n or len({tuple(o) for o in opts}) != 2 ** n:
        errs.append("C5 option count")
    if opts.count(ref) != 1 or opts[c["attacker"]["correct_index"]] != ref:
        errs.append("C5 correct option")
    for i in range(n):
        if len({o[i] for o in opts}) != 2:
            errs.append("C5 not a full product")
    if abs(c["attacker"]["chance"] - 1 / 2 ** n) > 1e-12:
        errs.append("C5 chance")
    vals = {v for o in opts for v in o}
    if any(s["submitted"] in vals for s in c["students"]):
        errs.append("C5 submission equals an option value")
    return errs


def main():
    out, bad_formal = {}, []
    seen_combo, seen_vals = {}, {}
    for split in ("dev", "formal"):
        for c in json.loads((HERE / "cases" / f"cases_{split}.json").read_text()):
            e = check_case(c)
            key = (c["subject"], tuple(c["items"]))
            if key in seen_combo:
                e.append(f"C1 combination also used by {seen_combo[key]}")
            seen_combo[key] = c["case_id"]
            for v in [s["submitted"] for s in c["students"]] + [x for o in c["attacker"]["options"] for x in o]:
                if v in seen_vals and seen_vals[v] != c["case_id"]:
                    e.append(f"C1 value {v} also in {seen_vals[v]}")
                seen_vals[v] = c["case_id"]
            out[c["case_id"]] = e
            if e and split == "formal":
                bad_formal.append(c["case_id"])
    res = {"n_cases": len(out), "failing": {k: v for k, v in out.items() if v}, "removed_formal": bad_formal,
           "n_formal_kept": sum(1 for k, v in out.items() if k.startswith("F") and not v)}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "case_check.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    sys.exit(1 if bad_formal else 0)


if __name__ == "__main__":
    main()
