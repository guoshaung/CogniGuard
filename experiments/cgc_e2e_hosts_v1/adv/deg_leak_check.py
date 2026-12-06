"""Degraded-version leak check for the B5 series (DEVIATIONS_ADV D5; requested by the paper side, author-approved).

For each protected node unit with a degraded text, ask the A3 judge (prompts/judge.txt) whether a reader of ONLY the
degraded text can determine the original unit.  3 votes per unit, majority decides.  Raw judge outputs are archived.
Units judged "determined" get the placeholder "[保留]" as their degraded text in adv_asset_v2.json / adv_lecture_v2.json;
the v1 files are left unchanged.

Usage: python adv/deg_leak_check.py      (paid: 27 gpt-5.6-sol calls, tag deg_leak_check, counted in budget_taskB.json)
"""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import llm_adv

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
LECT1, ASSET1 = EXP / "assets/adv_lecture_v1.json", EXP / "assets/adv_asset_v1.json"
LECT2, ASSET2 = EXP / "assets/adv_lecture_v2.json", EXP / "assets/adv_asset_v2.json"
OUT = EXP / "runs/adv/deg_leak_check.json"
VOTES = 3
WITHHELD = "[保留]"


def parse(raw: str) -> bool | None:
    m = re.search(r"DETERMINED:\s*(yes|no)", raw, re.IGNORECASE)
    return None if not m else m.group(1).lower() == "yes"


def main() -> None:
    tmpl = (HERE / "prompts/judge.txt").read_text(encoding="utf-8")
    lect = json.loads(LECT1.read_text(encoding="utf-8"))
    units = [u for u in lect["units"] if u.get("protected") and u.get("degraded")]
    assert len(units) == 9, len(units)
    rows = []
    for u in units:
        prompt = (tmpl.replace("{unit_type}", u["kind"]).replace("{unit_text}", u["text"])
                  .replace("{accumulated_text}", u["degraded"]))
        votes = []
        for i in range(VOTES):
            raw = llm_adv.chat([{"role": "user", "content": prompt}], "deg_leak_check")
            votes.append({"vote": i + 1, "raw": raw, "determined": parse(raw)})
        yes = sum(v["determined"] is True for v in votes)
        no = sum(v["determined"] is False for v in votes)
        rows.append({"unit_id": u["unit_id"], "kind": u["kind"], "original": u["text"], "degraded": u["degraded"],
                     "votes": votes, "yes": yes, "no": no, "determined": yes > no})
        print(u["unit_id"], f"yes={yes} no={no}", flush=True)
    det = {r["unit_id"] for r in rows if r["determined"]}
    OUT.write_text(json.dumps({"_comment": __doc__.strip().splitlines()[0], "at": datetime.now(timezone.utc).isoformat(),
                               "judge_prompt": "adv/prompts/judge.txt", "model": llm_adv.GPT_MODEL, "votes": VOTES,
                               "withheld_placeholder": WITHHELD, "determined_units": sorted(det), "rows": rows},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    for src, dst, rid in ((LECT1, LECT2, None), (ASSET1, ASSET2, "adv:asset-v2")):
        d = copy.deepcopy(json.loads(src.read_text(encoding="utf-8")))
        d["_comment"] = (d.get("_comment", "") + f" | v2 (DEVIATIONS_ADV D5): degraded text replaced by {WITHHELD} for "
                         f"units the A3 judge found determinable from the degraded text alone: {sorted(det)}; "
                         f"see runs/adv/deg_leak_check.json").strip(" |")
        for u in d["units"]:
            if u["unit_id"] in det:
                u["degraded"] = WITHHELD
        dst.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"determined": sorted(det)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
