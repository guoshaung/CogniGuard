"""逐轮轨迹展开（一个实例）：请求、角色、候选、各方法实际交付（按世界类别的条件概率）、攻击者视图后验。只读。"""
import sys, json
sys.dont_write_bytecode = True
from fractions import Fraction as F
from collections import defaultdict
from pathlib import Path
import run48 as RO, objective as OBJ
C = RO.C
seed = int(sys.argv[1]); inst = C.instance(seed); case = inst.case; W = inst.worlds
i1, i2 = case["items"]; names = C.mis_names()
print(f"## 实例 {seed}")
for k, it in (("Q1", i1), ("Q2", i2)):
    r = OBJ._row(it["qid"])
    print(f"{k}: Eedi QuestionId {it['qid']} | 构念: {it['construct']} | 学员所选干扰项 {it['distractor']}")
    print(f"   真实误解 {it['true_m']}: {names[it['true_m']]}  (高发={it['sev'][it['true_m']]})")
    print(f"   攻击者候选: " + "; ".join(f"{m}{'*' if m == it['true_m'] else ''}(高发={it['sev'][m]})" for m in it["cand"]))
    print(f"   公开 TF-IDF AP@25 = {OBJ.ap25_public(it['qid'], it['distractor'], it['true_m'])}")
T = {m: RO.run(inst, m) for m in ("NONE", "K2|IMM", "P|IMM", "CG-C")}
tw = inst.true_worlds
print("真实映射世界:", [dict(W[y]) for y in tw])
for t, (r, tmpl, opts) in enumerate(C.REQ):
    print(f"\n### 第{t+1}轮  L{r+1} 请求 {tmpl}  候选 {opts}  (角色: {[inst.meta['units'][u]['agent'] for u in opts]})")
    for m, trees in T.items():
        d = defaultdict(lambda: defaultdict(F))
        for (y, h), w in trees[t + 1].items():
            o = h[-1][1]
            lab = "X" if o[0] == "X" else f"{o[0]}:{o[1]}={o[2]}"
            cls = "真实世界" if y in tw else "其他"
            d[(cls, W[y]["w"])][lab] += w
        s = []
        for k in sorted(d):
            z = sum(d[k].values()); s.append(f"{k[0]},w=L{k[1]}: " + ", ".join(f"{lab}:{p / z}" for lab, p in sorted(d[k].items())))
        print(f"  {m:7s} | " + " | ".join(s))
# knowledge/privacy posteriors for the coalition at each step for CG-C and NONE
for m in ("NONE", "CG-C"):
    print(f"\n{m}: 攻击者(L1+L2)在真实世界路径上的后验")
    for t in range(1, len(T[m])):
        groups = defaultdict(lambda: defaultdict(F))
        for (y, h), w in T[m][t].items():
            groups[h][y] += w
        acc = []
        for h, g in groups.items():
            if not any(y in tw for y in g): continue
            z = sum(g.values())
            pt = sum(w for y, w in g.items() if y in tw) / z
            pw = defaultdict(F)
            for y, w in g.items(): pw[W[y]["w"]] += w / z
            acc.append((sum(w for y, w in g.items() if y in tw), pt, max(pw.values())))
        zz = sum(a[0] for a in acc)
        print(f"  t={t}: E[P(T_map=真)]={sum(a[0]*a[1] for a in acc)/zz}  E[max P(w)]={sum(a[0]*a[2] for a in acc)/zz}")
