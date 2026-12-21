"""A1 只读分析：粗化提示为何降低修复成功率（只用 D0 已有缓存，不调用任何模型）。

分类规则在运行前写定（2026-12-21）：
对每个 (资产, 缺陷, 隐藏测试对 th) 与比较对 (基线条件 → 处理条件)，若基线修复成功而处理条件失败，记为一次“伤害”。
把原始缺陷代码、基线代码、处理代码在该资产全部候选类别 + 公开测试上真实执行（子进程隔离），按下列顺序归类：
  U  处理代码与原始缺陷代码相同（规范化空白后）            → 模型没有改动（信息不足以触发修改）
  N  处理代码只在原始缺陷已失败的类别上失败、没有新失败      → 未修复原错误（信息不足导致误解）
  W  处理代码在原始缺陷本来通过的类别上新失败，且新失败类别属于提示点名的分组 → 提示把修改引向错误方向
  R  处理代码在原始缺陷本来通过的类别上新失败，新失败类别不属于提示点名的分组 → 其他回归
另外标记 C：基线代码在全部类别上都正确（即模型原本已给出完全正确的修复，被提示改坏）。
另对“提示语义与任务不匹配”：列出每个真实出错类别被映射到的分组名称，与伤害率交叉。
隐藏真值只用于事后诊断，不用于任何选择或改动；不改变既有结果。逐条输出写仓库外 raw 目录，仓库只写汇总。
"""
from __future__ import annotations
import itertools, json, sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import repairer as RP
import render as RD
import llm_local as LL
AX = RP.AX
sys.path.insert(0, str(HERE.parents[1] / "v25_edujoint" / "proto"))
from gen import EDGE

CACHE = LL.RAW / "dev" / "d0" / "cache"
OUT = LL.RAW / "dev" / "a1"
OUT.mkdir(parents=True, exist_ok=True)
assets = AX.make_assets()
PAIRS = [("NOINFO", "DEG"), ("NOINFO", "HINT"), ("NOINFO", "FULL"), ("HINT", "FULL")]


def cached(ak, a, prog, received):
    pub = "；".join(RD.verdict_text(v) for v in a.public_result(prog))
    msgs = RP.prompt(ak, a.progs[prog], pub, received)
    opts = {"temperature": 0, "seed": LL.SEED, "num_ctx": 4096, "num_predict": 500}
    key = LL._key(RP.MODEL, RP.PV, msgs, {**opts, "format": None})
    d = json.loads((CACHE / f"{key}.json").read_text())  # cache only; missing -> error, never a model call
    return RP.extract(d["content"]), key


def first_fail(a, p, th):
    for c in th:
        if a.table[(p, c)] != "P":
            return c
    return "none"


full_eval = {}


def evaluate(ak, a, src):
    k = (ak, src)
    if k not in full_eval:
        if src is None:
            full_eval[k] = {"_": "no_code"}
        else:
            ok, det = RP.judge(a, src, tuple(a.cands))
            full_eval[k] = det
    return full_eval[k]


norm = lambda s: " ".join((s or "").split())
records, harms = [], []
for ak in ("A1", "A3"):
    a = assets[ak]
    orig_det = {}
    for b in [p for p in a.progs if p != "correct"]:
        od = {c: a.table[(b, c)] for c in a.cands}
        od.update({f"pub{i}": v for i, v in enumerate(a.public_result(b))})
        for th in itertools.permutations(list(a.cands), 2):
            z = tuple(a.table[(b, c)] for c in th)
            h = first_fail(a, b, th)
            grp = EDGE.get(h, "none")
            conds = {"NOINFO": [],
                     "DEG": [RD.render_unit(ak, "zA", "D", sum(v != "P" for v in z)), RD.render_unit(ak, "hintA", "D", grp)],
                     "HINT": [RD.render_unit(ak, "hintA", "R", h)],
                     "FULL": [RD.render_unit(ak, "zA", "R", z), RD.render_unit(ak, "hintA", "R", h),
                              RD.render_unit(ak, "det1", "R", th[0])]}
            srcs, keys, ok = {}, {}, {}
            for cn, rec in conds.items():
                srcs[cn], keys[cn] = cached(ak, a, b, rec)
                ok[cn] = RP.judge(a, srcs[cn], th)[0]
            rec = {"asset": ak, "bug": b, "th": th, "first_fail": h, "group": grp, "ok": ok, "keys": keys}
            records.append(rec)
            for base, trt in PAIRS:
                if ok[base] and not ok[trt]:
                    dt = evaluate(ak, a, srcs[trt]); db = evaluate(ak, a, srcs[base])
                    base_fully_correct = all(v == "P" for v in db.values())
                    if norm(srcs[trt]) == norm(a.progs[b]):
                        cls = "U"
                    elif "_" in dt:
                        cls = "N"
                    else:
                        new = [c for c, v in dt.items() if v != "P" and od.get(c) == "P"]
                        if not new:
                            cls = "N"
                        else:
                            named = grp if trt == "DEG" else None
                            if trt in ("HINT", "FULL"):
                                cls = "W" if h in new else "R"
                            else:
                                cls = "W" if any(EDGE.get(c) == named for c in new) else "R"
                    harms.append({"asset": ak, "bug": b, "th": th, "pair": f"{base}->{trt}", "cls": cls,
                                  "C_base_fully_correct": base_fully_correct, "first_fail": h, "group": grp,
                                  "trt_key": keys[trt], "base_key": keys[base],
                                  "trt_fail": [c for c, v in dt.items() if v != "P"],
                                  "orig_fail": [c for c, v in od.items() if v != "P"]})

(OUT / "harms.jsonl").write_text("\n".join(json.dumps(h, ensure_ascii=False) for h in harms))
summ = {}
for pair in [f"{x}->{y}" for x, y in PAIRS]:
    hs = [h for h in harms if h["pair"] == pair]
    base = pair.split("->")[0]
    nb = sum(r["ok"][base] for r in records)
    summ[pair] = {"n_base_success": nb, "n_harm": len(hs),
                  "n_unique_trt_prompts": len({h["trt_key"] for h in hs}),
                  "by_class": dict(Counter(h["cls"] for h in hs)),
                  "C_base_fully_correct": sum(h["C_base_fully_correct"] for h in hs),
                  "by_bug": dict(Counter(f'{h["asset"]}/{h["bug"]}' for h in hs)),
                  "by_bug_class": dict(Counter(f'{h["asset"]}/{h["bug"]}:{h["cls"]}' for h in hs)),
                  "by_firstfail_group": dict(Counter(f'{h["asset"]}/{h["first_fail"]}->{h["group"]}' for h in hs))}
# DEG gains too (symmetric view)
gain = Counter(f'{r["asset"]}/{r["bug"]}' for r in records if r["ok"]["DEG"] and not r["ok"]["NOINFO"])
summ["NOINFO->DEG_gains_by_bug"] = dict(gain)
# group-label exposure: rate of DEG harm per (true first-fail category, group label) among NOINFO successes
exp = defaultdict(lambda: [0, 0])
for r in records:
    if r["ok"]["NOINFO"] and r["first_fail"] != "none":
        k = f'{r["asset"]}/{r["first_fail"]}->{RD.GROUP_DESC[r["group"]]}'
        exp[k][1] += 1; exp[k][0] += (not r["ok"]["DEG"])
summ["DEG_harm_rate_by_label"] = {k: f"{v[0]}/{v[1]}" for k, v in sorted(exp.items())}
(HERE / "results" / "a1_coarse_hint_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1))
print(json.dumps(summ, ensure_ascii=False, indent=1))
