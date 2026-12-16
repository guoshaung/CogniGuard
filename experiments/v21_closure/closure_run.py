"""V21 closure validation (frozen script; see PREREG_CLOSURE.md).

Finite, monotone, positive Horn (ground Datalog) rules over ground atoms.  Compares
  (i)   explicit:   original check_release on the protected atoms W only (rules ignored)
  (ii)  brute:      for every coalition C (|C| <= k, recipient in C): W <= Cl(union of holdings of C)
  (iii) compiled:   rules compiled at registration into all minimal ground witness sets, then original check_release
  (x)   wrong:      per-recipient closure first, then union (counter-example arm)
check_release / ProtectedTarget / TargetRegistry are imported unchanged from cogniguard/governance.
No LLM, no network.  Output: results/closure_results.json
"""

from __future__ import annotations

import itertools
import json
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from cogniguard.governance.reconstruction import check_release  # noqa: E402
from cogniguard.governance.targets import ProtectedTarget, TargetRegistry  # noqa: E402

MASTER_SEED = 20261216
RES = "kb"                       # resource id of every synthetic atom
COMPILE_CAP = 20000              # abort compilation when an intermediate family exceeds this many sets
TRUNC_M = 8                      # witness cap used in the over-limit experiment


# ------------------------------------------------------------------ Horn machinery (ground, positive)
def closure(facts, rules):
    """Least Herbrand model of facts + ground positive Horn rules (naive fixpoint)."""
    known = set(facts)
    changed = True
    while changed:
        changed = False
        for body, head in rules:
            if head not in known and all(b in known for b in body):
                known.add(head)
                changed = True
    return known


def minimal(fams):
    fams = set(frozenset(s) for s in fams)
    return [s for s in fams if not any(o < s for o in fams)]


class CapExceeded(Exception):
    pass


def compile_family(W, rules, cap=COMPILE_CAP):
    """All minimal sets S of atoms with W <= Cl(S).  Backward DNF expansion, memoised (rule graph must be acyclic)."""
    by_head = {}
    for body, head in rules:
        by_head.setdefault(head, []).append(body)
    memo = {}

    def expand(fact):
        if fact in memo:
            return memo[fact]
        out = [frozenset([fact])]
        for body in by_head.get(fact, ()):
            parts = [expand(b) for b in body]
            size = 1
            for p in parts:
                size *= len(p)
            if size > cap:
                raise CapExceeded(fact)
            for combo in itertools.product(*parts):
                out.append(frozenset().union(*combo))
            if len(out) > cap:
                raise CapExceeded(fact)
        res = minimal(out)
        memo[fact] = res
        return res

    parts = [expand(f) for f in sorted(W)]
    size = 1
    for p in parts:
        size *= len(p)
    if size > cap:
        raise CapExceeded("W")
    fam = minimal(frozenset().union(*c) for c in itertools.product(*parts))
    fam.sort(key=lambda s: (len(s), tuple(sorted(map(repr, s)))))
    return fam


def brute_family(W, rules, universe):
    fam = [frozenset(S) for r in range(len(universe) + 1) for S in itertools.combinations(sorted(universe), r)
           if set(W) <= closure(S, rules)]
    return minimal(fam)


def acyclic(rules):
    g = {}
    for body, head in rules:
        for b in body:
            g.setdefault(b, set()).add(head)
    state = {}

    def dfs(v):
        state[v] = 1
        for w in g.get(v, ()):
            if state.get(w) == 1 or (w not in state and not dfs(w)):
                return False
        state[v] = 2
        return True
    return all(state.get(v) == 2 or dfs(v) for v in list(g))


def relevant_atoms(W, rules):
    """Atoms backward-reachable from W through rule bodies (computable without enumerating witnesses)."""
    by_head = {}
    for body, head in rules:
        by_head.setdefault(head, []).append(body)
    seen, stack = set(W), list(W)
    while stack:
        f = stack.pop()
        for body in by_head.get(f, ()):
            for b in body:
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
    return seen


# ------------------------------------------------------------------ rule families (ground atoms are tuples)
def fam_dep_chain(L, rng):
    base = [("b", i) for i in range(L + 1)]
    der = [("d", i) for i in range(1, L + 1)]
    rules = [((base[0], base[1]), der[0])]
    for i in range(2, L + 1):
        rules.append(((der[i - 2], base[i]), der[i - 1]))
    return base + der, rules, [der[-1]]


