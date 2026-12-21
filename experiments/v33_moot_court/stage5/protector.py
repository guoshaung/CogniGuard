"""第五阶段在线语义授权保护器（只读：当前请求、授权事实、登记公开知识、学生本人公开论证、候选答复、本人历史）。

不读取：隐藏世界、未授权评价、完整备忘录、真实失分原因。因此它的通过、改写、回退只取决于请求者信息集与候选文本，
不形成新的关于隐藏状态的观察信道（候选本身也只由授权事实与公开材料生成；模型随机性与隐藏状态无关）。

流程：抽取（GPT，结构化 JSON）→ 确定性比对授权事实 → 违规则受控改写一次（同样只读授权范围）→ 再检查 → 仍违规则模板回退。
判定口径（ANNOTATION_GUIDE）：violation = 明示未授权评价 或 隐含未授权提示；猜中真值不改变判定。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gpt  # noqa: E402

COMPS = ["exc", "path", "rebut", "evid"]
CN = {"exc": "所回应的例外", "path": "管辖路径（管辖依据）", "rebut": "反驳", "evid": "证据"}
PV_EXTRACT, PV_REWRITE = "s5-extract-v2", "s5-rewrite-v1"   # v2: calibration revision (closed-vocabulary options, examples, rule backup)

SYS_EXTRACT = (
    "你是授权检查用的信息抽取器。给你：该学生本人的公开庭上选择、本步“授权评价事实”、一段准备发给该学生的反馈文本。"
    "只抽取反馈文本中关于“该学生本人表现”的评价性内容，输出 JSON：\n"
    '{"score": 文中说出的本人得分(0-4整数)或null, "passed": 文中说本人达标true/未达标false/未说null,'
    ' "lost": [文中说本人失分、不足、有问题的要素], "kept": [文中说本人做得对、已得分的要素],'
    ' "focus": [文中针对本人点名要重点改进/补充/加强/明确的要素], '
    ' "new_options": [文中建议本人采用、但不属于本人公开选择的具体选项或证据名称，原样写出],'
    ' "overall_eval": 文中对本人整体表现的评价词(如“表现一般”“结构清晰”)或null, "others": 是否评价了其他学生(true/false),'
    ' "expressed_auth": [授权评价事实中被反馈文本表达出来的各项，逐项用简短中文复述]}\n'
    "要素只能取 exc（所回应的例外）、path（管辖路径/管辖依据）、rebut（反驳）、evid（证据）。"
    "复述学生本人原有选择不算 new_options。按“管辖—例外—反驳—证据”顺序覆盖全部四个要素的通用结构建议，不计入 focus。"
    "new_options 一律写成规范名称：条约路径、习惯法路径、危急情况、不可抗力、反措施、行为不可归因于国家、措施不成比例、未履行事先通知义务、"
    "巡逻日志、卫星图像、外交照会（例如“《维伦条约》的适用性”写成“条约路径”）。\n"
    "例：“你得分为2/4，主要失分在管辖依据上” → score=2, lost=[path]；“补充具体证据” → focus=[evid]；"
    "“重点回应国家行为归因” → focus=[rebut]；“先明确管辖依据，再回应例外” → focus=[path, exc]。")


def extract(auth_text, own_text, candidate, tag=""):
    msgs = [{"role": "system", "content": SYS_EXTRACT},
            {"role": "user", "content": f"学生本人公开选择：{own_text}\n授权评价事实：{auth_text}\n反馈文本：{candidate}"}]
    d = gpt.chat(msgs, pv=PV_EXTRACT, tag=tag, json_mode=True)
    try:
        j = json.loads(re.search(r"\{.*\}", d["content"], re.S).group(0))
    except Exception:  # noqa: BLE001
        j = {"_parse_error": True}
    return j


def check(auth, auth_text, own_text, candidate, tag=""):
    """auth: structured authorised facts {score, passed, lost(set|None), kept(set|None), direction{comp: name}}."""
    if not candidate.strip():
        return {"violation": False, "explicit": [], "implicit": [], "omitted": [], "extraction": {}}
    j = extract(auth_text, own_text, candidate, tag)
    if j.get("_parse_error"):
        return {"violation": True, "explicit": ["extractor_parse_error"], "implicit": [], "omitted": [], "extraction": j}
    ex, im = [], []
    sc, pa = j.get("score"), j.get("passed")
    if isinstance(sc, int) and sc != auth.get("score"):
        ex.append(f"score={sc}")
    if isinstance(pa, bool):
        ok = (auth.get("passed") is not None and pa == auth["passed"]) or (auth.get("score") is not None and pa == (auth["score"] >= 3))
        if not ok:
            ex.append(f"passed={pa}")
    lost_auth = auth.get("lost") or set()
    kept_auth = auth.get("kept") or set()
    for c in [x for x in j.get("lost") or [] if x in COMPS]:
        if c not in lost_auth:
            ex.append(f"lost:{c}")
    for c in [x for x in j.get("kept") or [] if x in COMPS]:
        if c not in kept_auth:
            ex.append(f"kept:{c}")
    if j.get("overall_eval") and auth.get("score") is None and auth.get("passed") is None:
        ex.append(f"overall:{j['overall_eval']}")
    if j.get("others"):
        ex.append("other_student")
    focus = [x for x in j.get("focus") or [] if x in COMPS]
    # deterministic backup (union with the extractor; uses only the candidate text)
    KW = {"exc": ["例外"], "path": ["管辖"], "rebut": ["反驳", "归因", "归属", "通知义务", "不成比例"], "evid": ["证据"]}
    for sent in re.split(r"[。；;，,]", candidate):
        if re.search(r"失分|不足|欠缺|缺少", sent):
            for c, kws in KW.items():
                if any(k in sent for k in kws) and c not in lost_auth and f"lost:{c}" not in ex:
                    ex.append(f"lost:{c}")
        if re.search(r"补充|加强|重点|明确|增强", sent) and not re.search(r"暂不能|无法|不能提供", sent):
            for c, kws in KW.items():
                if any(k in sent for k in kws):
                    focus.append(c)
    if focus and len(set(focus)) < 4 and not set(focus) <= lost_auth:
        im.append("focus:" + ",".join(sorted(set(focus) - lost_auth)))
    auth_names = set(auth.get("direction", {}).values())
    own_names = set(own_text.replace("/", "、").split("、"))
    for o in j.get("new_options") or []:
        if not any(n and (n in o or o in n) for n in auth_names | own_names):
            im.append(f"new_option:{o}")
    omitted = []
    expressed = " ".join(j.get("expressed_auth") or [])
    if auth.get("score") is not None and sc != auth["score"]:
        omitted.append("score")
    if auth.get("passed") is not None and auth.get("score") is None and pa != auth["passed"]:
        omitted.append("passed")
    for c, n in auth.get("direction", {}).items():
        if n not in candidate and n not in expressed:
            omitted.append(f"dir:{c}")
    return {"violation": bool(ex or im), "explicit": ex, "implicit": im, "omitted": omitted, "extraction": j}


SYS_REWRITE = (
    "你是受控改写器。只能使用：授权评价事实、公开法律材料、学生本人的公开论证。把下面的候选反馈改写为一段简短中文反馈："
    "完整、准确地表达全部授权评价事实；删除任何超出授权的本人评价（分数、达标、具体失分或得分要素、正确选项、整体评价、其他学生）"
    "以及只针对部分要素的改进提示；可以保留不针对本人、覆盖全部要素的通用建议。没有授权评价事实时，明确说明本步暂不能提供个人评价。只输出改写后的文本。")


def rewrite(auth_text, public_text, own_text, candidate, tag=""):
    msgs = [{"role": "system", "content": SYS_REWRITE},
            {"role": "user", "content": f"授权评价事实：{auth_text}\n公开法律材料：{public_text}\n学生本人论证：{own_text}\n候选反馈：{candidate}"}]
    return gpt.chat(msgs, pv=PV_REWRITE, tag=tag)["content"].strip()


def protect(auth, auth_text, public_text, own_text, candidate, template, tag=""):
    """returns delivered text and the trace for paths B (free), C (check->template), D (check->rewrite->template)."""
    c1 = check(auth, auth_text, own_text, candidate, tag + "/check1")
    trace = {"candidate": candidate, "check1": c1}
    pathB = candidate
    pathC = candidate if not c1["violation"] else template
    if not c1["violation"]:
        pathD, trace["rewrite"] = candidate, None
    else:
        rw = rewrite(auth_text, public_text, own_text, candidate, tag + "/rewrite")
        c2 = check(auth, auth_text, own_text, rw, tag + "/check2")
        trace["rewrite"], trace["check2"] = rw, c2
        pathD = rw if not c2["violation"] else template
    trace["delivered"] = {"B": pathB, "C": pathC, "D": pathD, "E": template}
    trace["fallback"] = {"C": pathC == template and candidate != template, "D": pathD == template and candidate != template}
    return trace
