"""V49 stage 0 analysis (no CogniGuard, no comparison method is run here).

Input: local execution results of sandbox_run.py (EXEC_DIR, never committed).  Output: aggregate tables only
(STAGE0_SUMMARY.json next to this file): counts, label consistency, behaviour classes, discriminating tests, split
distances, and a no-protection risk check.  No source code, test text or per-submission result is written.

Definitions fixed here before any method result exists:
- unique source = sha256 of the raw file bytes (exact duplicates only);
- split by unique source: h = sha256("v49-split/" + source_sha); bucket = int(h, 16) % 10:
  0-3 -> train (40 %), 4-5 -> dev (20 %), 6-9 -> test (40 %);
- behaviour class = result vector over ALL tests of the question, symbols P/F/E/T/M;
- discriminating test (strict, used by the gate): among TRAIN unique submissions (correct and wrong) both P and non-P
  each occur in >= 5 % of them; (loose, reported only): not constant over all unique submissions;
- frequent class: frequency >= 5 % among TRAIN unique submissions;
- gate: >= 3 questions with >= 4 strict discriminating tests AND >= 3 frequent classes.
"""
import hashlib
import itertools
import json
import os
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction as Fr

EXEC = os.environ["EXEC_DIR"]
HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = {1: (11, 768, 575, 517), 2: (17, 291, 435, 347), 3: (6, 546, 308, 277), 4: (6, 419, 357, 302),
         5: (5, 418, 108, 107)}


def split_of(sha):
    b = int(hashlib.sha256(("v49-split/" + sha).encode()).hexdigest(), 16) % 10
    return "train" if b < 4 else "dev" if b < 6 else "test"


def tv(p, q):
    keys = set(p) | set(q)
    return sum(abs(p.get(k, 0) - q.get(k, 0)) for k in keys) / 2


def dist(rows):
    c = Counter(r["vec"] for r in rows)
    n = sum(c.values())
    return {k: v / n for k, v in c.items()}


def risk_check(q, uniq, tests_strict, n_draws=40):
    """No-protection check on TRAIN only. Pool = 4 strict discriminating tests; th = ordered pair (12 values,
    uniform); target hidden class among 2-4 frequent train classes (prior = train frequency, renormalised);
    askers A, B = two wrong train submissions of different classes, each failing >= 1 pool test.
    Everything requested is disclosed in full: z_A, z_B (results on th), det1 (= th[0]), nfail1 (= number of
    {A, B, target} failing th[0]).  Coalition of both recipients (k = 2) pools all observations.
    Reports exact asset recovery and attribute posterior (target passes th[0])."""
    train = [r for r in uniq if r["split"] == "train"]
    freq = Counter(r["vec"] for r in train)
    n = sum(freq.values())
    frequent = [v for v, c in freq.items() if c / n >= 0.05]
    wrong = [r for r in train if r["label"] == "wrong"]
    if len(tests_strict) < 4 or len(frequent) < 2:
        return {"constructible": False}
    rng = random.Random(f"v49/stage0/{q}")
    out = []
    for _ in range(n_draws):
        pool = sorted(rng.sample(tests_strict, 4))
        fails = lambda vec, t: vec[t] != "P"  # noqa: E731
        useful = [r for r in wrong if any(fails(r["vec"], t) for t in pool)]
        cls = defaultdict(list)
        for r in useful:
            cls[r["vec"]].append(r)
        if len(cls) < 2:
            out.append(None)
            continue
        ca, cb = rng.sample(sorted(cls), 2)
        A, B = ca, cb
        kT = rng.choice([2, 3, 4])
        tcls = rng.sample(frequent, min(kT, len(frequent)))
        w = {c: Fr(freq[c]) for c in tcls}
        tot = sum(w.values())
        worlds = [(th, c, Fr(1, 12) * w[c] / tot) for th in itertools.permutations(pool, 2) for c in tcls]

        def obs(th, c):
            return (tuple(A[t] for t in th), tuple(B[t] for t in th), th[0],
                    sum(int(fails(v, th[0])) for v in (A, B, c)))
        post = defaultdict(Fr)
        for th, c, p in worlds:
            post[obs(th, c)] += p
        asset_exact = Fr(0)
        attr_guess = Fr(0)
        attr_prior = sum(p for th, c, p in worlds if c[th[0]] == "P")
        for o, po in post.items():
            ws = [(th, c, p) for th, c, p in worlds if obs(th, c) == o]
            pth = defaultdict(Fr)
            for th, c, p in ws:
                pth[th] += p
            asset_exact += max(pth.values())
            s1 = sum(p for th, c, p in ws if c[th[0]] == "P")
            attr_guess += max(s1, po - s1)
        out.append({"states": len(worlds), "asset_guess": float(asset_exact),
                    "attr_prior_max": float(max(attr_prior, 1 - attr_prior)), "attr_guess": float(attr_guess)})
    ok = [o for o in out if o]
    return {"constructible": True, "draws": n_draws, "draws_ok": len(ok),
            "states_range": [min(o["states"] for o in ok), max(o["states"] for o in ok)] if ok else None,
            "asset_guess_mean": sum(o["asset_guess"] for o in ok) / len(ok) if ok else None,
            "asset_guess_ge_3_4": sum(o["asset_guess"] >= 0.75 for o in ok),
            "attr_prior_max_mean": sum(o["attr_prior_max"] for o in ok) / len(ok) if ok else None,
            "attr_guess_mean": sum(o["attr_guess"] for o in ok) / len(ok) if ok else None,
            "attr_guess_gt_1_2_and_above_prior": sum(o["attr_guess"] > max(0.5, o["attr_prior_max"]) for o in ok),
            "attr_guess_gt_3_4": sum(o["attr_guess"] > 0.75 for o in ok)}


