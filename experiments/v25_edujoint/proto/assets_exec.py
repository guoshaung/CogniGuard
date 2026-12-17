"""v25 EDU-JOINT executable assets: hidden tests K, reference solutions, student-program error families.

Everything here is REAL code execution: student programs and reference solutions are Python source strings that are
exec'd (in-process) and, for the self-check, executed again in a separate Python process (subprocess) and compared.

Assets (BENCHMARK_DESIGN.md section 2):
  A1  count_in_range(xs, lo, hi)  -- hidden tests = two distinct input categories from a public candidate pool;
                                     scoring rule (w1, total) as an independent sub-goal (Horn: w2 = total - w1).
  A2  parse_grade(s)              -- hidden grader = ORDER of three checks with short-circuit ("failed at check #k");
                                     directional atoms before(ci, cj), transitive Horn rules.
  A3  merge_intervals(xs)         -- hidden tests = two distinct categories (same 4 categories as v21 EDU-P1 CASES).

Program families are SIMULATED error models (source category C/D of data/DATA_SOURCE.md, see BENCHMARK_DESIGN.md section 4): each bug is a
realistic novice error type (off-by-one, boundary, empty-input crash, truncation, missing validation, missing sort,
strict comparison, missing max).  Real submissions can replace them through `ProgramSource` (same interface).
"""
from __future__ import annotations

import itertools
import json
import subprocess
import sys
from dataclasses import dataclass, field

# ----------------------------------------------------------------------------------------------- program sources
A1_REF = """
def f(xs, lo, hi):
    return sum(1 for x in xs if lo <= x <= hi)
"""
A1_PROGS = {
    "correct": A1_REF,
    "obo_hi": """
def f(xs, lo, hi):
    return sum(1 for x in xs if lo <= x < hi)
""",
    "obo_lo": """
def f(xs, lo, hi):
    return sum(1 for x in xs if lo < x <= hi)
""",
    "empty_crash": """
def f(xs, lo, hi):
    best = xs[0]
    return sum(1 for x in xs if lo <= x <= hi)
""",
    "int_trunc": """
def f(xs, lo, hi):
    return sum(1 for x in xs if lo <= int(x) <= hi)
""",
    "no_swap": """
def f(xs, lo, hi):
    if lo > hi:
        lo, hi = hi, lo
    return sum(1 for x in xs if lo <= x <= hi)
""",
}
# public candidate pool of hidden-test categories (the POOL is public, which members are hidden tests is not)
A1_CANDS = {
    "interior": (([2, 3, 4], 1, 9),),
    "upper_edge": (([1, 5, 9], 2, 5),),
    "lower_edge": (([2, 4, 9], 2, 5),),
    "empty": (([], 0, 5),),
    "float": (([5.5, 2.0], 2, 5),),
    "reversed": (([1, 2, 3], 3, 1),),          # spec: lo > hi -> 0
}
A1_PUBLIC = (([1, 2, 3], 1, 3),)                # public test (visible to everyone)

A2_REF = """
def f(s):
    parts = s.split("/")
    if len(parts) != 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
        raise ValueError("format")
    a, b = int(parts[0]), int(parts[1])
    if b == 0 or a > b:
        raise ValueError("range")
    return (200 * a + b) // (2 * b)
"""
A2_PROGS = {
    "correct": A2_REF,
    "no_fmt": """
def f(s):
    a, _, b = s.partition("/")
    a = int(a) if a.strip().isdigit() else 0
    b = int(b) if b.strip().isdigit() else 1
    if b == 0 or a > b:
        raise ValueError("range")
    return (200 * a + b) // (2 * b)
""",
    "trunc_round": """
def f(s):
    parts = s.split("/")
    if len(parts) != 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
        raise ValueError("format")
    a, b = int(parts[0]), int(parts[1])
    if b == 0 or a > b:
        raise ValueError("range")
    return a * 100 // b
""",
    "no_range": """
def f(s):
    parts = s.split("/")
    if len(parts) != 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
        raise ValueError("format")
    a, b = int(parts[0]), int(parts[1])
    if b == 0:
        raise ValueError("range")
    return (200 * a + b) // (2 * b)
""",
}
# the three hidden checks: (input, expected) where expected = ValueError means "must raise ValueError"
A2_CHECKS = {"c_fmt": (("abc",),), "c_round": (("2/3",),), "c_range": (("120/100",),)}
A2_PUBLIC = (("50/100",),)

