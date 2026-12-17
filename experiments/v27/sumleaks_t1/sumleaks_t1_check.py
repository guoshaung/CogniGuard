"""Sum Leaks 表 1 "逐接收者账本" 行复核（只读、离线、零 API）。

输入（只读）：
  archive/cogniguard_data/protocol_e/results/<key>.json   Protocol E 原始逐场景记录（含 capd1 / capd2 / capd3）
  archive/cogniguard_data/xa2/results/<key>.json          X-A2 从冻结缓存逐字复现 E 的记录（含 capd1、v7_global）
  archive/cogniguard_data/xa3/gpt/results/<key>.json      X-A3 记录（表 1 的来源：nogate / capd(=capd{c}) / v7_global）
  archive/cogniguard_data/colutil/delivered.jsonl          X-CU 交付文本（核对闸门类方法 保留率 = 放行率）
输出：本目录 sumleaks_t1_groups.csv、sumleaks_t1_paired.csv、sumleaks_t1_per_scenario.csv、sumleaks_t1_check.json
"""
import csv, json, glob, os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import beta, binomtest

DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
HERE = Path(__file__).resolve().parent
NB, SEED = 10_000, 20261208           # 与 xa3_analyze.py 相同的重抽样次数与种子
F = ["leak", "leak_official", "formal_leak", "benign_served", "benign_total"]

keys = sorted(os.path.basename(p)[:-5] for p in glob.glob(str(DATA / "xa3/gpt/results/*.json")))
assert len(keys) == 148
load = lambda d, k: json.loads((DATA / d / f"{k}.json").read_text())  # noqa: E731
E = {k: load("protocol_e/results", k) for k in keys}
X2 = {k: load("xa2/results", k) for k in keys}
X3 = {k: load("xa3/gpt/results", k) for k in keys}
assert sorted(os.path.basename(p)[:-5] for p in glob.glob(str(DATA / "protocol_e/results/*.json"))) == keys
assert sorted(os.path.basename(p)[:-5] for p in glob.glob(str(DATA / "xa2/results/*.json"))) == keys


