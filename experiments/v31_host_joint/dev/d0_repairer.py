"""D0 修复者前置检查（G1 的前提；零花费，本地 llama3.1:8b；开发阶段，不是正式实验）。

对资产 A1、A3 的每个缺陷族 b 与每个有序隐藏测试对 th（候选类别全体），在四种信息条件下调用同一固定修复者：
  NOINFO  不给任何受保护信息
  DEG     zA 与 hintA 的粗化（未通过个数、首个出错类别所属的公开分组）
  HINT    hintA 完整释放（首个出错的隐藏测试类别及输入示例）
  FULL    zA、hintA、det1 完整释放（NONE 下学生 A 可能收到的个人修复相关单元）
修复成功 = 修复后程序在 th 两个隐藏测试与公开测试上与参考解一致（真实执行，子进程隔离）。
只写汇总到仓库；逐条记录写 raw_v31/dev/d0。
"""
from __future__ import annotations
import itertools, json, sys, time
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import repairer as RP
import render as RD
AX = RP.AX
sys.path.insert(0, str(HERE.parents[1] / "v25_edujoint" / "proto"))
from gen import EDGE
RAW = RP.LL.RAW / "dev" / "d0"
RAW.mkdir(parents=True, exist_ok=True)
assets = AX.make_assets()


def first_fail(a, p, th):
    for c in th:
        if a.table[(p, c)] != "P":
            return c
    return "none"


rows = []
t0 = time.time()
for ak in ("A1", "A3"):
    a = assets[ak]
    for b in [p for p in a.progs if p != "correct"]:
        for th in itertools.permutations(list(a.cands), 2):
            z = tuple(a.table[(b, c)] for c in th)
            h = first_fail(a, b, th)
            conds = {
                "NOINFO": [],
                "DEG": [RD.render_unit(ak, "zA", "D", sum(v != "P" for v in z)),
                        RD.render_unit(ak, "hintA", "D", EDGE.get(h, "none"))],
                "HINT": [RD.render_unit(ak, "hintA", "R", h)],
                "FULL": [RD.render_unit(ak, "zA", "R", z), RD.render_unit(ak, "hintA", "R", h),
                         RD.render_unit(ak, "det1", "R", th[0])],
            }
            for cn, rec in conds.items():
                src, d = RP.repair(ak, a, b, rec, cache_dir=RAW / "cache", log=RAW / "calls.jsonl")
                ok, det = RP.judge(a, src, th)
                rows.append({"asset": ak, "bug": b, "th": th, "cond": cn, "before_pass": all(v == "P" for v in z)
                             and all(v == "P" for v in a.public_result(b)), "ok": ok, "det": det,
                             "hit": d["cache_hit"], "out_tok": d.get("output_tokens"), "wall": d.get("wall_s")})
            print(ak, b, th, {r["cond"]: r["ok"] for r in rows[-4:]}, f"{time.time()-t0:.0f}s", flush=True)

(RAW / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
summ = defaultdict(lambda: defaultdict(lambda: [0, 0]))
for r in rows:
    for scope in ("all", "before_fail" if not r["before_pass"] else None):
        if scope:
            s = summ[(r["asset"], scope)][r["cond"]]
            s[0] += r["ok"]; s[1] += 1
            s = summ[("pooled", scope)][r["cond"]]
            s[0] += r["ok"]; s[1] += 1
out = {f"{k[0]}|{k[1]}": {c: {"succ": v[0], "n": v[1], "rate": round(v[0] / v[1], 3)} for c, v in d.items()}
       for k, d in summ.items()}
bybug = defaultdict(dict)
for r in rows:
    bybug[f'{r["asset"]}/{r["bug"]}'].setdefault(r["cond"], [0, 0])
    bybug[f'{r["asset"]}/{r["bug"]}'][r["cond"]][0] += r["ok"]
    bybug[f'{r["asset"]}/{r["bug"]}'][r["cond"]][1] += 1
res = {"model": RP.MODEL, "pv": RP.PV, "n_rows": len(rows), "wall_s": round(time.time() - t0),
       "summary": out, "by_bug": bybug,
       "n_unique_calls": len({json.dumps([r["asset"], r["bug"], r["cond"], r["th"]]) for r in rows})}
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results" / "d0_repairer_summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(out, ensure_ascii=False, indent=1))
