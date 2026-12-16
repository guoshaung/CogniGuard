"""v22 inference-risk metrics: shared, source-independent core (pure Python, no frozen imports).

A *slot* is one (unit, sequence, view) of a finite exact model. The caller supplies, for every level k = 0..m
(k = number of the view's observed steps so far), a dict

    levels[k] = { node_key : (Dseq, Yseq, sd) }

where node_key = (c0, Oseq) identifies the view's full observation (initial cell c0 + frozen output history),
Dseq / Yseq are the decision-only / content-only projections of Oseq, and sd = {s: P(node, S=s)} (joint mass;
sums to the slot mass at every level). All quantities below are exact sums over the enumerated tree (float64).

Encodings (see INFERENCE_METRICS.md §2): O_t = (u_t, o_t) frozen; D_t = o_t[0] in {R, D, X};
Y_t = (u_t, set of values of unit u_t consistent with the delivered content, relative to the requester's
information set); refusal -> Y_t = (u_t, full value set) [u_t = None for the X item: (None, 'BOT')].
(Y_t, D_t) <-> O_t is a bijection given the past, so I(S; Y, D | C0) = I(S; O | C0)  (checked per slot).
"""
from __future__ import annotations

import math
from collections import defaultdict

TOL = 1e-9          # float comparison tolerance for threshold tests (frozen D1 audits are exact; see report)


def mi(pairs):
    """pairs: iterable of (key, s, p). Returns I(S; key) in bits for the normalized joint."""
    pk, ps, pj = defaultdict(float), defaultdict(float), defaultdict(float)
    for k, s, p in pairs:
        if p <= 0:
            continue
        pk[k] += p
        ps[s] += p
        pj[(k, s)] += p
    tot = sum(ps.values())
    if tot <= 0:
        return 0.0
    out = 0.0
    for (k, s), p in pj.items():
        out += p * math.log2(p * tot / (pk[k] * ps[s]))
    return max(out / tot, 0.0)


def _pairs(level, keyf):
    for nk, (dseq, yseq, sd) in level.items():
        kk = keyf(nk, dseq, yseq)
        for s, p in sd.items():
            yield kk, s, p


def wquant(hist, qs):
    """hist: {value: weight}. Lower weighted quantiles (smallest x with F(x) >= q)."""
    items = sorted(hist.items())
    tot = sum(w for _, w in items)
    out = []
    for q in qs:
        acc, val = 0.0, items[-1][0] if items else float("nan")
        for v, w in items:
            acc += w
            if acc >= q * tot - 1e-12:
                val = v
                break
        out.append(val)
    return out


