"""Read-only probe: monotone Horn closure compiled into a witness family; the CA-PD kernel is used unchanged."""
import itertools, random, sys, time, json
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer")
from cogniguard.governance.targets import ProtectedTarget, TargetRegistry
from cogniguard.governance.reconstruction import check_release

def closure(facts, rules):
    known = set(facts)
    changed = True
    while changed:
        changed = False
        for body, head in rules:
            if head not in known and set(body) <= known:
                known.add(head); changed = True
    return known

def minimal(fams):
    fams = {frozenset(s) for s in fams}
    return [s for s in fams if not any(o < s for o in fams)]

def expand(fact, rules, stack=frozenset()):
    """Minimal base-or-derived unit sets whose closure contains `fact` (backward DNF expansion, cycle-safe)."""
    out = [frozenset([fact])]
    if fact in stack:
        return out
    for body, head in rules:
        if head != fact:
            continue
        parts = [expand(b, rules, stack | {fact}) for b in body]
        for combo in itertools.product(*parts):
            out.append(frozenset().union(*combo))
    return minimal(out)

def compile_family(W, rules):
    parts = [expand(f, rules) for f in W]
    return minimal(frozenset().union(*c) for c in itertools.product(*parts))

def brute_family(W, rules, universe):
    fam = [frozenset(S) for r in range(len(universe) + 1) for S in itertools.combinations(sorted(universe), r)
           if set(W) <= closure(S, rules)]
    return minimal(fam)

R = "res"
def ref(u): return (R, u)

def random_instance(rng):
    base = [f"b{i}" for i in range(7)]
    derived = [f"d{i}" for i in range(4)]
    rules = []
    for d_i, d in enumerate(derived):
        for _ in range(rng.randint(1, 2)):
            pool = base + derived[:d_i]
            rules.append((tuple(rng.sample(pool, rng.randint(1, 3))), d))
    W = rng.sample(derived, 2)
    return base, derived, rules, W

def test_equivalence(n_inst=400, seed=7):
    rng = random.Random(seed)
    agree = total = viol = 0
    fam_sizes = []
    for _ in range(n_inst):
        base, derived, rules, W = random_instance(rng)
        universe = base + derived
        fam = compile_family(W, rules)
        assert set(fam) == set(brute_family(W, rules, universe)), "compile != brute"
        fam_sizes.append(len(fam))
        reg = TargetRegistry([ProtectedTarget("t", "o", "org", tuple(frozenset(ref(u) for u in s) for s in fam))])
        agents = [f"a{i}" for i in range(5)]
        hold = {a: set(rng.sample(base, rng.randint(0, 2))) for a in agents}
        for k in (1, 2, 3):
            recip = rng.choice(agents)
            rel = {rng.choice(universe)}
            def bad(h):  # brute force: some coalition (containing recip) derives all of W
                for size in range(1, k + 1):
                    for C in itertools.combinations(agents, size):
                        if recip not in C: continue
                        H = set().union(*(h[a] for a in C))
                        if set(W) <= closure(H, rules): return True
                return False
            if bad(hold):
                continue  # kernel attributes only new violations; compare from a safe state
            after = {a: (hold[a] | rel if a == recip else hold[a]) for a in agents}
            truth = bad(after)
            know = {a: frozenset(ref(u) for u in hold[a]) for a in agents}
            ker = not check_release(reg, recip, {ref(u) for u in rel}, know, k).safe
            total += 1; agree += (truth == ker); viol += truth
    return {"instances_compared": total, "agree": agree, "violations": viol,
            "family_size_max": max(fam_sizes), "family_size_mean": sum(fam_sizes) / len(fam_sizes)}

def blowup():
    """reach(s,t) over a layered DAG: edges are units, transitivity rules; minimal witnesses = s-t paths."""
    rows = []
    for w in (2, 3):
        for d in range(1, 6):
            layers = [["s"]] + [[f"v{l}_{j}" for j in range(w)] for l in range(1, d + 1)] + [["t"]]
            edges = [(x, y) for l in range(len(layers) - 1) for x in layers[l] for y in layers[l + 1]]
            rules = [((f"e:{x}>{y}",), f"r:{x}>{y}") for x, y in edges]
            nodes = [n for L in layers for n in L]
            for x, y, z in itertools.product(nodes, repeat=3):
                if (x, y) in edges:
                    rules.append(((f"e:{x}>{y}", f"r:{y}>{z}"), f"r:{x}>{z}"))
            t0 = time.perf_counter()
            fam = compile_family(["r:s>t"], rules)
            fam = [s for s in fam if all(u.startswith("e:") for u in s)]
            dt = time.perf_counter() - t0
            t1 = time.perf_counter(); cl = closure({f"e:{x}>{y}" for x, y in edges}, rules); dc = time.perf_counter() - t1
            rows.append({"width": w, "depth": d, "edge_units": len(edges), "rules": len(rules),
                         "minimal_witnesses": len(fam), "witness_size": len(fam[0]),
                         "compile_ms": round(dt * 1e3, 2), "closure_ms": round(dc * 1e3, 3)})
    return rows

def nonmonotone():
    """secret <- a, not b  (negation as failure): closure is not monotone."""
    def cl(H):
        H = set(H)
        if "a" in H and "b" not in H: H.add("secret")
        return H
    A, B = {"a"}, {"b"}
    return {"A_alone_derives_secret": "secret" in cl(A), "A_union_B_derives_secret": "secret" in cl(A | B),
            "eq5_global_union_check_would_say_safe_while_singleton_violates": ("secret" in cl(A)) and not ("secret" in cl(A | B)),
            "two_point_lo_D+={a}": "secret" in cl({"a"}), "two_point_hi_D+∪D?={a,b}": "secret" in cl({"a", "b"})}

if __name__ == "__main__":
    print(json.dumps({"equivalence": test_equivalence(), "nonmonotone": nonmonotone(), "blowup": blowup()}, indent=1, ensure_ascii=False))
