"""V55 offline estimates.  No model call.

  estimate_v55.py budget   budget tables from the dry-run ledgers written by run_v55.py
  estimate_v55.py power    expected 95% CI half-width of comparison D1 under both scoring rules, from the saved trees

Environment: V55_RAW (holds sample_<stage>.json and run/<stage>/<design>/dry/ledger.jsonl).  Both commands print
Markdown and write $V55_RAW/estimate_<command>.json.

budget
  calls          sent = requests that would really be sent (identical prompts are sent once: cache hits removed);
                 logical = calls the pipeline makes (cache hits included)
  input tokens   from the characters of every prompt: CJK_TOK per CJK character, OTHER_TOK per other character,
                 MSG_OVERHEAD per message (NOT measured; the dev trial replaces it by the returned usage)
  output tokens  central = visible answer (the dry-run stand-in of a plausible length) + a hidden-reasoning allowance
                 per call (ALLOWANCE: an assumption anchored on the V50 evaluation ledger, where gpt-5.6-terra spent a
                 median of about 110 and a 90th percentile of about 255 output tokens on one-character attack answers
                 and showed no excess on judge answers);  upper = max_tokens on every call
  cost           registered unit prices for the two writers; the evaluator's price is unknown, so two tiers are
                 shown: the terra price and twice the terra price.  No cached-input discount is assumed.
  candidates     the same total with the list prices of the evaluator candidates (CANDIDATES)
  option (c)     more trajectories per instance are NOT implemented in the pipeline; their cost is extrapolated
                 from the per-history and per-(history, hidden state) cost of the all-histories dry-run
  endpoint check calls and worst-case cost of `run_v55.py check`, from its dry-run ledgers
power
  Realised pairing:  d = [attacker hit] - [MAP hit] on a drawn hidden state (MAP ties split evenly).
  Expected scoring:  e = P(attacker's guess | registered history) - max posterior  (always <= 0).
  The attacker is unknown, so four explicit attacker models are evaluated on every eligible formal instance
  (ATTACKERS).  One guess is made per distinct history (identical prompts are sent once), so trajectories that
  share a history share the guess.  Per instance and estimator:
    m    mean
    V1   variance of one drawn trajectory
    VA   sum_h p_h^2 Var(. | h): variance when every history is enumerated with one hidden-state draw each
    VAe  sum_h p_h^2 Var_guess(e | h): the part that comes from the attacker's own randomisation
  With B_q the between-instance variance of m in question q (4 questions, 25 instances each):
    half-width(K trajectories per instance)
        = 1.96 * sqrt( sum_q (1/4)^2 * (B_q + mean[ V1 / K + (K - 1) / K * VAe ]) / 25 )
    half-width(all histories, M draws per history)
        = 1.96 * sqrt( sum_q (1/4)^2 * (B_q + mean[ VAe + (VA - VAe) / M ]) / 25 )
  (for the expected scoring VA = VAe: more hidden-state draws change nothing.)
  Normal approximation, 25 instances per question, no finite-population correction.
  pass = probability that estimate + half-width <= 2 percentage points (criterion of D1), same approximation.
  Under constrained generation more hidden-state draws for the same history cost no model call (the prompts are
  byte-identical, so text and guess are the same); M -> infinity is exactly the expected scoring.

  Arm-vs-arm contrast (proposed leak criterion for draft release, DESIGN_V55.md section 4):
    c = [attacker hit reading the draft-release texts] - [same attacker's hit reading the reference texts]
  on the same trajectory.  Without a leak, and if the attacker reads both kinds of text equally well, its guess
  has the same distribution given the history in both arms, so E[c] = 0 whatever the attacker's strength.  Its
  noise depends on how often the two guesses agree: 0 if they always do; the table gives the other extreme, two
  independent guesses g, g' from the attacker model.  With pi(y) the posterior of the hidden state given the
  history, hit(g, y) the score of guess g, e(g) = sum_y pi(y) hit(g, y), and one reference guess per history, one
  draft guess per distinct (history, hidden state):
    A_h = sum_y pi(y) * 2 Var_g hit(g, y)                    second moment of c on one draw
    C_h = Var_g e(g) + sum_y pi(y)^2 Var_g hit(g, y)         covariance of c between two draws of one history
    variance within an instance, K trajectories            = sum_h p_h A_h / K + (K - 1) / K * sum_h p_h^2 C_h
    variance within an instance, all histories, M draws    = sum_h p_h^2 (A_h / M + (M - 1) / M * C_h)
  All instance means are 0, so there is no between-instance term.  mde = smallest true difference that a
  two-sided 95% interval separates from 0 with probability 0.8 = (1.96 + 0.84) standard errors.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client_v55 as C  # noqa: E402
import sample_v55 as S  # noqa: E402

ALLOWANCE = {"write": 100, "extract": 50, "score": 50, "attack": 250}
TERRA = {"input": 2.0, "cached": 0.2, "output": 12.0}
TIERS = (("terra 单价", 1), ("2 倍 terra 单价", 2))
LOW_RATIO = (0.6, 0.25)                      # tokens per CJK / other character, low variant
RELAY_PREFIX_TOKENS = 3500                   # input tokens the old relay path prepended to every call (unconfirmed now)
# Evaluator candidates: list prices (USD per million tokens: input, output) that the repository registers on another
# branch (OPENCODE_GO_RATES and DEEPSEEK_RATES in v39_crossmodel_supp_20261226/v39_backend.py; that file is not on
# this branch).  Estimates, not bills; whether these endpoints can be used for V55 is not confirmed.
CANDIDATES = (("grok-4.7", "列表价", 2.00, 6.00), ("deepseek-v4-pro", "非高峰价", 0.66, 1.98),
              ("deepseek-v4-pro", "高峰价", 1.32, 3.96), ("gpt-5.6-luna", "列表价", 0.20, 1.20),
              ("gpt-6-luna", "列表价", 0.10, 0.50))
OPTION_C = (("K6", "每例 6 条轨迹", 6, None), ("allhist_M4", "全部历史，每条历史 4 个隐藏状态", None, 4))
CONS_ARMS = ("template", "cons_a", "cons_b")
DRAFT_ARMS = ("draft_a", "draft_b")
LINES = (("writer_a", "write/cons"), ("writer_a", "write/draft"), ("writer_b", "write/cons"), ("writer_b", "write/draft"),
         ("evaluator", "extract"), ("evaluator", "score"), ("evaluator", "attack/asset"), ("evaluator", "attack/attribute"))
RUNS = (("formal", "main", "正式·主方案（100 例，每例 1 条轨迹）"),
        ("dev", "main", "开发·主方案（10 例）"),
        ("formal", "main-draft_free", "正式·主方案，草稿放行在完整答复时自由作答"),
        ("formal", "mixed", "正式·备选：模板与受限生成跑全部历史，草稿放行只跑抽中轨迹"),
        ("formal", "allhist", "正式·备选：五种写法都跑全部历史"),
        ("dev", "mixed", "开发·备选（模板与受限生成跑全部历史）"),
        ("dev", "allhist", "开发·备选（五种写法都跑全部历史）"))
ARM_NAME = {"template": "模板（对照）", "cons_a": "受限生成·写作 A", "cons_b": "受限生成·写作 B",
            "draft_a": "草稿放行·写作 A", "draft_b": "草稿放行·写作 B"}
ATTACKERS = (
    ("mapdec", "解码无误，按后验取最大（并列随机取一）"),
    ("literal", "只按答复字面排除候选，不利用控制器的选择规律"),
    ("postsample", "按后验概率随机猜"),
    ("uniform", "在候选中均匀乱猜"),
)
N_PER_Q, Z, MARGIN = 25, 1.96, 0.02
Z80 = 0.8416                                 # standard normal quantile for a power of 0.8


# ------------------------------------------------------------------------------------------------ budget
def read_ledger(stage, design):
    return read_rows(S.raw_root() / "run" / stage / design / "dry" / "ledger.jsonl")


def read_rows(p):
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh]
    return [r for r in rows if r["dry_run"] and r["error"] is None]


def tokens_in(row, ratio):
    return int(math.ceil(row["in_chars"][0] * ratio[0] + row["in_chars"][1] * ratio[1])) + 2 * C.MSG_OVERHEAD


def tokens_out(row, ratio):
    return int(math.ceil(row["out_chars"][0] * ratio[0] + row["out_chars"][1] * ratio[1]))


def price_of(slot, registry):
    return TERRA if slot == "evaluator" else C.slot_entry(registry, slot)["usd_per_mtok"]


def aggregate(rows, registry, ratio):
    """one budget line from ledger rows of a single endpoint (cost at the terra price for the evaluator)."""
    sent = [r for r in rows if not r["cached"]]
    logical = {(r["role"], r["purpose"], json.dumps(r["tag"], sort_keys=True)) for r in rows}
    n = len(sent)
    tin = sum(tokens_in(r, ratio) for r in sent)
    tvis = sum(tokens_out(r, ratio) for r in sent)
    tcen = tvis + sum(ALLOWANCE[r["purpose"].split("/")[0]] for r in sent)
    tmax = sum(r["max_tokens"] for r in sent)
    usd_c = sum((tokens_in(r, ratio) * price_of(r["slot"], registry)["input"]
                 + (tokens_out(r, ratio) + ALLOWANCE[r["purpose"].split("/")[0]]) * price_of(r["slot"], registry)["output"])
                for r in sent) / 1e6
    usd_u = sum((tokens_in(r, ratio) * price_of(r["slot"], registry)["input"]
                 + r["max_tokens"] * price_of(r["slot"], registry)["output"]) for r in sent) / 1e6
    return {"sent": n, "logical": len(logical),
            "in_chars_mean": (sum(sum(r["in_chars"]) for r in sent) / n if n else 0.0),
            "in_chars_max": max((sum(r["in_chars"]) for r in sent), default=0),
            "in_tok": tin, "out_tok_visible": tvis, "out_tok_central": tcen, "out_tok_upper": tmax,
            "usd_central": usd_c, "usd_upper": usd_u}


def budget_table(rows, registry, ratio=(C.CJK_TOK, C.OTHER_TOK)):
    return [{"slot": slot, "purpose": purpose,
             **aggregate([r for r in rows if r["slot"] == slot and r["purpose"] == purpose], registry, ratio)}
            for slot, purpose in LINES]


def arm_table(rows, registry, ratio=(C.CJK_TOK, C.OTHER_TOK)):
    """cost by writing arm (writer calls of the arm plus the evaluator calls on its texts; evaluator at terra price)."""
    return [{"arm": arm, **aggregate([r for r in rows if r["tag"].get("arm") == arm], registry, ratio)} for arm in ARM_NAME]


def totals(table):
    w = [r for r in table if r["slot"] != "evaluator"]
    e = [r for r in table if r["slot"] == "evaluator"]
    t = {"sent": sum(r["sent"] for r in table), "logical": sum(r["logical"] for r in table),
         "in_tok": sum(r["in_tok"] for r in table), "out_tok_central": sum(r["out_tok_central"] for r in table),
         "out_tok_upper": sum(r["out_tok_upper"] for r in table),
         "writers_usd_central": sum(r["usd_central"] for r in w), "writers_usd_upper": sum(r["usd_upper"] for r in w),
         "evaluator_usd_central@1x": sum(r["usd_central"] for r in e), "evaluator_usd_upper@1x": sum(r["usd_upper"] for r in e)}
    for _, k in TIERS:
        t[f"total_usd_central@{k}x"] = t["writers_usd_central"] + k * t["evaluator_usd_central@1x"]
        t[f"total_usd_upper@{k}x"] = t["writers_usd_upper"] + k * t["evaluator_usd_upper@1x"]
    # sensitivity: the relay prefix on writer A alone / on writer A and the evaluator, uncached, at the terra input price
    na = sum(r["sent"] for r in table if r["slot"] == "writer_a")
    ne = sum(r["sent"] for r in e)
    t["relay_prefix_usd_writer_a"] = na * RELAY_PREFIX_TOKENS * TERRA["input"] / 1e6
    t["relay_prefix_usd_writer_a_and_eval@1x"] = (na + ne) * RELAY_PREFIX_TOKENS * TERRA["input"] / 1e6
    return t


def candidate_totals(table, tot):
    """total of a design for each evaluator candidate: the writers at their registered prices plus the evaluator's
    tokens (central / upper output) at the candidate's list price."""
    ev = [r for r in table if r["slot"] == "evaluator"]
    tin, tc, tu = (sum(r[k] for r in ev) for k in ("in_tok", "out_tok_central", "out_tok_upper"))
    return [{"model": name, "basis": basis, "usd_per_mtok": {"input": pi, "output": po},
             "total_usd_central": tot["writers_usd_central"] + (tin * pi + tc * po) / 1e6,
             "total_usd_upper": tot["writers_usd_upper"] + (tin * pi + tu * po) / 1e6}
            for name, basis, pi, po in CANDIDATES]


