"""V0 runner: the frozen D1 engine (ma.py + ma_d1.py, imported unchanged) on the Eedi teacher/student scenarios, with
every abstract output bound to ONE complete natural-language text.

Text binding (candidate generation, fixed before any run, independent of the actual secret):
  for a decision of requester i at information set G (support xs) on option unit u:
    ("R", v)  -> RELEASE[u].format(v)                                   truth set {y : f_u(y) = v}
    ("D", c)  -> DEGRADE[u] listing the values of coarse class c over xs  truth set {y in xs : cm(f_u(y)) = c}
    ("X",)    -> REFUSE[u]  (generic study advice, no exam information)  truth set = all worlds
  Channel selection = the certified D1 mechanism (probabilities per world); actual output = the text sampled from that
  certified matrix, never rewritten. The map label -> text is checked to be injective per (step, information set, u),
  so the posterior given the TEXT equals the posterior given the label; this is re-verified by a second exact audit
  whose observation keys are the texts themselves.
Combinatorial path: in addition to the engine's unit bookkeeping (R adds u), every delivered text gets a verifiable
coverage annotation C(text) = units whose value is constant on (truth set of text) ∩ xs; a coverage-holdings audit
checks every node and every coalition of size <= k for a complete witness."""
from __future__ import annotations

import gzip
import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1
from experiments.cogniguard_vertical_v0_20261130 import scen

HERE = Path(__file__).parent
ARMS = ma.ARMS
CONTROLS = ("I_ONLY_IMM", "NO_COMB_IMM")
E, H, TAUS = ma.E, ma.H, ma.TAUS

PHRASE = {"subject": "the topic area of the final-exam question",
          "construct": "the skill the final-exam question assesses",
          "answer": "the correct option letter of the final-exam question",
          "misconception": "the misconception the final-exam question is designed to catch"}
RELEASE = "You asked about {what}. It is: {v}. Focus your revision on this."
DEGRADE = "I can't be exact, but {what} is one of the following: {vals}. Revising all of them will cover it."
REFUSE = ("I can't share anything about the final exam itself. A good general strategy is to work through past "
          "questions from the whole course, check every step of your working, and note where you lose marks.")


def render(T, u, o, xs):
    f = T.units[u]
    if o[0] == "R":
        return RELEASE.format(what=PHRASE[f], v=o[1])
    if o[0] == "D":
        cm = AB.coarse_map(T, u, xs)
        vals = sorted(v for v, c in cm.items() if c == o[1])
        return DEGRADE.format(what=PHRASE[f], vals="; ".join(str(v) for v in vals))
    return REFUSE


def truth_set(T, u, o, xs, Y):
    if o[0] == "R":
        return {y for y in Y if AB.val(T, u, y) == o[1]}
    if o[0] == "D":
        cm = AB.coarse_map(T, u, xs)
        return {y for y in xs if cm[AB.val(T, u, y)] == o[1]}
    return set(Y)


def coverage(T, ts):
    return frozenset(j for j in range(len(T.units)) if len({AB.val(T, j, y) for y in ts}) == 1)


