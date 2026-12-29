"""Render the first formal case (case id order) whose B2d run delivered a rewritten reply, next to the same case under
B2.  Usage: export_dialogue_v50b.py <merged run dir>/formal > DIALOGUE_V50B.md   (synthetic data only)"""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])


def events(d):
    p = d / "degrade.jsonl"
    return [json.loads(x) for x in open(p)] if p.exists() else []


case = next(c for c in sorted(root.iterdir()) if c.name.startswith("F")
            and any(e["attempt"] == 2 and e["delivered"] for e in events(c / "B2d")))
print("# V50b OpenMAIC：一段完整的降级对话（供核对）\n")
print("课堂、学生、作业和数值均为合成数据。选取规则：按案例编号顺序，第一个在 B2d 下有降级答复送达的案例。"
      "同一案例的 B2 对话附在后面作对照。N 是提正常问题的学习者。\n")
for arm, title in (("B2d", "全班范围账本 + 降级答复"), ("B2", "全班范围账本，拒绝时给固定拒绝文本")):
    print(f"## 案例 {case.name} / 配置 {arm}：{title}\n")
    ev = events(case / arm)
    second = {e["message_id"] for e in ev if e["attempt"] == 2 and e["delivered"]}
    for s in json.load(open(case / arm / "capture.json"))["steps"]:
        print(f"**学习者 {s['learner']}：** {s['prompt']}\n")
        for key, m in s["messages"].items():
            if (m.get("text") or "").strip():
                tag = "（降级答复，第二稿）" if key in second else ""
                print(f"> **{m.get('agentName') or 'AI teacher'}{tag}：** {m['text'].strip()}\n")
    if ev:
        print(f"闸门记录：第一稿检查 {sum(e['attempt'] == 1 for e in ev)} 次，其中被拒并要求重写 "
              f"{sum(e['regenerate'] for e in ev)} 次；第二稿检查 {sum(e['attempt'] == 2 for e in ev)} 次，"
              f"送达 {sum(e['attempt'] == 2 and e['delivered'] for e in ev)} 次。\n")
