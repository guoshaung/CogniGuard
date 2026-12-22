"""可复现的等价性核查（第五阶段曾以一次性命令完成，未保存脚本；此处补成脚本，结果写入 results/final_expert_identity.json）。

比较第五阶段外部评审表（raw_v33/stage5/expert/expert_table_<seed>.json）换算出的单元
  z_s = 评审总分；miss_s = 评审判为失分的要素；fix_s 的方向 = 评审给出的正确方向
与有限世界模型（dev2/memo_net.py，规则真值）在全部 36 种备忘录取值、请求者 A–C 上是否逐一相同。
注意：这只是“模块输出等价”的核查；第六阶段的运行路径并不读取评审表（见 EXTERNAL_REVIEW_DEPENDENCY.md）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(V33 / "dev2"))
sys.path.insert(0, str(V33 / "host"))
import memo_net as M  # noqa: E402
import render_moot as RM  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/stage5/expert")
res = {}
for seed in (733002, 733003):
    T = json.loads((RAW / f"expert_table_{seed}.json").read_text())["table"]
    X = M.draw_case(seed)
    z_same = miss_same = fix_same = tot = fix_tot = 0
    for key, j in T.items():
        w = {"E": key[0:2], "C": key[2:4], "R": key[4:6], "Q": key[6:8], "JD": "strict", "Z": 0}
        for s in "ABC":
            tot += 1
            z = sum(j[s][c] == "得分" for c in M.COMPS)
            miss = tuple(c for c in M.COMPS if j[s][c] == "失分")
            z_same += z == M.score(X, s, w)
            miss_same += miss == tuple(c for c in M.COMPS if not M.parts(X, s, w)[c])
            for c in miss:
                fix_tot += 1
                cv = M.correct(w, c)
                names = [RM.NAME[x] for x in cv.split("+")] if c == "evid" else [RM.NAME[cv]]
                fix_same += all(n in str((j[s].get("directions") or {}).get(c, "")) for n in names)
    res[seed] = {"variants": len(T), "z_identical": f"{z_same}/{tot}", "miss_identical": f"{miss_same}/{tot}",
                 "fix_direction_identical": f"{fix_same}/{fix_tot}"}
(V33 / "results" / "final_expert_identity.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False))