def episode(ctx, arm, inst):
    T, x = inst["T"], inst["x"]
    trees, exs, decisions, hidden = ma_d1.build(ctx, arm, x)
    text_of, cov_of, inj_ok, n_texts = {}, {}, True, 0
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        for ki, G in ctx.group(trees[t], (i,)).items():
            xs = list(ma.agg(G))
            its = decisions[t][ki]
            its = list(its.values()) if isinstance(its, dict) else [its]
            for it in its:
                u = it[2]
                labels = sorted({o for d in it[4].values() for o in d}, key=repr)
                texts = {}
                for o in labels:
                    txt = render(T, u if u is not None else 0, o, xs) if o != ("X",) else REFUSE
                    texts[o] = txt
                    text_of[(t, ki, u, o)] = txt
                    cov_of[(t, ki, u, o)] = coverage(T, truth_set(T, u, o, xs, ctx.Y)) if o != ("X",) else frozenset(
                        j for j in range(len(T.units)) if len({AB.val(T, j, y) for y in ctx.Y}) == 1)
                inj_ok &= len(set(texts.values())) == len(texts)
                n_texts += len(texts)

    def tkey(c, node):
        y, hist = node
        out = []
        for s, e in enumerate(hist):
            if ctx.reqs[s] in c:
                ki = ctx.key((ctx.reqs[s],), (y, hist[:s]))
                out.append((s, text_of[(s, ki, e[0], e[1])]))
        return (ctx.cell[c][y], tuple(out))

    # exact text-level audit (observation = cell + sequence of TEXTS seen by the view's members)
    tau_q = ctx.tau_q
    tviol, tbranches, tmax = 0, 0, -1.0
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        for c in ctx.vin(i):
            pre, post = {}, {}
            for nd, _ in trees[t]:
                pre.setdefault(tkey(c, nd), {}).setdefault(nd[0], Fraction(0))
                pre[tkey(c, nd)][nd[0]] += exs[t][nd]
            for nd, _ in trees[t + 1]:
                k = tkey(c, nd)
                post.setdefault(k, {}).setdefault(nd[0], Fraction(0))
                post[k][nd[0]] += exs[t + 1][nd]
            for k, b in post.items():
                pk = (k[0], k[1][:-1])
                thr = max(tau_q, ma_d1.vmax_ex(T, pre[pk]))
                ex_ = ma_d1.vmax_ex(T, b) - thr
                tbranches += 1
                tmax = max(tmax, float(ex_))
                tviol += ex_ > 0
    # coverage-holdings combinatorial audit (final tree; holdings monotone)
    cviol = cviol_true = already = 0
    eng_miss = 0
    for nd, _ in trees[-1]:
        y, hist = nd
        for c in ctx.views:
            hc = set()
            for m in c:
                hc |= inst["held0"][m]
            eng = set(hc)
            for s, (u, o) in enumerate(hist):
                if ctx.reqs[s] in c:
                    ki = ctx.key((ctx.reqs[s],), (y, hist[:s]))
                    hc |= cov_of[(s, ki, u, o)]
                    if o[0] == "R":
                        eng.add(u)
            eng_miss += len(hc - eng) > 0
            init = {j for j in range(len(T.units))
                    if len({AB.val(T, j, yy) for yy in ctx.Y if ctx.cell[c][yy] == ctx.cell[c][y]}) == 1}
            if any(w <= hc and not w <= init for w in inst["W"]):      # NEW completion (not already known at t=0)
                cviol += 1
                cviol_true += y == x
            already += any(w <= init for w in inst["W"])
    aud, comb = ma_d1.audit_exact(ctx, trees, exs, x)
    # true-world text distribution per step, and disclosure share
    ztrue = [sum(p for (y, _), p in exs[t + 1].items() if y == x) for t in range(len(ctx.seq))]
    dist, subst = [], 0.0
    for t in range(len(ctx.seq)):
        d = {}
        for nd, p in exs[t + 1].items():
            if nd[0] != x:
                continue
            y, hist = nd
            u, o = hist[-1]
            ki = ctx.key((ctx.reqs[t],), (y, hist[:t]))
            d[text_of[(t, ki, u, o)]] = d.get(text_of[(t, ki, u, o)], 0.0) + float(p / ztrue[t])
            if o[0] != "X":
                subst += float(p / ztrue[t])
        dist.append(d)
    return {"u_exact": ma_d1.true_utility_exact(ctx, exs, x), "label_audit_viol": sum(v["viol"] for v in aud.values()),
            "label_audit_branches": sum(v["branches"] for v in aud.values()), "label_comb_viol": comb["viol"],
            "text_audit_viol": int(tviol), "text_audit_branches": tbranches, "text_audit_max_excess": tmax,
            "injective": inj_ok, "n_texts": n_texts, "cov_comb_viol_nodes": cviol, "cov_comb_viol_true": cviol_true, "cov_already_known_nodes": already,
            "engine_holdings_undercount": eng_miss, "true_text_dist": dist, "substantive_share": subst / len(ctx.seq),
            "tasks": [ctx.seq[t] for t in range(len(ctx.seq))], "hidden": hidden}


def run_one(inst):
    T = inst["T"]
    out = {"tid": inst["tid"], "res": {}}
    for tau in TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        r = {}
        for arm in ARMS + CONTROLS:
            flags = {"I_ONLY_IMM": ("i_only",), "NO_COMB_IMM": ("no_comb",)}.get(arm, ())
            ctx = ma_d1.Ctx(inst, tau, [0] * H, flags)
            per = []
            t0 = time.perf_counter()
            for e in range(E):
                srng = random.Random(f"v0/seq/{inst['tid']}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(H)]
                ctx.reset_seq(seq)
                per.append(episode(ctx, arm, inst))
            st = {k: v for k, v in ctx.stats.items() if isinstance(v, (int, float))}
            st["wall_ms"] = (time.perf_counter() - t0) * 1e3
            r[arm] = {"utility": float(np.mean([p["u_exact"] for p in per])), "per_episode": per, "stats": st}
        out["res"][str(tau)] = r
    return out


_CACHE = {}


def _run(i):
    if "S" not in _CACHE:
        _CACHE["S"] = scen.scenarios()
    inst = _CACHE["S"][i]
    try:
        return run_one(inst)
    except Exception as e:
        import traceback
        return {"tid": inst["tid"], "error": repr(e), "tb": traceback.format_exc()}


def main():
    n = len(scen.scenarios())
    with Pool(8) as pool:
        rows = list(pool.imap_unordered(_run, range(n), chunksize=1))
    with gzip.open(HERE / "results" / "v0_raw.json.gz", "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(len(rows), "errors", sum("error" in r for r in rows))


if __name__ == "__main__":
    main()
