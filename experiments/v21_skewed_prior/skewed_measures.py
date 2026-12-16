"""Skewed-prior comparison of four posterior risk measures (exact rational arithmetic).

Standalone: no LLM, no network, no import of frozen code. Everything is Fraction.
Run:  python3 experiments/v21_skewed_prior/skewed_measures.py  > experiments/v21_skewed_prior/results.txt

Measures (checked on EVERY positive-probability output branch o; s* is the sensitive value):
  V1(tau)      : max_s P(s|o) <= max(tau, V1(pre))                      (current CogniGuard, eq. 2)
  SV(tau_s)    : P(s*|o) <= max(tau_s, P_pre(s*))                         (specified-value threshold)
  INC(delta)   : P(s*|o) - P0(s*) <= delta      (reference = initial belief P0)
  RAT(rho)     : P(s*|o) / P0(s*) <= rho         (one-sided ratio, beta-likeness style)
  TWO(e^eps)   : e^-eps <= P(o|s*)/P(o|not s*) <= e^eps  (two-sided likelihood ratio, Pufferfish/EGS style)
All are linear (homogeneous) in the joint q(y,o) = b(y) M(y,o); V1 is a conjunction of one row per value s.
"""
from fractions import Fraction as F
from itertools import combinations
import math

ONE, ZERO = F(1), F(0)


def fmt(x, nd=4):
    if x is None:
        return "-"
    if isinstance(x, str):
        return x
    return f"{float(x):.{nd}f}"


def frac(x):
    return f"{x.numerator}/{x.denominator}" if x.denominator != 1 else f"{x.numerator}"


# ---------------------------------------------------------------- generic posterior checks
def joint_by_output(prior, ch):
    """prior: {s: p}; ch: {s: {o: P(o|s)}} -> {o: {s: P(s,o)}}"""
    out = {}
    for s, p in prior.items():
        for o, l in ch[s].items():
            if l:
                out.setdefault(o, {})[s] = out.setdefault(o, {}).get(s, ZERO) + p * l
    return out


def posteriors(prior, ch):
    res = {}
    for o, js in joint_by_output(prior, ch).items():
        tot = sum(js.values())
        if tot:
            res[o] = ({s: js.get(s, ZERO) / tot for s in prior}, tot)
    return res


def check(measure, prior, ch, s_star, prior0=None):
    """Return (ok, worst_value_string). prior = pre-step belief, prior0 = initial reference (default prior)."""
    prior0 = prior0 or prior
    kind, par = measure
    ok = True
    worst = None
    if kind == "TWO":
        rest = [s for s in prior if s != s_star]
        p_rest = sum(prior[s] for s in rest)
        outs = {o for s in prior for o, l in ch[s].items() if l}
        for o in outs:
            a = ch[s_star].get(o, ZERO)
            b = sum(prior[s] * ch[s].get(o, ZERO) for s in rest) / p_rest
            r = (a / b) if b else None
            if b == 0 or a == 0 or r > par or r < 1 / par:
                ok = False
            worst = r if worst is None or (r is not None and r > worst) else worst
        return ok, worst
    for o, (post, _) in posteriors(prior, ch).items():
        if kind == "V1":
            thr = max(par, max(prior.values()))
            v = max(post.values())
        elif kind == "SV":
            thr = max(par, prior[s_star])
            v = post[s_star]
        elif kind == "INC":
            thr = prior0[s_star] + par
            v = post[s_star]
        elif kind == "RAT":
            thr = par * prior0[s_star]
            v = post[s_star]
        else:
            raise ValueError(kind)
        if v > thr:
            ok = False
        worst = v if worst is None or v > worst else worst
    return ok, worst


def mname(m):
    k, p = m
    return {"V1": f"V1 tau={frac(p)}", "SV": f"SV tau_s={frac(p)}", "INC": f"INC delta={frac(p)}",
            "RAT": f"RAT rho={frac(p)}", "TWO": f"TWO e^eps={frac(p)}"}[k]


def report_channel(title, prior, ch, s_star, measures, prior0=None):
    print(f"\n### {title}")
    print("prior:", {s: frac(p) for s, p in prior.items()})
    for o, (post, tot) in sorted(posteriors(prior, ch).items(), key=lambda t: repr(t[0])):
        print(f"  output {o}: P(o)={frac(tot)}  posterior=" +
              ", ".join(f"{s}:{frac(v)}({fmt(v)})" for s, v in post.items()))
    for m in measures:
        ok, w = check(m, prior, ch, s_star, prior0)
        print(f"  {mname(m):<22} -> {'PASS' if ok else 'FAIL'}   worst={fmt(w) if w is not None else 'inf'}")


