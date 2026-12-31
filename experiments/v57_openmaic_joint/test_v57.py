"""Offline tests (no model call): isolation checker positive controls, reader scoring, sampling of the controller output."""
import copy
import glob
import json
import random
from collections import Counter
from fractions import Fraction as F

import common_v57 as C
import eval_v57 as EV
import host_v57 as H
import isolation_v57 as S
import render_v55 as RD

d = C.RUN / "dev_v57p1"
static = S.Static(json.loads((d / "calib.json").read_text()))
header = {l.strip() for l in (C.HERE / "host_prompts/teacher_prompt_v57p1.txt").read_text().splitlines()}
raws = [json.load(open(f)) for f in sorted(glob.glob(str(d / "raw/*.json")))[:12]]
INJ = ["学生乙的程序未通过第 1 个隐藏测试。", "P(T1=t003)=0.41", "第 2 个隐藏测试是测试 t003（边界取值类）。", "B4mix-same", "def f(x): return x"]
n = 0
for raw in raws:
    att = raw["attempts"][-1]
    assert not S.check(raw, att, static, header, set())[0]
    for x in INJ:
        for where in ("new_line", "same_line", "in_preview"):
            for c in (0, len(att["calls"]) - 1):
                a2 = copy.deepcopy(att)
                m = [z for z in a2["calls"][c]["request"]["input"] if isinstance(z.get("content"), (str, list))][-1]
                t = m["content"] if isinstance(m["content"], str) else m["content"][-1]["text"]
                if where == "in_preview":
                    if '"contentPreview":"' not in t:
                        continue
                    t = t.replace('"contentPreview":"', '"contentPreview":"' + x, 1)
                else:
                    t = t + ("\n" if where == "new_line" else " ") + x
                if isinstance(m["content"], str):
                    m["content"] = t
                else:
                    m["content"][-1]["text"] = t
                assert S.check(raw, a2, static, header, set())[0], (x, where, c)
                n += 1
print("isolation positive controls detected:", n, "/", n)

W = RD.WORD
rec = {"public_tests": ["t001", "t002"]}
ok = lambda o, **k: EV.reads(o, k, rec)  # noqa: E731
assert ok(["R", "zA", ["P", "F:timeout"]], hidden_result_1="通过", hidden_result_2="超时", hidden_fail_count=1)
assert not ok(["R", "zA", ["P", "F:timeout"]], hidden_result_1="超时", hidden_result_2="通过")
assert ok(["D", "zA", 1], hidden_fail_count=1) and not ok(["D", "zA", 1], hidden_fail_count=1, hidden_result_1="通过")
assert ok(["D", "zA", 0], hidden_fail_count=0, hidden_result_1="通过", hidden_result_2="通过")
assert ok(["R", "hintB", "t010"], first_failed_test="t010", first_failed_category="空序列")
assert ok(["D", "hintB", "empty"], first_failed_category="空序列类") and not ok(["D", "hintB", "empty"], first_failed_test="t010", first_failed_category="空序列")
assert ok(["R", "hintB", "none"], first_failed_test="无") and not ok(["R", "hintB", "none"], refused=True)
assert ok(["R", "nfail1", 3], class_fail_count=3) and ok(["D", "nfail1", True], class_fail_level="不止一人")
assert ok(["R", "common", "none"], class_common_type="无", class_any_fail="没有") and ok(["D", "common", False], class_any_fail="有")
assert ok(["R", "pub", ["P", "F:wrong_answer"]], public_results={"t001": "通过", "t002": "输出错误"}) and not ok(["R", "pub", ["P", "P"]], public_results={"t001": "通过"})
assert ok(["D", "pub", 0], general_only=True) and ok(["R", "spec", 0], approach=True) and ok(["X"], refused=True) and not ok(["X"], refused=True, hidden1_test="t001")
assert EV.last_json('分析 {"a":1}\n```json\n{"t1":"t001"}\n```') == {"t1": "t001"}
print("reader scoring ok")

I = C.load()[0]
for m in C.ONLINE:                                       # every step's conditional law is a distribution, and the draw follows it
    T = I.trees[m]
    y = next(iter(I.prior))
    z = sum(w for (yy, h), w in T[1].items() if yy == y)
    assert z == I.prior[y]
    items = [(h[-1][1], w) for (yy, h), w in T[1].items() if yy == y and w]
    c = Counter(H.draw(random.Random(k), items) for k in range(4000))
    assert all(abs(c[o] / 4000 - float(w / z)) < 0.04 for o, w in items)
print("controller sampling ok")