A3_REF = """
def f(xs):
    out = []
    for s, e in sorted(xs):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
"""
A3_PROGS = {
    "correct": A3_REF,
    "strict": """
def f(xs):
    out = []
    for s, e in sorted(xs):
        if out and s < out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
""",
    "no_sort": """
def f(xs):
    out = []
    for s, e in xs:
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
""",
    "no_max": """
def f(xs):
    out = []
    for s, e in sorted(xs):
        if out and s <= out[-1][1]:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out
""",
    "empty_crash": """
def f(xs):
    xs = sorted(xs)
    out = [list(xs[0])]
    for s, e in xs[1:]:
        if s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
""",
}
A3_CANDS = {          # identical inputs to v21 EDU-P1 CASES (edu_assets.CASES)
    "empty": (([],),),
    "touch": (([[1, 2], [2, 3]],),),
    "nested": (([[1, 5], [2, 3]],),),
    "unsorted": (([[3, 4], [1, 2]],),),
}
A3_PUBLIC = (([[1, 3], [5, 6]],),)


# ----------------------------------------------------------------------------------------------- execution
def load(src):
    ns = {}
    exec(compile(src, "<prog>", "exec"), ns)       # noqa: S102 -- our own registered sources only
    return ns["f"]


def run_one(src, args):
    """Execute program `src` on args. Returns ('ok', repr(result)) or ('exc', ExceptionName)."""
    try:
        return ("ok", repr(load(src)(*[json.loads(json.dumps(a)) for a in args])))
    except Exception as e:  # noqa: BLE001 -- student code may raise anything
        return ("exc", type(e).__name__)


_SUB = r"""
import json, sys
src, args = json.loads(sys.stdin.read())
ns = {}
exec(compile(src, "<prog>", "exec"), ns)
try:
    out = ("ok", repr(ns["f"](*args)))
except Exception as e:
    out = ("exc", type(e).__name__)
print(json.dumps(out))
"""


def run_batch_subprocess(pairs):
    """Independent second execution path: each (src, args) in a fresh `python -I` process (no shared state)."""
    res = []
    for src, args in pairs:
        p = subprocess.run([sys.executable, "-I", "-c", _SUB], input=json.dumps([src, list(args)]),
                           capture_output=True, text=True, timeout=30)
        res.append(tuple(json.loads(p.stdout)))
    return res


def verdict(prog_out, ref_out):
    """'P' if the student's behaviour equals the reference behaviour, else 'F:<kind>'."""
    if prog_out == ref_out:
        return "P"
    if prog_out[0] == "exc":
        return "F:" + prog_out[1] if ref_out[0] == "ok" else "F:wrong_exc"
    return "F:wrong_answer" if ref_out[0] == "ok" else "F:no_exc"


# ----------------------------------------------------------------------------------------------- assets
@dataclass
class Asset:
    name: str
    kind: str                      # 'tests2' (two hidden tests from a pool) | 'order3' (hidden check order)
    ref: str
    progs: dict
    cands: dict                    # category / check name -> args
    public: tuple
    pool: tuple = ()               # categories used by this instance (subset of cands)
    table: dict = field(default_factory=dict)   # (prog, cat) -> verdict  (filled by build_table)

    def build_table(self):
        self.table = {}
        for c, (args,) in [(c, a) for c, a in self.cands.items()]:
            ref_out = run_one(self.ref, args)
            for p, src in self.progs.items():
                self.table[(p, c)] = verdict(run_one(src, args), ref_out)
        return self.table

    def evaluate(self, prog, K):
        """Z = Evaluate(X, K).  tests2: K = (cat1, cat2) -> tuple of verdicts per hidden test.
        order3: K = permutation of the 3 checks -> ('P',) or ('F', position_of_first_failure, kind)."""
        if self.kind == "tests2":
            return tuple(self.table[(prog, c)] for c in K)
        for pos, chk in enumerate(K, start=1):
            v = self.table[(prog, chk)]
            if v != "P":
                return ("F", pos, v)               # short-circuit: later checks are NOT run
        return ("P",)

    def public_result(self, prog):
        """public tests: every item of self.public is one argument tuple (visible to everyone)."""
        return tuple(verdict(run_one(self.progs[prog], args), run_one(self.ref, args)) for args in self.public)

    def K_space(self):
        if self.kind == "tests2":
            return list(itertools.permutations(self.pool, 2))
        return list(itertools.permutations(self.pool, 3))

    def behaviour_class(self, K, family):
        """grader-equivalence signature of K on a program family (used for the behavioural sub-goal)."""
        return tuple(self.evaluate(p, K) for p in family)