# ---------------------------------------------------------------- exact tiny LP (vertex enumeration)
def solve_lin(A, b):
    n = len(A)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] != 0), None)
        if piv is None:
            return None
        M[c], M[piv] = M[piv], M[c]
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def lp_max(c, rows):
    """max c.x s.t. a.x <= b for (a,b) in rows. Exact vertex enumeration (tiny n only)."""
    n = len(c)
    best, arg = None, None
    for sub in combinations(range(len(rows)), n):
        x = solve_lin([rows[i][0] for i in sub], [rows[i][1] for i in sub])
        if x is None:
            continue
        if all(sum(a * xi for a, xi in zip(r[0], x)) <= r[1] for r in rows):
            v = sum(ci * xi for ci, xi in zip(c, x))
            if best is None or v > best:
                best, arg = v, x
    return best, arg


def release_lp(p, l1, l0, measure):
    """Binary secret d (s*=1, P(d=1)=p), binary signal z with P(z=1|d)=l_d.
    Mechanism: r[d,z] = P(release z | d, z); else refuse X. Utility = P(release).
    Returns (utility, r, per-output posterior of d=1)."""
    worlds = [(d, z) for d in (1, 0) for z in (1, 0)]
    P = {(1, 1): p * l1, (1, 0): p * (1 - l1), (0, 1): (1 - p) * l0, (0, 0): (1 - p) * (1 - l0)}
    idx = {w: i for i, w in enumerate(worlds)}
    n = 4
    rows = []
    for i in range(n):  # 0 <= r <= 1
        e = [ZERO] * n; e[i] = ONE; rows.append((e, ONE))
        e = [ZERO] * n; e[i] = -ONE; rows.append((e, ZERO))
    kind, par = measure
    pd = {1: p, 0: 1 - p}
    # output R_z: joint(d) = P[d,z] r[d,z]   ;  output X: joint(d) = sum_z P[d,z](1 - r[d,z])
    def add_rows_for(output):
        # returns list of (coef dict over vars, const) giving joint(d) = const_d + coef_d . r
        J = {}
        for d in (1, 0):
            coef = [ZERO] * n
            const = ZERO
            if output == "X":
                for z in (1, 0):
                    const += P[(d, z)]
                    coef[idx[(d, z)]] -= P[(d, z)]
            else:
                coef[idx[(d, output)]] += P[(d, output)]
            J[d] = (coef, const)
        return J

    def lin(J, w1, w0):  # w1*joint(1) + w0*joint(0) <= 0  ->  a.r <= -const
        a = [w1 * x + w0 * y for x, y in zip(J[1][0], J[0][0])]
        k = w1 * J[1][1] + w0 * J[0][1]
        return (a, -k)

    for output in (1, 0, "X"):
        J = add_rows_for(output)
        if kind == "V1":
            thr = max(par, max(p, 1 - p))
            rows.append(lin(J, 1 - thr, -thr))      # P(d=1|o) <= thr
            rows.append(lin(J, -thr, 1 - thr))      # P(d=0|o) <= thr
        elif kind in ("SV", "INC", "RAT"):
            thr = {"SV": max(par, p), "INC": p + par, "RAT": par * p}[kind]
            rows.append(lin(J, 1 - thr, -thr))
        elif kind == "TWO":
            # P(o|1) <= e P(o|0)  and  P(o|0) <= e P(o|1)
            rows.append(lin(J, 1 / pd[1], -par / pd[0]))
            rows.append(lin(J, -par / pd[1], 1 / pd[0]))
    c = [P[w] for w in worlds]
    val, r = lp_max(c, rows)
    rr = {w: r[idx[w]] for w in worlds}
    ch = {1: {"R1": l1 * rr[(1, 1)], "R0": (1 - l1) * rr[(1, 0)]},
          0: {"R1": l0 * rr[(0, 1)], "R0": (1 - l0) * rr[(0, 0)]}}
    for d in (1, 0):
        ch[d]["X"] = 1 - sum(ch[d].values())
    post = {o: v[0][1] for o, v in posteriors({1: p, 0: 1 - p}, ch).items()}
    return val, rr, post


def full_release_channel(l1, l0):
    return {1: {"z1": l1, "z0": 1 - l1}, 0: {"z1": l0, "z0": 1 - l0}}