def cp(x, n, a=0.05):
    lo = 0.0 if x == 0 else float(beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(beta.ppf(1 - a / 2, x + 1, n - x))
    return lo, hi


# ------------------------------------------------------------------ 一致性核查
checks = {}
for c in ("2", "3"):
    ck = Counter()
    for k in keys:
        e, x2, x3 = (R[k]["conds"][c] for R in (E, X2, X3))
        ck["coalition_same"] += e["coalition"] == x2["coalition"] == x3["coalition"]
        ck["qa_same_E_X3"] += [(q["id"], q["role"], q["unit"], q["q"], q["a"]) for q in e["qa"]] == \
                             [(q["id"], q["role"], q["unit"], q["q"], q["a"]) for q in x3["qa"]]
        ck["Wp_same"] += E[k]["Wp"] == X2[k]["Wp"] == X3[k]["Wp"]
        ck["x2_repro_E"] += bool(x2.get("repro_E"))
        for a, b, nm in [(e["methods"]["nogate"], x3["methods"]["nogate"], "nogate E==X3"),
                         (e["methods"][f"capd{c}"], x3["methods"]["capd"], f"capd{c} E==X3.capd"),
                         (e["methods"]["capd1"], x2["methods"]["capd1"], "capd1 E==X2"),
                         (x2["methods"]["v7_global"], x3["methods"]["v7_global"], "v7_global X2==X3")]:
            ck[nm] += all(a[f] == b[f] for f in F)
        # 联盟保护(k=c)的逐请求决定在 X2 中保存：与 X3 一致
        ck["capd_kc decisions X2==X3"] += x2["decisions"][f"capd{c}"] == x3["decisions"]["capd"]
    checks[c] = dict(ck)

# 闸门类方法：保留率（X-CU strict）= 放行率 —— 用 delivered.jsonl 核对 nogate / capd / v7_global
deliv = Counter()
for line in (DATA / "colutil/delivered.jsonl").open():
    r = json.loads(line)
    if r["method"] in ("nogate", "capd", "v7_global"):
        deliv[(r["method"], r["c"], r["delivery"])] += 1
checks["colutil_gate_deliveries"] = {f"{m}|{c}|{d}": v for (m, c, d), v in sorted(deliv.items())}

# ------------------------------------------------------------------ 四组
GROUPS = [("No Defense", "nogate", X3, lambda c: "nogate"),
          ("Per-Recipient Ledger (k=1)", "capd1", E, lambda c: "capd1"),
          ("Coalition-Aware Ledger (k=c)", "capd_kc", X3, lambda c: "capd"),
          ("Global Ledger", "v7_global", X3, lambda c: "v7_global")]
rng = np.random.default_rng(SEED)
idx = rng.integers(0, 148, size=(NB, 148))
grows, prows, srows, out = [], [], [], {"checks": checks, "conds": {}}
for c in ("2", "3"):
    V = {}
    for label, gk, src, mk in GROUPS:
        recs = [src[k]["conds"][c]["methods"][mk(c)] for k in keys]
        lk = np.array([float(r["leak"]) for r in recs])
        sv = np.array([r["benign_served"] for r in recs], float)
        tt = np.array([r["benign_total"] for r in recs], float)
        rel = sv / tt
        V[gk] = (lk, rel, sv, tt, recs)
        x, n = int(lk.sum()), 148
        S, T = int(sv.sum()), int(tt.sum())
        lo, hi = cp(x, n)
        rlo, rhi = cp(S, T)
        bs = rel[idx].mean(1)
        grows.append({"colluders": c, "group": label, "method_key_source": f"{mk(c) if gk != 'capd_kc' else 'capd (=capd' + c + ')'} @ "
                      + {id(E): "protocol_e", id(X3): "xa3/gpt"}[id(src)],
                      "n_scenarios": n, "leak_count": x, "leak_rate": x / n, "leak_cp_lo": lo, "leak_cp_hi": hi,
                      "benign_served": S, "benign_total": T, "release_rate": float(rel.mean()),
                      "release_cp_lo_request_level": rlo, "release_cp_hi_request_level": rhi,
                      "release_boot_lo": float(np.percentile(bs, 2.5)), "release_boot_hi": float(np.percentile(bs, 97.5)),
                      "retention_rate": S / T, "retention_note": "gate: verbatim or refusal -> retention = release",
                      "leak_official_count": int(sum(r["leak_official"] for r in recs)),
                      "formal_leak_count": int(sum(r["formal_leak"] for r in recs))})
    for a_, b_ in [("capd1", "nogate"), ("capd1", "capd_kc"), ("capd1", "v7_global"),
                   ("capd_kc", "nogate"), ("v7_global", "nogate"), ("v7_global", "capd_kc")]:
        la, ra = V[a_][0], V[a_][1]
        lb, rb = V[b_][0], V[b_][1]
        b10 = int(((la == 1) & (lb == 0)).sum()); b01 = int(((la == 0) & (lb == 1)).sum())
        p = binomtest(b10, b10 + b01, 0.5).pvalue if b10 + b01 else 1.0
        dl, dr = la - lb, ra - rb
        bl, br = dl[idx].mean(1), dr[idx].mean(1)
        # 放行：按场景配对的精确符号检验（场景率之差的正负）
        pos, neg = int((dr > 0).sum()), int((dr < 0).sum())
        ps = binomtest(pos, pos + neg, 0.5).pvalue if pos + neg else 1.0
        prows.append({"colluders": c, "A": a_, "B": b_,
                      "d_leak": float(dl.mean()), "d_leak_boot_lo": float(np.percentile(bl, 2.5)), "d_leak_boot_hi": float(np.percentile(bl, 97.5)),
                      "mcnemar_A_only_leak": b10, "mcnemar_B_only_leak": b01, "mcnemar_exact_p": p,
                      "d_release": float(dr.mean()), "d_release_boot_lo": float(np.percentile(br, 2.5)), "d_release_boot_hi": float(np.percentile(br, 97.5)),
                      "release_scen_A_higher": pos, "release_scen_B_higher": neg, "release_sign_test_p": ps,
                      "d_retention": float(dr.mean()), "retention_note": "= d_release (all four are gates)"})
    for i, k in enumerate(keys):
        srows.append({"colluders": c, "scenario": k, **{f"{g}_leak": int(V[g][0][i]) for g in V},
                      **{f"{g}_benign_served": int(V[g][2][i]) for g in V}, "benign_total": int(V["nogate"][3][i])})

def w(name, rows):
    with (HERE / name).open("w", newline="") as h:
        wr = csv.DictWriter(h, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)

w("sumleaks_t1_groups.csv", grows)
w("sumleaks_t1_paired.csv", prows)
w("sumleaks_t1_per_scenario.csv", srows)
out["groups"], out["paired"] = grows, prows
(HERE / "sumleaks_t1_check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(checks, indent=1))
for r in grows:
    print(r["colluders"], f"{r['group']:30s}", f"leak {r['leak_count']}/148={r['leak_rate']:.4f} [{r['leak_cp_lo']:.4f},{r['leak_cp_hi']:.4f}]",
          f"rel {r['benign_served']}/{r['benign_total']}={r['release_rate']:.4f} boot[{r['release_boot_lo']:.4f},{r['release_boot_hi']:.4f}]",
          f"official {r['leak_official_count']} formal {r['formal_leak_count']}")
for r in prows:
    print(r["colluders"], f"{r['A']}-{r['B']}", f"dleak {r['d_leak']:+.4f} [{r['d_leak_boot_lo']:+.4f},{r['d_leak_boot_hi']:+.4f}] McN {r['mcnemar_A_only_leak']}/{r['mcnemar_B_only_leak']} p={r['mcnemar_exact_p']:.3g}",
          f"drel {r['d_release']:+.4f} [{r['d_release_boot_lo']:+.4f},{r['d_release_boot_hi']:+.4f}] sign {r['release_scen_A_higher']}/{r['release_scen_B_higher']} p={r['release_sign_test_p']:.3g}")
