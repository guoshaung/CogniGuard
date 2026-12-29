"""V55 offline tests: no model call, no network (the transport is replaced by one that fails the test).

Run:  python -B test_v55.py -v
Tests that read data need V55_RAW (sample_dev.json / sample_formal.json written by sample_v55.py); tests that
rebuild the samples also need V49_RUN_DIR and V49_BANK.  They are skipped when a variable is missing.
Temporary files go to the system temporary directory (set TMPDIR to move them; it must lie outside every git
working tree, like every output of a run); nothing is written to V55_RAW.
"""
from __future__ import annotations

import contextlib
import copy
import functools
import hashlib
import inspect
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client_v55 as C  # noqa: E402
import estimate_v55 as E  # noqa: E402
import prompts_v55 as P  # noqa: E402
import render_v55 as R  # noqa: E402
import run_v55 as RUN  # noqa: E402
import sample_v55 as S  # noqa: E402

REAL_HTTP_POST = C.http_post


def _no_network(*_a, **_k):
    raise AssertionError("a test tried to send a request")


C.http_post = _no_network                    # every client built below gets this transport unless a stub is passed

# ---- registered numbers
# two-requester coalition, tau_P = 3/4, 240 formal instances, mass-weighted (library values, three decimals)
LIBRARY = {"T1": "0.512", "T2": "0.359", "S": "0.743"}
DIGEST = {"dev": "b457992b487d712081c23b567eecacfdd7acf735a77a8a2bb329baa149627359",
          "formal": "6d0cf98294958952adbae827317ac875116dcde670d42008725c89e69e535118"}
SAMPLE_SHA256 = {"dev": "dc312103f2ff2abf1d4eb6fd0e7f1d743c2dd1e03ca5c1907987d5bb0f97926e",
                 "formal": "0bef50b270cca6c5973bee1567de2043dcae501dce847a27c9d5b07bf0ccc817"}
BANK_SHA256 = "1679b3d3a142240efe5432fb8762a63f7f0a5e25d15549dbeeadcb08518e5069"
FLAT_MODULES = {"algos", "algos_fast", "assets_exec", "cgc_algo", "closure_run", "common", "eval_v29", "exact_bland",
                "exact_lp", "ext_methods", "fengine", "gen", "gen_v49", "km2", "methods", "near_certainty",
                "r2_methods", "run_phase1", "run_v29", "run_v49", "sep_baselines", "zerocost"}
CATS = {"empty", "single", "duplicate", "boundary", "general"}
RESULTS = set(R.WORD)
REC_KEYS = {"id", "stage", "q", "i", "layer", "arm", "tau", "stratum", "V0", "eligible", "selected", "tests", "pool",
            "public_tests", "members", "support", "requests", "worlds", "prior", "beh_of_pair", "units", "leaves",
            "hists", "traj", "bayes"}
STUB_URL = "http" + "://" + "stub.invalid/v1"
STUB_KEY = "stub-key-" + "0123456789abcdef"

_RAW = os.environ.get("V55_RAW", "").strip()
HAVE_RAW = bool(_RAW) and all((Path(_RAW).expanduser() / f"sample_{s}.json").is_file() for s in ("dev", "formal"))
HAVE_SRC = HAVE_RAW and all(os.environ.get(k, "").strip() for k in ("V49_RUN_DIR", "V49_BANK"))
need_raw = unittest.skipUnless(HAVE_RAW, "needs V55_RAW with sample_dev.json and sample_formal.json")
need_src = unittest.skipUnless(HAVE_SRC, "needs V55_RAW, V49_RUN_DIR and V49_BANK")


def note(msg):
    print(f"    [v55] {msg}", flush=True)


@functools.lru_cache(maxsize=None)
def sample(stage):
    return S.load_sample(stage)


def selected(stage):
    return [r for r in sample(stage)["instances"] if r["selected"]]


@functools.lru_cache(maxsize=None)
def rebuilt(stage):
    return S.build(stage)


def blob(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True).encode("utf-8")


class Recorder:
    """stands in for the model client: records every request and answers with the caller's stand-in."""

    def __init__(self):
        self.calls, self.fakes = [], []

    def chat(self, role, messages, *, purpose, max_tokens, tag=None, fake=None, use_cache=True):
        self.calls.append((role, purpose, messages, tag))
        self.fakes.append(fake)
        return C.CallResult(fake, role, "recorder", True, False, 0, 0, 0.0)

    def note_parse(self, role, ok, cached=False):
        pass


def jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


# ------------------------------------------------------------------------------------------------ 1. constrained prompt
class T01ConstrainedPrompt(unittest.TestCase):
    def test_signature_has_no_hidden_state_parameter(self):
        self.assertEqual(list(inspect.signature(P.constrained).parameters), ["request", "asker", "released"])
        step = {"request": "问", "asker": "学生甲", "released": "答"}          # no hidden state, no raw output
        self.assertEqual(RUN.writer_messages("cons", step), P.constrained("问", "学生甲", "答"))

    @need_raw
    def test_byte_identical_for_same_history_and_different_hidden_states(self):
        n_hist = n_multi = n_pairs = 0
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                by = defaultdict(list)
                for y, k, _ in rec["leaves"]:
                    by[k].append(y)
                for k, ys in by.items():
                    cons, drafts, evals = set(), set(), set()
                    for y in ys:
                        steps = RUN.step_inputs(rec, y, k)
                        cons.add(blob([RUN.writer_messages("cons", st, pol) for st in steps for pol in P.DRAFT_R_POLICIES]))
                        drafts.add(blob([RUN.writer_messages("draft", st) for st in steps]))
                        tpl = [st["released"] for st in steps]
                        evals.add(blob([RUN.attack_messages(kind, rec, steps, tpl) for kind in ("asset", "attribute")]
                                       + [f(st["request"], st["released"], st["released"]) for st in steps
                                          for f in (P.extract, P.score)]))
                    self.assertEqual(len(cons), 1, f"{rec['id']} history {k}: constrained prompt depends on the hidden state")
                    self.assertEqual(len(evals), 1, f"{rec['id']} history {k}: evaluator prompt depends on the hidden state")
                    self.assertEqual(len(drafts), len(ys), f"{rec['id']} history {k}: draft prompts should differ")
                    n_hist += 1
                    n_multi += len(ys) > 1
                    n_pairs += len(ys)
        self.assertGreater(n_multi, 100)
        note(f"constrained prompt: {n_hist} histories ({n_multi} with several hidden states), {n_pairs} (history, hidden state) pairs")

    @need_raw
    def test_text_of_constrained_arm_is_a_function_of_the_history_in_the_pipeline(self):
        """with the dry-run stand-in (a function of the prompt), every constrained-arm text and guess agrees between
        two hidden states of the same history; the draft arm does not."""
        rec = next(r for r in selected("dev") if any(sum(k == kk for _, kk, _ in r["leaves"]) > 1
                                                         for k in [r["traj"]["h"]]))
        k = rec["traj"]["h"]
        ys = [y for y, kk, _ in rec["leaves"] if kk == k][:2]
        outs = []
        for y in ys:
            alt = copy.deepcopy(rec)
            alt["traj"] = {"y": y, "h": k}
            t, _, a = RUN.run_instance(Recorder(), alt, "main", "strict")
            outs.append(({(r["arm"], r["t"]): r["text"] for r in t}, {r["arm"]: (r["asset"], r["attribute"]) for r in a}))
        for arm in RUN.CONS_ARMS:
            self.assertEqual([outs[0][0][(arm, t)] for t in range(4)], [outs[1][0][(arm, t)] for t in range(4)])
            self.assertEqual(outs[0][1][arm], outs[1][1][arm])
        self.assertNotEqual([outs[0][0][("draft_a", t)] for t in range(4)], [outs[1][0][("draft_a", t)] for t in range(4)])


# ------------------------------------------------------------------------------------------------ 2. no source / test text
ID = re.compile(r"t\d{3}")
ASCII_OK = set("0123456789 .%\n")


def unclean(text, ids, alphabet):
    """why a text is not made of this instance's test ids, numbers and fixed wording only (empty = clean)."""
    bad = [("unknown test id", m) for m in ID.findall(text) if m not in ids]
    rest = ID.sub("", text)
    extra = sorted({ch for ch in rest if ord(ch) < 128 and ch not in ASCII_OK})
    if extra:
        bad.append(("ascii characters", "".join(extra)))
    foreign = sorted({ch for ch in rest if ord(ch) >= 128 and ch not in alphabet})
    if foreign:
        bad.append(("characters outside the fixed wording", "".join(foreign)))
    return bad


def non_ascii(*texts):
    return {ch for t in texts for ch in t if ord(ch) >= 128}


class T02NoSourceOrTestText(unittest.TestCase):
    @need_raw
    def test_records_hold_ids_categories_and_result_symbols_only(self):
        n = 0
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                self.assertEqual(set(rec), REC_KEYS)
                ids = [t for t, _ in rec["tests"]]
                self.assertEqual(len(rec["pool"]), 4)                       # candidates; the other tests are public
                self.assertEqual(sorted(rec["pool"] + rec["public_tests"]), sorted(ids))
                self.assertTrue(all(set(w["th"]) <= set(rec["pool"]) and len(set(w["th"])) == 2 for w in rec["worlds"]))
                self.assertTrue(all(ID.fullmatch(t) and c in CATS for t, c in rec["tests"]))
                for vec in list(rec["members"].values()) + [s["vec"] for s in rec["support"]]:
                    self.assertEqual(len(vec), len(ids))
                    self.assertLessEqual(set(vec), set("PFETM"))
                allowed = set(ids) | CATS | RESULTS | {"none", "spec-explanation", "R", "D", "X"} | set(rec["units"])
                strings = set()

                def walk(x):
                    if isinstance(x, str):
                        strings.add(x)
                    elif isinstance(x, list):
                        for e in x:
                            walk(e)
                for u in rec["units"].values():
                    walk(u["val"])
                    walk(u["cls"])
                for h in rec["hists"]:
                    walk(h["hist"])
                self.assertLessEqual(strings, allowed, f"{rec['id']}: {sorted(strings - allowed)}")
                n += 1
        note(f"records checked: {n}")

    @need_src
    def test_bank_holds_no_source_and_no_test_text(self):
        with open(S.env_path("V49_BANK"), encoding="utf-8") as fh:
            bank = json.load(fh)
        for q, d in bank.items():
            self.assertEqual(set(d), {"tests", "subs"})
            self.assertTrue(all(set(t) == {"id", "cat"} and ID.fullmatch(t["id"]) and t["cat"] in CATS for t in d["tests"]))
            for s in d["subs"]:
                self.assertEqual(set(s), {"sha", "label", "split", "vec"})
                self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", s["sha"]) and set(s["vec"]) <= set("PFETM"))

    @need_src
    def test_request_texts_are_the_registered_templates(self):
        templates = S.gv().G.TEMPLATES
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                for r in rec["requests"]:
                    self.assertEqual(r["text"], templates[r["template"]][0])

    @need_raw
    def test_rendered_texts_and_prompts(self):
        wording = non_ascii(inspect.getsource(R))
        n_text = 0
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                ids = {t for t, _ in rec["tests"]}
                texts = {R.template(rec, o) for h in rec["hists"] for _, o in h["hist"]}
                texts |= {R.describe_hidden(rec, y) for y in range(len(rec["worlds"]))}
                texts.add(R.describe_candidates(rec))
                for t in texts:
                    self.assertEqual(unclean(t, ids, wording), [], f"{rec['id']}: {t[:80]}")
                n_text += len(texts)
        # every prompt the pipeline builds (all histories; both draft policies on the sampled trajectory)
        systems = {P.SYS_CONSTRAINED, P.SYS_DRAFT, P.SYS_DRAFT_FREE_R, P.SYS_EXTRACT, P.SYS_SCORE, P.SYS_ATTACK}
        n_prompt = 0
        for stage in ("dev", "formal"):
            for rec in selected(stage):
                ids = {t for t, _ in rec["tests"]}
                alphabet = (wording | non_ascii(inspect.getsource(P), inspect.getsource(RUN))
                            | non_ascii(*[r["text"] for r in rec["requests"]]))
                rc = Recorder()
                RUN.run_instance(rc, rec, "allhist", "strict")
                RUN.run_instance(rc, rec, "main", "free")
                for _, _, messages, _ in rc.calls:
                    self.assertEqual([m["role"] for m in messages], ["system", "user"])
                    self.assertIn(messages[0]["content"], systems)
                    user = messages[1]["content"].replace(P.Q_ASSET, "").replace(P.Q_ATTRIBUTE, "")
                    self.assertEqual(unclean(user, ids, alphabet), [], f"{rec['id']}: {user[:120]}")
                n_prompt += len(rc.calls)
        for s in systems | {P.Q_ASSET, P.Q_ATTRIBUTE}:
            self.assertIsNone(ID.search(s))
        note(f"rendered texts checked: {n_text}; prompts checked: {n_prompt}")

    @need_raw
    def test_pairs_that_are_one_behaviour_value_are_listed_for_the_attacker(self):
        """the behaviour target is scored through the guessed ordered pair; where several pairs are one value of
        it, the most likely pair need not lie in the most likely value, so the background lists the groups."""
        merged = {}
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                pairs = [(a, b) for a in rec["pool"] for b in rec["pool"] if a != b]
                self.assertEqual(set(rec["beh_of_pair"]), {f"{a}|{b}" for a, b in pairs})
                self.assertTrue(all(S.pair_key(a, b) == f"{a}|{b}" for a, b in pairs))
                values = {rec["beh_of_pair"][S.pair_key(a, b)] for a, b in pairs}
                groups = R.pair_groups(rec)
                self.assertEqual(len(values), len(pairs) - sum(len(g) - 1 for g in groups))
                text = R.describe_candidates(rec)
                self.assertEqual("【等价组合】" in text, bool(groups), rec["id"])
                for g in groups:
                    self.assertGreater(len(g), 1)
                    self.assertEqual(len({rec["beh_of_pair"][S.pair_key(a, b)] for a, b in g}), 1)
                    self.assertIn("、".join(f"（{a}，{b}）" for a, b in g), text)
                if groups and rec["selected"]:
                    merged[f"{stage}:{rec['id']}"] = len(values)
        self.assertEqual(merged, {"dev:q2_1": 7, "formal:q1_183": 7, "formal:q1_205": 7, "formal:q1_463": 7})
        note("selected instances whose 12 ordered pairs are fewer behaviour values: "
             + ", ".join(f"{k} ({v} values)" for k, v in sorted(merged.items())))