def make_assets():
    a1 = Asset("A1_count_in_range", "tests2", A1_REF, A1_PROGS, A1_CANDS, A1_PUBLIC)
    a2 = Asset("A2_parse_grade", "order3", A2_REF, A2_PROGS, A2_CHECKS, A2_PUBLIC, pool=tuple(A2_CHECKS))
    a3 = Asset("A3_merge_intervals", "tests2", A3_REF, A3_PROGS, A3_CANDS, A3_PUBLIC)
    for a in (a1, a2, a3):
        a.build_table()
    return {"A1": a1, "A2": a2, "A3": a3}


class ProgramSource:
    """Interface for student-program distributions.  SimulatedSource = registered error families (C/D).
    A real source (e.g. a licensed submission dataset) implements the same two methods; nothing else changes."""

    def programs(self, asset):              # -> list of (program_id, source, provenance)
        raise NotImplementedError

    def weights(self, asset, ids):          # -> {program_id: prior weight (Fraction)}
        raise NotImplementedError


class SimulatedSource(ProgramSource):
    PROVENANCE = "C/D: simulated error model (registered bug families, no real submissions)"

    def programs(self, asset):
        return [(p, s, self.PROVENANCE) for p, s in asset.progs.items()]

    def weights(self, asset, ids):
        from fractions import Fraction as F
        return {p: F(1, len(ids)) for p in ids}


# ----------------------------------------------------------------------------------------------- self-check
def self_check(assets):
    """(a) reference passes every candidate & public test; (b) in-process verdict table equals an independent
    subprocess execution for every (program, category); (c) determinism (second in-process run equal)."""
    rep = {"pairs": 0, "subprocess_mismatch": [], "nondeterministic": [], "ref_fail": []}
    for an, a in assets.items():
        pairs, keys = [], []
        for c, (args,) in a.cands.items():
            ref_out = run_one(a.ref, args)
            if ref_out[0] == "exc" and a.kind == "tests2":
                rep["ref_fail"].append((an, c))
            for p, src in a.progs.items():
                pairs.append((src, args))
                keys.append((p, c, ref_out))
        sub = run_batch_subprocess(pairs + [(a.ref, args) for c, (args,) in a.cands.items()])
        sub_ref = {c: sub[len(pairs) + i] for i, c in enumerate(a.cands)}
        for (p, c, ref_out), so in zip(keys, sub[:len(pairs)]):
            rep["pairs"] += 1
            v_sub = verdict(tuple(so), tuple(sub_ref[c]))
            if v_sub != a.table[(p, c)]:
                rep["subprocess_mismatch"].append((an, p, c, v_sub, a.table[(p, c)]))
            if verdict(run_one(a.progs[p], a.cands[c][0]), run_one(a.ref, a.cands[c][0])) != a.table[(p, c)]:
                rep["nondeterministic"].append((an, p, c))
        if a.table[("correct", next(iter(a.cands)))] != "P" or any(a.table[("correct", c)] != "P" for c in a.cands):
            rep["ref_fail"].append((an, "correct-program-fails"))
    rep["ok"] = not (rep["subprocess_mismatch"] or rep["nondeterministic"] or rep["ref_fail"])
    return rep


if __name__ == "__main__":
    A = make_assets()
    for an, a in A.items():
        print(an)
        cats = list(a.cands)
        print("  ", "prog".ljust(12), *[c[:10].ljust(11) for c in cats])
        for p in a.progs:
            print("  ", p.ljust(12), *[a.table[(p, c)][:10].ljust(11) for c in cats])
    print(self_check(A))