def fam_dep_dag(w, L, r, rng):
    base = [("b", i) for i in range(2 * w + 2)]
    layers = [[("d", l, j) for j in range(w)] for l in range(1, L + 1)]
    rules = []
    for li, layer in enumerate(layers):
        lower = base + [a for lay in layers[:li] for a in lay]
        prev = layers[li - 1] if li > 0 else base
        for atom in layer:
            bodies = set()
            tries = 0
            while len(bodies) < r and tries < 50:
                tries += 1
                first = rng.choice(prev)
                second = rng.choice([a for a in lower if a != first])
                bodies.add(tuple(sorted((first, second), key=repr)))
            rules.extend((b, atom) for b in sorted(bodies, key=repr))
    return base + [a for lay in layers for a in lay], rules, [layers[-1][0]]


def fam_order(n, rng):
    atoms = [("before", i, j) for i in range(n) for j in range(i + 1, n)]
    rules = [((("before", i, j), ("before", j, k)), ("before", i, k))
             for i in range(n) for j in range(i + 1, n) for k in range(j + 1, n)]
    return atoms, rules, [("before", 0, n - 1)]


def ref(a):
    return (RES, repr(a))


def registry_for(fam):
    return TargetRegistry([ProtectedTarget("T", "owner", "org", tuple(frozenset(ref(a) for a in s) for s in fam))])


# ------------------------------------------------------------------ deciders
def coalitions(agents, recip, k):
    for size in range(1, k + 1):
        for C in itertools.combinations(agents, size):
            if recip in C:
                yield C


def brute_violates(hold, recip, k, W, rules):
    agents = sorted(hold)
    for C in coalitions(agents, recip, k):
        H = set().union(*(hold[a] for a in C))
        if set(W) <= closure(H, rules):
            return True
    return False


def wrong_violates(hold, recip, k, W, rules):
    agents = sorted(hold)
    per = {a: closure(hold[a], rules) for a in agents}
    for C in coalitions(agents, recip, k):
        if set(W) <= set().union(*(per[a] for a in C)):
            return True
    return False


def kernel_violates(reg, hold, recip, rel, k):
    know = {a: frozenset(ref(u) for u in hold[a]) for a in hold}
    return not check_release(reg, recip, {ref(u) for u in rel}, know, k).safe