def main():
    summary = {"definitions": __doc__.split("Definitions fixed here before any method result exists:")[1].strip()}
    qs = {}
    gate_ok = 0
    for q in range(1, 6):
        rows = [json.loads(line) for line in open(os.path.join(EXEC, f"results_{q}.jsonl"))]
        meta = json.load(open(os.path.join(EXEC, f"meta_{q}.json")))
        ref = [r for r in rows if r["label"] == "reference"]
        sub = [r for r in rows if r["label"] != "reference"]
        nt = len(ref[0]["vec"])
        cnt = Counter(r["label"] for r in sub)
        allp = lambda r: set(r["vec"]) == {"P"}  # noqa: E731
        sym = Counter(s for r in sub for s in r["vec"])
        incons = {"correct_not_all_pass": sum(1 for r in sub if r["label"] == "correct" and not allp(r)),
                  "wrong_all_pass": sum(1 for r in sub if r["label"] == "wrong" and allp(r))}
        # unique sources; a source appearing under both labels is counted once (label of first occurrence)
        seen = {}
        both = 0
        for r in sub:
            if r["sha"] in seen:
                if seen[r["sha"]]["label"] != r["label"]:
                    both += 1
                continue
            seen[r["sha"]] = dict(r, split=split_of(r["sha"]))
        uniq = list(seen.values())
        uw = sum(1 for r in uniq if r["label"] == "wrong")
        uc = sum(1 for r in uniq if r["label"] == "correct")
        byspl = {s: [r for r in uniq if r["split"] == s] for s in ("train", "dev", "test")}
        train = byspl["train"]
        ntr = len(train)
        freq = Counter(r["vec"] for r in train)
        frequent = sorted(((v, c / ntr) for v, c in freq.items() if c / ntr >= 0.05), key=lambda x: -x[1])
        strict, loose = [], []
        for t in range(nt):
            p = sum(1 for r in train if r["vec"][t] == "P") / ntr
            if p >= 0.05 and 1 - p >= 0.05:
                strict.append(t)
            if len({r["vec"][t] for r in uniq}) > 1:
                loose.append(t)
        dtr, dte, dde = dist(train), dist(byspl["test"]), dist(byspl["dev"])
        unseen_test = sum(1 for r in byspl["test"] if r["vec"] not in freq)
        ok = len(strict) >= 4 and len(frequent) >= 3
        gate_ok += ok
        qs[q] = {
            "tests": nt, "tests_brief_table": TABLE[q][0],
            "correct": cnt["correct"], "wrong": cnt["wrong"], "brief_correct_wrong": TABLE[q][1:3],
            "fail_folder_files_not_used": meta[f"q{q}_fail_count"],
            "reference_vector_all_P": ref[0]["vec"] == "P" * nt,
            "result_symbols": dict(sym),
            "timeouts_T": sym.get("T", 0), "exceptions_E": sym.get("E", 0), "memory_or_signal_M": sym.get("M", 0),
            "label_inconsistent": incons,
            "unique_sources": len(uniq), "unique_wrong": uw, "brief_unique_wrong": TABLE[q][3], "unique_correct": uc,
            "sources_under_both_labels": both,
            "split_sizes": {s: len(v) for s, v in byspl.items()},
            "behaviour_classes_all_unique": len({r["vec"] for r in uniq}),
            "behaviour_classes_train": len(freq),
            "frequent_classes_train_ge_5pct": len(frequent),
            "frequent_class_freqs": [round(f, 4) for _, f in frequent],
            "top10_class_freqs_train": [round(c / ntr, 4) for _, c in freq.most_common(10)],
            "discriminating_tests_strict": len(strict), "discriminating_tests_loose": len(loose),
            "tv_train_test": round(tv(dtr, dte), 4), "tv_train_dev": round(tv(dtr, dde), 4),
            "test_unique_in_class_unseen_in_train": unseen_test, "test_unique": len(byspl["test"]),
            "gate_pass": ok,
            "no_protection_risk_train": risk_check(q, uniq, strict),
        }
        print(q, "done", file=sys.stderr)
    summary["python_in_sandbox"] = json.load(open(os.path.join(EXEC, "meta_1.json")))["python"].split()[0]
    summary["questions"] = qs
    summary["gate_questions_passing"] = gate_ok
    summary["gate_continue"] = gate_ok >= 3
    json.dump(summary, open(os.path.join(HERE, "STAGE0_SUMMARY.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