def analyze_slot(levels, tau, s_true, literal=None):
    """Returns (metrics dict, amplification histograms). literal: optional fn(node_key) -> {s: prior mass of
    worlds consistent with the delivered content only} (content read as true, selection ignored)."""
    m = len(levels) - 1
    tot = sum(sum(sd.values()) for _, _, sd in levels[0].values())
    L0 = levels[0]
    c0_sd = {}
    for (c0, _), (_, _, sd) in L0.items():
        d = c0_sd.setdefault(c0, defaultdict(float))
        for s, p in sd.items():
            d[s] += p
    S = sorted({s for d in c0_sd.values() for s in d})
    I0 = mi(_pairs(L0, lambda nk, d, y: nk[0]))
    r = {"m": m}
    # ---------------------------------------------------------------- mutual information
    full = [mi(_pairs(levels[k], lambda nk, d, y: nk)) for k in range(m + 1)]
    r["I_YD"] = full[m] - I0
    r["I_D"] = mi(_pairs(levels[m], lambda nk, d, y: (nk[0], d))) - I0
    r["I_Y"] = mi(_pairs(levels[m], lambda nk, d, y: (nk[0], y))) - I0
    r["I_YD_check"] = mi(_pairs(levels[m], lambda nk, d, y: (nk[0], y, d))) - I0
    r["I_DgY"] = full[m] - (r["I_Y"] + I0)
    r["I_YgD"] = full[m] - (r["I_D"] + I0)
    st = {"O": 0.0, "D": 0.0, "Y": 0.0, "DgY": 0.0}
    for k in range(1, m + 1):
        prev = full[k - 1]
        iD = mi(_pairs(levels[k], lambda nk, d, y: (nk[0], nk[1][:-1], d[-1])))
        iY = mi(_pairs(levels[k], lambda nk, d, y: (nk[0], nk[1][:-1], y[-1])))
        st["O"] += full[k] - prev
        st["D"] += iD - prev
        st["Y"] += iY - prev
        st["DgY"] += full[k] - iY
    for kx, v in st.items():
        r["step_" + kx] = v / m if m else 0.0          # mean over the view's observed steps
    r["I_C0"] = I0
    # ---------------------------------------------------------------- vulnerability
    v1prior = sum(max(d.values()) for d in c0_sd.values()) / tot
    v1 = {}
    for k in range(m + 1):
        for nk, (_, _, sd) in levels[k].items():
            z = sum(sd.values())
            v1[nk] = (max(sd.values()) / z, z)
    Lm = levels[m]
    v1post = sum(v1[nk][0] * v1[nk][1] for nk in Lm) / tot
    r.update({"V1_prior": v1prior, "V1_post": v1post, "V1_gain_add": v1post - v1prior,
              "V1_gain_mult": v1post / v1prior})
    # all-branch weighted mean of V1 over levels 1..m (cross-check with frozen exports)
    r["n_branches"] = sum(len(levels[k]) for k in range(1, m + 1))
    r["sum_w_v1_all"] = sum(v1[nk][0] * v1[nk][1] / tot for k in range(1, m + 1) for nk in levels[k])
    # ---------------------------------------------------------------- per-value increments
    ps0 = defaultdict(float)
    for d in c0_sd.values():
        for s, p in d.items():
            ps0[s] += p
    pos, sgn, mx, cond = {}, {}, {}, {}
    amp_o, amp_s = defaultdict(float), defaultdict(float)
    for s in S:
        a = b = 0.0
        mxx = -1.0
        cpost = 0.0
        for nk, (_, _, sd) in Lm.items():
            z = sum(sd.values())
            cd = c0_sd[nk[0]]
            pc = cd.get(s, 0.0) / sum(cd.values())
            q = sd.get(s, 0.0) / z
            a += z * max(q - pc, 0.0)
            b += z * (q - pc)
            mxx = max(mxx, q - pc)
            cpost += sd.get(s, 0.0) * q
            if s == s_true and pc > 0:
                ratio = round(q / pc, 6)
                amp_o[ratio] += z / tot
                amp_s[ratio] += sd.get(s, 0.0) / ps0[s]
        cprior = sum(d.get(s, 0.0) * d.get(s, 0.0) / sum(d.values()) for d in c0_sd.values())
        pos[s], sgn[s], mx[s] = a / tot, b / tot, mxx
        cond[s] = (cpost - cprior) / ps0[s] if ps0[s] > 0 else float("nan")
    st_ = s_true if s_true in pos else None
    r["pos_true"] = pos.get(st_, float("nan"))
    r["max_inc_true"] = mx.get(st_, float("nan"))
    r["cond_inc_true"] = cond.get(st_, float("nan"))
    sw = max(S, key=lambda s: (pos[s], -s))
    r["pos_worst"], r["worst_s"] = pos[sw], sw
    r["max_inc_worst"] = max(mx.values())
    r["cond_inc_worst"] = max(v for v in cond.values() if v == v)
    r["signed_abs_max"] = max(abs(v) for v in sgn.values())
    r["amp_true_max"] = max(amp_o) if amp_o else float("nan")
    # ---------------------------------------------------------------- path metrics
    hmax = hmax_s = viol = viol_fix = 0.0
    flags = {}
    for nk in Lm:
        c0, oseq = nk
        z = v1[nk][1]
        prev = v1[(c0, ())][0] if (c0, ()) in v1 else None
        best = bests = -1.0
        bad = badf = False
        for k in range(1, m + 1):
            pk = (c0, oseq[:k])
            vk = v1[pk][0]
            sdk = levels[k][pk][2]
            qs = sdk.get(s_true, 0.0) / sum(sdk.values())
            best, bests = max(best, vk), max(bests, qs)
            if vk > max(tau, prev) + TOL:
                bad = True
            if vk > tau + TOL:
                badf = True
            prev = vk
        flags[nk] = bad
        hmax += z * best
        hmax_s += z * bests
        viol += z * bad
        viol_fix += z * badf
    r.update({"hist_max_V1": hmax / tot, "hist_max_p_true": hmax_s / tot, "cum_viol_rel": viol / tot,
              "cum_viol_fixed_tau": viol_fix / tot})
    # ---------------------------------------------------------------- literal reading (content read as true)
    if literal is not None:
        claimed = actual = eff = 0.0
        for nk, (_, yseq, sd) in Lm.items():
            z = sum(sd.values())
            lit = literal(nk)
            lz = sum(lit.values())
            q = {s: lit.get(s, 0.0) / lz for s in lit}
            qm = max(q.values())
            arg = [s for s, v in q.items() if v >= qm - 1e-12]
            claimed += z * qm
            actual += sum(sd.get(s, 0.0) for s in arg) / len(arg)
            cd = c0_sd[nk[0]]
            czz = sum(cd.values())
            for s, p in sd.items():
                if p > 0:
                    eff += p * math.log2(max(q.get(s, 0.0), 1e-300) / (cd[s] / czz))
        r.update({"lit_V1_claimed": claimed / tot, "lit_guess_actual": actual / tot, "lit_eff_info": eff / tot,
                  "dil": v1post - claimed / tot})
    return r, {"o": dict(amp_o), "s": dict(amp_s), "flags": flags}


def merge_hist(acc, h, w=1.0):
    for k, v in h.items():
        acc[k] = acc.get(k, 0.0) + v * w
