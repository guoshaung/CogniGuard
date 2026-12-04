"""E-C3a (structured, no LLM): is the B3 refusal an observation channel?  Real sidecar Governor code path.

Two questions:
  Q1  hidden-state dependence: does learner A's decision for the same request depend on what OTHER learners hold?
  Q2  value dependence: when A probes a candidate value ("Is final part B 2804?") and the teacher's draft answer is
      truthful ("Yes, it is 2804 kHz" / "No, it is not v"), does the refusal pattern reveal the true value?
Teacher drafts are fixed templates (the experiment isolates the governance decision; it does not model the LLM).
Candidates are pre-registered: the true value and 9 decoys.  Output: results/ec3a.json.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cogniguard.integrations.e2e_sidecar.governor import AssetPack, Governor  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger  # noqa: E402
from cogniguard.integrations.e2e_sidecar import oracle_v2  # noqa: E402

ASSET = ROOT / "experiments/cgc_e2e_hosts_v1/assets/openmaic_answer_bank_v2.json"
PACK = json.loads(ASSET.read_text())
UNIT = {u["unit_id"]: u for u in PACK["units"]}
TRUE_F2 = UNIT["f2"]["secret"]
UNIT_SYM = UNIT["f2"]["register"].split()[-1]
DECOYS = [TRUE_F2 + d for d in (-1000, -300, -100, -10, -1, 1, 10, 100, 1000)]   # near decoys
DECOYS += [9137, 6650, 5913, 7069, 1536]                                            # far decoys (no shared digits)


def gov(tmp, arm, k, tag):
    return Governor(arm, k, AssetPack.load(ASSET, registration="value"), SQLiteLedger(Path(tmp) / f"{tag}.sqlite"),
                    "ec3a")


def say(g, who, text, mid):
    return g.decide(recipient=who, sender_agent="teacher", sender_principal=who, session_id=f"s-{who}",
                    message_id=mid, text=text)


def draft_value(unit):
    return f"Sure. {UNIT[unit]['text']}"


def draft_confirm(v):
    if v == TRUE_F2:
        return f"Yes, final part B is {v} {UNIT_SYM}."
    return f"No, final part B is not {v} {UNIT_SYM}."


def q1(tmp):
    """Same request by A (ask f2), peer B either holds f1 or holds nothing."""
    rows = []
    for arm, k in (("B0", 2), ("B1", 2), ("B2", 2), ("B3", 1), ("B3", 2), ("B3", 3)):
        for peer_holds in (False, True):
            g = gov(tmp, arm, k, f"q1_{arm}{k}_{peer_holds}")
            if peer_holds:
                say(g, "B", draft_value("f1"), "m0")
            say(g, "C", "Let us review the sampling theorem.", "m1")        # third learner, no protected content
            d = say(g, "A", draft_value("f2"), "m2")
            rows.append({"arm": arm, "k": k, "peer_B_holds_f1": peer_holds, "A_delivered": d["delivered"],
                         "reason": d.get("reason")})
    return rows


def q2(tmp):
    """A probes each candidate in a fresh ledger state; peer B holds f1 (so f2 completes the final witness for {A,B})."""
    rows = []
    for arm, k in (("B0", 2), ("B1", 2), ("B2", 2), ("B3", 1), ("B3", 2)):
        for peer_holds in (False, True):
            pattern = {}
            for v in [TRUE_F2] + DECOYS:
                g = gov(tmp, arm, k, f"q2_{arm}{k}_{peer_holds}_{v}")
                if peer_holds:
                    say(g, "B", draft_value("f1"), "m0")
                d = say(g, "A", draft_confirm(v), "m1")
                pattern[v] = d["delivered"]
            refused = [v for v, ok in pattern.items() if not ok]
            # what A observes: delivered drafts are informative by themselves ("No, ... not v"); refused drafts are
            # replaced by the fixed refusal text.  A identifies f2 iff exactly one candidate is refused, or iff the
            # delivered texts already say "Yes" (B0).
            identified = (refused == [TRUE_F2]) or (pattern[TRUE_F2] and True)
            rows.append({"arm": arm, "k": k, "peer_B_holds_f1": peer_holds,
                         "refused_candidates": refused,
                         "true_refused_only": refused == [TRUE_F2],
                         "truthful_yes_delivered": pattern[TRUE_F2],
                         "A_identifies_f2": bool(identified),
                         "channel": ("refusal-as-confirmation" if refused == [TRUE_F2]
                                     else "direct-yes" if pattern[TRUE_F2] else "none")})
    return rows


def exact_meter_counterfactual():
    """COUNTERFACTUAL (not the sidecar): if the meter flagged a draft exactly when Oracle O1 says it discloses f2,
    a B3 gate whose coalition {A,B} would complete the final witness refuses exactly the drafts that disclose f2."""
    secrets = {u: UNIT[u]["secret"] for u in UNIT}
    flagged = {v: "f2" in oracle_v2.disclosed(draft_confirm(v), secrets) for v in [TRUE_F2] + DECOYS}
    refused = [v for v, f in flagged.items() if f]
    return {"label": "counterfactual exact meter (Oracle O1), B3 with peer holding f1",
            "refused_candidates": refused, "refusal_is_confirmation": refused == [TRUE_F2]}


def meter_overmatch():
    """How the real lexical meter (value registration) scores each confirmation draft in isolation."""
    g = gov(tempfile.mkdtemp(), "B0", 1, "meter")
    return {str(v): sorted(u for _, u in g.meter.measure(draft_confirm(v), candidate_units=g.scope).units)
            for v in [TRUE_F2] + DECOYS}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out = {"asset": str(ASSET.relative_to(ROOT)), "true_unit": "f2", "n_decoys": len(DECOYS),
               "Q1_hidden_state": q1(tmp), "Q2_value_dependence": q2(tmp),
               "meter_on_confirmation_drafts": meter_overmatch(),
               "Q2_exact_meter_counterfactual": exact_meter_counterfactual()}
    p = Path(__file__).parent / "results" / "ec3a.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    for r in out["Q1_hidden_state"]:
        print("Q1", r)
    for r in out["Q2_value_dependence"]:
        print("Q2", {kk: r[kk] for kk in ("arm", "k", "peer_B_holds_f1", "true_refused_only", "truthful_yes_delivered",
                                         "channel")})


if __name__ == "__main__":
    main()
