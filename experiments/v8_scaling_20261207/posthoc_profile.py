"""Post hoc description of the saved pstats tables (DEVIATIONS_SCALE D11).  Not preregistered.

    python3 posthoc_profile.py <out.json> <dump_dir>
For every N (instances pooled by summing seconds):
  frozen    self time by the frozen categories of profile_ek1.py (should agree with the cProfile-only pass);
  callers   the same, except that self time of built-ins and of anonymous code objects (<genexpr>, <listcomp>,
            <lambda>, ...) that the frozen rule leaves in "其余" is passed on to the categories of the functions
            that called them, in proportion to the time pstats attributes to each caller (applied recursively);
  phases    cumulative time of the top-level steps of one run, as a share of all profiled time;
  top_other the named functions with the largest self time that stay in "其余";
  mismatch  self time recorded on entries whose bookkeeping is inconsistent (see below).

Profiler caveat found on the first saved table: around the LP solver the profiler loses return events.  ek1.run and
ek1._run have no record, build / choose / menu_cert / menu / lp show zero primitive calls and zero cumulative time, and
one scipy function shows more self time than cumulative time.  Self time is still conserved (it sums to the wall
time), but the self time of those ancestors is booked on a stale entry, and cumulative times along that chain are
unusable.  Hence: (a) entries with zero primitive calls or self > cumulative time are reported as "mismatch" and, in
the callers view, time routed through them goes to a separate bucket; (b) the share of ma_d1.build with everything
it calls is obtained by difference (all time minus the phases whose cumulative time is consistent).
"""
import json
import pstats
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profile_ek1 import category  # noqa: E402  (frozen categorisation)

OTHER = "其余"
MISMATCH = "调用栈失配（无法归类）"


def transparent(func):
    f, _, n = func
    return f == "~" or n.startswith("<")


def analyse(path):
    stats = pstats.Stats(str(path)).stats
    bad = {func for func, (cc, _, tt, ct, _) in stats.items() if cc == 0 or ct < tt - 1e-6}
    frozen = defaultdict(float)
    for (f, _, n), (_, _, tt, _, _) in stats.items():
        frozen[category(f, n)] += tt
    memo, active = {}, set()

    def dist(func):
        """category distribution of the self time of func after passing transparent 'other' time to callers"""
        c = category(func[0], func[2])
        if func in bad:
            return {MISMATCH: 1.0}
        if c != OTHER or not transparent(func):
            return {c: 1.0}
        if func in memo:
            return memo[func]
        if func in active:  # recursion among transparent functions: leave in "other"
            return {OTHER: 1.0}
        active.add(func)
        callers = stats[func][4]
        tot = sum(v[2] for v in callers.values())
        out = defaultdict(float)
        if tot <= 0:
            out[OTHER] = 1.0
        else:
            for caller, v in callers.items():
                if v[2] <= 0:
                    continue
                for k, w in (dist(caller) if caller in stats else {OTHER: 1.0}).items():
                    out[k] += w * v[2] / tot
        active.discard(func)
        memo[func] = dict(out)
        return memo[func]

    sys.setrecursionlimit(10000)
    by_caller = defaultdict(float)
    named_other = defaultdict(float)
    for func, (_, _, tt, _, _) in stats.items():
        for k, w in dist(func).items():
            by_caller[k] += w * tt
        if category(func[0], func[2]) == OTHER and not transparent(func):
            named_other[f"{Path(func[0]).name}:{func[2]}"] += tt
    total = sum(v[2] for v in stats.values())
    phases = defaultdict(float)
    for func, (cc, _, _, ct, _) in stats.items():
        f, _, n = func
        if func in bad:
            continue
        if (n in ("audit_exact", "true_utility_exact", "certify") and f.endswith("ma_d1.py")) or \
                (n in ("comb_by_size", "prob_by_size", "restrict") and f.endswith("ek1.py")) or \
                (n == "make" and f.endswith("md.py")):
            phases[n] += ct
    phases["build_by_difference"] = total - sum(v for k, v in phases.items() if k != "certify")
    mismatch = {f"{Path(func[0]).name}:{func[2]}": stats[func][2] for func in bad}
    return dict(frozen), dict(by_caller), dict(phases), total, dict(named_other), mismatch


def main(out, dump_dir):
    files = defaultdict(list)
    for p in sorted(Path(dump_dir).glob("N*_*.pstats")):
        files[int(p.name[1:].split("_")[0])].append(p)
    res = {}
    for N in sorted(files):
        F, C, P, T, O, M = (defaultdict(float), defaultdict(float), defaultdict(float), 0.0, defaultdict(float),
                            defaultdict(float))
        for p in files[N]:
            f, c, ph, run_ct, no, mm = analyse(p)
            for src, dst in ((f, F), (c, C), (ph, P), (no, O), (mm, M)):
                for k, v in src.items():
                    dst[k] += v
            T += run_ct
        tot = sum(F.values())
        res[N] = {"instances": len(files[N]),
                  "frozen": {k: v / tot for k, v in F.items()},
                  "callers": {k: v / sum(C.values()) for k, v in C.items()},
                  "phases": {k: v / T for k, v in P.items()},
                  "top_other": sorted(((k, v / tot) for k, v in O.items()), key=lambda x: -x[1])[:12],
                  "mismatch": {k: v / tot for k, v in M.items()}}
    Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for N, r in res.items():
        print(N, r["instances"])
        for key in ("frozen", "callers", "phases", "mismatch"):
            print("  ", key, {k: round(v, 3) for k, v in sorted(r[key].items(), key=lambda x: -x[1])})
        print("   top_other", [(k, round(v, 3)) for k, v in r["top_other"][:8]])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