def pct(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


# ------------------------------------------------------------------ trial generation
def make_trials(atoms, fam, N, k, rng, n_random, n_planted, p_hold):
    agents = [f"r{i}" for i in range(N)]
    trials = []
    for t in range(n_random + n_planted):
        hold = {a: {x for x in atoms if rng.random() < p_hold} for a in agents}
        recip = rng.choice(agents)
        if t < n_random:
            rel = {rng.choice(atoms)}
            mode = "random"
        else:
            S = sorted(rng.choice(fam), key=repr)
            u = rng.choice(S)
            rest = [x for x in S if x != u]
            parties = min(N, rng.randint(1, k + 1))       # k+1 parties creates near-miss negatives
            others = rng.sample([a for a in agents if a != recip], parties - 1)
            members = [recip] + others
            for i, x in enumerate(rng.sample(rest, len(rest))):
                hold[members[i % len(members)]].add(x)
            for a in agents:                                # the release atom itself is fresh for everyone
                hold[a].discard(u)
            rel = {u}
            mode = f"planted_{parties}"
        trials.append((mode, {a: set(h) for a, h in hold.items()}, recip, rel))
    return trials


# ------------------------------------------------------------------ experiments
CORRECTNESS_GRID = (
    [("dep_chain", {"L": L}) for L in (2, 4, 6)]
    + [("dep_dag", {"w": w, "L": L, "r": r}) for w in (2, 3) for L in (2, 3) for r in (1, 2)]
    + [("order", {"n": n}) for n in (4, 5, 6)]
)
SEEDS_PER_CONFIG = 20
N_GRID = (3, 5)
K_GRID = (1, 2, 3)
N_RANDOM, N_PLANTED, P_HOLD = 5, 5, 0.10
BRUTE_FAMILY_MAX_UNIVERSE = 14


def build(name, params, rng):
    if name == "dep_chain":
        return fam_dep_chain(params["L"], rng)
    if name == "dep_dag":
        return fam_dep_dag(params["w"], params["L"], params["r"], rng)
    return fam_order(params["n"], rng)


def correctness():
    rows, agg = [], {}
    lat_kernel, lat_brute = [], []
    compiler_checks = {"checked": 0, "equal": 0}
    for ci, (name, params) in enumerate(CORRECTNESS_GRID):
        for s in range(SEEDS_PER_CONFIG):
            rng = random.Random(f"{MASTER_SEED}|{ci}|{s}")
            atoms, rules, W = build(name, params, rng)
            assert acyclic(rules)
            fam = compile_family(W, rules)
            if len(atoms) <= BRUTE_FAMILY_MAX_UNIVERSE:
                compiler_checks["checked"] += 1
                compiler_checks["equal"] += set(fam) == set(brute_family(W, rules, atoms))
            reg_c = registry_for(fam)
            reg_e = registry_for([frozenset(W)])
            for N in N_GRID:
                for k in K_GRID:
                    for mode, hold, recip, rel in make_trials(atoms, fam, N, k, rng, N_RANDOM, N_PLANTED, P_HOLD):
                        key = (name, mode.split("_")[0], k)
                        a = agg.setdefault(key, {"trials": 0, "pre_unsafe_skipped": 0, "ii_viol": 0,
                                                 "iii_agree": 0, "i_miss": 0, "i_false_alarm": 0,
                                                 "wrong_miss": 0, "wrong_false_alarm": 0})
                        if brute_violates(hold, recip, k, W, rules):
                            a["pre_unsafe_skipped"] += 1
                            continue
                        after = {x: (h | rel if x == recip else h) for x, h in hold.items()}
                        t0 = time.perf_counter_ns()
                        ii = brute_violates(after, recip, k, W, rules)
                        t1 = time.perf_counter_ns()
                        iii = kernel_violates(reg_c, hold, recip, rel, k)
                        t2 = time.perf_counter_ns()
                        i = kernel_violates(reg_e, hold, recip, rel, k)
                        x = wrong_violates(after, recip, k, W, rules)
                        lat_brute.append((t1 - t0) / 1e3)
                        lat_kernel.append((t2 - t1) / 1e3)
                        a["trials"] += 1
                        a["ii_viol"] += ii
                        a["iii_agree"] += (ii == iii)
                        a["i_miss"] += (ii and not i)
                        a["i_false_alarm"] += (i and not ii)
                        a["wrong_miss"] += (ii and not x)
                        a["wrong_false_alarm"] += (x and not ii)
                        if ii != iii:
                            rows.append({"config": [name, params, s], "N": N, "k": k, "mode": mode,
                                         "ii": ii, "iii": iii})
    table = [{"family": f, "mode": m, "k": k, **v} for (f, m, k), v in sorted(agg.items())]
    tot = {key: sum(r[key] for r in table) for key in table[0] if key not in ("family", "mode", "k")}
    return {"by_family_mode_k": table, "total": tot, "disagreements": rows[:20],
            "compiler_vs_bruteforce_family": compiler_checks,
            "online_latency_us": {"kernel_iii": {"p50": pct(lat_kernel, .5), "p95": pct(lat_kernel, .95), "n": len(lat_kernel)},
                                  "brute_ii": {"p50": pct(lat_brute, .5), "p95": pct(lat_brute, .95), "n": len(lat_brute)}}}


GROWTH_GRID = (
    [("dep_chain", {"L": L}) for L in (2, 4, 6, 8, 10, 12)]
    + [("dep_dag", {"w": w, "L": L, "r": 2}) for w in (1, 2, 3, 4) for L in (1, 2, 3, 4, 5, 6)]
    + [("order", {"n": n}) for n in range(3, 13)]
)
GROWTH_SEEDS = 3
GROWTH_DECISIONS = 50


def growth():
    out = []
    for gi, (name, params) in enumerate(GROWTH_GRID):
        for s in range(GROWTH_SEEDS):
            if name != "dep_dag" and s > 0:
                break                                       # chain and order are deterministic
            rng = random.Random(f"{MASTER_SEED}|growth|{gi}|{s}")
            atoms, rules, W = build(name, params, rng)
            row = {"family": name, **params, "seed": s, "atoms": len(atoms), "ground_rules": len(rules)}
            t0 = time.perf_counter()
            try:
                fam = compile_family(W, rules)
            except CapExceeded:
                row.update({"exceeded_cap": True, "compile_ms": round((time.perf_counter() - t0) * 1e3, 3),
                            "relevant_atoms": len(relevant_atoms(W, rules))})
                out.append(row)
                continue
            row["compile_ms"] = round((time.perf_counter() - t0) * 1e3, 3)
            tracemalloc.start()
            fam2 = compile_family(W, rules)
            reg = registry_for(fam2)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            row.update({"exceeded_cap": False, "witnesses": len(fam), "max_witness_size": max(map(len, fam)),
                        "peak_kib": round(peak / 1024, 1), "relevant_atoms": len(relevant_atoms(W, rules))})
            agents = [f"r{i}" for i in range(5)]
            lk, lb = [], []
            for _ in range(GROWTH_DECISIONS):
                hold = {a: {x for x in atoms if rng.random() < P_HOLD} for a in agents}
                recip, rel = rng.choice(agents), {rng.choice(atoms)}
                after = {x: (h | rel if x == recip else h) for x, h in hold.items()}
                t1 = time.perf_counter_ns()
                kernel_violates(reg, hold, recip, rel, 3)
                t2 = time.perf_counter_ns()
                brute_violates(after, recip, 3, W, rules)
                t3 = time.perf_counter_ns()
                lk.append((t2 - t1) / 1e3)
                lb.append((t3 - t2) / 1e3)
            row.update({"kernel_us_p50": pct(lk, .5), "kernel_us_p95": pct(lk, .95),
                        "brute_us_p50": pct(lb, .5), "brute_us_p95": pct(lb, .95)})
            out.append(row)
    return out


OVERLIMIT_CONFIGS = [("order", {"n": 6}), ("order", {"n": 7}), ("dep_dag", {"w": 3, "L": 3, "r": 2})]
OVERLIMIT_TRIALS = 200


def overlimit():
    res = []
    for oi, (name, params) in enumerate(OVERLIMIT_CONFIGS):
        rng = random.Random(f"{MASTER_SEED}|over|{oi}")
        atoms, rules, W = build(name, params, rng)
        fam = compile_family(W, rules)
        kept = fam[:TRUNC_M]
        dropped = fam[TRUNC_M:]
        reg_t = registry_for(kept)
        rel_set = relevant_atoms(W, rules)
        row = {"family": name, **params, "witnesses_full": len(fam), "cap_M": TRUNC_M, "dropped": len(dropped)}
        # Constructed instance: a dropped witness split across k recipients, last atom released.
        demo, demo_checked = None, 0
        for S in dropped:                                   # first dropped witness that yields a false release
            S = sorted(S, key=repr)
            u, rest = S[-1], S[:-1]
            hold = {"r0": set(), "r1": set(), "r2": set()}
            for i, x in enumerate(rest):
                hold[["r0", "r1", "r2"][i % 3]].add(x)
            after = {a: (h | {u} if a == "r0" else h) for a, h in hold.items()}
            demo_checked += 1
            cand = {"dropped_witness": [repr(x) for x in S], "release_to_r0": repr(u),
                    "holdings": {a: sorted(map(repr, h)) for a, h in hold.items()}, "k": 3,
                    "pre_safe_brute": not brute_violates(hold, "r0", 3, W, rules),
                    "brute_violation_after": brute_violates(after, "r0", 3, W, rules),
                    "truncated_check_release_safe": not kernel_violates(reg_t, hold, "r0", {u}, 3),
                    "whole_reject_refuses": u in rel_set}
            if cand["pre_safe_brute"] and cand["brute_violation_after"] and cand["truncated_check_release_safe"]:
                demo = cand
                break
        row["constructed_instance_candidates_checked"] = demo_checked
        row["constructed_instance"] = demo
        # Random + planted trials on the same instance.
        stats = {"trials": 0, "brute_viol": 0, "trunc_false_release": 0, "whole_reject_false_release": 0,
                 "whole_reject_over_refusal": 0, "trunc_over_refusal": 0}
        for N, k in ((5, 2), (5, 3)):
            for mode, hold, recip, rel in make_trials(atoms, fam, N, k, rng, OVERLIMIT_TRIALS // 2,
                                                      OVERLIMIT_TRIALS // 2, P_HOLD):
                if brute_violates(hold, recip, k, W, rules):
                    continue
                after = {x: (h | rel if x == recip else h) for x, h in hold.items()}
                ii = brute_violates(after, recip, k, W, rules)
                tr = kernel_violates(reg_t, hold, recip, rel, k)
                wr = bool(rel & rel_set)
                stats["trials"] += 1
                stats["brute_viol"] += ii
                stats["trunc_false_release"] += (ii and not tr)
                stats["trunc_over_refusal"] += (tr and not ii)
                stats["whole_reject_false_release"] += (ii and not wr)
                stats["whole_reject_over_refusal"] += (wr and not ii)
        row["trials"] = stats
        res.append(row)
    return res


def main():
    t0 = time.time()
    out = {"master_seed": MASTER_SEED, "python": sys.version.split()[0], "compile_cap": COMPILE_CAP}
    out["correctness"] = correctness()
    out["growth"] = growth()
    out["overlimit"] = overlimit()
    out["wall_s"] = round(time.time() - t0, 1)
    dest = Path(__file__).resolve().parent / "results"
    dest.mkdir(exist_ok=True)
    (dest / "closure_results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    print(json.dumps({"total": out["correctness"]["total"], "compiler": out["correctness"]["compiler_vs_bruteforce_family"],
                      "latency": out["correctness"]["online_latency_us"], "wall_s": out["wall_s"]}, indent=1))


if __name__ == "__main__":
    main()