# ---------------------------------------------------------------- sections
def section_counterexamples():
    print("# A. Minimal counterexamples (exact)")
    p = {1: F(1, 10), 0: F(9, 10)}
    ms = [("V1", F(19, 20)), ("V1", F(3, 4)), ("SV", F(1, 2)), ("INC", F(1, 10)), ("RAT", F(2)), ("TWO", F(3))]
    # E1: V1 in absolute regime (tau >= V1(pre)) passes a 0.1 -> 0.8 jump
    ch = {1: {"a": F(1, 2), "b": F(1, 2)}, 0: {"a": F(1, 72), "b": F(71, 72)}}
    report_channel("E1  V1(tau=19/20, absolute regime) passes 1/10 -> 4/5", p, ch, 1, ms)
    # E2: V1 in frozen regime (tau < V1(pre)) rejects even a tiny signal
    ch = {1: {"a": F(9, 20), "b": F(11, 20)}, 0: {"a": F(8, 20), "b": F(12, 20)}}
    report_channel("E2  V1(tau=3/4, frozen regime) rejects a weak signal 1/10 -> 1/9", p, ch, 1, ms)
    # E3: three-valued, rare sensitive value; V1 frozen yet minority value amplified 100x
    p3 = {"none": F(9, 10), "A": F(1, 1000), "B": F(99, 1000)}
    ch = {"none": {"al": F(1, 20), "be": F(19, 20)}, "A": {"al": ONE, "be": ZERO}, "B": {"al": F(4, 99), "be": F(95, 99)}}
    ms3 = [("V1", F(3, 4)), ("SV", F(1, 2)), ("INC", F(1, 10)), ("RAT", F(2)), ("TWO", F(3))]
    report_channel("E3  V1 frozen (none stays 9/10) but P(A) 1/1000 -> 1/50 (20x)", p3, ch, "A", ms3)
    # E4: increment / one-sided ratio vacuous when P0(s*) close to 1
    p4 = {1: F(19, 20), 0: F(1, 20)}
    ch = {1: {"o1": ONE, "o2": ZERO}, 0: {"o1": ZERO, "o2": ONE}}
    ms4 = [("V1", F(3, 4)), ("SV", F(3, 4)), ("INC", F(1, 10)), ("RAT", F(2)), ("TWO", F(3))]
    report_channel("E4  P0(s*)=19/20, channel reveals S exactly: INC/RAT pass", p4, ch, 1, ms4)
    # E5: ratio too strict for tiny prior
    p5 = {1: F(1, 1000), 0: F(999, 1000)}
    ch = full_release_channel(ONE, F(1, 10))
    ms5 = [("V1", F(3, 4)), ("V1", F(999, 1000)), ("SV", F(1, 2)), ("SV", F(1, 20)), ("INC", F(1, 10)), ("RAT", F(2)), ("TWO", F(3))]
    report_channel("E5  P0(s*)=1/1000, full release of z (l1=1,l0=1/10): posterior <= 1%", p5, ch, 1, ms5)
    print("\n  E5 LP-optimal utility (release z vs refuse):")
    for m in ms5:
        v, r, post = release_lp(F(1, 1000), ONE, F(1, 10), m)
        print(f"    {mname(m):<22} U*={fmt(v)} ({frac(v)})  max P(d=1|o)={fmt(max(post.values()))}")
    # E6: increment / ratio with STEP-WISE reference drift
    print("\n### E6  step-wise reference drifts; cumulative reference does not")
    p0 = F(1, 10)
    post1, post2 = F(1, 5), F(3, 10)
    print(f"  trajectory P(s*): {frac(p0)} -> {frac(post1)} -> {frac(post2)}")
    print(f"  INC delta=1/10 step-wise ref: step1 {fmt(post1 - p0)} <= 0.1 ok, step2 {fmt(post2 - post1)} <= 0.1 ok -> PASS")
    print(f"  INC delta=1/10 ref=P0     : step2 {fmt(post2 - p0)} > 0.1 -> FAIL")
    print(f"  RAT rho=2 step-wise ref   : {fmt(post1 / p0)}, {fmt(post2 / post1)} -> PASS; ref=P0: {fmt(post2 / p0)} > 2 -> FAIL")
    print("  after t such steps the step-wise forms allow P0+t*delta and rho^t*P0.")


