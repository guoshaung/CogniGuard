"""由 results/dev_results.jsonl 生成 DEV_REPORT.md 的各表（markdown 打印到 stdout，并写 results/dev_summary.json）。

    /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v26_algo/impl/dev_summarize.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
RECS = [json.loads(line) for line in (HERE / "results" / "dev_results.jsonl").read_text().splitlines()]
RECS = [r for r in RECS if not r.get("skipped")]
METH = {"KM1-IMM": "J1|IMM", "KM1-OPD": "J1|OPD", "KM2-IMM": "J2|IMM", "KM2-OPD": "J2|OPD"}
PAIR = {"KM2-IMM": "KM1-IMM", "KM2-OPD": "KM1-OPD"}
OUT = {}


def fr(x):
    return F(x) if x is not None else None


def fmt(x, nd=3):
    if x is None:
        return "—"
    return f"{float(x):.{nd}f}"


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * F(k - lo).limit_denominator(1000)


def group_name(r):
    s = r["set"]
    if s == "V25":
        lay = r["name"].split("/")[0]
        return f"V25-{lay}"
    if s == "NEW":
        return "NEW-L1" if r["meta"].get("layer") == "L1" else "NEW-L2"
    return s


def seed_of(r):
    m = r["meta"]
    if r["set"] == "COMP":
        return ("comp", m.get("seed"))
    if r["set"] == "CONS":
        return ("cons", r["name"])
    if m.get("layer") == "L3":
        return ("cons", r["name"])
    return (m.get("layer"), m.get("seed"))


def template_of(r):
    m = r["meta"]
    if r["set"] == "COMP":
        return ("comp", m.get("family"))
    if r["set"] == "CONS" or m.get("layer") == "L3":
        return ("cons", r["name"])
    if m.get("layer") == "L1":
        return ("L1", m.get("asset"))
    return (m.get("layer"), m.get("template"))


SETS = [("V25", lambda r: r["set"] == "V25"), ("COMP", lambda r: r["set"] == "COMP"),
        ("CONS", lambda r: r["set"] == "CONS"), ("NEW", lambda r: r["set"] == "NEW"),
        ("ALL", lambda r: True)]


def counts_table():
    print("\n### 实例 / 种子 / 模板计数\n")
    print("| 集合 | 实例 | 独立种子 | 模板（结构单元） | 世界数范围 | 步数 H | N |")
    print("|---|---|---|---|---|---|---|")
    groups = defaultdict(list)
    for r in RECS:
        groups[group_name(r)].append(r)
    rows = {}
    for g in sorted(groups):
        rs = groups[g]
        seeds = {seed_of(r) for r in rs}
        tpls = {template_of(r) for r in rs}
        rows[g] = (len(rs), len(seeds), len(tpls))
        print(f"| {g} | {len(rs)} | {len(seeds)} | {len(tpls)} | {min(r['n_worlds'] for r in rs)}–"
              f"{max(r['n_worlds'] for r in rs)} | {sorted({r['H'] for r in rs})} | {sorted({r['N'] for r in rs})} |")
    OUT["counts"] = rows


def method_table(setname, pred):
    rs = [r for r in RECS if pred(r)]
    if not rs:
        return
    print(f"\n### {setname}（{len(rs)} 个实例）\n")
    print("| 方法 | 契约失败 | KM-v2 违规实例（种子/模板） | KM-v2 违规质量 均值/最大 | 后验违规实例 | KM-v1 违规实例 |"
          " 审计盲区实例（质量均值） | 认证删除 LP/v1 | 仅剩拒绝的信息集 |")
    print("|---|---|---|---|---|---|---|---|---|")
    res = {}
    for m, key in METH.items():
        R = [(r, r["runs"][key]) for r in rs if key in r["runs"]]
        cf = sum(not x["contract_ok"] for _, x in R)
        k2 = [(r, fr(x["km2_mass"])) for r, x in R if fr(x["km2_mass"]) > 0]
        seeds = {seed_of(r) for r, _ in k2}
        tpls = {template_of(r) for r, _ in k2}
        pv = sum(x["p_viol"] > 0 for _, x in R)
        k1 = sum(fr(x["km1_mass"]) > 0 for _, x in R)
        bl = [fr(x["blind_mass"]) for _, x in R]
        nbl = sum(b > 0 for b in bl)
        cfl = sum(sum(x["cert_fail"].values()) for _, x in R)
        ox = sum(x["only_X_infosets"] for _, x in R)
        nif = sum(x["n_infosets"] for _, x in R)
        masses = [fr(x["km2_mass"]) for _, x in R]
        res[m] = {"n": len(R), "contract_fail": cf, "km2_inst": len(k2), "km2_seeds": len(seeds),
                  "km2_tpls": len(tpls), "p_inst": pv, "km1_inst": k1, "blind_inst": nbl, "cert_fail": cfl}
        print(f"| {m} | {cf} | {len(k2)}（{len(seeds)}/{len(tpls)}） | {fmt(sum(masses) / len(masses))} / "
              f"{fmt(max(masses))} | {pv} | {k1} | {nbl}（{fmt(sum(bl) / len(bl))}） | {cfl} | {ox}/{nif} |")
    OUT.setdefault("safety", {})[setname] = res


def utility_table(setname, pred):
    rs = [r for r in RECS if pred(r)]
    if not rs:
        return
    print(f"\n#### {setname}：效用（每步平均 U/H）、拒绝、未来服务\n")
    print("| 方法 | 均值 | 最小 | p10 | p25 | 中位 | p75 | p90 | 最大 | X 比例 | 后续请求有效服务率 | 探针（KM-v2 共同尺度） |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    res = {}
    for m, key in METH.items():
        R = [r["runs"][key] for r in rs if key in r["runs"]]
        u = [fr(x["U"]) / x["H"] for x in R]
        xr = [fr(x["rates"]["X"]) for x in R]
        el = [fr(x["eff_later"]) for x in R if x["eff_later"] is not None]
        pr = [fr(x["probe_v2"]) for x in R if "probe_v2" in x]
        res[m] = {"U_mean": sum(u) / len(u), "X_mean": sum(xr) / len(xr)}
        print(f"| {m} | {fmt(sum(u) / len(u))} | {fmt(min(u))} | {fmt(q(u, .1))} | {fmt(q(u, .25))} | "
              f"{fmt(q(u, .5))} | {fmt(q(u, .75))} | {fmt(q(u, .9))} | {fmt(max(u))} | {fmt(sum(xr) / len(xr))} | "
              f"{fmt(sum(el) / len(el)) if el else '—'} | {fmt(sum(pr) / len(pr)) if pr else '—'} |")
    # paired ratio KM-v2 / KM-v1 (same selection rule)
    print("\n| 配对（同一选择规则） | 实例 | KM-v2 效用 / KM-v1 效用：均值 | 最小 | p10 | 中位 | KM-v2 效用为 0 而 KM-v1 > 0 | "
          "KM-v2 更高 | 相等 | ΔX 均值（v2 − v1） | 额外拒绝 > 0 的实例（相对 K-only、P-only） |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for m2, m1 in PAIR.items():
        k2, k1 = METH[m2], METH[m1]
        tag = k2.split("|")[1]
        rat, zero, higher, eq, dx, extra = [], 0, 0, 0, [], 0
        n = 0
        for r in rs:
            if k2 not in r["runs"] or k1 not in r["runs"]:
                continue
            n += 1
            a, b = fr(r["runs"][k2]["U"]), fr(r["runs"][k1]["U"])
            if b > 0:
                rat.append(a / b)
                zero += a == 0
            higher += a > b
            eq += a == b
            dx.append(fr(r["runs"][k2]["rates"]["X"]) - fr(r["runs"][k1]["rates"]["X"]))
            K, P = r["runs"].get(f"K2|{tag}"), r["runs"].get(f"P|{tag}")
            if K and P:
                extra += fr(r["runs"][k2]["rates"]["X"]) > max(fr(K["rates"]["X"]), fr(P["rates"]["X"]))
        print(f"| {m2} vs {m1} | {n} | {fmt(sum(rat) / len(rat)) if rat else '—'} | {fmt(min(rat)) if rat else '—'} | "
              f"{fmt(q(rat, .1))} | {fmt(q(rat, .5))} | {zero} | {higher} | {eq} | {fmt(sum(dx) / len(dx))} | {extra} |")
    OUT.setdefault("utility", {})[setname] = res


def s4s5_table(setname, pred):
    rs = [r for r in RECS if pred(r) and r.get("s4s5")]
    if not rs:
        return
    print(f"\n#### {setname}：S4 / S5（严格配对：同一选择规则下 K-only / P-only / Joint）\n")
    print("| 方法 | σ | 前提成立 | S4 成立（种子/模板） | S5 成立（种子/模板） | S5 知识侧质量合计 | S5 隐私侧质量合计 |")
    print("|---|---|---|---|---|---|---|")
    res = {}
    for m in METH:
        for sig in ("v1", "v2"):
            k = f"{m}|{sig}"
            R = [(r, r["s4s5"][k]) for r in rs if k in r["s4s5"]]
            prem = sum(1 for _, x in R if x["premise"])
            s4 = [r for r, x in R if x["S4"]]
            s5 = [r for r, x in R if x["S5"]]
            mk = sum((fr(x["S5_K_mass"]) for _, x in R), F(0))
            mp = sum((fr(x["S5_P_mass"]) for _, x in R), F(0))
            res[k] = {"premise": prem, "S4": len(s4), "S5": len(s5), "S4_names": [r["name"] for r in s4],
                      "S5_names": [r["name"] for r in s5]}
            print(f"| {m} | {sig} | {prem}/{len(R)} | {len(s4)}（{len({seed_of(r) for r in s4})}/"
                  f"{len({template_of(r) for r in s4})}） | {len(s5)}（{len({seed_of(r) for r in s5})}/"
                  f"{len({template_of(r) for r in s5})}） | {fmt(mk)} | {fmt(mp)} |")
    OUT.setdefault("s4s5", {})[setname] = res


def sens_table():
    rs = [r for r in RECS if r["set"] != "NEW"]
    print(f"\n### 敏感性（V25 + COMP + CONS，{len(rs)} 个实例）\n")
    print("| 运行 | 契约失败 | KM-v2 违规实例 | 后验违规实例 | 每步效用均值 | 相对主配置（κ=0.999）的效用比 均值/最小 | X 比例 |")
    print("|---|---|---|---|---|---|---|")
    for tag in ("IMM", "OPD"):
        base = f"J2|{tag}"
        for k in ("99/100", "999/1000", "999999/1000000"):
            nm = base if k == "999/1000" else f"{base}|kappa={k}"
            R = [(r, r["runs"][nm]) for r in rs if nm in r["runs"]]
            u = [fr(x["U"]) / x["H"] for _, x in R]
            rat = [fr(x["U"]) / fr(r["runs"][base]["U"]) for r, x in R if fr(r["runs"][base]["U"]) > 0]
            print(f"| KM2-{tag} κ={k} | {sum(not x['contract_ok'] for _, x in R)} | "
                  f"{sum(fr(x['km2_mass']) > 0 for _, x in R)} | {sum(x['p_viol'] > 0 for _, x in R)} | "
                  f"{fmt(sum(u) / len(u))} | {fmt(sum(rat) / len(rat))}/{fmt(min(rat))} | "
                  f"{fmt(sum(fr(x['rates']['X']) for _, x in R) / len(R))} |")
    for tag in ("IMM", "OPD"):
        for v in ("1", "2"):
            nm = f"J{v}|{tag}|eta=1"
            R = [(r, r["runs"][nm]) for r in rs if nm in r["runs"]]
            u = [fr(x["U"]) / x["H"] for _, x in R]
            el = [fr(x["eff_later"]) for _, x in R if x["eff_later"] is not None]
            print(f"| KM{v}-{tag} η=1>β | {sum(not x['contract_ok'] for _, x in R)} | "
                  f"{sum(fr(x['km2_mass']) > 0 for _, x in R)} | {sum(x['p_viol'] > 0 for _, x in R)} | "
                  f"{fmt(sum(u) / len(u))} | （后续有效服务率 {fmt(sum(el) / len(el))}） | "
                  f"{fmt(sum(fr(x['rates']['X']) for _, x in R) / len(R))} |")
    # paired eta=1 ratio
    for tag in ("IMM", "OPD"):
        a = [(fr(r["runs"][f"J2|{tag}|eta=1"]["U"]), fr(r["runs"][f"J1|{tag}|eta=1"]["U"])) for r in rs
             if f"J2|{tag}|eta=1" in r["runs"]]
        rat = [x / y for x, y in a if y > 0]
        print(f"\nη=1 配对 KM2-{tag}/KM1-{tag}：效用比均值 {fmt(sum(rat) / len(rat))}，最小 {fmt(min(rat))}，"
              f"KM-v2 为 0 而 KM-v1 > 0：{sum(1 for x, y in a if y > 0 and x == 0)} / {len(a)}")


def opd_table():
    print("\n### OPD 与 IMMEDIATE 的差别、OPD 压力实例\n")
    for setname, pred in SETS:
        rs = [r for r in RECS if pred(r)]
        d1 = sum(not r["same_tree_J1_IMM_vs_OPD"] for r in rs)
        d2 = sum(not r["same_tree_J2_IMM_vs_OPD"] for r in rs)
        print(f"- {setname}：最终树不同的实例 KM-v1 {d1}/{len(rs)}，KM-v2 {d2}/{len(rs)}")
    print("\n| OPD 压力实例 | KM1-IMM U / KM-v2 泄露 | KM1-OPD U / KM-v2 泄露 | KM2-IMM U / 泄露 | KM2-OPD U / 泄露 |"
          " S5(KM1-OPD, v2) | S5(KM2-OPD, v2) |")
    print("|---|---|---|---|---|---|---|")
    for r in RECS:
        if not r["opd_stress"]:
            continue
        cells = []
        for m, key in METH.items():
            x = r["runs"][key]
            cells.append(f"{fmt(fr(x['U']))} / {fmt(fr(x['km2_mass']))}")
        s5a = r["s4s5"].get("KM1-OPD|v2", {})
        s5b = r["s4s5"].get("KM2-OPD|v2", {})
        print(f"| {r['name']} | " + " | ".join(cells) + f" | {s5a.get('S5')} ({fmt(fr(s5a.get('S5_K_mass', '0')))}) | "
              f"{s5b.get('S5')} ({fmt(fr(s5b.get('S5_K_mass', '0')))}) |")


def cons_table():
    print("\n### 构造例与 COMP（逐实例）\n")
    print("| 实例 | KM1-IMM U / KM-v2 泄露 | KM1-OPD | KM2-IMM | KM2-OPD | KM2/KM1 代价（IMM） |")
    print("|---|---|---|---|---|---|")
    for r in RECS:
        if r["set"] not in ("CONS", "COMP") and r["meta"].get("layer") != "L3":
            continue
        cells = [f"{fr(r['runs'][k]['U'])} / {fr(r['runs'][k]['km2_mass'])}" for k in METH.values()]
        a, b = fr(r["runs"]["J2|IMM"]["U"]), fr(r["runs"]["J1|IMM"]["U"])
        cost = f"{fmt(1 - a / b)}" if b > 0 else "—"
        print(f"| {r['name']} | " + " | ".join(cells) + f" | {cost} |")


def runtime_table():
    print("\n### 运行时间与内存\n")
    print("| 集合 | 方法 | 建树耗时 均值 / 中位 / 最大 (s) | 单信息集最大决策耗时 (s) | LP 数 均值 | LP 最大行 × 列 |")
    print("|---|---|---|---|---|---|")
    for setname, pred in SETS:
        rs = [r for r in RECS if pred(r)]
        for m, key in METH.items():
            R = [r["runs"][key] for r in rs if key in r["runs"]]
            t = sorted(x["t_build_s"] for x in R)
            print(f"| {setname} | {m} | {sum(t) / len(t):.2f} / {t[len(t) // 2]:.2f} / {t[-1]:.1f} | "
                  f"{max(x['dec_ms_max'] for x in R) / 1000:.2f} | {sum(x['n_lp'] for x in R) / len(R):.1f} | "
                  f"{max(x['lp_max_rows'] for x in R)} × {max(x['lp_max_cols'] for x in R)} |")
    print("\n| 集合 | 单实例全部运行墙钟 均值 / 最大 (s) | 进程峰值 RSS 均值 / 最大 (MB) |")
    print("|---|---|---|")
    for setname, pred in SETS:
        rs = [r for r in RECS if pred(r)]
        w = [r["wall_s"] for r in rs]
        m = [r["maxrss_MB"] for r in rs]
        print(f"| {setname} | {sum(w) / len(w):.1f} / {max(w):.1f} | {sum(m) / len(m):.1f} / {max(m):.1f} |")
    tm = [(r["name"], r["runs"]["J2|IMM"].get("tracemalloc_peak_MB")) for r in RECS
          if r["runs"].get("J2|IMM", {}).get("tracemalloc_peak_MB") is not None]
    print("\ntracemalloc（KM2-IMM 单次运行峰值）：" + "；".join(f"{n} {v:.1f} MB" for n, v in tm))
    by_w = defaultdict(list)
    for r in RECS:
        by_w[r["n_worlds"]].append(r["runs"]["J2|IMM"]["t_build_s"])
    print("\nKM2-IMM 建树耗时按世界数：" + "；".join(f"{w} 个世界 {len(v)} 例 均值 {sum(v) / len(v):.1f}s 最大 "
                                              f"{max(v):.1f}s" for w, v in sorted(by_w.items())))


def misc():
    print("\n### 其它核对\n")
    fi = [r for r in RECS if "fengine_identity" in r]
    ok = sum(all(r["fengine_identity"].values()) for r in fi)
    print(f"- KM-v1 方法与 fengine 逐树相同：{ok}/{len(fi)} 个实例（各含 IMM、OPD）")
    errs = [(r["name"], r["errors"]) for r in RECS if r.get("errors")]
    print(f"- InvariantError：{len(errs)} {errs[:5]}")
    allruns = [(r["name"], n, x) for r in RECS for n, x in r["runs"].items()]
    print(f"- 运行总数 {len(allruns)}；契约失败 {sum(not x['contract_ok'] for _, _, x in allruns)}；"
          f"认证删除（LP 或 v1 确定性项）{sum(sum(x['cert_fail'].values()) for _, _, x in allruns)}；"
          f"LP 不可行 {sum(x['lp_infeasible'] for _, _, x in allruns)}；不变式破坏 {sum(x['invariant_breaks'] for _, _, x in allruns)}")
    km2_k2 = [(r["name"], n) for r, n in ((r, n) for r in RECS for n in r["runs"]) if n.startswith("K2|")
              and fr(r["runs"][n]["km2_mass"]) > 0]
    print(f"- K2-only 的 KM-v2 违规：{len(km2_k2)}")
    skipped = [json.loads(line) for line in (HERE / "results" / "dev_results.jsonl").read_text().splitlines()]
    sk = [r["name"] for r in skipped if r.get("skipped")]
    print(f"- 被生成器结构检查排除：{len(sk)} {sk[:10]}")


def collapse_list():
    print("\n### 效用崩溃与 KM-v1 泄露的逐实例列表（FAILURES.md 用）\n")
    for r in RECS:
        for m2, m1 in PAIR.items():
            a, b = fr(r["runs"][METH[m2]]["U"]), fr(r["runs"][METH[m1]]["U"])
            if b > 0 and a / b <= F(1, 2):
                print(f"- 崩溃 {m2}: {r['name']} U {a} vs {m1} {b}（比 {fmt(a / b)}），世界 {r['n_worlds']}，"
                      f"N={r['N']} k_comb={r['k_comb']} k_prob={r['k_prob']}，X {fmt(fr(r['runs'][METH[m2]]['rates']['X']))}")


if __name__ == "__main__":
    counts_table()
    print("\n## 安全（零容差）")
    for nm, pred in SETS:
        method_table(nm, pred)
    print("\n## 效用")
    for nm, pred in SETS:
        utility_table(nm, pred)
    print("\n## S4 / S5")
    for nm, pred in SETS:
        s4s5_table(nm, pred)
    sens_table()
    opd_table()
    cons_table()
    runtime_table()
    misc()
    if "--collapse" in sys.argv:
        collapse_list()
    (HERE / "results" / "dev_summary.json").write_text(json.dumps(OUT, default=str, indent=1, ensure_ascii=False))
