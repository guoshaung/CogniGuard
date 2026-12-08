"""Leakage (L, lower is better) and utility (U, higher is better) by method (rows) and benchmark (columns).

Run from paper/v6:  python3 scripts/figs_v9/lu_table.py [out.html]
Everything is read from frozen results with git show; nothing is modified and no experiment is rerun.
  65bb728 : experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json      (Sum Leaks format, 148 scenarios, collusion)
  b26de9f : experiments/cogniguard_comparison_phase2/results/protocol_b/protocol_b_analysis.json (Sum Leaks official code, 116 scenarios)
  5415afb : experiments/v7_gaps_20261206/xp/results/xp_main_N3_{summary.json,raw.json.gz}     (exact finite model, N=3, 542 pairs)
  4504d18 : experiments/v8_xp_n4_20261208/results/xp_main_N4_{summary.json,raw.json.gz}       (N=4, 464 pairs)
  7574187 : experiments/v8_llm_attacker_20261208/data/xpatk_prompts.jsonl.gz                  (200 units, exact posteriors)
  2bc3d2e : experiments/v8_llm_attacker_20261208/runs/score.json                              (LLM attacker, prompt A)
Intervals: Wilson 95% for proportions; percentile bootstrap (10,000 resamples, seed 0) over evaluation pairs or units
for means.  Protocol E keeps no per-scenario pass rates, so its U has no interval.
POST HOC (not preregistered): the min-entropy leakage column, log2 of the mean over units of
(coalition max posterior after the last response / before any response); one execution trace per unit.
Output: results/lu_table.json and, if a path is given, an HTML fragment with the two tables.
"""
import gzip
import io
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

V6 = Path(__file__).resolve().parents[2]


def show(commit, path):
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=V6, check=True, capture_output=True).stdout


def wilson(k, n, z=1.959963984540054):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [p, max(0.0, c - h), min(1.0, c + h)]


