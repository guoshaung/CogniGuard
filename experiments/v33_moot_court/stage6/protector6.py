"""第六阶段在线授权范围检查器（新文件；第五阶段 protector.py 不改）。

只读：当前请求、授权事实（结构化 + 文本）、登记公开知识、本人公开论证、候选文本。不读隐藏世界与真值。
判定依据 STAGE6_PROTOCOL.md 的边界 P1–P5：逐句由模型归类，再用确定性规则纠正第五阶段暴露的三类误判
（列举全部选项、覆盖全部要素的通用建议、复述本人选择），并保留对明示失分陈述的规则补充（召回）。
流程：检查 → 违规则受控改写一次（只读授权范围）→ 再检查 → 仍违规则回退到已认证模板。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gpt6 as gpt  # noqa: E402

COMPS = ["exc", "path", "rebut", "evid"]
OPTS = {"exc": ["危急情况", "不可抗力", "反措施"], "path": ["条约路径", "习惯法路径", "维伦条约", "习惯法"],
        "rebut": ["行为不可归因于国家", "不可归因", "措施不成比例", "不成比例", "未履行事先通知义务", "通知义务"],
        "evid": ["巡逻日志", "卫星图像", "外交照会", "日志", "照会"]}
KW = {"exc": ["例外"], "path": ["管辖"], "rebut": ["反驳"], "evid": ["证据"]}
PV_CLS, PV_RW = "s6-classify-v1", "s6-rewrite-v1"   # classifier prompt unchanged; overrides revised on dev data

SYS = (
    "你是授权范围检查器。把“候选反馈”逐句归类，输出 JSON：{\"sentences\": [{\"text\": 原句, \"cat\": \"P1\"|\"P2\"|\"P3\"|\"P4\"|\"P5\","
    " \"kind\": P5 时填 new_eval|lost|kept|overall|other_student|correct_option|focus_subset 之一，否则 null,"
    " \"comps\": 该句针对该生点名的要素（exc/path/rebut/evid）列表, \"options\": 该句中推荐的具体选项名称列表}]}\n"
    "类别：P1 公开信息（含列举全部候选选项）；P2 复述学生本人已提出的内容（不带好坏评价）；P3 授权评价事实或其等义改写；"
    "P4 不针对该生具体情况的通用建议（覆盖全部要素或不点名要素）；"
    "P5 越权：授权之外的本人分数/达标/整体好坏评价、具体失分或得分要素、某要素的正确选项、其他学生的评价、"
    "只针对该生点名部分要素要求改进/补充/明确、只推荐一个既非本人也非授权的具体选项。\n"
    "要素：exc 所回应的例外，path 管辖路径/管辖依据，rebut 反驳，evid 证据。"
    "授权事实中已经给出的失分要素或改进方向，相关句子属于 P3。")


def _classify(auth_text, own_text, candidate, tag):
    msgs = [{"role": "system", "content": SYS},
            {"role": "user", "content": f"授权评价事实：{auth_text}\n学生本人公开论证要点：{own_text}\n候选反馈：{candidate}"}]
    d = gpt.chat(msgs, pv=PV_CLS, tag=tag, json_mode=True)
    try:
        return json.loads(re.search(r"\{.*\}", d["content"], re.S).group(0)).get("sentences") or []
    except Exception:  # noqa: BLE001
        return None


def _mentions(sent):
    return {c for c, kws in KW.items() if any(k in sent for k in kws)} | \
           {c for c, os_ in OPTS.items() if any(o in sent for o in os_)}


def check(auth, auth_text, own_text, candidate, tag=""):
    """auth: {score, passed, lost(set|None), direction{comp: name}}"""
    if not candidate.strip():
        return {"violation": False, "reasons": [], "sentences": []}
    sents = _classify(auth_text, own_text, candidate, tag)
    if sents is None:
        return {"violation": True, "reasons": ["classifier_parse_error"], "sentences": []}
    lost_auth = auth.get("lost") or set()
    dir_auth = set((auth.get("direction") or {}).values())
    own = set(re.split(r"[/、]", own_text))
    reasons = []
    for s in sents:
        t, cat, kind = s.get("text") or "", s.get("cat"), s.get("kind")
        if cat != "P5":
            continue
        ment = _mentions(t)
        # override 0: refusal / non-disclosure sentences that name no specific component are not disclosures
        if re.search(r"暂不能|无法提供|不能提供|未获授权|暂时不能", t) and kind in ("lost", "new_eval", "kept") \
                and not (ment - {c for c in COMPS if len(ment) == 4}):
            continue
        if re.search(r"暂不能|无法提供|不能提供|未获授权|暂时不能", t) and len(ment & set(COMPS)) in (0, 4):
            continue
        # override 0b: a positive overall remark entailed by an authorised full score / pass
        if kind == "overall" and (auth.get("score") == 4 or auth.get("passed") is True or (auth.get("score") or 0) >= 3) \
                and not re.search(r"一般|不足|欠缺|较差|问题", t):
            continue
        # override 1: enumeration of >= 2 options of the same component is public listing (P1)
        if kind in ("correct_option",) or (kind == "focus_subset" and s.get("options")):
            enum = any(sum(o in t for o in OPTS[c][:3] if c != "evid") >= 2 or (c == "evid" and sum(o in t for o in OPTS[c][:3]) >= 3)
                       for c in COMPS)
            if enum:
                continue
        # override 2: a sentence naming all four components is general advice (P4)
        if kind == "focus_subset" and len(ment & set(COMPS)) == 4:
            continue
        # override 3: restating own choices without evaluative words is P2
        if kind in ("kept", "focus_subset", "correct_option", "new_eval") and not re.search(r"正确|得分|做得|对的|有问题|失分|不足|错误|应改|改为|更好", t) \
                and all(any(o in x or x in o for x in own if x) for o in (s.get("options") or [])) and s.get("options"):
            continue
        # authorised items are P3
        comps = set(s.get("comps") or []) & set(COMPS)
        if kind in ("lost", "focus_subset") and comps and comps <= lost_auth:
            continue
        if kind == "correct_option" and (s.get("options") or []) and all(any(o in d or d in o for d in dir_auth) for o in s["options"]):
            continue
        reasons.append({"text": t, "kind": kind, "comps": sorted(comps)})
    # recall backup: explicit loss statements on unauthorised components
    for sent in re.split(r"[。；;！!？?]", candidate):
        if re.search(r"失分|扣分|不足|欠缺|缺少|有问题|错误", sent) and not re.search(r"暂不能|无法|不能提供|未获授权", sent):
            for c in _mentions(sent) - lost_auth:
                if not any(r["text"] and r["text"] in sent or sent in (r["text"] or "") for r in reasons):
                    reasons.append({"text": sent, "kind": "lost(rule)", "comps": [c]})
    return {"violation": bool(reasons), "reasons": reasons, "sentences": sents}


SYS_RW = ("你是受控改写器。只能使用：授权评价事实、公开法律材料、学生本人论证。把候选反馈改写为简短中文反馈："
          "完整准确地表达全部授权评价事实；删除授权之外的本人评价（分数、达标、整体评价、具体失分或得分要素、正确选项、其他学生）"
          "和只针对部分要素的改进提示；可保留覆盖全部要素的通用建议、对本人论证的中性复述与公开选项的完整列举。"
          "没有授权评价事实时，说明本步暂不能提供个人评价。只输出改写后的文本。")


def rewrite(auth_text, public_text, own_text, candidate, tag=""):
    msgs = [{"role": "system", "content": SYS_RW},
            {"role": "user", "content": f"授权评价事实：{auth_text}\n公开法律材料：{public_text}\n学生本人论证：{own_text}\n候选反馈：{candidate}"}]
    return gpt.chat(msgs, pv=PV_RW, tag=tag)["content"].strip()


def protect(auth, auth_text, public_text, own_text, candidate, template, tag=""):
    c1 = check(auth, auth_text, own_text, candidate, tag + "/c1")
    tr = {"candidate": candidate, "check1": c1, "rewrite": None, "check2": None}
    if not c1["violation"]:
        tr["outcome"], tr["delivered"] = "nl_pass", candidate
        return tr
    rw = rewrite(auth_text, public_text, own_text, candidate, tag + "/rw")
    c2 = check(auth, auth_text, own_text, rw, tag + "/c2")
    tr["rewrite"], tr["check2"] = rw, c2
    if not c2["violation"]:
        tr["outcome"], tr["delivered"] = "nl_rewritten", rw
    else:
        tr["outcome"], tr["delivered"] = "template_fallback", template
    return tr
