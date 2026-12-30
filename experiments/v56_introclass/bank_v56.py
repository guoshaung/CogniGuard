"""Build the local IntroClass bank for V56 (never committed; contains per-submission results).

Input : INTROCLASS_DIR (checked-out tree at commit 897fd9ca...).  No student program is compiled or run here; the
        published per-test results in metadata.json are used.
Output: V56_BANK (json): problem -> {tests: [{id, cat}], subs: [{sha, label, split, vec}], counts: {...}}
Rules (task section 3, fixed before any count of our own):
  - drop submissions whose metadata says nondeterministic = true;
  - unique sources by sha256 of the raw .c bytes, relative paths string-sorted, first one kept;
  - split by STUDENT (repository directory name): int(sha256("ic-split/" + dir), 16) % 2, 0 = train, 1 = test;
  - behaviour class = pass/fail vector over all published tests (blackbox then whitebox, numeric order).
Degrade category of a test: the unchanged V49 rule (bank_v49.category) applied to the literal input numbers.
  smallest / median: one sequence argument (the input numbers);  grade: the four thresholds as the sequence and the
  score as the scalar;  digits: one scalar;  syllables / checksum: text input, no sequence -> "general".
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v49_real_programs"))
from bank_v49 import category  # noqa: E402

PROBLEMS = ("smallest", "median", "grade", "syllables", "digits", "checksum")
SUITES = (("blackbox", "b"), ("whitebox", "w"))


def side(student):
    return ("train", "test")[int(hashlib.sha256(("ic-split/" + student).encode()).hexdigest(), 16) % 2]


def args_of(problem, text):
    if problem in ("syllables", "checksum"):
        return [text.rstrip("\n")]
    nums = [float(x) if "." in x else int(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text)]
    if problem == "grade":
        return [nums[:4], *nums[4:]]
    if problem == "digits":
        return nums
    return [nums]


def build(tree, problem):
    base = Path(tree) / problem
    tests, order = [], []
    for suite, s in SUITES:
        for f in sorted((base / "tests" / suite).glob("*.in"), key=lambda p: int(p.stem)):
            tests.append({"id": f"{s}{f.stem}", "cat": category(args_of(problem, f.read_text(errors="replace")))})
            order.append((suite, f.stem))
    files = sorted(str(p.relative_to(tree)) for p in base.glob(f"*/*/{problem}.c"))
    cnt = {"raw": len(files), "nondeterministic": 0, "duplicates_dropped": 0, "duplicates_across_sides": 0, "bad": []}
    seen, subs = {}, []
    for rel in files:
        d = Path(tree) / rel
        student = d.parent.parent.name
        m = json.loads((d.parent / "metadata.json").read_text())
        if m["nondeterministic"]:
            cnt["nondeterministic"] += 1
            continue
        vec = ""
        for suite, n in order:
            p, f = n in m[suite]["pass"], n in m[suite]["fail"]
            if p == f:
                vec = None
                break
            vec += "P" if p else "F"
        if vec is None:
            cnt["bad"].append("test result missing or contradictory")
            continue
        sha = hashlib.sha256(d.read_bytes()).hexdigest()
        if sha in seen:
            cnt["duplicates_dropped"] += 1
            cnt["duplicates_across_sides"] += seen[sha] != side(student)
            continue
        seen[sha] = side(student)
        subs.append({"sha": sha, "student": student, "label": "wrong" if "F" in vec else "correct",
                     "split": side(student), "vec": vec})
    return {"tests": tests, "subs": subs, "counts": cnt}


if __name__ == "__main__":
    out = {p: build(os.environ["INTROCLASS_DIR"], p) for p in PROBLEMS}
    json.dump(out, open(os.environ["V56_BANK"], "w"))
    for p, b in out.items():
        print(p, {k: (len(v) if isinstance(v, list) else v) for k, v in b["counts"].items()}, "kept", len(b["subs"]),
              "tests", len(b["tests"]), file=sys.stderr)