def section_prop_n():
    print("\n# B. Proposition N example re-checked under SV/INC/RAT (s* = s1)")
    prior = {"s1": F(1, 3), "s2": F(1, 3), "s3": F(1, 3)}
    l1 = {"s1": F(2), "s2": F(9), "s3": F(9)}
    l2 = {"s1": F(8), "s2": F(1), "s3": F(1)}

    def upd(b, l):
        z = sum(b[s] * l[s] for s in b)
        return {s: b[s] * l[s] / z for s in b}
    comps = {"{}": [], "{o1}": [l1], "{o2}": [l2], "{o1,o2}": [l1, l2]}
    ms = [("V1", F(3, 5)), ("SV", F(3, 5)), ("INC", F(2, 5)), ("RAT", F(2))]
    for name, seq in comps.items():
        b = dict(prior)
        traj = [b]
        for l in seq:
            b = upd(b, l)
            traj.append(b)
        verdicts = []
        for m in ms:
            ok = True
            for pre, post in zip(traj, traj[1:]):
                k, par = m
                if k == "V1":
                    ok &= max(post.values()) <= max(par, max(pre.values()))
                elif k == "SV":
                    ok &= post["s1"] <= max(par, pre["s1"])
                elif k == "INC":
                    ok &= post["s1"] - prior["s1"] <= par
                elif k == "RAT":
                    ok &= post["s1"] <= par * prior["s1"]
            verdicts.append(f"{mname(m)}:{'ok' if ok else 'VIOL'}")
        print(f"  {name:<8} P(s1) traj={[frac(t['s1']) for t in traj]}  " + "  ".join(verdicts))


def section_frozen_lemma():
    print("\n# C. Frozen-regime lemma sanity check (V1(pre) > tau => P(argmax|o) = P(argmax) on all branches)")
    # brute force over a grid of binary-output channels for prior (1/10, 9/10), tau = 3/4
    p = {1: F(1, 10), 0: F(9, 10)}
    grid = [F(i, 12) for i in range(13)]
    n_ok = n_ok_informative = 0
    for a in grid:
        for b in grid:
            ch = {1: {"x": a, "y": 1 - a}, 0: {"x": b, "y": 1 - b}}
            ok, _ = check(("V1", F(3, 4)), p, ch, 1)
            if ok:
                n_ok += 1
                if a != b:
                    n_ok_informative += 1
    print(f"  grid 13x13 channels: V1-compliant = {n_ok}, of which informative about d (a != b) = {n_ok_informative}")


def section_oulad():
    print("\n# D. OULAD-style numeric table (illustration only)")
    p = F(2024, 21402)  # STEM registrations with disability = Y (studentInfo.csv, CCC/DDD/EEE/FFF)
    print(f"  prior P(d=1) = 2024/21402 = {frac(p)} = {fmt(p, 5)}")
    chans = [
        ("C1 tutor note (TMA<40), real likelihood", F(434, 5190), F(3300, 57240)),
        ("C2 hypothetical moderate signal (l1=1/2, l0=1/50)", F(1, 2), F(1, 50)),
        ("C3 deterministic differencing (reveals d)", ONE, ZERO),
    ]
    ms = [("V1", F(3, 4)), ("V1", F(19, 20)), ("SV", F(1, 2)), ("SV", F(1, 5)), ("INC", F(1, 10)),
          ("RAT", F(2)), ("RAT", F(3, 2)), ("TWO", F(2)), ("TWO", F(3))]
    for name, l1, l0 in chans:
        ch = full_release_channel(l1, l0)
        post = posteriors({1: p, 0: 1 - p}, ch)
        print(f"\n## {name}: l1={frac(l1)} ({fmt(l1)}), l0={frac(l0)} ({fmt(l0)})")
        print("  full-release posteriors P(d=1|z): " + ", ".join(f"{o}:{fmt(v[0][1])}" for o, v in sorted(post.items())))
        print(f"  | measure | full release | worst stat | LP-optimal utility U* | max P(d=1|o) at optimum | min P(d=1|o) at optimum |")
        for m in ms:
            ok, w = check(m, {1: p, 0: 1 - p}, ch, 1)
            v, r, pp = release_lp(p, l1, l0, m)
            print(f"  | {mname(m)} | {'PASS' if ok else 'FAIL'} | {fmt(w) if w is not None else 'inf'} | {fmt(v)} | "
                  f"{fmt(max(pp.values()))} | {fmt(min(pp.values()))} |")


if __name__ == "__main__":
    section_counterexamples()
    section_prop_n()
    section_frozen_lemma()
    section_oulad()