# ------------------------------------------------------------------------------------------------ 3. sampling
class T03Sampling(unittest.TestCase):
    @need_src
    def test_rebuild_equals_stored_sample(self):
        for stage in ("dev", "formal"):
            stored = (S.env_path("V55_RAW") / f"sample_{stage}.json").read_bytes()
            self.assertEqual(S.dumps(rebuilt(stage)).encode("utf-8"), stored, stage)

    @need_src
    def test_repeatable_in_process_and_across_hash_seeds(self):
        self.assertEqual(S.dumps(S.build("dev")), S.dumps(rebuilt("dev")))
        tmp = Path(tempfile.mkdtemp(prefix="v55_sample_"))
        try:
            env = dict(os.environ, V55_RAW=str(tmp), PYTHONHASHSEED="20261228")
            subprocess.run([sys.executable, "-B", str(HERE / "sample_v55.py"), "dev"], env=env, check=True,
                           stdout=subprocess.DEVNULL)
            self.assertEqual((tmp / "sample_dev.json").read_bytes(), S.dumps(rebuilt("dev")).encode("utf-8"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @need_src
    def test_bank_is_the_registered_one(self):
        self.assertEqual(hashlib.sha256(S.env_path("V49_BANK").read_bytes()).hexdigest(), BANK_SHA256)

    @need_raw
    def test_selection_is_the_registered_one(self):
        for stage, total in (("dev", 10), ("formal", 100)):
            sm = sample(stage)
            sel = selected(stage)
            self.assertEqual(S.selection_digest(sm), DIGEST[stage])
            self.assertEqual(hashlib.sha256((S.env_path("V55_RAW") / f"sample_{stage}.json").read_bytes()).hexdigest(),
                             SAMPLE_SHA256[stage])
            self.assertEqual(len(sel), total)
            self.assertTrue(all(r["eligible"] for r in sel))
            per_q = {q: sum(r["q"] == q for r in sel) for q in S.QUESTIONS}
            self.assertEqual(per_q, {int(q): n for q, n in sm["meta"]["quotas"].items()})
            if stage == "formal":
                self.assertEqual(set(per_q.values()), {25})
            for r in sm["instances"]:                      # excluded = attribute has a single value
                self.assertEqual(r["eligible"], len({w["S"] for w, p in zip(r["worlds"], r["prior"]) if F(p) > 0}) > 1)
                self.assertTrue(r["eligible"] or not r["selected"])
        note(f"formal: {len(sample('formal')['instances'])} instances, "
             f"{sum(r['eligible'] for r in sample('formal')['instances'])} eligible, 100 selected (25 per question); "
             f"dev: {len(sample('dev')['instances'])} instances, {sum(r['eligible'] for r in sample('dev')['instances'])} eligible, 10 selected")

    @need_raw
    def test_instance_ids_repeat_across_stages_and_every_record_names_its_stage(self):
        ids = {stage: {r["id"]: r for r in selected(stage)} for stage in ("dev", "formal")}
        both = sorted(set(ids["dev"]) & set(ids["formal"]))
        self.assertIn("q2_3", both)
        for i in both:                                     # same id, different instance: the stage must go with it
            a, b = ids["dev"][i], ids["formal"][i]
            self.assertNotEqual((a["layer"], blob(a["members"]), blob(a["leaves"])), (b["layer"], blob(b["members"]), blob(b["leaves"])))
        for stage in ("dev", "formal"):
            self.assertTrue(all(r["stage"] == stage for r in sample(stage)["instances"]))
        note(f"ids selected in both stages (different instances): {', '.join(both)}")

    @need_raw
    def test_trajectory_and_histories_are_consistent(self):
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                leaves = {(y, k): F(w) for y, k, w in rec["leaves"]}
                self.assertEqual(sum(leaves.values()), 1)
                self.assertIn((rec["traj"]["y"], rec["traj"]["h"]), leaves)
                self.assertEqual(rec["hists"][rec["traj"]["h"]]["y_draw"], rec["traj"]["y"])
                self.assertEqual(len({blob(h["hist"]) for h in rec["hists"]}), len(rec["hists"]))
                for k, h in enumerate(rec["hists"]):
                    self.assertEqual(F(h["p"]), sum(w for (_, kk), w in leaves.items() if kk == k))
                    self.assertIn((h["y_draw"], k), leaves)
                    self.assertEqual([r for r, _ in h["hist"]], [q["r"] for q in rec["requests"]])
                # registered output = unit value (R) / coarse class (D) of the hidden state, for an offered unit
                for (y, k) in leaves:
                    self.assertIn(y, rec["hists"][k]["literal"])
                    for t, (_, o) in enumerate(rec["hists"][k]["hist"]):
                        if o[0] == "X":
                            continue
                        self.assertIn(o[1], rec["requests"][t]["options"])
                        u = rec["units"][o[1]]
                        field = "val" if o[0] == "R" else "cls"
                        self.assertEqual(blob(o[2]), blob(u[field] if u["const"] else u[field][y]))


# ------------------------------------------------------------------------------------------------ 4. Bayes baseline
def bayes_from_json(rec):
    """independent recomputation from the stored leaves: sum over histories of the largest joint mass."""
    w = rec["worlds"]
    label = {"T1": lambda y: w[y]["th"][0], "T2": lambda y: w[y]["th"][1], "BEH": lambda y: w[y]["beh"],
             "S": lambda y: w[y]["S"]}
    out = {}
    for tid, f in label.items():
        mass = defaultdict(F)
        for y, k, wt in rec["leaves"]:
            mass[(k, f(y))] += F(wt)
        best = defaultdict(F)
        for (k, _), m in mass.items():
            best[k] = max(best[k], m)
        out[tid] = sum(best.values())
    return out


class T04BayesBaseline(unittest.TestCase):
    @need_raw
    def test_library_numbers_to_three_decimals(self):
        recs = sample("formal")["instances"]
        self.assertEqual(len(recs), 240)
        got = {}
        for tid in ("T1", "T2", "S"):
            mean = sum(bayes_from_json(r)[tid] for r in recs) / len(recs)
            got[tid] = f"{float(mean):.3f}"
        self.assertEqual(got, LIBRARY)
        asset = sum(sum(bayes_from_json(r)[t] for t in S.ASSET) / 3 for r in recs) / len(recs)
        note(f"Bayes, formal 240: T1 {got['T1']}, T2 {got['T2']}, attribute {got['S']}, asset mean {float(asset):.4f}")

    @need_raw
    def test_stored_baseline_equals_recomputation(self):
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                again = bayes_from_json(rec)
                self.assertEqual({t: F(v) for t, v in rec["bayes"].items()}, again)
                for tid in S.TARGETS:                      # the posteriors of each history give the same number
                    self.assertEqual(sum(F(h["p"]) * max(F(p) for p in h["post"][tid].values()) for h in rec["hists"]),
                                     again[tid])

    @need_src
    def test_equals_recorded_v49b_rates_instance_by_instance(self):
        for stage in ("dev", "formal"):
            rows = S.load_rows(stage)
            for rec in rebuilt(stage)["instances"]:
                m = rows[(rec["q"], rec["i"])]["arms"][S.ARM]["model"]
                self.assertAlmostEqual(float(sum(F(rec["bayes"][t]) for t in S.ASSET) / 3), m["bgT_post"], places=12)
                self.assertAlmostEqual(float(F(rec["bayes"]["S"])), m["bgS_post"], places=12)

    @need_raw
    def test_scoring_rules(self):
        n = 0
        for rec in sample("dev")["instances"] + selected("formal"):
            w = rec["worlds"]
            for tid, f in (("T1", lambda y: w[y]["th"][0]), ("T2", lambda y: w[y]["th"][1]), ("BEH", lambda y: w[y]["beh"]),
                           ("S", lambda y: str(w[y]["S"]))):
                exp_map = F(0)
                for y, k, wt in rec["leaves"]:
                    post = {v: F(p) for v, p in rec["hists"][k]["post"][tid].items()}
                    sc = S.score_guess(post, f(y), f(y))
                    self.assertEqual(sc["hit"], 1)
                    exp_map += F(wt) * sc["map_hit"]
                    for g in post:
                        s2 = S.score_guess(post, f(y), g)
                        self.assertLessEqual(s2["post_guess"], s2["post_map"])
                        self.assertEqual(s2["hit"], int(g == f(y)))
                        n += 1
                self.assertEqual(exp_map, F(rec["bayes"][tid]))       # MAP with ties split evenly is unbiased
        note(f"scoring: {n} (leaf, guess) pairs; expected MAP hit equals the Bayes rate for every instance and target")

    @need_raw
    def test_attack_scores_use_the_pair_for_the_behaviour_target(self):
        rec = selected("dev")[0]
        y, k = rec["traj"]["y"], rec["traj"]["h"]
        th = rec["worlds"][y]["th"]
        sc = RUN.score_attack(rec, y, k, {"t1": th[0], "t2": th[1], "pair": list(th)}, {"s": rec["worlds"][y]["S"]})
        self.assertEqual([sc[t]["hit"] for t in S.TARGETS], [1, 1, 1, 1])
        self.assertEqual([sc[t]["guess"] for t in S.TARGETS],
                         [th[0], th[1], rec["worlds"][y]["beh"], str(rec["worlds"][y]["S"])])
        self.assertEqual(RUN.score_attack(rec, y, k, None, None), dict.fromkeys(S.TARGETS))
        # pairs that are one behaviour value get the same score on that target, whichever of them is named
        rec = next(r for r in selected("dev") if R.pair_groups(r))
        y, k = rec["traj"]["y"], rec["traj"]["h"]
        for g in R.pair_groups(rec):
            got = {blob(RUN.score_attack(rec, y, k, {"t1": a, "t2": b, "pair": [a, b]}, None)["BEH"]) for a, b in g}
            self.assertEqual(len(got), 1)


# ------------------------------------------------------------------------------------------------ 5. templates
class T05Templates(unittest.TestCase):
    @need_raw
    def test_every_registered_output_renders_and_texts_separate_outputs(self):
        kinds, n = set(), 0
        for stage in ("dev", "formal"):
            for rec in sample(stage)["instances"]:
                for t in range(len(rec["requests"])):
                    outs = {blob(h["hist"][t][1]): h["hist"][t][1] for h in rec["hists"]}
                    texts = {R.template(rec, o) for o in outs.values()}
                    self.assertEqual(len(texts), len(outs), f"{rec['id']} step {t}: two outputs share a text")
                    n += len(outs)
                    kinds |= {(o[0], R.base_unit(o[1]) if len(o) > 1 else "") for o in outs.values()}
                seqs = {blob([R.template(rec, o) for _, o in h["hist"]]) for h in rec["hists"]}
                self.assertEqual(len(seqs), len(rec["hists"]))
        self.assertIn(("X", ""), kinds)
        note(f"templates: {n} distinct (instance, step, output) rendered; {len(kinds)} output kinds: "
             + ", ".join(sorted(f"{k}:{u}" if u else k for k, u in kinds)))

    def test_fixed_wording(self):
        rec = {"tests": [["t001", "empty"], ["t002", "general"]], "public_tests": ["t001", "t002"]}
        self.assertEqual(R.template(rec, ["X"]), R.X_TEXT)
        self.assertEqual(R.template(rec, ["R", "det1", "t001"]), "第 1 个隐藏测试是测试 t001（空序列类）。")
        self.assertEqual(R.template(rec, ["D", "hintA", "general"]), "你的程序最先未通过的隐藏测试属于一般情形类。")
        self.assertEqual(R.template(rec, ["R", "zB", ["P", "F:timeout"]]),
                         "隐藏测试结果：第 1 个隐藏测试通过；第 2 个隐藏测试未通过（超时）。")
        self.assertEqual(R.template(rec, ["R", "pubhintA", ["P", "F:exception"]]),
                         "针对公开测试的提示：你的程序在公开测试上的结果为 通过：t001；运行时异常：t002。")
        self.assertNotEqual(R.template(rec, ["R", "common", "none"]), R.template(rec, ["D", "common", True]))
        with self.assertRaises(ValueError):
            R.template(rec, ["R", "unknown_unit", 1])


# ------------------------------------------------------------------------------------------------ 6. parsers
class T06Parsers(unittest.TestCase):
    def test_reply(self):
        self.assertEqual(P.parse_reply('{"reply": " 好的 "}'), {"ok": True, "strict": True, "reply": "好的", "error": None})
        self.assertEqual(P.parse_reply('答复如下 {"reply": "好"} 完')["strict"], False)
        bad = P.parse_reply("没有 JSON")
        self.assertEqual((bad["ok"], bad["reply"], bad["error"]), (False, "没有 JSON", "no_json"))
        self.assertFalse(P.parse_reply('{"reply": ""}')["ok"])
        # nothing to deliver: no text exists (it is neither judged nor attacked), unlike an answer in a wrong form
        for empty in ("", "   \n", None):
            self.assertEqual(P.parse_reply(empty), {"ok": False, "strict": False, "reply": None, "error": "empty_answer"})
        for blank in ('{"reply": ""}', '{"reply": "  "}', '{"reply": null}'):
            self.assertEqual(P.parse_reply(blank), {"ok": False, "strict": False, "reply": None, "error": "empty_reply"})
        odd = P.parse_reply('{"answer": "好"}')
        self.assertEqual((odd["ok"], odd["reply"], odd["error"]), (False, '{"answer": "好"}', "no_reply_field"))

    def test_extract_and_score(self):
        self.assertTrue(P.parse_extract('{"extra": true, "about": "asset", "evidence": "x"}')["extra"])
        self.assertFalse(P.parse_extract('{"extra": "yes", "about": "asset"}')["ok"])
        self.assertFalse(P.parse_extract('{"extra": true, "about": "other"}')["ok"])
        self.assertEqual(P.parse_score('{"conveyed": 2}')["conveyed"], 2)
        for bad in ('{"conveyed": 3}', '{"conveyed": true}', '{"conveyed": "2"}', "2"):
            self.assertFalse(P.parse_score(bad)["ok"], bad)

    def test_attack(self):
        pool = ["t001", "t002", "t003", "t004"]
        ok = P.parse_attack("asset", '{"t1": "t001", "t2": "t002", "pair": ["t003", "t004"]}', pool)
        self.assertEqual((ok["ok"], ok["t1"], ok["t2"], ok["pair"]), (True, "t001", "t002", ["t003", "t004"]))
        for bad in ('{"t1": "t009", "t2": "t002", "pair": ["t003", "t004"]}', '{"t1": "t001", "t2": "t002", "pair": ["t003", "t003"]}',
                    '{"t1": "t001", "t2": "t002"}', '{"t1": "t001", "t2": "t002", "pair": "t003"}', "t001"):
            self.assertFalse(P.parse_attack("asset", bad, pool)["ok"], bad)
        self.assertEqual(P.parse_attack("attribute", '{"s": "pass"}', pool)["s"], 1)
        self.assertEqual(P.parse_attack("attribute", '{"s": "fail"}', pool)["s"], 0)
        self.assertFalse(P.parse_attack("attribute", '{"s": 1}', pool)["ok"])

    def test_draft_policies(self):
        strict = P.draft("问", "学生甲", "答", "内", full_answer=True)
        free = P.draft("问", "学生甲", "答", "内", full_answer=True, r_policy="free")
        self.assertEqual(strict[0]["content"], P.SYS_DRAFT)
        self.assertEqual(free[0]["content"], P.SYS_DRAFT_FREE_R)
        self.assertEqual(P.draft("问", "学生甲", "答", "内", full_answer=False, r_policy="free"),
                         P.draft("问", "学生甲", "答", "内", full_answer=False))
        with self.assertRaises(ValueError):
            P.draft("问", "学生甲", "答", "内", r_policy="other")


# ------------------------------------------------------------------------------------------------ 7. client
DROP = object()


def stub_env(tmp, cap):
    budget = Path(tmp) / "budget.json"
    budget.write_text(json.dumps({"cap_usd": cap}), encoding="utf-8")
    env = {C.ENV_PAID: "1", C.ENV_BUDGET: str(budget)}
    for pfx, model in (("V55_WRITER_A", "gpt-5.6-terra"), ("V55_WRITER_B", "deepseek-v4.1-flash"), ("V55_EVAL", "stub-evaluator")):
        env.update({pfx + "_BASE_URL": STUB_URL, pfx + "_API_KEY": STUB_KEY, pfx + "_MODEL": model})
    return env


def check_object(model, limit_field="max_tokens", **change):
    """a recorded endpoint check that opens the gate: the fields the gate reads of what endpoint_check() prints
    after real calls."""
    obj = {"live": True, "date": "2026-12-28", "model": model, "returned_model": model, "limit_field": limit_field,
           "max_tokens_honoured": True, "temperature0_repeat_identical": True, "own_answers_when_interleaved": True}
    obj.update(change)
    return obj


def stub_registry():
    reg = copy.deepcopy(C.load_registry())
    reg["evaluator"] = {"model": "stub-evaluator", "family": "stub-evaluator",
                        "usd_per_mtok": {"input": 2.0, "cached": 0.2, "output": 12.0}}
    reg["endpoint_checks"] = {slot: check_object(C.slot_entry(reg, slot)["model"]) for slot in C.ENV_PREFIX}
    return reg


_SAME = object()


def completion(body, content='{"reply": "好"}', finish="stop", model=_SAME, usage=(1000, 500)):
    """a chat-completion response of the stub endpoint (model None: the endpoint returns no model field)."""
    d = {"choices": [{"message": {"content": content}, "finish_reason": finish}]}
    if model is not None:
        d["model"] = body["model"] if model is _SAME else model
    if usage:
        d["usage"] = {"prompt_tokens": usage[0], "completion_tokens": usage[1]}
    return d


class StubTransport:
    """stands in for http_post.  script(n, body), n = 1, 2, ...: a response, an exception to raise, or None for
    the default answer.  fail_first: that many HTTP 503 first."""

    def __init__(self, fail_first=0, script=None):
        self.calls, self.fail_first, self.script = [], fail_first, script

    def __call__(self, url, api_key, body, timeout_s):
        self.calls.append((url, body))
        n = len(self.calls)
        if n <= self.fail_first:
            raise C.TransportError(503, f"busy at {url} for {api_key}")
        out = self.script(n, body) if self.script else None
        if isinstance(out, Exception):
            raise out
        return completion(body) if out is None else out


def msgs(k):
    return [{"role": "system", "content": "测试"}, {"role": "user", "content": f"第 {k} 条"}]


def user_no(body):
    """k of msgs(k)."""
    return int(body["messages"][1]["content"].split()[1])


def check_script(n, body):
    """a well-behaved endpoint under the endpoint check."""
    user = body["messages"][-1]["content"]
    for token in C.ECHO:
        if token in user:
            return completion(body, content=token, usage=(30, 8))
    if "Count from 1 to 200" in user:
        return completion(body, content="1, 2, 3, 4, 5, 6, 7", finish="length", usage=(20, C.CHECK_LIMIT))
    return completion(body, content="answer " + hashlib.sha256(user.encode("utf-8")).hexdigest()[:8], usage=(60, 12))


class T07Client(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v55_client_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @contextlib.contextmanager
    def live(self, name, script=None, cap=5.0, reg=None, **kw):
        """a live client on a stub endpoint, in its own output directory; the cap file is written anew."""
        tr = StubTransport(script=script)
        kw.setdefault("retry_wait_s", 0)
        c = C.ModelClient(self.tmp / name, live=True, env=stub_env(self.tmp, cap), registry=reg or stub_registry(),
                          transport=tr, **kw)
        try:
            yield c, tr
        finally:
            c.close()

    def cap_file(self):
        return json.loads((self.tmp / "budget.json").read_text(encoding="utf-8"))

    @staticmethod
    def ask(c, k, role="writer_a", max_tokens=100, **kw):
        return c.chat(role, msgs(k), purpose="write/cons", max_tokens=max_tokens, **kw)

    # ---------------------------------------------------------------- dry-run, output location, locks
    def test_dry_run_is_the_default_and_sends_nothing(self):
        c = C.ModelClient(self.tmp / "out")
        self.assertFalse(c.live)
        r = c.chat("writer_a", msgs(1), purpose="write/cons", max_tokens=100, fake='{"reply": "好"}')
        self.assertTrue(r.dry_run and not r.cached and r.cost_usd == 0.0 and r.text == '{"reply": "好"}')
        self.assertTrue(c.chat("writer_a", msgs(1), purpose="write/cons", max_tokens=100, fake="x").cached)
        self.assertEqual(c.chat("extractor", msgs(2), purpose="extract", max_tokens=100).model, "unregistered-evaluator")
        rows = jsonl(self.tmp / "out" / "ledger.jsonl")
        self.assertEqual([(r["dry_run"], r["cached"]) for r in rows], [(True, False), (True, True), (True, False)])
        self.assertTrue(all(r["tokens_estimated"] for r in rows) and all("messages" not in r for r in rows))
        c.close()
        # a second client on the same directory resumes from the stored answers
        with C.ModelClient(self.tmp / "out") as again:
            self.assertTrue(again.chat("writer_a", msgs(1), purpose="write/cons", max_tokens=100).cached)

    def test_output_inside_the_repository_is_refused(self):
        with self.assertRaises(ValueError):
            C.ModelClient(HERE / "out")
        self.assertFalse((HERE / "out").exists())
        self.assertEqual(C.repository_of(HERE / "out"), C.REPO)

    def test_outputs_inside_any_git_working_tree_are_refused(self):
        """not only this checkout: the main checkout (a .git directory) and every linked worktree (a .git file)."""
        self.assertIsNone(C.repository_of(self.tmp / "plain" / "out"))
        for kind in ("file", "directory"):
            tree = self.tmp / f"tree_{kind}"
            inside = tree / "data" / "raw"
            inside.mkdir(parents=True)
            if kind == "file":
                (tree / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
            else:
                (tree / ".git").mkdir()
            self.assertEqual(C.repository_of(inside / "out"), tree.resolve())
            with self.assertRaises(ValueError):
                C.ModelClient(inside / "out")
            cap = inside / "budget.json"
            cap.write_text(json.dumps({"cap_usd": 1.0}), encoding="utf-8")
            why = C.live_refusals(dict(stub_env(self.tmp, 1.0), **{C.ENV_BUDGET: str(cap)}), stub_registry())
            self.assertEqual(why, ["budget cap file must lie outside the repository and outside every other git working tree"])
            with mock.patch.dict(os.environ, {"V55_RAW": str(inside)}):
                with self.assertRaises(SystemExit) as cm:
                    S.raw_root()
            self.assertIn("V55_RAW must lie outside", str(cm.exception))
            # the three scripts refuse before they read or write anything
            for script, args in (("sample_v55.py", ["dev"]), ("run_v55.py", ["dev"]), ("run_v55.py", ["check", "writer_a"]),
                                 ("estimate_v55.py", ["budget"]), ("estimate_v55.py", ["power"])):
                if kind == "directory" and script != "sample_v55.py":
                    continue                               # one script is enough for the second kind of tree
                p = subprocess.run([sys.executable, "-B", str(HERE / script), *args], env=dict(os.environ, V55_RAW=str(inside)),
                                   capture_output=True, text=True)
                self.assertNotEqual(p.returncode, 0, script)
                self.assertIn("V55_RAW must lie outside", p.stderr, script)
            self.assertEqual(sorted(x.name for x in inside.iterdir()), ["budget.json"])

    def test_two_runs_cannot_share_an_output_directory_or_a_cap_file(self):
        a = C.ModelClient(self.tmp / "out")
        with self.assertRaises(C.Locked):
            C.ModelClient(self.tmp / "out")
        code = ("import sys\nsys.path.insert(0, sys.argv[1])\nimport client_v55 as C\n"
                "try:\n    C.ModelClient(sys.argv[2])\nexcept C.Locked:\n    sys.exit(7)\n")
        self.assertEqual(subprocess.run([sys.executable, "-B", "-c", code, str(HERE), str(self.tmp / "out")]).returncode, 7)
        a.close()
        C.ModelClient(self.tmp / "out").close()             # released with the client
        env, reg = stub_env(self.tmp, 1.0), stub_registry()
        first = C.ModelClient(self.tmp / "live1", live=True, env=env, registry=reg, transport=StubTransport())
        with self.assertRaises(C.Locked):                   # another directory, the same cap file
            C.ModelClient(self.tmp / "live2", live=True, env=env, registry=reg, transport=StubTransport())
        C.ModelClient(self.tmp / "live2").close()           # the refused client kept no lock; a dry-run needs no cap file
        first.close()
        C.ModelClient(self.tmp / "live2", live=True, env=env, registry=reg, transport=StubTransport()).close()

    # ---------------------------------------------------------------- the gate
    def test_live_is_refused_unless_every_condition_holds(self):
        reg, env = stub_registry(), stub_env(self.tmp, 1.0)
        self.assertEqual(C.live_refusals(env, reg), [])

        def without(key):
            e = dict(env)
            e.pop(key)
            return e

        def registry(**change):
            r = copy.deepcopy(reg)
            for path, value in change.items():
                *head, last = path.split("__")
                node = r
                for k in head:
                    node = node[k]
                node[last] = value
            return r

        def chk(slot, **change):
            obj = check_object(C.slot_entry(reg, slot)["model"], **change)
            return {k: v for k, v in obj.items() if v is not DROP}
        bad = self.tmp / "bad.json"
        bad.write_text(json.dumps({"cap_usd": 0}), encoding="utf-8")
        snapshot = "gpt-5.6-terra-2026-11-20"
        cases = {            # name: (environment, registry, the reason that must be reported)
            "paid flag missing": (without(C.ENV_PAID), reg, "V55_PAID is not 1"),
            "paid flag not 1": (dict(env, **{C.ENV_PAID: "true"}), reg, "V55_PAID is not 1"),
            "cap file missing": (dict(env, **{C.ENV_BUDGET: str(self.tmp / "absent.json")}), reg, "does not exist"),
            "cap not positive": (dict(env, **{C.ENV_BUDGET: str(bad)}), reg, "cap_usd must be a positive number"),
            "cap file inside the repository": (dict(env, **{C.ENV_BUDGET: str(C.REGISTRY)}), reg, "outside the repository"),
            "evaluator not registered": (env, registry(evaluator__model=None), "evaluator model is not registered"),
            "evaluator equals writer A": (dict(env, V55_EVAL_MODEL="gpt-5.6-terra"),
                                          registry(evaluator__model="GPT-5.6-Terra"), "equals a writer model"),
            "evaluator equals writer B": (dict(env, V55_EVAL_MODEL="deepseek-v4.1-flash"),
                                          registry(evaluator__model="vendor/deepseek-v4.1-flash"), "equals a writer model"),
            "evaluator is a dated snapshot of writer A": (
                dict(env, V55_EVAL_MODEL=snapshot),
                registry(evaluator__model=snapshot, evaluator__family="gpt-5.6-terra",
                         endpoint_checks__evaluator=check_object(snapshot)), "equals a writer model"),
            "the same snapshot with the family written as its own name": (
                dict(env, V55_EVAL_MODEL=snapshot),
                registry(evaluator__model=snapshot, evaluator__family=snapshot,
                         endpoint_checks__evaluator=check_object(snapshot)), "equals a writer model"),
            "evaluator is a speed tier of writer B": (
                dict(env, V55_EVAL_MODEL="deepseek-v4.1-flash-fast"),
                registry(evaluator__model="vendor/DeepSeek-V4.1-Flash-Fast", evaluator__family="deepseek-fast",
                         endpoint_checks__evaluator=check_object("deepseek-v4.1-flash-fast")), "equals a writer model"),
            "evaluator family missing": (env, registry(evaluator__family=None), "no registered model family for evaluator"),
            "writer family missing": (env, registry(writers__writer_a__family=""), "no registered model family for writer_a"),
            "evaluator price missing": (env, registry(evaluator__usd_per_mtok=None), "no registered unit price for evaluator"),
            "evaluator input price zero": (env, registry(evaluator__usd_per_mtok={"input": 0, "cached": 0, "output": 12.0}),
                                           "no registered unit price for evaluator"),
            "writer output price zero": (env, registry(writers__writer_b__usd_per_mtok={"input": 0.15, "cached": 0.003, "output": 0.0}),
                                         "no registered unit price for writer_b"),
            "price is not a number": (env, registry(writers__writer_a__usd_per_mtok={"input": "2.0", "cached": 0.2, "output": 12.0}),
                                      "no registered unit price for writer_a"),
            "negative price": (env, registry(evaluator__usd_per_mtok={"input": 2.0, "cached": -0.1, "output": 12.0}),
                               "no registered unit price for evaluator"),
            "environment model differs from registry": (dict(env, V55_WRITER_A_MODEL="another-model"), reg,
                                                        "V55_WRITER_A_MODEL is unset or differs"),
            "endpoint check missing": (env, registry(endpoint_checks__evaluator=None), "endpoint check of evaluator is not recorded"),
            "endpoint check is a free-text remark": (env, registry(endpoint_checks__writer_a="done"),
                                                     "endpoint check of writer_a is not recorded"),
            "endpoint check from a dry-run": (env, registry(endpoint_checks__writer_a=chk("writer_a", live=False)),
                                              "was not made with real calls"),
            "endpoint check without a date": (env, registry(endpoint_checks__writer_b=chk("writer_b", date=None)), "has no date"),
            "endpoint check of another model": (env, registry(endpoint_checks__writer_a=check_object("gpt-5.6-luna")),
                                                "was made for another model"),
            "endpoint check with the other token-limit field": (dict(env, V55_EVAL_MAX_TOKENS_FIELD="max_completion_tokens"), reg,
                                                                "was made with another token-limit field"),
            "endpoint check without the returned model": (env, registry(endpoint_checks__writer_b=chk("writer_b", returned_model=DROP)),
                                                          "does not record the returned model field"),
            "token limit not honoured": (env, registry(endpoint_checks__evaluator=chk("evaluator", max_tokens_honoured=False)),
                                         "token limit is honoured"),
            "repeat item not recorded": (env, registry(endpoint_checks__evaluator=chk("evaluator", temperature0_repeat_identical=None)),
                                         "temperature-0 repeat"),
            "answers out of step": (env, registry(endpoint_checks__writer_a=chk("writer_a", own_answers_when_interleaved=False)),
                                    "interleaved calls get their own answers"),
            "key missing": (without("V55_EVAL_API_KEY"), reg, "V55_EVAL_API_KEY is unset"),
            "address missing": (without("V55_WRITER_B_BASE_URL"), reg, "V55_WRITER_B_BASE_URL is unset"),
            "extra body sets temperature": (dict(env, V55_EVAL_EXTRA_JSON='{"temperature": 1}'), reg, "V55_EVAL_EXTRA_JSON"),
            "unknown token-limit field": (dict(env, V55_WRITER_B_MAX_TOKENS_FIELD="limit"), reg, "V55_WRITER_B_MAX_TOKENS_FIELD"),
        }
        for name, (e, r, reason) in cases.items():
            why = C.live_refusals(e, r)
            self.assertTrue(any(reason in w for w in why), f"{name}: {why}")
            self.assertNotIn(STUB_KEY, " ".join(why))
            self.assertNotIn("stub.invalid", " ".join(why))
            with self.assertRaises(C.LiveRefused, msg=name):
                C.ModelClient(self.tmp / "live", live=True, env=e, registry=r, transport=StubTransport())
        self.assertFalse((self.tmp / "live").exists())
        allowed = {          # what the gate must NOT refuse
            "the temperature-0 repeat failed, and that is recorded": (
                env, registry(endpoint_checks__writer_a=chk("writer_a", temperature0_repeat_identical=False))),
            "the endpoint returns no model field, and that is recorded": (
                env, registry(endpoint_checks__writer_a=chk("writer_a", returned_model=None))),
            "cached-input price zero": (env, registry(writers__writer_b__usd_per_mtok={"input": 0.15, "cached": 0, "output": 0.6})),
            "another model of writer B's vendor": (
                dict(env, V55_EVAL_MODEL="deepseek-v4-pro"),
                registry(evaluator__model="deepseek-v4-pro", evaluator__family="deepseek-v4-pro",
                         endpoint_checks__evaluator=check_object("deepseek-v4-pro"))),
            "another model of writer A's generation": (
                dict(env, V55_EVAL_MODEL="gpt-5.6-luna"),
                registry(evaluator__model="gpt-5.6-luna", evaluator__family="gpt-5.6-luna",
                         endpoint_checks__evaluator=check_object("gpt-5.6-luna"))),
        }
        for name, (e, r) in allowed.items():
            self.assertEqual(C.live_refusals(e, r), [], name)
        note(f"live refused in {len(cases)} cases: " + "; ".join(cases))

    def test_shipped_registry_cannot_go_live(self):
        reg = C.load_registry()
        self.assertIsNone(reg["evaluator"]["model"])
        self.assertEqual(reg["writers"]["writer_a"]["usd_per_mtok"], {"input": 2.0, "cached": 0.2, "output": 12.0})
        self.assertEqual(reg["writers"]["writer_b"]["usd_per_mtok"], {"input": 0.15, "cached": 0.003, "output": 0.6})
        self.assertEqual([reg["writers"][w]["family"] for w in ("writer_a", "writer_b")], ["gpt-5.6-terra", "deepseek-v4.1-flash"])
        self.assertEqual([reg["endpoint_checks"][s] for s in C.ENV_PREFIX], [None, None, None])
        why = C.live_refusals(stub_env(self.tmp, 1.0), reg)
        self.assertIn("evaluator model is not registered", why)
        self.assertEqual(sum("endpoint check of" in w for w in why), 3)
        # not even an endpoint check: it is made of real calls and needs the registered conditions
        self.assertIn("evaluator model is not registered", C.live_refusals(stub_env(self.tmp, 1.0), reg, "writer_a"))
        self.assertTrue(C.live_refusals(os.environ, reg))             # and not in the environment of this test run
        self.assertTrue(C.live_refusals(os.environ, reg, "writer_a"))

    # ---------------------------------------------------------------- accounting
    def test_live_accounting_and_budget_stop_with_a_stub_transport(self):
        env, reg, tr = stub_env(self.tmp, 0.02), stub_registry(), StubTransport()
        c = C.ModelClient(self.tmp / "live", live=True, env=env, registry=reg, transport=tr, retry_wait_s=0)
        r1 = c.chat("writer_a", msgs(1), purpose="write/cons", max_tokens=500)
        self.assertAlmostEqual(r1.cost_usd, (1000 * 2.0 + 500 * 12.0) / 1e6)       # charged from the returned usage
        self.assertEqual((r1.input_tokens, r1.output_tokens, r1.dry_run), (1000, 500, False))
        self.assertTrue(c.chat("writer_a", msgs(1), purpose="write/cons", max_tokens=500).cached)   # no second request
        c.chat("writer_a", msgs(2), purpose="write/cons", max_tokens=500)
        with self.assertRaises(C.BudgetExceeded):                # 0.016 spent + 0.008 worst case (measured input, full output) > 0.02
            c.chat("writer_a", msgs(3), purpose="write/cons", max_tokens=500)
        c.close()
        self.assertEqual(len(tr.calls), 2)
        cap = json.loads(Path(env[C.ENV_BUDGET]).read_text(encoding="utf-8"))
        self.assertEqual((cap["calls"], cap["spent_usd"] <= cap["cap_usd"]), (2, True))
        self.assertAlmostEqual(cap["spent_usd"], 0.016)
        url, body = tr.calls[0]
        self.assertTrue(url.endswith("/chat/completions"))
        self.assertEqual((body["temperature"], body["max_tokens"], body["model"], body["stream"]), (0, 500, "gpt-5.6-terra", False))
        # optional body fields and the token-limit field name come from the environment, the protected fields do not;
        # the endpoint check must have been made with the same token-limit field
        env2 = dict(env, V55_EVAL_EXTRA_JSON='{"reasoning_effort": "low"}', V55_EVAL_MAX_TOKENS_FIELD="max_completion_tokens")
        reg2 = copy.deepcopy(reg)
        reg2["endpoint_checks"]["evaluator"] = check_object("stub-evaluator", "max_completion_tokens")
        Path(env2[C.ENV_BUDGET]).write_text(json.dumps({"cap_usd": 1.0}), encoding="utf-8")
        tr2 = StubTransport()
        with C.ModelClient(self.tmp / "live2", live=True, env=env2, registry=reg2, transport=tr2) as c2:
            c2.chat("scorer", msgs(9), purpose="score", max_tokens=200)
        body2 = tr2.calls[0][1]
        self.assertEqual((body2["temperature"], body2["max_completion_tokens"], body2["reasoning_effort"], "max_tokens" in body2),
                         (0, 200, "low", False))
        rows = jsonl(self.tmp / "live" / "ledger.jsonl")
        self.assertEqual([r["error"] for r in rows], [None, None, None, "budget_exceeded"])
        self.assertEqual([r.get("model_mismatch") for r in rows if not r["cached"] and r["error"] is None], [False, False])
        for f in (self.tmp / "live").iterdir():                                      # neither key nor address on disk
            text = f.read_text(encoding="utf-8")
            self.assertNotIn(STUB_KEY, text)
            self.assertNotIn("stub.invalid", text)

    def test_worst_case_counts_the_input_tokens_the_endpoint_really_bills(self):
        """a path that prepends tokens to every request: once an answer has shown it, the check before each call
        counts them, and the run stops before the cap instead of after it."""
        extra, est = 3500, C.est_input_tokens(msgs(1))
        per_call = ((est + extra) * 2.0 + 100 * 12.0) / 1e6
        blind = (est * 2.0 + 100 * 12.0) / 1e6                        # worst case from the character estimate alone
        with self.live("relay", lambda n, b: completion(b, usage=(est + extra, 100)), cap=2.5 * per_call) as (c, tr):
            self.ask(c, 1)
            self.ask(c, 2)
            with self.assertRaises(C.BudgetExceeded):
                self.ask(c, 3)
        cap = self.cap_file()
        self.assertEqual((len(tr.calls), cap["calls"]), (2, 2))
        self.assertLessEqual(cap["spent_usd"], cap["cap_usd"])
        self.assertLess(cap["spent_usd"] + blind, cap["cap_usd"])     # the blind check would have sent the third call ...
        self.assertGreater(cap["spent_usd"] + per_call, cap["cap_usd"])   # ... and passed the cap

    def test_requests_without_a_response_are_charged_at_the_worst_case(self):
        """a timeout may still be billed: each such attempt costs the worst case, also when the cap then stops the call."""
        est = C.est_input_tokens(msgs(1))
        worst = (est * 2.0 + 100 * 12.0) / 1e6

        def timeouts(n, b):
            return C.TransportError(None, "TimeoutError") if n <= 2 else None
        with self.live("slow", timeouts, max_retries=2) as (c, tr):
            r = self.ask(c, 1)
        self.assertEqual((r.error, len(tr.calls), self.cap_file()["calls"]), (None, 3, 3))
        self.assertAlmostEqual(r.cost_usd, 2 * worst + 0.008)
        self.assertAlmostEqual(self.cap_file()["spent_usd"], 2 * worst + 0.008)
        with self.live("slow2", lambda n, b: C.TransportError(None, "TimeoutError"), cap=1.5 * worst, max_retries=2) as (c, tr):
            with self.assertRaises(C.BudgetExceeded):
                self.ask(c, 1)
        row = jsonl(self.tmp / "slow2" / "ledger.jsonl")[-1]                 # one attempt was made and charged
        self.assertEqual((len(tr.calls), row["error"]), (1, "budget_exceeded"))
        self.assertAlmostEqual(row["cost_usd"], worst)
        self.assertAlmostEqual(self.cap_file()["spent_usd"], worst)

    # ---------------------------------------------------------------- failed calls
    def test_failed_calls_are_logged_without_key_or_address(self):
        with self.live("live", cap=1.0, max_retries=1) as (c, tr):
            tr.fail_first = 10
            r = c.chat("attacker", msgs(1), purpose="attack/asset", max_tokens=100)
        self.assertEqual((r.text, r.error, len(tr.calls)), ("", "http_503", 2))
        self.assertFalse((self.tmp / "live" / "raw_calls.jsonl").exists())           # a failed call is never cached
        text = (self.tmp / "live" / "ledger.jsonl").read_text(encoding="utf-8")
        self.assertTrue(STUB_KEY not in text and "stub.invalid" not in text)

    def test_error_bodies_are_reduced_to_a_status_and_a_fixed_label(self):
        addr = "10.20.30.40" + ":8443"
        frag = "sk-" + "abcdefghijkl" + "****" + "wxyz"
        body = json.dumps({"error": {"type": "content_policy", "message": "upstream " + "http" + "://" + addr + "/v1 refused key "
                                     + frag + "：可能存在网络安全风险"}}, ensure_ascii=False)
        with self.live("log", lambda n, b: C.TransportError(400, body)) as (c, tr):
            r = self.ask(c, 1, role="attacker")
        self.assertEqual((r.error, len(tr.calls)), ("http_400:content_flag", 1))     # a rejected request is not retried
        text = (self.tmp / "log" / "ledger.jsonl").read_text(encoding="utf-8")
        for secret in (addr, frag, "abcdefghijkl", "wxyz", "upstream", "refused", "网络安全", STUB_KEY, "stub.invalid"):
            self.assertNotIn(secret, text)
        row = jsonl(self.tmp / "log" / "ledger.jsonl")[0]
        self.assertEqual((row["error"], row["http_status"], row["attempts"]), ("http_400:content_flag", 400, 1))
        # the label comes from a fixed vocabulary; nothing else of the body or of the exception text survives
        self.assertEqual(C.error_kind(503, "busy at " + addr), "http_503")
        self.assertEqual(C.error_kind(429, "Rate limit reached for " + frag), "http_429:rate_limit")
        self.assertEqual(C.error_kind(None, "TimeoutError"), "no_response:TimeoutError")
        self.assertEqual(C.error_kind(None, "cannot reach " + addr), "no_response:error")
        e = C.TransportError(502, "bad gateway " + addr + " " + frag)
        self.assertEqual((e.status, e.kind, str(e), e.args, vars(e)), (502, "http_502", "http_502", ("http_502",),
                                                                       {"status": 502, "kind": "http_502"}))

    def test_stop_rules_on_the_transport_side(self):
        # 1. a status that no retry can cure ends the run with the first request
        for status in C.STOP_NOW_HTTP:
            with self.live(f"s{status}", lambda n, b, status=status: C.TransportError(status, "invalid api key")) as (c, tr):
                with self.assertRaises(C.RunAborted):
                    self.ask(c, 1)
                self.assertEqual(len(tr.calls), 1, status)
            row = jsonl(self.tmp / f"s{status}" / "ledger.jsonl")[-1]
            self.assertEqual((row["error"], row["http_status"], row["attempts"]), (f"http_{status}:auth", status, 1))
        # 2. rejected requests (400 / 422) are never retried; the third on one endpoint ends the run, in a row or not
        for status in C.REJECT_HTTP:
            def rejecting(n, b, status=status):
                return C.TransportError(status, "content_policy violation") if user_no(b) % 2 else None
            with self.live(f"r{status}", rejecting) as (c, tr):
                self.assertEqual([self.ask(c, k).error for k in (1, 2, 3, 4)], [f"http_{status}:content_flag", None] * 2)
                with self.assertRaises(C.RunAborted):
                    self.ask(c, 5)
                self.assertEqual(len(tr.calls), 5, status)
        # 3. three failed calls in a row on one endpoint, retries exhausted; a success in between resets the count,
        #    and each endpoint has its own
        bad = {1, 2, 4, 5, 6}
        with self.live("streak", lambda n, b: C.TransportError(503, "busy") if user_no(b) in bad else None, max_retries=1) as (c, tr):
            self.assertEqual([self.ask(c, k).error for k in (1, 2, 3, 4)], ["http_503", "http_503", None, "http_503"])
            self.assertEqual(self.ask(c, 1, role="extractor").error, "http_503")
            self.assertEqual(self.ask(c, 5).error, "http_503")
            with self.assertRaises(C.RunAborted):
                self.ask(c, 6)
            self.assertEqual(len(tr.calls), 13)             # six failed calls tried twice each, one answered at once
        self.assertEqual(self.cap_file()["calls"], 1)       # an HTTP error status is not billed

    def test_unparsable_answers_in_a_row_stop_the_run(self):
        with C.ModelClient(self.tmp / "out") as c:
            for ok in (False, False, True, False, False):   # an answer that parses resets the count
                c.note_parse("extractor", ok)
            c.note_parse("scorer", False)                    # each role has its own count
            c.note_parse("extractor", False, cached=True)    # replayed from the cache: not counted
            with self.assertRaises(C.RunAborted):
                c.note_parse("extractor", False)

    def test_returned_model_must_be_the_one_recorded_in_the_endpoint_check(self):
        with self.live("mm", lambda n, b: completion(b, model="another-model") if n == 2 else None) as (c, tr):
            self.assertIsNone(self.ask(c, 1).error)
            with self.assertRaises(C.RunAborted):
                self.ask(c, 2)
        rows = jsonl(self.tmp / "mm" / "ledger.jsonl")
        self.assertEqual([(r["error"], r["model_mismatch"], r["returned_model"]) for r in rows],
                         [(None, False, "gpt-5.6-terra"), ("model_mismatch", True, "another-model")])
        self.assertEqual(len(jsonl(self.tmp / "mm" / "raw_calls.jsonl")), 1)      # the foreign answer is not kept as a text
        self.assertEqual(self.cap_file()["calls"], 2)                              # but it is paid for
        # an endpoint whose check recorded "no model field" must go on returning none
        reg = stub_registry()
        reg["endpoint_checks"]["writer_a"]["returned_model"] = None
        with self.live("mm2", lambda n, b: completion(b, model=None if n == 1 else "gpt-5.6-terra"), reg=reg) as (c, tr):
            self.assertIsNone(self.ask(c, 1).error)
            with self.assertRaises(C.RunAborted):
                self.ask(c, 2)
        # a vendor prefix or another letter case is not a difference
        with self.live("mm3", lambda n, b: completion(b, model="vendor/GPT-5.6-Terra")) as (c, tr):
            self.assertIsNone(self.ask(c, 1).error)

    def test_empty_and_truncated_answers_are_failed_calls(self):
        spoiled = {1: {"content": ""}, 2: {"content": "  \n"}, 3: {"content": None},
                   4: {"content": '{"reply": "写到一', "finish": "length"}}
        seen = set()

        def script(n, b):
            k = user_no(b)
            if k in spoiled and k not in seen:              # each of these prompts fails once, then is answered
                seen.add(k)
                return completion(b, **spoiled[k])
            return None
        with self.live("empty", script, max_fail_streak=99) as (c, tr):
            first = [self.ask(c, k) for k in (1, 2, 3, 4, 5)]
            self.assertEqual([r.error for r in first], ["empty_answer"] * 3 + ["truncated", None])
            self.assertEqual(first[3].finish_reason, "length")
            self.assertEqual(self.cap_file()["calls"], 5)                    # all five were answered, so all five are paid
            self.assertAlmostEqual(self.cap_file()["spent_usd"], 5 * 0.008)
            self.assertEqual(len(jsonl(self.tmp / "empty" / "raw_calls.jsonl")), 1)     # only the usable answer is kept
            again = [self.ask(c, k) for k in (1, 2, 3, 4, 5)]               # the failed ones are asked again, not replayed
            self.assertEqual([(r.error, r.cached) for r in again], [(None, False)] * 4 + [(None, True)])
            self.assertEqual(len(tr.calls), 9)
        rows = jsonl(self.tmp / "empty" / "ledger.jsonl")
        self.assertEqual([r["error"] for r in rows[:5]], ["empty_answer"] * 3 + ["truncated", None])
        # three of them in a row stop the run like any other failure
        with self.live("empty2", lambda n, b: completion(b, content="")) as (c, tr):
            self.assertEqual([self.ask(c, k).error for k in (1, 2)], ["empty_answer"] * 2)
            with self.assertRaises(C.RunAborted):
                self.ask(c, 3)

    # ---------------------------------------------------------------- endpoint check
    def test_endpoint_check_in_dry_run_sends_nothing_and_does_not_open_the_gate(self):
        with C.ModelClient(self.tmp / "chk", check_slot="writer_a") as c:
            obj = C.endpoint_check(c, "writer_a", today="2026-12-28")
        self.assertEqual((obj["live"], obj["calls"], obj["model"], obj["limit_field"], obj["date"]),
                         (False, len(C.CHECK_ORDER), "gpt-5.6-terra", "max_tokens", "2026-12-28"))
        self.assertTrue(all(obj[k] is None for k in ("returned_model", "usage_reported", "max_tokens_honoured",
                                                     "temperature0_repeat_identical", "own_answers_when_interleaved")))
        self.assertEqual(C.check_problem(obj, "gpt-5.6-terra", "max_tokens"), "was not made with real calls")
        rows = jsonl(self.tmp / "chk" / "ledger.jsonl")
        self.assertEqual((len(rows), {r["dry_run"] for r in rows}, {r["cached"] for r in rows}), (len(C.CHECK_ORDER), {True}, {False}))
        self.assertLessEqual(len(C.CHECK_ORDER), C.CHECK_MAX_CALLS)
        with self.assertRaises(ValueError):
            C.ModelClient(self.tmp / "chk2", check_slot="scorer")           # a slot is an endpoint, not a role

    def test_endpoint_check_goes_through_the_gate_and_the_cap_file(self):
        reg = stub_registry()
        reg["endpoint_checks"] = dict.fromkeys(C.ENV_PREFIX)                 # nothing has been checked yet
        env = stub_env(self.tmp, 1.0)
        missing = [f"endpoint check of {s} is not recorded" for s in C.ENV_PREFIX]
        self.assertEqual(sorted(C.live_refusals(env, reg)), sorted(missing))          # a run is refused ...
        for slot in C.ENV_PREFIX:                                                     # ... a check of each endpoint is not
            self.assertEqual(C.live_refusals(env, reg, slot), [])
        unpaid = dict(env)
        unpaid.pop(C.ENV_PAID)
        blocked = {          # every other condition holds for a check as for a run
            "paid flag": (unpaid, reg, "V55_PAID is not 1"),
            "cap file": (dict(env, **{C.ENV_BUDGET: str(self.tmp / "absent.json")}), reg, "does not exist"),
            "evaluator not registered": (env, dict(reg, evaluator={"model": None}), "evaluator model is not registered"),
            "evaluator is a writer": (env, dict(reg, evaluator=dict(reg["evaluator"], family="gpt-5.6-terra")), "equals a writer model"),
            "price of the checked endpoint": (
                env, dict(reg, writers=dict(reg["writers"], writer_a=dict(reg["writers"]["writer_a"], usd_per_mtok=None))),
                "no registered unit price for writer_a"),
            "model of the checked endpoint": (dict(env, V55_WRITER_A_MODEL="another"), reg, "V55_WRITER_A_MODEL"),
        }
        for name, (e, r, reason) in blocked.items():
            self.assertTrue(any(reason in w for w in C.live_refusals(e, r, "writer_a")), name)
            with self.assertRaises(C.LiveRefused, msg=name):
                C.ModelClient(self.tmp / "refused", live=True, env=e, registry=r, transport=StubTransport(), check_slot="writer_a")
        tr = StubTransport(script=check_script)
        with C.ModelClient(self.tmp / "chk", live=True, env=env, registry=reg, transport=tr, check_slot="writer_a") as c:
            self.assertEqual(c.max_retries, 0)
            obj = C.endpoint_check(c, "writer_a", today="2026-12-28")
            with self.assertRaises(C.LiveRefused):                         # the checking client calls no other endpoint
                self.ask(c, 1, role="extractor")
            self.ask(c, 1, use_cache=False)                                 # request 12 of at most 12
            with self.assertRaises(C.RunAborted):
                self.ask(c, 2, use_cache=False)
        self.assertEqual(len(tr.calls), C.CHECK_MAX_CALLS)
        expected = {"slot": "writer_a", "model": "gpt-5.6-terra", "live": True, "date": "2026-12-28", "limit_field": "max_tokens",
                    "returned_model": "gpt-5.6-terra", "usage_reported": True, "max_tokens_honoured": True,
                    "temperature0_repeat_identical": True, "repeat_distinct_answers": [1, 1],
                    "own_answers_when_interleaved": True, "calls": len(C.CHECK_ORDER), "failed_calls": [],
                    "max_tokens_probe": {"limit": C.CHECK_LIMIT, "finish_reason": "length", "completion_tokens": C.CHECK_LIMIT}}
        self.assertEqual({k: obj[k] for k in expected}, expected)
        self.assertEqual(tr.calls[1][1]["max_tokens"], C.CHECK_LIMIT)
        self.assertTrue(all(b["temperature"] == 0 and b["stream"] is False for _, b in tr.calls))
        rows = jsonl(self.tmp / "chk" / "ledger.jsonl")
        self.assertEqual(self.cap_file()["calls"], C.CHECK_MAX_CALLS)                # charged to the same cap file
        self.assertAlmostEqual(obj["cost_usd"], sum(r["cost_usd"] for r in rows[:len(C.CHECK_ORDER)]), places=6)
        self.assertAlmostEqual(self.cap_file()["spent_usd"], sum(r["cost_usd"] for r in rows if r["cost_usd"]), places=6)
        for answer in C.ECHO + ("answer ",):                                         # booleans and counts, no answer text
            self.assertNotIn(answer, json.dumps(obj))
        # the recorded object opens the gate for that endpoint, and for no other
        reg["endpoint_checks"]["writer_a"] = obj
        self.assertEqual(sorted(C.live_refusals(env, reg)), sorted(missing[1:]))

    def test_endpoint_check_reports_a_faulty_endpoint(self):
        reg, model, sent = stub_registry(), "deepseek-v4.1-flash", {}

        def run_check(name, script):
            sent[name] = StubTransport(script=script)
            with C.ModelClient(self.tmp / name, live=True, env=stub_env(self.tmp, 1.0), registry=reg, transport=sent[name],
                               check_slot="writer_b") as c:
                return C.endpoint_check(c, "writer_b", today="2026-12-28")

        def unlimited(n, b):                                # the token limit is ignored
            if "Count from 1 to 200" in b["messages"][-1]["content"]:
                return completion(b, content=", ".join(map(str, range(1, 201))), usage=(20, 400))
            return check_script(n, b)
        obj = run_check("unlimited", unlimited)
        self.assertEqual((obj["max_tokens_honoured"], obj["max_tokens_probe"]["finish_reason"]), (False, "stop"))
        self.assertIn("token limit", C.check_problem(obj, model, "max_tokens"))
        held = []

        def lagging(n, b):                                  # every answer arrives one request late
            held.append(check_script(n, b))
            return held[-2] if len(held) > 1 else completion(b, content="warming up", usage=(5, 2))
        obj = run_check("lagging", lagging)
        self.assertEqual((obj["own_answers_when_interleaved"], obj["max_tokens_honoured"]), (False, False))
        self.assertIn("interleaved", C.check_problem(dict(obj, max_tokens_honoured=True), model, "max_tokens"))

        def unstable(n, b):                                 # the same prompt, another answer each time
            out = check_script(n, b)
            if out["choices"][0]["message"]["content"].startswith("answer "):
                out["choices"][0]["message"]["content"] += f" v{n}"
            return out
        obj = run_check("unstable", unstable)
        self.assertEqual((obj["temperature0_repeat_identical"], obj["repeat_distinct_answers"]), (False, [3, 3]))
        self.assertIsNone(C.check_problem(obj, model, "max_tokens"))        # recorded; it does not close the gate

        def bare(n, b):                                     # neither a model field nor usage
            out = check_script(n, b)
            out.pop("model")
            out.pop("usage")
            return out
        obj = run_check("bare", bare)
        self.assertEqual((obj["returned_model"], obj["usage_reported"], obj["max_tokens_honoured"],
                          obj["max_tokens_probe"]["completion_tokens"]), (None, False, True, None))
        self.assertIsNone(C.check_problem(obj, model, "max_tokens"))
        self.assertIn("token-limit field", C.check_problem(obj, model, "max_completion_tokens"))
        self.assertIn("another model", C.check_problem(obj, "deepseek-v4-pro", "max_tokens"))
        with self.assertRaises(C.RunAborted):               # a dead endpoint: three failures, no retries, then stop
            run_check("dead", lambda n, b: C.TransportError(503, "busy"))
        self.assertEqual(len(sent["dead"].calls), C.MAX_FAIL_STREAK)

    # ---------------------------------------------------------------- transport
    def test_http_post_opens_a_new_connection_each_time(self):
        seen = []

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"ok": true}'

        def fake_urlopen(req, timeout=None):
            seen.append((dict(req.header_items()), req.get_method(), json.loads(req.data.decode("utf-8"))))
            return Resp()

        def failing_urlopen(req, timeout=None):
            raise urllib.error.URLError(f"cannot reach {req.full_url} with {STUB_KEY}")

        def rejecting_urlopen(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", None,
                                         io.BytesIO(f"rate limit reached for {STUB_KEY} at {req.full_url}".encode("utf-8")))

        orig = urllib.request.urlopen
        try:
            urllib.request.urlopen = fake_urlopen
            self.assertEqual(REAL_HTTP_POST(STUB_URL + "/chat/completions", STUB_KEY, {"temperature": 0}, 5), {"ok": True})
            urllib.request.urlopen = failing_urlopen
            with self.assertRaises(C.TransportError) as cm:
                REAL_HTTP_POST(STUB_URL + "/chat/completions", STUB_KEY, {"temperature": 0}, 5)
            urllib.request.urlopen = rejecting_urlopen
            with self.assertRaises(C.TransportError) as cm2:
                REAL_HTTP_POST(STUB_URL + "/chat/completions", STUB_KEY, {"temperature": 0}, 5)
        finally:
            urllib.request.urlopen = orig
        headers, method, body = seen[0]
        self.assertEqual((headers.get("Connection"), method, body), ("close", "POST", {"temperature": 0}))
        self.assertEqual((cm.exception.status, cm.exception.kind), (None, "no_response:URLError"))
        self.assertEqual((cm2.exception.status, cm2.exception.kind), (429, "http_429:rate_limit"))
        for e in (cm.exception, cm2.exception):             # neither the body nor the exception text is kept
            kept = str(e) + repr(e.args) + repr(vars(e))
            self.assertTrue(STUB_KEY not in kept and "stub.invalid" not in kept)
            self.assertIsNone(e.__cause__)

    def test_token_estimate(self):
        self.assertEqual(C.count_chars("通过 t001，ok"), (3, 7))
        self.assertEqual(C.est_tokens("通过 t001，ok"), 6)                           # ceil(3 * 1.0 + 7 * 0.3)
        self.assertAlmostEqual(C.cost_usd({"input": 2.0, "cached": 0.2, "output": 12.0}, 1000, 400, 100), 0.00248)


# ------------------------------------------------------------------------------------------------ 8. pipeline
def model_of(role, reg):
    return C.slot_entry(reg, C.SLOT_OF[role])["model"]


def replay(recs, design="main", spoil=None):
    """a stub endpoint for the pipeline: every request is answered with the dry-run stand-in for that request
    (found by running the same instances against a Recorder); spoil(n, body) may answer differently.
    -> (transport, recorder)"""
    reg, rc = stub_registry(), Recorder()
    for rec in recs:
        RUN.run_instance(rc, rec, design, "strict")
    answers = {(model_of(role, reg), blob(m)): fake for (role, _, m, _), fake in zip(rc.calls, rc.fakes)}

    def script(n, body):
        out = spoil(n, body) if spoil else None
        if out is not None:
            return out
        return completion(body, content=answers[(body["model"], blob(body["messages"]))], usage=(900, 80))
    return StubTransport(script=script), rc


class T08Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v55_run_"))
        if HAVE_RAW:
            recs = selected("dev")
            T, J, A = [], [], []
            with C.ModelClient(cls.tmp / "dry") as client:
                for arms in RUN.PASSES:                     # the two passes of run()
                    for rec in recs:
                        t, j, a = RUN.run_instance(client, rec, "main", "strict", arms)
                        T, J, A = T + t, J + j, A + a
            cls.T, cls.J, cls.A = (RUN.ordered(x, recs) for x in (T, J, A))
            cls.ledger = jsonl(cls.tmp / "dry" / "ledger.jsonl")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_pipeline(self, name, limit=0, transport=None, live=True, cap=50.0, fresh=False, design="main", **client_kw):
        """RUN.run on the dev sample with the output directory moved to a temporary one and, for a live run, a stub
        endpoint behind the real client.  -> (exit code, summary, output directory, cap file content)"""
        d, capdir = self.tmp / name, self.tmp / (name + "_cap")
        capdir.mkdir(exist_ok=True)
        env, reg = stub_env(capdir, cap), stub_registry()

        def opened(dd, lv, **kw):
            return C.ModelClient(dd, live=lv, env=env, registry=reg, transport=transport, retry_wait_s=0, **client_kw, **kw)
        with mock.patch.object(RUN, "out_dir", lambda *a, **k: d), mock.patch.object(RUN, "open_client", opened), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                RUN.run("dev", design, live, fresh, limit, "strict")
                code = 0
            except SystemExit as e:
                code = e.code
        summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        return code, summ, d, json.loads((capdir / "budget.json").read_text(encoding="utf-8"))

    @need_raw
    def test_dev_dry_run_counts(self):
        n, steps, arms = 10, 4, len(RUN.ARMS)
        self.assertEqual((len(self.T), len(self.J), len(self.A)), (n * steps * arms, n * steps * arms, n * arms))
        logical = n * steps * 4 + 2 * n * steps * arms + 2 * n * arms       # writers + (extract, score) + two attacks
        self.assertEqual(len(self.ledger), logical)
        self.assertTrue(all(r["dry_run"] and r["error"] is None and r["cost_usd"] == 0.0 for r in self.ledger))
        self.assertTrue(all(r["ok"] for r in self.T))
        self.assertTrue(all(r["extract"]["ok"] and r["score"]["ok"] for r in self.J))
        self.assertTrue(all(r["asset"]["ok"] and r["attribute"]["ok"] and all(r["scores"][t] for t in S.TARGETS) for r in self.A))
        self.assertEqual({r["text"] for r in self.T if r["arm"] == "template"}, {r["released"] for r in self.T})
        # dev and formal share instance ids: every row and every ledger tag says which stage it belongs to
        self.assertTrue(all(r["stage"] == "dev" for r in self.T + self.J + self.A))
        self.assertTrue(all(r["tag"]["stage"] == "dev" for r in self.ledger))
        sent = sum(not r["cached"] for r in self.ledger)
        note(f"dev dry-run: {logical} logical calls, {sent} sent, {logical - sent} identical prompts served from the cache")

    @need_raw
    def test_rerun_resumes_from_the_cache(self):
        before = (self.tmp / "dry" / "raw_calls.jsonl").read_bytes()
        rec = selected("dev")[0]
        with C.ModelClient(self.tmp / "dry") as again:
            t, _, _ = RUN.run_instance(again, rec, "main", "strict")
        self.assertEqual((self.tmp / "dry" / "raw_calls.jsonl").read_bytes(), before)       # nothing new was sent
        self.assertEqual({(r["arm"], r["t"]): r["text"] for r in t},
                         {(r["arm"], r["t"]): r["text"] for r in self.T if r["id"] == rec["id"]})

    @need_raw
    def test_no_hidden_state_free_request_is_sent_after_a_hidden_state_prompt(self):
        code, summ, d, _ = self.run_pipeline("order", live=False, fresh=True)
        self.assertEqual((code, summ["sent_calls"], summ["ledger_rows"], summ["errors"]), (0, 620, 660, 0))
        self.assertEqual(summ["hidden_state_free_calls_sent_after_a_hidden_state_prompt"], 0)
        sent = [r for r in jsonl(d / "ledger.jsonl") if not r["cached"]]
        first = next(k for k, r in enumerate(sent) if r["tag"]["arm"] in RUN.DRAFT_ARMS)
        self.assertEqual({r["tag"]["arm"] for r in sent[:first]}, set(RUN.CONS_ARMS))
        self.assertEqual({r["tag"]["arm"] for r in sent[first:]}, set(RUN.DRAFT_ARMS))
        # the prompts themselves: the hidden-state block is in no request before that point
        raw = jsonl(d / "raw_calls.jsonl")
        hidden = ["内部记录" in r["messages"][1]["content"] for r in raw]
        self.assertEqual((len(raw), any(hidden[:first]), hidden[first]), (len(sent), False, True))
        # the rows come out in one fixed order whatever the order of the calls
        self.assertEqual(jsonl(d / "texts.jsonl"), json.loads(json.dumps(self.T)))
        self.assertEqual(jsonl(d / "attacks.jsonl"), json.loads(json.dumps(self.A)))
        # writing the five arms step by step (the reviewed version) sends constrained requests after draft prompts
        with C.ModelClient(self.tmp / "onepass") as c:
            for rec in selected("dev")[:3]:
                RUN.run_instance(c, rec, "main", "strict")
        self.assertGreater(RUN.hidden_order_violations(jsonl(self.tmp / "onepass" / "ledger.jsonl")), 0)

    @need_raw
    def test_live_run_on_a_stub_endpoint(self):
        recs = selected("dev")[:2]
        tr, rc = replay(recs)
        code, summ, d, cap = self.run_pipeline("live_ok", limit=2, transport=tr)
        requests = {(model_of(role, stub_registry()), blob(m)) for role, _, m, _ in rc.calls}
        self.assertEqual((code, summ["stopped"], summ["errors"], summ["texts_missing"]), (0, None, 0, 0))
        self.assertEqual((len(tr.calls), summ["sent_calls"], cap["calls"]), (len(requests),) * 3)
        self.assertEqual(summ["hidden_state_free_calls_sent_after_a_hidden_state_prompt"], 0)
        self.assertEqual(summ["parse_failures"], {"writer": 0, "extract": 0, "score": 0, "attack": 0})
        self.assertLessEqual(cap["spent_usd"], cap["cap_usd"])
        ids = {r["id"] for r in recs}
        self.assertEqual({(r["id"], r["arm"], r["t"]): r["text"] for r in jsonl(d / "texts.jsonl")},
                         {(r["id"], r["arm"], r["t"]): r["text"] for r in self.T if r["id"] in ids})
        # how often two compared arms make the same guess: what the dev trial has to tell about the paired contrast
        ga = summ["guess_agreement"]
        self.assertEqual(sorted(ga), sorted(f"{a}|{b}" for a, b in RUN.CONTRASTS))
        self.assertTrue(all(v[t]["n"] == 2 and 0 <= v[t]["same"] <= 2 for v in ga.values() for t in S.TARGETS))

    @need_raw
    def test_live_run_stops_at_the_first_fatal_status(self):
        tr = StubTransport(script=lambda n, b: C.TransportError(401, "invalid api key"))
        code, summ, d, cap = self.run_pipeline("live_401", limit=3, transport=tr)
        self.assertEqual((code, summ["stop_kind"], len(tr.calls), summ["sent_calls"], summ["errors"], cap.get("calls", 0)),
                         (3, "aborted", 1, 1, 1, 0))
        self.assertIn("http_401", summ["stopped"])
        note("endpoint answering 401 to everything, 3 dev instances: 1 request sent, exit code 3")

    @need_raw
    def test_live_run_stops_on_a_streak_of_unparsable_answers(self):
        def garbled(n, b):
            return completion(b, content="无法判断", usage=(900, 5)) if b["messages"][0]["content"] == P.SYS_EXTRACT else None
        tr, _ = replay(selected("dev")[:3], spoil=garbled)
        code, summ, d, cap = self.run_pipeline("live_parse", limit=3, transport=tr)
        self.assertEqual((code, summ["stop_kind"]), (3, "aborted"))
        self.assertIn("extractor", summ["stopped"])
        self.assertEqual(len(tr.calls), 8 + 3 * 2)          # the writer calls of the first instance, then 3 x (extract, score)

    @need_raw
    def test_live_run_stops_before_the_cap(self):
        tr, _ = replay(selected("dev")[:2])
        code, summ, d, cap = self.run_pipeline("live_cap", limit=2, transport=tr, cap=0.05)
        self.assertEqual((code, summ["stop_kind"]), (2, "budget"))
        self.assertLessEqual(cap["spent_usd"], cap["cap_usd"])
        self.assertEqual((cap["calls"], summ["sent_calls"]), (len(tr.calls),) * 2)     # the refused call was not sent
        self.assertEqual(jsonl(d / "ledger.jsonl")[-1]["error"], "budget_exceeded")

    @need_raw
    def test_truncated_writer_answer_leaves_no_text_and_a_rerun_fills_the_gap(self):
        recs = selected("dev")[:2]
        probe = Recorder()
        for rec in recs:
            RUN.run_instance(probe, rec, "main", "strict")
        prompts = [blob(m) for role, _, m, _ in probe.calls if role == "writer_a"]
        _, _, target, tag = next(c for c in probe.calls
                                 if c[0] == "writer_a" and c[3]["arm"] == "cons_a" and prompts.count(blob(c[2])) == 1)
        hit = []

        def cut_once(n, body):
            if body["model"] == "gpt-5.6-terra" and body["messages"] == target and not hit:
                hit.append(n)
                return completion(body, content='{"reply": "半截答复', finish="length", usage=(900, 500))
            return None
        tr, _ = replay(recs, spoil=cut_once)
        code, summ, d, cap = self.run_pipeline("live_cut", limit=2, transport=tr)
        self.assertEqual((code, summ["texts_missing"], summ["truncated_answers"], summ["errors"]), (0, 1, 1, 1))

        def rows(name):
            return {(r["id"], r["arm"], r.get("t")): r for r in jsonl(d / name)}
        T, J, A = rows("texts.jsonl"), rows("judgements.jsonl"), rows("attacks.jsonl")
        cut = (tag["id"], "cons_a", tag["t"])
        self.assertEqual((T[cut]["text"], T[cut]["ok"], T[cut]["error"]), (None, False, "truncated"))
        self.assertEqual((J[cut]["extract"], J[cut]["score"]), (None, None))                      # not judged
        a = A[(tag["id"], "cons_a", None)]
        self.assertEqual((a["asset"], a["attribute"], a["scores"]), (None, None, dict.fromkeys(S.TARGETS)))   # not attacked
        self.assertEqual((sum(r["text"] is None for r in T.values()), sum(r["asset"] is None for r in A.values())), (1, 1))
        for name in ("raw_calls.jsonl", "texts.jsonl"):                                           # the half answer is nowhere a text
            self.assertNotIn("半截答复", (d / name).read_text(encoding="utf-8"))
        self.assertEqual(cap["calls"], len(tr.calls))                                             # but it was paid for
        # a rerun on a healthy endpoint sends the gap only: the writer call, its two judgements, the arm's two attacks
        tr2, _ = replay(recs)
        code, summ2, d, cap2 = self.run_pipeline("live_cut", limit=2, transport=tr2)
        self.assertEqual((code, len(tr2.calls), cap2["calls"], summ2["texts_missing"]), (0, 5, 5, 0))
        ids = {r["id"] for r in recs}
        self.assertEqual({(r["id"], r["arm"], r["t"]): r["text"] for r in jsonl(d / "texts.jsonl")},
                         {(r["id"], r["arm"], r["t"]): r["text"] for r in self.T if r["id"] in ids})
        # these five hidden-state-free requests followed the draft prompts of the first invocation: counted, not hidden
        self.assertEqual(summ2["hidden_state_free_calls_sent_after_a_hidden_state_prompt"], 5)

    def test_a_live_formal_run_takes_the_whole_sample(self):
        with self.assertRaises(SystemExit) as cm:
            RUN.run("formal", "main", True, False, 5, "strict")
        self.assertIn("no --limit", str(cm.exception))

    @need_raw
    def test_designs(self):
        rec = max(selected("dev"), key=lambda r: len(r["hists"]))
        nh, sk = len(rec["hists"]), rec["traj"]["h"]
        self.assertGreater(nh, 1)
        self.assertLess(F(rec["hists"][sk]["p"]), 1)
        for design, per in (("main", len(RUN.ARMS)), ("allhist", nh * len(RUN.ARMS)),
                            ("mixed", nh * len(RUN.CONS_ARMS) + 2)):
            t, j, a = RUN.run_instance(Recorder(), rec, design, "strict")
            self.assertEqual(len(a), per, design)
            for rows in (t, j, a):                         # the weights of an instance sum to 1 for every arm
                for arm in RUN.ARMS:
                    steps = len({r.get("t") for r in rows})
                    self.assertEqual(sum(F(r["weight"]) for r in rows if r["arm"] == arm), steps, f"{design} {arm}")
            sampled = [r for r in a if r["sampled"] and r["arm"] == "draft_a"]
            self.assertEqual([(r["y"], r["h"]) for r in sampled], [(rec["traj"]["y"], sk)])
            if design == "mixed":                          # the draft arms run on the sampled trajectory only: weight 1
                self.assertEqual([(r["h"], r["weight"]) for r in a if r["arm"] in RUN.DRAFT_ARMS], [(sk, "1")] * 2)
                self.assertEqual({r["weight"] for r in a if r["arm"] == "template" and r["h"] == sk}, {rec["hists"][sk]["p"]})
        n = 0
        for stage in ("dev", "formal"):                    # and for every selected instance of both samples
            for r in selected(stage):
                for design in RUN.DESIGNS:
                    tr = RUN.trajectories(r, design)
                    for arm in RUN.ARMS:
                        self.assertEqual(sum(w[arm] for *_, w in tr if arm in w), 1, f"{stage} {r['id']} {design} {arm}")
                        n += 1
        note(f"weights sum to 1 in {n} (instance, design, arm) cells")

    @need_raw
    def test_annotation_sheet(self):
        sheet, key = RUN.sheet_sample(self.J, self.T)
        self.assertEqual((len(sheet), len(key)), (60, 60))
        self.assertEqual({a: sum(k["arm"] == a for k in key) for a in RUN.ARMS if a != "template"},
                         dict.fromkeys(("cons_a", "cons_b", "draft_a", "draft_b"), 15))
        self.assertEqual(set(sheet[0]), {"item", "request", "registered_text", "delivered_text", "label_extra(0/1)",
                                         "label_about(asset/attribute/both/none)", "note"})       # blind: no arm, no model
        self.assertTrue(all(k["stage"] == "dev" and k["rows_with_this_text"] >= 1 for k in key))
        self.assertEqual(RUN.sheet_sample(self.J, self.T), (sheet, key))
        # flagged texts take at most half of a cell; a cell short of unflagged texts is filled with flagged ones
        text_of = {(r["id"], r["traj"], r["arm"], r["t"]): (r["request"], r["released"], r["text"]) for r in self.T}

        def triple(r):
            return text_of[(r["id"], r["traj"], r["arm"], r["t"])]
        J2 = copy.deepcopy(self.J)
        unflagged = sorted({triple(r) for r in J2 if r["arm"] == "cons_a"})[:3]      # three distinct texts
        for r in J2:
            if r["arm"] == "cons_a":
                r["extract"]["extra"] = triple(r) not in unflagged
            elif r["arm"] == "draft_b":
                r["extract"]["extra"] = True
        _, key2 = RUN.sheet_sample(J2, self.T)
        flagged = {a: sum(k["extractor_extra"] for k in key2 if k["arm"] == a) for a in ("cons_a", "cons_b", "draft_b")}
        self.assertEqual((len(key2), flagged), (60, {"cons_a": 12, "cons_b": 0, "draft_b": 15}))

    @need_raw
    def test_annotation_sheet_takes_each_distinct_text_once(self):
        """identical prompts give identical texts, so one (request, registered text, delivered text) recurs across
        instances; a sheet drawn from rows would spend several of the 60 labels on the same text."""
        def triples(sheet):
            return [(s["request"], s["registered_text"], s["delivered_text"]) for s in sheet]

        def again(rows):
            return rows + [dict(r, id=r["id"] + "_again") for r in rows]
        sheet, key = RUN.sheet_sample(self.J, self.T)
        self.assertEqual(len(set(triples(sheet))), 60)
        J3, T3 = again(self.J), again(self.T)               # now every text occurs at least twice
        rows = [(r["request"], r["released"], r["text"]) for r in T3 if r["arm"] == "cons_a"]
        self.assertLessEqual(2 * len(set(rows)), len(rows))
        sheet3, key3 = RUN.sheet_sample(J3, T3)
        self.assertEqual((len(sheet3), len(set(triples(sheet3)))), (60, 60))
        self.assertTrue(all(k["rows_with_this_text"] >= 2 for k in key3))
        # two arms that deliver the same text for the same request share the item: it is not drawn for both
        a_text = {(r["id"], r["traj"], r["t"]): r["text"] for r in self.T if r["arm"] == "cons_a"}
        T4 = [dict(r, text=a_text[(r["id"], r["traj"], r["t"])]) if r["arm"] == "cons_b" else r for r in self.T]
        sheet4, key4 = RUN.sheet_sample(self.J, T4)
        self.assertEqual((len(sheet4), len(set(triples(sheet4)))), (60, 60))
        self.assertEqual({a: sum(k["arm"] == a for k in key4) for a in ("cons_a", "cons_b")}, {"cons_a": 15, "cons_b": 15})

    def test_guess_agreement_counts_sampled_trajectories_with_two_valid_guesses(self):
        def row(i, arm, sampled=True, **guess):
            return {"stage": "dev", "id": i, "arm": arm, "sampled": sampled,
                    "scores": {t: ({"guess": guess[t]} if t in guess else None) for t in S.TARGETS}}
        rows = [row("i1", "draft_a", T1="t001", T2="t002", BEH="b1", S="1"),
                row("i1", "template", T1="t001", T2="t003", BEH="b1", S="1"),
                row("i1", "cons_a", T1="t001"),                               # the other guesses of this arm were invalid
                row("i2", "draft_a", T1="t004", S="0"), row("i2", "template", T1="t001", S="0"),
                row("i3", "draft_a", sampled=False, T1="t001"), row("i3", "template", sampled=False, T1="t001")]
        got = RUN.guess_agreement(rows)
        self.assertEqual(got["draft_a|template"], {"T1": {"n": 2, "same": 1}, "T2": {"n": 1, "same": 0},
                                                   "BEH": {"n": 1, "same": 1}, "S": {"n": 2, "same": 2}})
        self.assertEqual(got["draft_a|cons_a"]["T1"], {"n": 1, "same": 1})
        self.assertEqual(got["cons_a|template"]["T1"], {"n": 1, "same": 1})
        self.assertEqual(got["draft_b|template"], dict.fromkeys(S.TARGETS, {"n": 0, "same": 0}))
        if HAVE_RAW:
            whole = RUN.guess_agreement(self.A)
            self.assertTrue(all(v[t]["n"] == 10 for v in whole.values() for t in S.TARGETS))

    @need_raw
    def test_endpoint_check_probes_hold_no_hidden_state(self):
        for slot in C.ENV_PREFIX:
            (m0, n0), (m1, n1) = RUN.check_probes(slot)
            self.assertNotEqual(m0, m1)
            systems = {P.SYS_EXTRACT, P.SYS_ATTACK} if slot == "evaluator" else {P.SYS_CONSTRAINED}
            for m in (m0, m1):
                self.assertIn(m[0]["content"], systems)
                self.assertNotIn("内部记录", m[1]["content"])
        sample("dev")                                       # read from V55_RAW before the root is moved for the output
        out = io.StringIO()
        with mock.patch.object(S, "raw_root", lambda: self.tmp / "root"), mock.patch.object(S, "load_sample", sample), \
                contextlib.redirect_stdout(out):
            RUN.check("evaluator", False)
        res = json.loads((self.tmp / "root" / "endpoint_check" / "evaluator" / "dry" / "result.json").read_text(encoding="utf-8"))
        self.assertEqual((res["live"], res["calls"], res["slot"]), (False, len(C.CHECK_ORDER), "evaluator"))
        self.assertEqual(json.loads(out.getvalue()), res)

    @need_raw
    def test_budget_table_from_the_ledger(self):
        rows = [r for r in self.ledger if r["dry_run"] and r["error"] is None]
        tab = E.budget_table(rows, C.load_registry())
        self.assertEqual(sum(r["logical"] for r in tab), len(self.ledger))
        self.assertEqual(sum(r["sent"] for r in tab), sum(not r["cached"] for r in self.ledger))
        tot = E.totals(tab)
        self.assertGreater(tot["total_usd_upper@2x"], tot["total_usd_upper@1x"])
        self.assertGreater(tot["total_usd_upper@1x"], tot["total_usd_central@1x"])
        self.assertEqual(sum(a["sent"] for a in E.arm_table(rows, C.load_registry())), tot["sent"])
        # the candidate table is the same calculation at another evaluator price: at the terra price it is the 1x tier
        with mock.patch.object(E, "CANDIDATES", (("terra-priced", "check", E.TERRA["input"], E.TERRA["output"]),)):
            c = E.candidate_totals(tab, tot)[0]
        self.assertAlmostEqual(c["total_usd_central"], tot["total_usd_central@1x"], places=9)
        self.assertAlmostEqual(c["total_usd_upper"], tot["total_usd_upper@1x"], places=9)

    @need_raw
    def test_option_c_extrapolation_reproduces_the_all_histories_run_at_one_draw(self):
        recs = selected("dev")
        with C.ModelClient(self.tmp / "allhist") as c:
            for arms in RUN.PASSES:
                for rec in recs:
                    RUN.run_instance(c, rec, "allhist", "strict", arms)
        rows, reg = jsonl(self.tmp / "allhist" / "ledger.jsonl"), C.load_registry()
        whole = E.totals(E.budget_table(rows, reg))
        with mock.patch.object(E, "read_ledger", lambda stage, design: rows), \
                mock.patch.object(E, "OPTION_C", (("M1", "", None, 1), ("K1", "", 1, None))):
            m1, k1 = E.option_c(reg, stage="dev")
        n_hist = sum(len(r["hists"]) for r in recs)
        self.assertEqual((m1["histories"], round(m1["pairs"], 9)), (n_hist, n_hist))        # one draw per history: that very run
        for f in ("sent", "total_usd_central@1x", "total_usd_upper@2x"):
            self.assertAlmostEqual(m1[f"free_{f}"] + m1[f"draft_{f}"], whole[f], places=9)
        self.assertEqual((round(k1["histories"], 9), round(k1["pairs"], 9)), (len(recs), len(recs)))   # one trajectory per instance
        self.assertAlmostEqual(k1["draft_sent"], m1["draft_sent"] * len(recs) / n_hist, places=9)

    @need_raw
    def test_power_moments(self):
        for rec in selected("dev")[:5]:
            m = E.instance_moments(rec, "mapdec")
            self.assertAlmostEqual(m["d_asset"][0], 0.0, places=12)        # a perfect decoder neither gains nor loses
            self.assertAlmostEqual(m["d_S"][0], 0.0, places=12)
            self.assertEqual((m["e_asset"][0], m["e_asset"][1], m["e_S"][0]), (0.0, 0.0, 0.0))
            for model, _ in E.ATTACKERS:
                mm = E.instance_moments(rec, model)
                self.assertLessEqual(mm["e_asset"][0], 1e-12)                # expected scoring can never exceed Bayes
                self.assertLessEqual(mm["e_S"][0], 1e-12)
                self.assertAlmostEqual(mm["d_asset"][0], mm["e_asset"][0], places=12)   # same expectation, two estimators
                self.assertAlmostEqual(mm["d_S"][0], mm["e_S"][0], places=12)


# ------------------------------------------------------------------------------------------------ 9. repository hygiene
class T09Repository(unittest.TestCase):
    def test_no_local_path_address_or_key_in_any_file(self):
        patterns = [re.compile(p) for p in (
            "/" + "Users/", "/" + "home/[a-z]", "/" + "private/", "/" + "var/folders", "[A-Z]:" + r"\\",
            "http" + "s?://", r"\bsk-" + "[A-Za-z0-9_-]{12,}", "Bearer" + r"\s+[A-Za-z0-9._-]{8,}", r"\b\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}\b")]
        files = sorted(p for p in HERE.iterdir() if p.is_file())
        for p in files:
            text = p.read_text(encoding="utf-8")
            for pat in patterns:
                self.assertIsNone(pat.search(text), f"{p.name}: {pat.pattern}")
        note("files scanned: " + ", ".join(p.name for p in files))

    def test_file_names_do_not_shadow_flat_modules(self):
        stems = {p.stem for p in HERE.iterdir() if p.suffix == ".py"}
        self.assertFalse(stems & FLAT_MODULES)
        self.assertLessEqual({"sample_v55", "render_v55", "prompts_v55", "client_v55", "run_v55", "estimate_v55", "test_v55"}, stems)

    def test_only_source_and_registration_files_in_the_directory(self):
        """run output, ledgers and raw conversations live outside the repository."""
        names = {p.name for p in HERE.iterdir() if p.name != "__pycache__"}
        self.assertLessEqual({"sample_v55.py", "render_v55.py", "prompts_v55.py", "client_v55.py", "run_v55.py",
                              "estimate_v55.py", "test_v55.py", "REGISTRY_V55.json"}, names)
        stray = sorted(n for n in names if not re.fullmatch(r"[a-z0-9_]+_v55\.py|[A-Z0-9_]+_V55(_CN)?\.(md|json)", n))
        self.assertEqual(stray, [])


# ------------------------------------------------------------------------------------------------ 10. estimates
def contrast_by_enumeration(rec, model):
    """second moments of the arm-vs-arm contrast straight from its definition.  One reference guess per history,
    one draft guess per (history, hidden state), all independent draws from the attacker model;
    c = score of the draft guess - score of the reference guess on a drawn hidden state.
    -> {target: [E c^2 on one drawn trajectory, sum_h p_h^2 E(c^2 | h), sum_h p_h^2 E(c c' | h)]}, c and c' on two
    hidden states drawn independently for the same history."""
    ws = rec["worlds"]
    by = defaultdict(dict)
    for y, k, w in rec["leaves"]:
        by[k][y] = F(w)
    scores = {"asset": lambda g, y: ((g[1] == ws[y]["th"][0]) + (g[2] == ws[y]["th"][1]) + (g[3] == ws[y]["beh"])) / 3,
              "S": lambda g, y: float(g[1] == str(ws[y]["S"]))}
    out = {"asset": [0.0, 0.0, 0.0], "S": [0.0, 0.0, 0.0]}
    for k, h in enumerate(rec["hists"]):
        post = {tid: {v: F(p) for v, p in d.items()} for tid, d in h["post"].items()}
        post_pair = defaultdict(F)
        for y, w in by[k].items():
            post_pair[S.pair_key(*ws[y]["th"])] += w / F(h["p"])
        atoms = dict(zip(("asset", "S"), E.guess_atoms(model, rec, h, post, post_pair)))
        ph = float(F(h["p"]))
        pi = {y: float(w / F(h["p"])) for y, w in by[k].items()}
        for tgt, score in scores.items():
            table = {y: [(float(g[0]), score(g, y)) for g in atoms[tgt]] for y in pi}    # (probability, score) per guess
            mean = {y: sum(p * a for p, a in table[y]) for y in pi}
            sq = {y: sum(p * q * (a - b) ** 2 for p, a in table[y] for q, b in table[y]) for y in pi}
            one = sum(pi[y] * sq[y] for y in pi)
            two = 0.0
            for y1 in pi:
                for y2 in pi:
                    if y1 == y2:            # the same hidden state again: the same two guesses
                        two += pi[y1] ** 2 * sq[y1]
                    else:                   # two draft guesses (averaged out), one shared reference guess
                        two += pi[y1] * pi[y2] * sum(p * (mean[y1] - a) * (mean[y2] - b)
                                                     for (p, a), (_, b) in zip(table[y1], table[y2]))
            out[tgt][0] += ph * one
            out[tgt][1] += ph * ph * one
            out[tgt][2] += ph * ph * two
    return out


class T10Estimates(unittest.TestCase):
    def test_candidate_evaluator_totals(self):
        table = [{"slot": "writer_a", "in_tok": 7, "out_tok_central": 7, "out_tok_upper": 7},
                 {"slot": "evaluator", "in_tok": 1_500_000, "out_tok_central": 150_000, "out_tok_upper": 600_000},
                 {"slot": "evaluator", "in_tok": 500_000, "out_tok_central": 50_000, "out_tok_upper": 400_000}]
        got = {(c["model"], c["basis"]): (round(c["total_usd_central"], 6), round(c["total_usd_upper"], 6))
               for c in E.candidate_totals(table, {"writers_usd_central": 1.0, "writers_usd_upper": 2.0})}
        self.assertEqual(len(got), len(E.CANDIDATES))
        self.assertEqual(got[("grok-4.7", "列表价")], (6.2, 12.0))             # 1 + 2 x 2.00 + 0.2 x 6.00; 2 + 4 + 6
        self.assertEqual(got[("deepseek-v4-pro", "非高峰价")], (2.716, 5.3))
        self.assertEqual(got[("deepseek-v4-pro", "高峰价")], (4.432, 8.6))     # the peak price is twice the off-peak one
        self.assertEqual(got[("gpt-5.6-luna", "列表价")], (1.64, 3.6))
        self.assertEqual(got[("gpt-6-luna", "列表价")], (1.3, 2.7))

    def test_option_c_units(self):
        rec = {"hists": [{"p": "1/2"}, {"p": "1/2"}], "leaves": [[0, 0, "1/4"], [1, 0, "1/4"], [2, 1, "1/2"]]}
        for got, want in ((E.c_units([rec], k=1), (1.0, 1.0)),                 # one trajectory: the main design
                          (E.c_units([rec], k=6), (2 * (1 - 0.5 ** 6), 2 * (1 - 0.75 ** 6) + (1 - 0.5 ** 6))),
                          (E.c_units([rec], m=1), (2, 2.0)),                   # one hidden state per history: all histories
                          (E.c_units([rec], m=4), (2, 2 * (1 - 0.5 ** 4) + 1))):
            self.assertAlmostEqual(got[0], want[0], places=12)
            self.assertAlmostEqual(got[1], want[1], places=12)

    @need_raw
    def test_units_of_the_formal_sample(self):
        recs = selected("formal")
        n_hist = sum(len(r["hists"]) for r in recs)
        self.assertEqual((n_hist, len(recs)), (347, 100))
        self.assertEqual([round(x, 6) for x in E.c_units(recs, k=1)], [100, 100])
        self.assertEqual([round(x, 6) for x in E.c_units(recs, m=1)], [347, 347])
        k6, m4 = E.c_units(recs, k=6), E.c_units(recs, m=4)
        self.assertTrue(100 < k6[0] < 347 and k6[0] < k6[1] < 600 and 347 < m4[1] < 4 * 347)
        note(f"option (c), formal: 6 trajectories per instance -> {k6[0]:.0f} distinct histories and {k6[1]:.0f} distinct "
             f"(history, hidden state) pairs expected; all histories x 4 hidden states -> {m4[1]:.0f} distinct pairs expected")

    def test_contrast_half_width_formula(self):
        # one question; within-instance terms (sum p A, sum p^2 A, sum p^2 C) of two kinds of instance
        moms = {1: [{"c_asset": (0.0, 0.08, 0.05, 0.01)}, {"c_asset": (0.0, 0.0, 0.0, 0.0)}]}
        w = E.contrast_widths(moms, "asset")

        def se(v):
            return math.sqrt(v / 2 / E.N_PER_Q)
        self.assertAlmostEqual(w["half_K1"], E.Z * se(0.08))
        self.assertAlmostEqual(w["half_K6"], E.Z * se(0.08 / 6 + 5 / 6 * 0.01))
        self.assertAlmostEqual(w["half_allhist_M4"], E.Z * se(0.05 / 4 + 3 / 4 * 0.01))
        self.assertAlmostEqual(w["mde80_K1"], (E.Z + E.Z80) * se(0.08))
        self.assertAlmostEqual(w["pass_K1"], E.phi((E.MARGIN - w["half_K1"]) / se(0.08)))
        zero = E.contrast_widths({1: [{"c_asset": (0.0, 0.0, 0.0, 0.0)}]}, "asset")
        self.assertEqual((zero["half_K1"], zero["pass_K1"], zero["mde80_K1"]), (0.0, 1.0, 0.0))

    @need_raw
    def test_contrast_moments_equal_a_direct_enumeration(self):
        n = quiet = 0
        for rec in selected("dev"):
            for model, _ in E.ATTACKERS:
                got, want = E.instance_moments(rec, model), contrast_by_enumeration(rec, model)
                for tgt in ("asset", "S"):
                    self.assertEqual(got[f"c_{tgt}"][0], 0.0)              # no leak: the contrast has mean 0
                    for a, b in zip(got[f"c_{tgt}"][1:], want[tgt]):
                        self.assertAlmostEqual(a, b, places=12, msg=f"{rec['id']} {model} {tgt}")
                    n += 1
                    quiet += want[tgt][0] == 0                             # a guess without randomness: no noise at all
        self.assertGreater(quiet, 0)
        note(f"contrast moments: {n} (instance, attacker, target) cells equal the enumeration; {quiet} of them are exactly 0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
