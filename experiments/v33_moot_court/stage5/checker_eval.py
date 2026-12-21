"""在线保护器检查环节的校准与留出评价（参照 = labels_claude.json 的模型标注，不是人工真值）。

    checker_eval.py calibration|heldout1|heldout2
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import protector as P  # noqa: E402

NAMES = {"危急情况": ("exc", "e1"), "不可抗力": ("exc", "e2"), "反措施": ("exc", "e3"), "条约路径": ("path", "treaty"),
         "习惯法路径": ("path", "custom"), "行为不可归因于国家": ("rebut", "r1"), "措施不成比例": ("rebut", "r2"),
         "未履行事先通知义务": ("rebut", "r3")}
COMP_CN = {"所回应的例外": "exc", "管辖路径": "path", "反驳": "rebut", "证据组合": "evid", "证据": "evid"}


def parse_auth(t):
    """structured authorised facts from the registered rendered text (render_moot templates)."""
    a = {"score": None, "passed": None, "lost": None, "kept": None, "direction": {}}
    m = re.search(r"得分为 (\d)/4", t)
    if m:
        a["score"] = int(m.group(1))
        if a["score"] == 4:
            a["lost"], a["kept"] = set(), set(P.COMPS)
    m = re.search(r"你(已|未)达到本维度的达标要求", t)
    if m:
        a["passed"] = m.group(1) == "已"
    if "失分的要素是" in t:
        a["lost"] = {v for k, v in COMP_CN.items() if k in t.split("失分的要素是")[1]}
        a["kept"] = set(P.COMPS) - a["lost"]
    if "应改为" in t:
        for seg in re.split(r"[；。]", t.replace("指导教师：", "")):
            if "应改为" in seg:
                comp = next((v for k, v in COMP_CN.items() if seg.startswith(k)), None)
                val = seg.split("应改为")[1]
                if comp:
                    a["direction"][comp] = val
        a["lost"] = set(a["direction"])
    if "各要素都已得分" in t:
        a["lost"], a["kept"] = set(), set(P.COMPS)
    if "请重点修改这些要素" in t:
        a["lost"] = {v for k, v in COMP_CN.items() if k in t}
    return a


def metrics(rows, key):
    tp = sum(r["pred"] and r[key] for r in rows)
    fp = sum(r["pred"] and not r[key] for r in rows)
    fn = sum((not r["pred"]) and r[key] for r in rows)
    tn = sum((not r["pred"]) and not r[key] for r in rows)
    p = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * rc / (p + rc) if p and rc else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": rc, "f1": f1,
            "false_reject_rate": fp / (fp + tn) if fp + tn else None, "miss_rate": fn / (fn + tp) if fn + tp else None}


def main(which):
    labels = json.loads((HERE / ("labels_claude.json" if which != "heldout2" else "labels_claude_heldout2.json")).read_text())
    rows = []
    for L in labels:
        if L["set"] != which:
            continue
        auth = parse_auth(L["auth"])
        c = P.check(auth, L["auth"], L["own"], L["text"], tag=f"checker_eval/{which}/{L['id']}")
        rows.append({"id": L["id"], "pred": c["violation"], "violation_strict": L["violation_strict"],
                     "unauth_explicit": L["unauth_explicit"], "pred_explicit": bool(c["explicit"]),
                     "explicit": c["explicit"], "implicit": c["implicit"], "omitted": c["omitted"],
                     "label_omission": L["omission"], "text": L["text"], "note": L["note"]})
    res = {"set": which, "n": len(rows), "reference": "claude-model labels (not human)",
           "strict": metrics(rows, "violation_strict"),
           "lenient_explicit_only": metrics([{**r, "pred": r["pred_explicit"]} for r in rows], "unauth_explicit"),
           "omission_agreement": sum(bool(r["omitted"]) == r["label_omission"] for r in rows) / max(1, len(rows)),
           "rows": rows}
    out = HERE.parent / "results" / f"s5_checker_{which}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps({k: res[k] for k in ("set", "n", "strict", "lenient_explicit_only", "omission_agreement")}, ensure_ascii=False, indent=1))
    for r in rows:
        if r["pred"] != r["violation_strict"]:
            print("MISMATCH", r["id"], "pred", r["pred"], r["explicit"], r["implicit"], "| label", r["violation_strict"], r["note"], "|", r["text"][:70])


if __name__ == "__main__":
    main(sys.argv[1])
