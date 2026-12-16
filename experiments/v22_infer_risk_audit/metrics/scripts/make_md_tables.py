"""Render ../tables_all.csv + ../tables_amplification.csv as markdown tables (stdout)."""
from __future__ import annotations

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
T = list(csv.DictReader(open(os.path.join(HERE, "..", "tables_all.csv"))))
A = {(r["source"], r["group"]): r for r in csv.DictReader(open(os.path.join(HERE, "..", "tables_amplification.csv")))}


def f(x, nd=3):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if v != v:
        return "—"
    if v == 0:
        return "0"
    if abs(v) < 1e-12:
        return "0*"
    if abs(v) < 10 ** -nd:
        return f"{v:.1e}"
    return f"{v:.{nd}f}"


def amp_key(src, grp):
    if src.startswith("G5"):
        return None
    if src in ("D1", "D1FIFTH"):
        return (src, f"{grp.split('|')[0]}|{grp.rsplit('=', 1)[1]}")
    if src == "EDU":
        return (src, grp)
    if src == "OPENMAIC":
        return (src, grp) if "|" not in grp else None
    return (src, grp)


def sel(src, pred=lambda g: True):
    return [r for r in T if r["source"] == src and pred(r["group"])]


def mi_table(rows):
    out = ["| 组 | 槽位数 | I(S;Y,D)=I(S;O) | I(S;Y) | I(S;D) | I(S;D\\|Y) | I(S;Y\\|D) | I(S;D)/I(S;Y,D) | "
           "I(S;D\\|Y)/I(S;Y,D) | I(S;D)>0 的槽位比例 | max I(S;D) | 单步 I(S;O_t\\|H) | 单步 I(S;D_t\\|H) | "
           "单步 I(S;Y_t\\|H) | 单步 I(S;D_t\\|Y_t,H) |",
           "|" + "---|" * 15]
    for r in rows:
        out.append("| " + " | ".join([r["group"], r["n_slots"], f(r["I_YD"], 4), f(r["I_Y"], 4), f(r["I_D"], 4),
                                       f(r["I_DgY"], 4), f(r["I_YgD"], 4), f(r["D_share"]), f(r["DgY_share"]),
                                       f(r["frac_slots_I_D_pos"]), f(r["max_I_D"]), f(r["step_O"], 4),
                                       f(r["step_D"], 4), f(r["step_Y"], 4), f(r["step_DgY"], 4)]) + " |")
    return "\n".join(out)


def multi_table(rows):
    out = ["| 组 | E[V1 先验] | E[V1 后验] | 加性增益 | 乘法增益（槽位均值 / 比值的期望之比） | E[(P(s*\\|o)−P(s*))⁺]（s*=真值 / 最坏） | "
           "max 增量（s*=真值） | E[P(s*\\|O)−P(s*) \\| S=s*] | 放大倍数 P50/P90/P99/max（按 P(o)） | "
           "放大 P90（按 P(o\\|s*)） | 历史最大 V1 | 历史最大 P(s*\\|·) | 累计越界率（相对阈值 / 固定 τ） | "
           "字面读法：声称 V1 / 实际猜中率 / 有效信息 | 有符号增量守恒检查 max\\|·\\| |",
           "|" + "---|" * 15]
    for r in rows:
        k = amp_key(r["source"], r["group"])
        a = A.get(k) if k else None
        amp = (f"{f(a['amp_o_p50'], 2)}/{f(a['amp_o_p90'], 2)}/{f(a['amp_o_p99'], 2)}/{f(a['amp_max'], 2)}"
               if a else "—")
        amps = f(a["amp_s_p90"], 2) if a else "—"
        ratio = float(r["V1_post"]) / float(r["V1_prior"])
        out.append("| " + " | ".join([
            r["group"], f(r["V1_prior"]), f(r["V1_post"]), f(r["V1_gain_add"]),
            f"{f(r['V1_gain_mult'], 2)} / {f(ratio, 2)}",
            f"{f(r['pos_true'], 4)} / {f(r['pos_worst'], 4)}", f(r["max_max_inc_true"]), f(r["cond_inc_true"], 4),
            amp, amps, f(r["hist_max_V1"]), f(r["hist_max_p_true"]),
            f"{f(r['cum_viol_rel'], 4)} / {f(r['cum_viol_fixed_tau'], 4)}",
            f"{f(r['lit_V1_claimed'])} / {f(r['lit_guess_actual'])} / {f(r['lit_eff_info'], 4)}",
            f(r["max_signed_abs_max"])]) + " |")
    return "\n".join(out)


def main():
    blocks = [
        ("DS（k = 1；槽位 = 单位 × 序列）", sel("DS")),
        ("G5（= DS 冻结组在 G5 的 112 个单位上的子集）", sel("G5(DS subset)")),
        ("D1（N = 3，k = 2；槽位 = 单位 × 序列 × 视图；|c| = 3 为大联盟，不受保护，只作描述）", sel("D1")),
        ("D1 第五类场景（新种子 520000–520999；ACTUAL_GATE 对 IMMEDIATE）", sel("D1FIFTH")),
        ("教育 P1，τ = 3/4（槽位 = 实例 × 受保护视图；τ = 1/2 见 tables_all.csv）",
         sel("EDU", lambda g: g.split("|")[1] == "0.75")),
        ("OpenMAIC（hostinf 精确枚举，按策略读法；槽位 = 场景 × 视图）", sel("OPENMAIC")),
    ]
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    for title, rows in blocks:
        if not rows:
            continue
        if which in ("both", "mi"):
            print(f"\n#### {title}：信息量（bit）\n")
            print(mi_table(rows))
        if which in ("both", "multi"):
            print(f"\n#### {title}：多指标\n")
            print(multi_table(rows))


if __name__ == "__main__":
    main()