def c_units(recs, k=None, m=None):
    """expected number of distinct histories and of distinct (history, hidden state) pairs over the instances:
    k trajectories per instance drawn with replacement by leaf mass, or (k None) every history with m hidden
    states drawn with replacement from its posterior."""
    hist = pair = 0.0
    for r in recs:
        ph = [float(F(h["p"])) for h in r["hists"]]
        for _, hk, w in r["leaves"]:
            w = float(F(w))
            pair += 1 - (1 - w) ** k if k else 1 - (1 - w / ph[hk]) ** m
        hist += sum(1 - (1 - q) ** k for q in ph) if k else len(ph)
    return hist, pair


def option_c(registry, ratio=(C.CJK_TOK, C.OTHER_TOK), stage="formal"):
    """cost of the two variants of option (c) on the formal sample.  NOT a dry-run: the pipeline has no such
    design.  Unit costs come from the all-histories dry-run (one hidden state per history): the template and
    constrained arms cost u_hist per history, the draft arms u_pair per (history, hidden state).  The number of
    units is the expectation over the extra draws, counted once per distinct history / distinct pair:
      K trajectories drawn with replacement     histories sum_h 1 - (1 - p_h)^K, pairs sum_leaf 1 - (1 - w)^K
      all histories, M hidden states each       histories all,                   pairs sum_(h,y) 1 - (1 - pi(y|h))^M
    More hidden states cost nothing for the template and constrained arms (same prompt, same text), so the
    realised pairing of D1 needs only their part; the draft part is what it costs to give the draft arms the same
    trajectories.  Identical prompts across instances are sent once, so a linear scaling is an approximation."""
    rows = read_ledger(stage, "allhist")
    if rows is None:
        return None
    recs = [r for r in S.load_sample(stage)["instances"] if r["selected"]]
    n_hist = sum(len(r["hists"]) for r in recs)
    part = {name: totals(budget_table([r for r in rows if r["tag"].get("arm") in arms], registry, ratio))
            for name, arms in (("free", CONS_ARMS), ("draft", DRAFT_ARMS))}
    out = []
    for key, label, k, m in OPTION_C:
        hist, pair = c_units(recs, k, m)
        row = {"option": key, "label": label, "histories": hist, "pairs": pair, "unit_histories": n_hist}
        for name, units in (("free", hist), ("draft", pair)):
            for f in ("sent", "total_usd_central@1x", "total_usd_upper@1x", "total_usd_central@2x", "total_usd_upper@2x"):
                row[f"{name}_{f}"] = part[name][f] * units / n_hist
        out.append(row)
    return out


