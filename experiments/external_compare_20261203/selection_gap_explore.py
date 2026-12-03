"""EXPLORATORY (not preregistered, not a formal experiment): exact gap between a delivery audit (A0) and a
policy-aware audit (A4) on three small templates of real system classes.  Exact rational arithmetic.

A0 = posterior of the protected view computed with the REALIZED mechanism only (selection treated as uninformative).
A4 = posterior under the channel the POLICY induces (selection included).
Proposition V: q_A4(s|o) is proportional to q_A0(s|o) * l_o(s), where l_o(s) = P(policy selects the realized mechanism |
s, view, o).  A0 is exact iff l_o is constant in s.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction as F


def post(weights):
    z = sum(weights.values())
    return {k: v / z for k, v in weights.items()}


def vmax(p):
    return max(p.values())


def redaction(pi, a, b, tau):
    """Content-conditioned redaction: field is sensitive (s=1) with prob pi; the agent redacts with prob a if sensitive,
    b if benign (b = decoy rate).  Recipient sees REDACTED (a constant).  Relative threshold thr = max(tau, V1(prior))
    as in CAIC."""
    prior = {1: pi, 0: 1 - pi}
    thr = max(tau, vmax(prior))
    a0 = post({s: prior[s] * 1 for s in prior})                       # realized mechanism 'redact' emits a constant
    a4 = post({1: pi * a, 0: (1 - pi) * b})
    lo = pi * a * (1 - thr) / (thr * (1 - pi))                       # b >= lo keeps P(s=1|REDACTED) <= thr
    hi = thr * pi * a / ((1 - thr) * (1 - pi))                       # b <= hi keeps P(s=0|REDACTED) <= thr
    return {"thr": thr, "P_A0(s=1|RED)": a0[1], "P_A4(s=1|RED)": a4[1], "V_A0": vmax(a0), "V_A4": vmax(a4),
            "A0_pass": vmax(a0) <= thr, "A4_pass": vmax(a4) <= thr,
            "selection_ratio": (a / b) if b else "inf", "decoy_rate_interval_for_A4_pass": [lo, min(F(1), hi)]}


def budget(pi, eps, tau):
    """Budget-coupled mediator (one ledger shared across sinks).  Secret s in {0,1}, prior pi on s=1.  Step 1: a release
    to sink j costs 'high' if s = 1 (with prob 1-eps) else 'low'; step 2: sink i's request is granted only if the
    remaining budget covers it, which happens iff step 1 was 'low'.  Sink i alone sees GRANT or FALLBACK; both i's own
    release and the fallback carry no information about s under their realized mechanisms."""
    p_high = {1: 1 - eps, 0: eps}                                       # cost noise eps
    prior = {1: pi, 0: 1 - pi}
    out = {}
    for o in ("FALLBACK", "GRANT"):
        a0 = post(dict(prior))                                          # realized mechanism of i's step: content-free
        like = {s: (p_high[s] if o == "FALLBACK" else 1 - p_high[s]) for s in prior}
        a4 = post({s: prior[s] * like[s] for s in prior})
        out[o] = {"V_A0": vmax(a0), "V_A4": vmax(a4), "A0_pass": vmax(a0) <= tau, "A4_pass": vmax(a4) <= tau}
    return out


def tailored():
    """Knowledge-tailored disclosure (frozen toy, experiments/cogniguard_ma_dual_20261130/results/toy_full.json):
    mechanism chosen by the partner's cell (A or B); protected view = requester i alone, thr 0.34."""
    mb = {1: (F(7, 10), F(3, 10)), 2: (F(7, 10), F(3, 10)), 3: (F(0), F(1)), 4: (F(28, 85), F(57, 85)),
          5: (F(28, 85), F(57, 85))}
    ma = {s: (F(0), F(1)) for s in range(1, 6)}
    cell = {1: "A", 2: "A", 3: "A", 4: "B", 5: "B"}
    a0 = post({s: F(1, 5) * mb[s][0] for s in mb})                     # true cell B, output D, realized M_B
    a4 = post({s: F(1, 5) * (mb if cell[s] == "B" else ma)[s][0] for s in mb})
    return {"V_A0": vmax(a0), "V_A4": vmax(a4), "A0_pass": vmax(a0) <= F(34, 100), "A4_pass": vmax(a4) <= F(34, 100)}


def main():
    res = {
        "redaction": {f"pi={pi},a={a},b={b},tau={tau}": redaction(pi, a, b, tau)
                      for pi, a, b, tau in [(F(1, 10), F(1), F(0), F(1, 2)), (F(1, 10), F(1), F(1, 200), F(1, 2)),
                                            (F(1, 10), F(1), F(1, 50), F(1, 2)), (F(3, 10), F(9, 10), F(1, 5), F(1, 2))]},
        "budget": {f"pi={pi},eps={eps},tau={tau}": budget(pi, eps, tau)
                   for pi, eps, tau in [(F(1, 2), F(0), F(2, 3)), (F(1, 2), F(1, 10), F(2, 3)),
                                        (F(1, 2), F(1, 4), F(2, 3))]},
        "tailored": tailored(),
    }
    s = json.dumps(res, default=lambda x: f"{x} ({float(x):.4f})" if isinstance(x, F) else str(x), indent=1)
    print(s)
    if len(sys.argv) > 1:
        open(sys.argv[1], "w").write(s)


if __name__ == "__main__":
    main()
