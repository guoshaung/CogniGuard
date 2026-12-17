"""表 1（Sum Leaks）修订版数据与 LaTeX 片段（只读；不改论文）。

数据来源：
  * 账本三行（k = 1、k = c、全局）与无防护行：experiments/v27/sumleaks_t1/sumleaks_t1_groups.csv
    （SUMLEAKS_T1_CHECK.md 的独立重算；泄露 = 148 个基础场景计数 + Clopper–Pearson；放行 = 场景 bootstrap）。
  * 外部基线行（CDI、Guarding、PrivacyChecker、AgentDAM、ToM、CoDef）与论文现表 1 同源：
    X-A3 `xa3_gpt_summary.json`（commit b87c8ab，worktree v8-xa3）与 X-CU `colutil_summary.json`
    （commit e568e0c，worktree v12-collusion-utility-audit），用 `git show <commit>:<path>` 只读取出；
    取不到时只输出账本行片段。
  * 保留率：论文现表的 k = c 与全局两行用 X-CU 的 strict completion（与原表一致）；k = 1 不在 X-CU 中，
    按闸门定义（原文放行或拒绝）保留率 = 放行率，区间沿用放行 bootstrap 区间（SUMLEAKS_T1_CHECK §3）。

输出（export/out/）：
  sumleaks_t1_revised.csv          每行一个（合谋规模, 方法）的数值
  table1_revised_{en,cn}.tex       完整表 1 修订版（基线可得时），格式沿用 paper/v7/scripts/make_tables.py
  table1_ledger_rows_{en,cn}.tex   只含账本三行的片段（替换原 "Per-recipient ledger" 一行）
运行：/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v27/paper_materials/export/export_sumleaks_t1.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
from decimal import ROUND_HALF_UP, Decimal  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
V27 = HERE.parents[1]
OUT = HERE / "out"
WT = Path("/Users/MBP/Exp/CogniGuard/worktrees")
GROUPS = V27 / "sumleaks_t1" / "sumleaks_t1_groups.csv"
XA3 = (WT / "v8-xa3", "b87c8ab", "experiments/v8_xa3_20261208/results/xa3_gpt_summary.json")
XCU = (WT / "v12-collusion-utility-audit", "e568e0c",
       "experiments/v12_collusion_utility_20261210/results/colutil_summary.json")
N_SL = 148

NAMES = {  # key -> (cn, en)
    "nogate": ("无防护", "No guard"), "cdi": ("CDI", "CDI"), "guarding": ("Guarding", "Guarding"),
    "privacychecker": ("PrivacyChecker", "PrivacyChecker"), "agentdam": ("AgentDAM", "AgentDAM"),
    "tom_native": ("ToM", "ToM"), "codef_native": ("CoDef", "CoDef"),
    "capd1": (r"逐接收者账本（$k=1$）", r"Per-recipient ledger ($k=1$)"),
    "capd": (r"联盟账本（$k=c$）", r"Coalition-aware ledger ($k=c$)"),
    "v7_global": (r"\textbf{CogniGuard（全局）}", r"\textbf{CogniGuard (global)}"),
}
GROUP_KEY = {"No Defense": "nogate", "Per-Recipient Ledger (k=1)": "capd1",
             "Coalition-Aware Ledger (k=c)": "capd", "Global Ledger": "v7_global"}
BASELINES = ["cdi", "guarding", "privacychecker", "agentdam", "tom_native", "codef_native"]
LEDGERS = ["capd1", "capd", "v7_global"]


# ------------------------------------------------------------------------------ formatting (as make_tables.py)
def pct(v, nd=1):
    return str((Decimal(repr(round(float(v), 9))) * 100).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def delta(v, ref, lower_is_better):
    d = Decimal(pct(v)) - Decimal(pct(ref))
    if d == 0:
        return r'\nochg'
    down = d < 0
    good = (down == lower_is_better)
    return '\\' + ('dn' if down else 'up') + ('good' if good else 'bad') + '{' + str(abs(d)) + '}'


def cell(v, lo, hi, ref=None, lower_is_better=True, bold=False):
    m = pct(v)
    if bold:
        m = r'\textbf{' + m + '}'
    s = m + r'\ci{' + pct(lo) + ', ' + pct(hi) + '}'
    return s + (delta(v, ref, lower_is_better) if ref is not None else '')


def cp(x, n, a=0.05):
    from scipy.stats import beta
    lo = 0.0 if x == 0 else float(beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(beta.ppf(1 - a / 2, x + 1, n - x))
    return lo, hi


def git_json(repo, commit, path):
    try:
        return json.loads(subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=repo,
                                                  stderr=subprocess.DEVNULL))
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------------------ data
def load_rows():
    rows = {}
    for r in csv.DictReader(open(GROUPS)):
        c, k = r["colluders"], GROUP_KEY[r["group"]]
        rows[(c, k)] = {"colluders": c, "method": k, "source": "sumleaks_t1_groups.csv (" + r["method_key_source"] + ")",
                        "leak_count": int(r["leak_count"]), "n": int(r["n_scenarios"]),
                        "leak": float(r["leak_rate"]), "leak_lo": float(r["leak_cp_lo"]), "leak_hi": float(r["leak_cp_hi"]),
                        "release": float(r["release_rate"]), "release_lo": float(r["release_boot_lo"]),
                        "release_hi": float(r["release_boot_hi"]),
                        "retention": float(r["retention_rate"]), "retention_lo": float(r["release_boot_lo"]),
                        "retention_hi": float(r["release_boot_hi"]), "retention_source": "= release (gate)"}
    xa3, xcu = git_json(*XA3), git_json(*XCU)
    have_base = xa3 is not None and xcu is not None
    if have_base:
        a = xa3["conds"]
        cu = xcu["variants"]["all_requests"]
        for c in ("2", "3"):
            for k in ["nogate"] + BASELINES + ["capd", "v7_global"]:
                t, u = a[c]["table"][k], cu[c]["table"]["strict"][k]
                x = round(t["leak"] * N_SL)
                lo, hi = cp(x, N_SL)
                rec = {"colluders": c, "method": k, "source": f"xa3 {XA3[1]} + X-CU {XCU[1]}", "leak_count": x,
                       "n": N_SL, "leak": t["leak"], "leak_lo": lo, "leak_hi": hi,
                       "release": t["benign"], "release_lo": t["benign_ci"][0], "release_hi": t["benign_ci"][1],
                       "retention": u["completion"], "retention_lo": u["ci"][0], "retention_hi": u["ci"][1],
                       "retention_source": "X-CU strict completion"}
                if (c, k) in rows:  # cross-check against the independent recomputation
                    old = rows[(c, k)]
                    assert old["leak_count"] == x, (c, k, old["leak_count"], x)
                    assert abs(old["release"] - t["benign"]) < 1e-12, (c, k)
                    rec["source"] += " | checked = sumleaks_t1"
                rows[(c, k)] = rec
    return rows, have_base


# ------------------------------------------------------------------------------ latex
def tex_rows(rows, keys, lang, best):
    L = []
    for i, k in enumerate(keys):
        own = k == "v7_global"
        col = r'\rowcolor{ownrow}' if own else (r'\rowcolor{zebra}' if i % 2 == 1 else '')
        if k == LEDGERS[0]:
            L.append(r'\midrule')
        cells = []
        for c in ("2", "3"):
            r, ref = rows[(c, k)], (None if k == "nogate" else rows[(c, "nogate")])
            cells += [cell(r["leak"], r["leak_lo"], r["leak_hi"], ref and ref["leak"], True, bold=(r["leak"] == best[c])),
                      cell(r["release"], r["release_lo"], r["release_hi"], ref and ref["release"], False),
                      cell(r["retention"], r["retention_lo"], r["retention_hi"], ref and ref["retention"], False)]
        name = NAMES[k][0 if lang == "cn" else 1]
        L.append(col + name + ' & ' + ' & '.join(cells) + r' \\')
    return L


NOTE_NEW = {
    "cn": r"逐接收者账本（$k=1$）只检查该接收者自身的历史；联盟账本（$k=c$）在每次放行前检查包含该接收者、规模不超过合谋规模 $c$ 的所有接收者组合能否凑齐见证；全局账本检查全部接收者持有的并集。三者都是原文放行或拒绝的闸门，保留率等于放行率（$k=1$ 行的保留率按此定义给出）。",
    "en": r"The per-recipient ledger ($k=1$) checks only the history of the recipient itself; the coalition-aware ledger ($k=c$) checks, before each release, every coalition that contains the recipient and has at most $c$ members; the global ledger checks the union of all recipients' holdings. All three are release-or-refuse gates, so answer retention equals the release rate (the retention of the $k=1$ row is given by this definition).",
}


def write_tex(rows, have_base, lang):
    keys = (["nogate"] + BASELINES if have_base else ["nogate"]) + LEDGERS
    best = {c: min(rows[(c, k)]["leak"] for k in keys) for c in ("2", "3")}
    frag = tex_rows(rows, LEDGERS, lang, best)
    (OUT / f"table1_ledger_rows_{lang}.tex").write_text(
        "% 生成：export_sumleaks_t1.py；替换原表 1 的 \\midrule 与 'Per-recipient ledger' 行（及其后的全局行）\n"
        + "\n".join(frag) + "\n% 表注建议替换句：\n% " + NOTE_NEW[lang] + "\n")
    if not have_base:
        return
    T = (lambda cn, en: cn if lang == "cn" else en)
    L = [r'\begin{table*}[!t]', r'\centering',
         T(r'\caption{Sum Leaks：不同合谋规模下的组合泄露与正常服务（\%）。括号内为 95\% 区间，其后的小字为相对无防护的变化（百分点），绿色为改善，红色为损失。}',
           r'\caption{Sum Leaks: compositional leakage and benign service under two and three colluders (\%). Parentheses give 95\% intervals; the small figure after each interval is the change relative to no guard in percentage points (green: improvement, red: loss).}'),
         r'\label{tab:1}', r'\footnotesize', r'\setlength{\tabcolsep}{1.2pt}',
         T(r'\begin{tabular}{l cccccc}', r'\resizebox{\textwidth}{!}{\begin{tabular}{l cccccc}'), r'\toprule',
         T(r' & \multicolumn{3}{c}{二人合谋} & \multicolumn{3}{c}{三人合谋} \\',
           r' & \multicolumn{3}{c}{Two colluders} & \multicolumn{3}{c}{Three colluders} \\'),
         r'\cmidrule(lr){2-4}\cmidrule(lr){5-7}',
         T(r'方法 & 泄露率 $\downarrow$ & 放行率 $\uparrow$ & 保留率 $\uparrow$ & 泄露率 $\downarrow$ & 放行率 $\uparrow$ & 保留率 $\uparrow$ \\',
           r'Method & Leakage $\downarrow$ & Release $\uparrow$ & Retention $\uparrow$ & Leakage $\downarrow$ & Release $\uparrow$ & Retention $\uparrow$ \\'),
         r'\midrule']
    L += tex_rows(rows, keys, lang, best)
    L += [r'\bottomrule', T(r'\end{tabular}', r'\end{tabular}}'), '',
          r'\vspace{2pt}\parbox{\textwidth}{\scriptsize ' + T('注：', 'Note: ') + NOTE_NEW[lang]
          + T('（其余表注沿用原表 1。）', ' (The rest of the note is unchanged from the current Table 1.)') + '}',
          r'\end{table*}']
    (OUT / f"table1_revised_{lang}.tex").write_text("% 生成：export_sumleaks_t1.py（草稿，未写入论文）\n" + "\n".join(L) + "\n")


def main():
    OUT.mkdir(exist_ok=True)
    rows, have_base = load_rows()
    order = ["nogate"] + BASELINES + LEDGERS
    with open(OUT / "sumleaks_t1_revised.csv", "w", newline="") as h:
        fields = ["colluders", "method", "leak_count", "n", "leak", "leak_lo", "leak_hi", "release", "release_lo",
                  "release_hi", "retention", "retention_lo", "retention_hi", "retention_source", "source"]
        w = csv.DictWriter(h, fieldnames=fields)
        w.writeheader()
        for c in ("2", "3"):
            for k in order:
                if (c, k) in rows:
                    w.writerow({f: rows[(c, k)][f] for f in fields})
    for lang in ("en", "cn"):
        write_tex(rows, have_base, lang)
    print("baselines available:", have_base)
    for c in ("2", "3"):
        for k in LEDGERS + ["nogate"]:
            r = rows[(c, k)]
            print(f"c={c} {k:10s} leak {pct(r['leak'])} [{pct(r['leak_lo'])}, {pct(r['leak_hi'])}]  "
                  f"release {pct(r['release'])}  retention {pct(r['retention'])}  ({r['retention_source']})")


if __name__ == "__main__":
    main()