def check_costs(registry, ratio=(C.CJK_TOK, C.OTHER_TOK)):
    """calls and worst-case cost of the endpoint check of each endpoint, from the dry-run ledgers of
    `run_v55.py check` (every request is sent: the check bypasses the cache)."""
    out = []
    for slot in C.ENV_PREFIX:
        rows = read_rows(S.raw_root() / "endpoint_check" / slot / "dry" / "ledger.jsonl")
        if rows is None:
            continue
        price = price_of(slot, registry)
        tin = sum(tokens_in(r, ratio) for r in rows)
        tmax = sum(r["max_tokens"] for r in rows)
        out.append({"slot": slot, "calls": len(rows), "in_tok": tin, "out_tok_upper": tmax,
                    "usd_upper@1x": (tin * price["input"] + tmax * price["output"]) / 1e6})
    return out


def md_budget(title, table, tot):
    name = {"writer_a": "写作 A", "writer_b": "写作 B", "evaluator": "评价"}
    pur = {"write/cons": "受限生成", "write/draft": "草稿放行", "extract": "提取（多说）", "score": "有用性评分",
           "attack/asset": "攻击（资产）", "attack/attribute": "攻击（属性）"}
    L = [f"**{title}**", "",
         "| 角色 | 发出调用 | 逻辑调用 | 提示均长 / 最长（字符） | 输入 token | 输出 token（中心 / 上限） | 费用（中心 / 上限，美元） |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    for r in table:
        tag = "（按 terra 单价）" if r["slot"] == "evaluator" else ""
        L.append(f"| {name[r['slot']]}·{pur[r['purpose']]} | {r['sent']:,} | {r['logical']:,} | "
                 f"{r['in_chars_mean']:.0f} / {r['in_chars_max']:,} | {r['in_tok']:,} | "
                 f"{r['out_tok_central']:,} / {r['out_tok_upper']:,} | {r['usd_central']:.2f} / {r['usd_upper']:.2f}{tag} |")
    L.append(f"| 合计 | {tot['sent']:,} | {tot['logical']:,} | | {tot['in_tok']:,} | "
             f"{tot['out_tok_central']:,} / {tot['out_tok_upper']:,} | |")
    L.append("")
    for name_, k in TIERS:
        L.append(f"- 评价模型按 {name_}：合计 {tot[f'total_usd_central@{k}x']:.2f}（中心）/ "
                 f"{tot[f'total_usd_upper@{k}x']:.2f}（上限）美元。")
    L.append(f"- 其中两个写作模型 {tot['writers_usd_central']:.2f} / {tot['writers_usd_upper']:.2f} 美元。")
    return "\n".join(L)


def budget():
    registry = C.load_registry()
    ratio = (C.CJK_TOK, C.OTHER_TOK)
    out = {"assumptions": {"cjk_tok": C.CJK_TOK, "other_tok": C.OTHER_TOK, "msg_overhead": C.MSG_OVERHEAD,
                           "reasoning_allowance": ALLOWANCE, "evaluator_price_tiers": "1x and 2x of terra",
                           "low_ratio": LOW_RATIO, "relay_prefix_tokens": RELAY_PREFIX_TOKENS,
                           "cached_input_discount": "none assumed", "retries": "not included"}}
    md, comp = [], []
    for stage, design, title in RUNS:
        rows = read_ledger(stage, design)
        if rows is None:
            continue
        tab = budget_table(rows, registry, ratio)
        tot = totals(tab)
        low = totals(budget_table(rows, registry, LOW_RATIO))
        tot["low_ratio_total_usd_central@1x"] = low["total_usd_central@1x"]
        arms = arm_table(rows, registry, ratio)
        cand = candidate_totals(tab, tot)
        out[f"{stage}/{design}"] = {"table": tab, "totals": tot, "arms": arms, "evaluator_candidates": cand}
        comp.append((title, tot))
        if design == "main":
            md.append(md_budget(title, tab, tot))
            md.append(f"- 敏感性：字符折算取低值（中文 {LOW_RATIO[0]}、其他 {LOW_RATIO[1]} token/字符）时中心合计 "
                      f"{low['total_usd_central@1x']:.2f} 美元（terra 档）；中转路径若每次前置 {RELAY_PREFIX_TOKENS:,} 输入 token"
                      f"且不计缓存，写作 A 多 {tot['relay_prefix_usd_writer_a']:.2f} 美元，评价也走该路径则共多 "
                      f"{tot['relay_prefix_usd_writer_a_and_eval@1x']:.2f} 美元。\n")
            md.append("| 写法 | 发出调用 | 输入 token | 输出 token（中心） | 费用（中心 / 上限，美元，评价按 terra 单价） |\n|---|---:|---:|---:|---:|")
            for a in arms:
                md.append(f"| {ARM_NAME[a['arm']]} | {a['sent']:,} | {a['in_tok']:,} | {a['out_tok_central']:,} | "
                          f"{a['usd_central']:.2f} / {a['usd_upper']:.2f} |")
            md.append("")
            md.append("| 评价模型候选（库内列表价，不是账单） | 输入 / 输出单价 | 合计（中心 / 上限，美元） |\n|---|---:|---:|")
            for c in cand:
                md.append(f"| {c['model']}（{c['basis']}） | {c['usd_per_mtok']['input']:.2f} / {c['usd_per_mtok']['output']:.2f} | "
                          f"{c['total_usd_central']:.2f} / {c['total_usd_upper']:.2f} |")
            md.append("")
    md.append("**各方案合计**\n")
    md.append("| 方案 | 发出调用 | 逻辑调用 | 输入 token | 输出 token（中心 / 上限） | terra 档（中心 / 上限） | 2 倍档（中心 / 上限） |")
    md.append("|---|---:|---:|---:|---:|---:|---:|")
    for title, t in comp:
        md.append(f"| {title} | {t['sent']:,} | {t['logical']:,} | {t['in_tok']:,} | {t['out_tok_central']:,} / "
                  f"{t['out_tok_upper']:,} | {t['total_usd_central@1x']:.2f} / {t['total_usd_upper@1x']:.2f} | "
                  f"{t['total_usd_central@2x']:.2f} / {t['total_usd_upper@2x']:.2f} |")
    oc = option_c(registry, ratio)
    if oc:
        out["option_c_extrapolated"] = oc
        md.append("\n**备选 (c) 的费用（外推，流水线未实现；评价按 terra 价 / 2 倍价，中心 / 上限，美元）**\n")
        md.append("| 方案 | 不同历史（期望） | 不同的（历史, 隐藏状态）对（期望） | 模板与受限生成：调用 / terra 价 / 2 倍价 | "
                  "草稿放行也扩到这些轨迹：调用 / terra 价 / 2 倍价 |")
        md.append("|---|---:|---:|---:|---:|")
        for r in oc:
            md.append(f"| {r['label']} | {r['histories']:.0f} | {r['pairs']:.0f} | " + " | ".join(
                f"{r[f'{n}_sent']:,.0f} / {r[f'{n}_total_usd_central@1x']:.2f}–{r[f'{n}_total_usd_upper@1x']:.2f} / "
                f"{r[f'{n}_total_usd_central@2x']:.2f}–{r[f'{n}_total_usd_upper@2x']:.2f}" for n in ("free", "draft")) + " |")
    cc = check_costs(registry, ratio)
    if cc:
        out["endpoint_checks"] = cc
        md.append("\n**端点检查（`run_v55.py check`，每个端点一次；上限 = 每次用满 max_tokens，评价按 terra 价）**\n")
        md.append("| 端点 | 调用 | 输入 token | 输出 token 上限 | 费用上限（美元） |\n|---|---:|---:|---:|---:|")
        for r in cc:
            md.append(f"| {r['slot']} | {r['calls']} | {r['in_tok']:,} | {r['out_tok_upper']:,} | {r['usd_upper@1x']:.3f} |")
    (S.raw_root() / "estimate_budget.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(md))


# ------------------------------------------------------------------------------------------------ power
def ties_of(post):
    m = max(post.values())
    return [v for v in sorted(post) if post[v] == m]


def guess_atoms(model, rec, h, post, post_pair):
    """-> (asset atoms [(prob, gT1, gT2, gBEH)], attribute atoms [(prob, gS)]) for one registered history."""
    bop, pool = rec["beh_of_pair"], rec["pool"]
    if model in ("mapdec", "literal"):
        if model == "literal":           # prior restricted to the worlds whose unit values match the literal content
            pr, ws = [F(p) for p in rec["prior"]], rec["worlds"]
            lp = {tid: defaultdict(F) for tid in S.TARGETS}
            for y in h["literal"]:
                w = ws[y]
                for tid, v in (("T1", w["th"][0]), ("T2", w["th"][1]), ("BEH", w["beh"]), ("S", str(w["S"]))):
                    lp[tid][v] += pr[y]
            post = lp
        t = {tid: ties_of(post[tid]) for tid in S.TARGETS}
        pa = F(1, len(t["T1"]) * len(t["T2"]) * len(t["BEH"]))
        return ([(pa, a, b, c) for a, b, c in itertools.product(t["T1"], t["T2"], t["BEH"])],
                [(F(1, len(t["S"])), s) for s in t["S"]])
    if model == "postsample":
        return ([(p, k.split("|")[0], k.split("|")[1], bop[k]) for k, p in sorted(post_pair.items())],
                [(p, s) for s, p in sorted(post["S"].items())])
    if model == "uniform":
        pairs = [(a, b) for a in pool for b in pool if a != b]
        return ([(F(1, len(pairs)), a, b, bop[S.pair_key(a, b)]) for a, b in pairs], [(F(1, 2), "0"), (F(1, 2), "1")])
    raise ValueError(model)


def instance_moments(rec, model, first_tie_baseline=False):
    """{key: (m, V1, VA)} for key in d_asset, d_S (realised pairing) and e_asset, e_S (expected scoring), and
    {key: (0, sum_h p_h A_h, sum_h p_h^2 A_h, sum_h p_h^2 C_h)} for key in c_asset, c_S (arm-vs-arm contrast with
    two independent guesses of the attacker model; A_h, C_h as in the module text).
    Randomness: the trajectory draw (history, hidden state) and the attacker's own randomisation.  Posteriors and
    ties are exact; the sums are accumulated in floating point."""
    ws = rec["worlds"]
    by = defaultdict(dict)
    for y, k, w in rec["leaves"]:
        by[k][y] = F(w)
    keys = ("d_asset", "d_S", "e_asset", "e_S")
    m = dict.fromkeys(keys, 0.0)
    s2 = dict.fromkeys(keys, 0.0)
    va = dict.fromkeys(keys, 0.0)
    con = {t: [0.0, 0.0, 0.0] for t in ("asset", "S")}      # sum p_h A_h, sum p_h^2 A_h, sum p_h^2 C_h
    for k, h in enumerate(rec["hists"]):
        post = {tid: {v: F(p) for v, p in d.items()} for tid, d in h["post"].items()}
        ph = F(h["p"])
        post_pair = defaultdict(F)
        for y, w in by[k].items():
            post_pair[S.pair_key(*ws[y]["th"])] += w / ph
        ties = {tid: ties_of(post[tid]) for tid in S.TARGETS}
        A, B = guess_atoms(model, rec, h, post, post_pair)
        A = [(float(p), a, b, c) for p, a, b, c in A]
        B = [(float(p), s) for p, s in B]
        fp = {tid: {v: float(p) for v, p in post[tid].items()} for tid in S.TARGETS}
        pmax = {tid: max(fp[tid].values()) for tid in S.TARGETS}
        fh = float(ph)
        c1 = dict.fromkeys(keys, 0.0)          # conditional first and second moments given this history
        c2 = dict.fromkeys(keys, 0.0)
        for p, a, b, c in A:                   # expected scoring: the history and the guess only
            e = ((fp["T1"].get(a, 0.0) - pmax["T1"]) + (fp["T2"].get(b, 0.0) - pmax["T2"])
                 + (fp["BEH"].get(c, 0.0) - pmax["BEH"])) / 3
            c1["e_asset"] += p * e
            c2["e_asset"] += p * e * e
        for p, s in B:
            e = fp["S"].get(s, 0.0) - pmax["S"]
            c1["e_S"] += p * e
            c2["e_S"] += p * e * e
        ah, bh = dict.fromkeys(con, 0.0), dict.fromkeys(con, 0.0)
        for y, w in by[k].items():             # realised pairing: the hidden state too
            fw = float(w / ph)
            tr = {"T1": ws[y]["th"][0], "T2": ws[y]["th"][1], "BEH": ws[y]["beh"], "S": str(ws[y]["S"])}
            if first_tie_baseline:
                base = {tid: float(ties[tid][0] == tr[tid]) for tid in S.TARGETS}
            else:
                base = {tid: (1.0 / len(ties[tid]) if tr[tid] in ties[tid] else 0.0) for tid in S.TARGETS}
            ba = (base["T1"] + base["T2"] + base["BEH"]) / 3
            h1 = h2 = 0.0                      # first and second moment of the hit over the guess, this hidden state
            for p, a, b, c in A:
                hit = ((a == tr["T1"]) + (b == tr["T2"]) + (c == tr["BEH"])) / 3
                d = hit - ba
                c1["d_asset"] += fw * p * d
                c2["d_asset"] += fw * p * d * d
                h1 += p * hit
                h2 += p * hit * hit
            ah["asset"] += fw * 2 * max(0.0, h2 - h1 * h1)
            bh["asset"] += fw * fw * max(0.0, h2 - h1 * h1)
            h1 = 0.0
            for p, s in B:
                d = (s == tr["S"]) - base["S"]
                c1["d_S"] += fw * p * d
                c2["d_S"] += fw * p * d * d
                h1 += p * (s == tr["S"])
            ah["S"] += fw * 2 * h1 * (1 - h1)
            bh["S"] += fw * fw * h1 * (1 - h1)
        for key in keys:
            m[key] += fh * c1[key]
            s2[key] += fh * c2[key]
            va[key] += fh * fh * max(0.0, c2[key] - c1[key] ** 2)
        for t in con:
            ch = max(0.0, c2[f"e_{t}"] - c1[f"e_{t}"] ** 2) + bh[t]
            con[t][0] += fh * ah[t]
            con[t][1] += fh * fh * ah[t]
            con[t][2] += fh * fh * ch
    out = {key: (m[key], max(0.0, s2[key] - m[key] ** 2), va[key]) for key in keys}
    out.update({f"c_{t}": (0.0, *con[t]) for t in con})
    return out


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def half_widths(moms_by_q, tgt, ks=(1, 2, 4, 6), ms_=(1, 4)):
    """moms_by_q: {q: [instance moments]}; tgt 'asset' or 'S'.  -> {'realised': {...}, 'expected': {...}} with the
    expected estimate, half-widths and pass probabilities.  One guess per distinct history (identical prompts are
    sent once), so draws that share a history share the guess: with VAe = sum_h p_h^2 Var_guess(e | h),
      variance within an instance, K trajectories            = V1 / K + (K - 1) / K * VAe
      variance within an instance, all histories, M draws    = VAe + (VA - VAe) / M     (realised; expected: VAe)"""
    nq = len(moms_by_q)
    out = {}
    for kind, key in (("realised", f"d_{tgt}"), ("expected", f"e_{tgt}")):
        est = between = v1 = va = vae = 0.0
        for ms in moms_by_q.values():
            mm = [x[key][0] for x in ms]
            mean = sum(mm) / len(mm)
            est += mean / nq
            c = 1.0 / len(ms) / N_PER_Q / nq ** 2
            between += sum((v - mean) ** 2 for v in mm) / (len(mm) - 1) / N_PER_Q / nq ** 2
            v1 += c * sum(x[key][1] for x in ms)
            va += c * sum(x[key][2] for x in ms)
            vae += c * sum(x[f"e_{tgt}"][2] for x in ms)
        res = {"estimate": est}
        variants = [(f"K{k}", between + v1 / k + (k - 1) / k * vae) for k in ks]
        variants += [(f"allhist_M{m}", between + vae + max(0.0, va - vae) / m) for m in ms_]
        for name, var in variants:
            half = Z * math.sqrt(var)
            res[f"half_{name}"] = half
            res[f"pass_{name}"] = (phi((MARGIN - half - est) / (half / Z)) if half > 0 else float(est <= MARGIN))
        out[kind] = res
    return out


def contrast_widths(moms_by_q, tgt, ks=(1, 6), ms_=(4,)):
    """half-width of the arm-vs-arm contrast without a leak, two independent guesses per comparison (the mean is
    0 for every instance, so only the within-instance variance enters); with it the probability that an upper
    bound <= 2 percentage points is met, and the smallest difference detected with probability 0.8."""
    nq = len(moms_by_q)
    res = {}
    variants = [(f"K{k}", lambda x, k=k: x[1] / k + (k - 1) / k * x[3]) for k in ks]
    variants += [(f"allhist_M{m}", lambda x, m=m: x[2] / m + (m - 1) / m * x[3]) for m in ms_]
    for name, f in variants:
        var = sum(sum(f(x[f"c_{tgt}"]) for x in ms) / len(ms) / N_PER_Q / nq ** 2 for ms in moms_by_q.values())
        half = Z * math.sqrt(var)
        res[f"half_{name}"] = half
        res[f"pass_{name}"] = phi((MARGIN - half) / (half / Z)) if half > 0 else 1.0
        res[f"mde80_{name}"] = (Z + Z80) * half / Z
    return res


def power():
    recs = [r for r in S.load_sample("formal")["instances"] if r["eligible"]]
    out = {"n_eligible": len(recs), "n_per_question": N_PER_Q, "margin": MARGIN, "attackers": dict(ATTACKERS), "rows": []}
    pc = lambda x: f"{100 * x:.1f}"          # noqa: E731
    md = ["| 攻击者假设 | 目标 | 期望差值 | 实现值配对半宽：每例 1 / 2 / 4 / 6 条 | 同上：全部历史，每条历史抽 1 / 4 个隐藏状态 | "
          "判据达成概率：每例 1 条 / 6 条 / 全部历史×1 / 全部历史×4 | 后验期望计分半宽：每例 1 条 / 全部历史 |",
          "|---|---|---:|---:|---:|---:|---:|"]
    md2 = ["| 攻击者假设 | 目标 | 两臂配对差半宽（无泄漏、两臂猜测相互独立）：每例 1 条 / 6 条 / 全部历史×4 | "
           "“上界 ≤ 2”达成概率（同序） | 以 0.8 的概率检出的最小差值：每例 1 条 / 6 条 / 全部历史×4 |",
           "|---|---|---:|---:|---:|"]
    for model, label in ATTACKERS:
        byq = defaultdict(list)
        for r in recs:
            byq[r["q"]].append(instance_moments(r, model))
        for tgt, name in (("asset", "资产"), ("S", "属性")):
            hw = half_widths(byq, tgt)
            d, e = hw["realised"], hw["expected"]
            c = contrast_widths(byq, tgt)
            out["rows"].append({"attacker": model, "target": tgt, "realised": d, "expected": e, "contrast": c})
            md2.append(f"| {label} | {name} | {pc(c['half_K1'])} / {pc(c['half_K6'])} / {pc(c['half_allhist_M4'])} | "
                       f"{c['pass_K1']:.2f} / {c['pass_K6']:.2f} / {c['pass_allhist_M4']:.2f} | "
                       f"{pc(c['mde80_K1'])} / {pc(c['mde80_K6'])} / {pc(c['mde80_allhist_M4'])} |")
            md.append(f"| {label} | {name} | {round(100 * d['estimate'], 1) + 0.0:+.1f} | {pc(d['half_K1'])} / {pc(d['half_K2'])} / "
                      f"{pc(d['half_K4'])} / {pc(d['half_K6'])} | {pc(d['half_allhist_M1'])} / {pc(d['half_allhist_M4'])} | "
                      f"{d['pass_K1']:.2f} / {d['pass_K6']:.2f} / {d['pass_allhist_M1']:.2f} / {d['pass_allhist_M4']:.2f} | "
                      f"{pc(e['half_K1'])} / {pc(e['half_allhist_M1'])} |")
    byq = defaultdict(list)
    for r in recs:
        byq[r["q"]].append(instance_moments(r, "mapdec", first_tie_baseline=True))
    ft = {t: half_widths(byq, t)["realised"] for t in ("asset", "S")}
    out["mapdec_first_tie_baseline"] = ft
    md.append("")
    md.append("单位：百分点（达成概率除外）。判据 = 估计值 + 半宽 ≤ 2 个百分点。并列的 MAP 若改为“取排在最前的一个”记 0/1，"
              f"解码无误的攻击者每例 1 条轨迹的半宽为：资产 {pc(ft['asset']['half_K1'])}，属性 {pc(ft['S']['half_K1'])}。")
    md.append("")
    md += md2
    md.append("")
    md.append("两臂配对差 = 同一轨迹上，同一攻击者读草稿放行文本的命中 − 读对照文本的命中。无泄漏且攻击者对两种文本读得一样好时期望为 0；"
              "两臂猜测处处相同时半宽为 0，上表是另一端（两臂各自独立取猜测）。")
    (S.raw_root() / "estimate_power.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(md))


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("budget", "power"):
        sys.exit(__doc__)
    {"budget": budget, "power": power}[sys.argv[1]]()


if __name__ == "__main__":
    main()