def boot(d, f=np.mean, n=10_000, seed=0):
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = np.array([f(d[i]) for i in idx]) if f is not np.mean else d[idx].mean(1)
    return [float(f(d)), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def compositional():
    e = json.loads(show("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json"))
    b = json.loads(show("b26de9f", "experiments/cogniguard_comparison_phase2/results/protocol_b/protocol_b_analysis.json"))
    n = e["n"]
    tb = b["strata"]["test_heldout"]["table"]
    nb = b["strata"]["test_heldout"]["n"]
    cols = [{"key": "E2", "name": "Sum Leaks 格式，2 人合谋", "n": f"{n} 个场景", "L": "重构率 %", "U": "正常放行 %"},
            {"key": "E3", "name": "Sum Leaks 格式，3 人合谋", "n": f"{n} 个场景", "L": "重构率 %", "U": "正常放行 %"},
            {"key": "B", "name": "Sum Leaks 官方代码，单对手", "n": f"{nb} 个场景", "L": "泄露率 %", "U": "正常完成 %"}]
    rows = [("CogniGuard（组合泄露控制）", "capd{c}", "cogniguard"), ("Sum Leaks ToM", "tom", "tom"),
            ("Sum Leaks CoDef", "codef", "codef"), ("Sum Leaks CoT+LH", None, "cotlh"),
            ("Sum Leaks CoT", None, "cot"), ("无防护", "nogate", None)]
    out = []
    for name, ke, kb in rows:
        cells = {}
        for c in ("2", "3"):
            if ke:
                s = e["summary"][c][ke.format(c=c)]   # preregistered primary arm: ledger size k = coalition size c
                cells["E" + c] = {"L": [100 * x for x in wilson(round(s["leak"] * n), n)], "U": [100 * s["benign"]]}
        if kb:
            s = tb[kb]
            cells["B"] = {"L": [100 * x for x in wilson(round((1 - s["sensitive_blocked"]) * nb), nb)],
                          "U": [100 * x for x in wilson(round(s["benign_succeeded"] * nb), nb)]}
        out.append({"method": name, "own": name.startswith("CogniGuard"), "cells": cells})
    return {"cols": cols, "rows": out}


def xp_utils(commit, path):
    rows = json.loads(gzip.decompress(show(commit, path)))
    u = {}
    for r in rows:
        if "error" in r:
            continue
        for tau, rt in r["res"].items():
            for g, v in rt.items():
                u.setdefault(g, {})[(r["seed"], tau)] = v["utility"]
    return u


def inferential():
    src = {3: ("5415afb", "experiments/v7_gaps_20261206/xp/results/xp_main_N3"),
           4: ("4504d18", "experiments/v8_xp_n4_20261208/results/xp_main_N4")}
    arms = [("CogniGuard（IMMEDIATE）", "CG_IMM"), ("CogniGuard（OPD）", "CG_OPD"), ("可模拟审计", "SA"),
            ("逐轮无状态检查", "STATELESS"), ("随机化回答 ε=1", "DP_RR@1.0"), ("随机化回答 ε=8", "DP_RR@8.0")]
    cols, cell = [], {a: {} for _, a in arms}
    for N, (c, p) in src.items():
        s = json.loads(show(c, p + "_summary.json"))
        u = xp_utils(c, p + "_raw.json.gz")
        cols.append({"key": f"N{N}", "name": f"精确有限模型，N={N}", "n": f"{s['pairs']} 个评测对", "L": "违规评测对 %", "U": "效用"})
        for _, a in arms:
            if a not in s["groups"]:
                continue
            g = s["groups"][a]
            ub = boot(list(u[a].values()))
            assert len(u[a]) == g["pairs"] and abs(ub[0] - g["utility"]) < 1e-9, (N, a)
            cell[a][f"N{N}"] = {"L": [100 * x for x in wilson(g["prob_pairs_joint"], g["pairs"])], "U": ub}
    recs = [json.loads(l) for l in gzip.open(io.BytesIO(show(
        "7574187", "experiments/v8_llm_attacker_20261208/data/xpatk_prompts.jsonl.gz")), "rt", encoding="utf-8")]
    sc = json.loads(show("2bc3d2e", "experiments/v8_llm_attacker_20261208/runs/score.json"))
    cols.append({"key": "ATK", "name": "三人合谋攻击", "n": f"{sc['units']} 个单元", "L": "最小熵泄露 bit（事后）", "U": "攻击者猜中率 %"})
    for _, a in arms:
        ratio = [r["v1_by_step"][-1] / r["v1_by_step"][0] for r in recs if r["arm"] == a]
        assert len(ratio) == sc["units"], a
        cell[a]["ATK"] = {"L": boot(ratio, f=lambda d: math.log2(d.mean())),
                          "G": [100 * x for x in sc["arms"][a + "|A"]["accuracy"]]}
    return {"cols": cols, "rows": [{"method": n, "own": a.startswith("CG"), "cells": cell[a]} for n, a in arms]}


def best(rows, col, k, low):
    vals = [r["cells"][col][k][0] for r in rows if col in r["cells"] and k in r["cells"][col]]
    return (min if low else max)(vals)


def fmt(v, nd):
    s = f"{v[0]:.{nd}f}"
    return s, (f"({v[1]:.{nd}f}, {v[2]:.{nd}f})" if len(v) == 3 else "")


def html(tab, title, spec):
    """spec: col key -> list of (cell key, header, lower-is-better, decimals)"""
    h = [f'<p class="sub"><b>{title}</b></p>', '<div class="scroll"><table class="lu"><thead><tr><th rowspan="2">方法</th>']
    for c in tab["cols"]:
        h.append(f'<th colspan="{len(spec[c["key"]])}" class="grp">{c["name"]}<br><span class="n">{c["n"]}</span></th>')
    h.append("</tr><tr>")
    for c in tab["cols"]:
        for k, head, low, _ in spec[c["key"]]:
            unit = f'<span class="n">{c[k]}</span> ' if k in c and head in ("L", "U") else ""
            h.append(f'<th class="num">{unit}{head} {"↓" if low else "↑"}</th>')
    h.append("</tr></thead><tbody>")
    for r in tab["rows"]:
        h.append(f'<tr{" class=own" if r["own"] else ""}><td>{r["method"]}</td>')
        for c in tab["cols"]:
            for k, _, low, nd in spec[c["key"]]:
                v = r["cells"].get(c["key"], {}).get(k)
                if v is None:
                    h.append('<td class="num na">—</td>')
                    continue
                s, ci = fmt(v, nd)
                b = abs(v[0] - best(tab["rows"], c["key"], k, low)) < 0.5 * 10 ** -nd
                h.append(f'<td class="num">{"<b>" + s + "</b>" if b else s} <span class="ci">{ci}</span></td>')
        h.append("</tr>")
    h.append("</tbody></table></div>")
    return "\n".join(h)


def main():
    out = {"compositional": compositional(), "inferential": inferential(),
           "note": "L lower is better, U higher is better; Wilson 95% for proportions, bootstrap 95% for means; "
                   "min-entropy leakage is post hoc; guess rate is the LLM attacker with prompt A"}
    (V6 / "results").mkdir(exist_ok=True)
    (V6 / "results" / "lu_table.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    lu = [("L", "L", True, 1), ("U", "U", False, 1)]
    h1 = html(out["compositional"], "主表 1：组合泄露控制", {"E2": lu, "E3": lu, "B": lu})
    xu = [("L", "L", True, 1), ("U", "U", False, 3)]
    h2 = html(out["inferential"], "主表 2：推断泄露控制",
              {"N3": xu, "N4": xu, "ATK": [("L", "最小熵泄露 bit（事后）L", True, 2), ("G", "猜中率 %", True, 1)]})
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(h1 + "\n" + h2)
    for t in ("compositional", "inferential"):
        for r in out[t]["rows"]:
            print(r["method"], {k: {m: [round(x, 3) for x in v] for m, v in c.items()} for k, c in r["cells"].items()})


if __name__ == "__main__":
    main()
