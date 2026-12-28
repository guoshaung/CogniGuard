"""Build the local program bank for V49 (never committed; contains per-submission results).

Inputs (local, outside the repository): DATA_DIR (unpacked Refactory data/), EXEC_DIR (stage-0 sandbox results with
global.py preloaded).  Output: BANK (json): per question
  tests:  [{id, cat}]  cat = degrade category from the input STRUCTURE (rule below), never from results
  subs:   [{sha, label, split, vec}]  unique sources (raw-byte sha256), split by hash (stage-0 rule)
Degrade category rule (fixed in PREREG_V49 section 4, first match wins), applied to the literal arguments of the
test call (names bound in the question's global.py are resolved to their literal value):
  empty      some sequence argument is empty
  single     some sequence argument has exactly one element
  duplicate  some sequence argument contains a repeated element (for pairs/tuples: a repeated second field or
             a repeated whole element)
  boundary   some scalar argument is <= min or >= max of a numeric sequence argument, or equals 0 or the length of a
             sequence argument
  general    otherwise
"""
import ast
import hashlib
import json
import os
import sys


def split_of(sha):
    b = int(hashlib.sha256(("v49-split/" + sha).encode()).hexdigest(), 16) % 10
    return "train" if b < 4 else "dev" if b < 6 else "test"


def literal_globals(qdir):
    g = {}
    p = os.path.join(qdir, "code", "global.py")
    if os.path.exists(p):
        for node in ast.parse(open(p).read()).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    g[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return g


def args_of(expr, glob):
    call = ast.parse(expr, mode="eval").body
    out = []
    for a in call.args:
        if isinstance(a, ast.Name) and a.id in glob:
            out.append(glob[a.id])
        else:
            out.append(ast.literal_eval(a))
    return out


def category(args):
    seqs = [a for a in args if isinstance(a, (list, tuple))]
    scal = [a for a in args if not isinstance(a, (list, tuple))]
    if any(len(s) == 0 for s in seqs):
        return "empty"
    if any(len(s) == 1 for s in seqs):
        return "single"
    for s in seqs:
        if len(set(map(repr, s))) < len(s):
            return "duplicate"
        if all(isinstance(e, (list, tuple)) and len(e) >= 2 for e in s):
            sec = [repr(e[1]) for e in s]
            if len(set(sec)) < len(sec):
                return "duplicate"
    for x in scal:
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            for s in seqs:
                nums = [e for e in s if isinstance(e, (int, float)) and not isinstance(e, bool)]
                if nums and (x <= min(nums) or x >= max(nums)):
                    return "boundary"
                if x == 0 or x == len(s):
                    return "boundary"
    return "general"


def main():
    data, ex, bank = os.environ["DATA_DIR"], os.environ["EXEC_DIR"], os.environ["BANK"]
    out = {}
    for q in range(1, 6):
        qdir = os.path.join(data, f"question_{q}")
        glob = literal_globals(qdir)
        ans = os.path.join(qdir, "ans")
        ids = sorted(f[len("input_"):-4] for f in os.listdir(ans) if f.startswith("input_"))
        tests = [{"id": f"t{i}", "cat": category(args_of(open(os.path.join(ans, f"input_{i}.txt")).read().strip(), glob))}
                 for i in ids]
        rows = [json.loads(line) for line in open(os.path.join(ex, f"results_{q}.jsonl"))]
        seen = {}
        for r in rows:
            if r["label"] == "reference" or r["sha"] in seen:
                continue
            seen[r["sha"]] = {"sha": r["sha"], "label": r["label"], "split": split_of(r["sha"]), "vec": r["vec"]}
        ref = next(r for r in rows if r["label"] == "reference")
        assert ref["vec"] == "P" * len(ids), (q, ref["vec"])
        out[q] = {"tests": tests, "subs": list(seen.values())}
        print(q, {c: sum(t["cat"] == c for t in tests) for c in ("empty", "single", "duplicate", "boundary", "general")},
              file=sys.stderr)
    json.dump(out, open(bank, "w"))


if __name__ == "__main__":
    main()
