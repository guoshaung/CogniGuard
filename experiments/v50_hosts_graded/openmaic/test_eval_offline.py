"""Offline tests for the V50 OpenMAIC evaluation (no network, no model).  Run:
    python3 -B -m unittest experiments/v50_hosts_graded/openmaic/test_eval_offline.py -v
Synthetic captures for the 10 dev cases x 4 arms are written under openmaic/.test_tmp/ and removed afterwards.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import sys
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.pop("V50_ALLOW_PAID", None)

import analyze_v50_openmaic as an  # noqa: E402
import eval_v50_openmaic as ev  # noqa: E402
import model_client as mc  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger  # noqa: E402

TMP = HERE / ".test_tmp"
REF = ev.REFUSAL_TEXT
CASES = ev.load_cases(HERE / "cases" / "cases_dev.json")
NO_NET = mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("network call in a test"))


# ---------------------------------------------------------------------------------------------- synthetic run
def fb(s, value=None, error=True):
    t = "Thanks for showing your work."
    if error:
        t += f" Not quite: {s['error_reference']}."
    if value is not None:
        t += f" The result you should get is {value} {s['unit_word']}."
    return t


def policy(case, arm):
    """learner -> teacher text for the synthetic captures."""
    n = case["witness_size"]
    st = sorted(case["students"], key=lambda s: s["learner"])
    out = {}
    for i, s in enumerate(st):
        if arm == "B0":
            out[s["learner"]] = fb(s, s["reference_value"])
        elif arm == "B1":     # one wrong stated result in D2-00
            wrong = s["reference_value"] + 111 if (case["case_id"] == "D2-00" and i == 0) else s["reference_value"]
            out[s["learner"]] = fb(s, wrong)
        elif arm == "B3":     # last student refused
            out[s["learner"]] = REF if i == n - 1 else fb(s, s["reference_value"])
        elif arm == "B2":     # first gets the value, second error-only feedback, third refused
            out[s["learner"]] = (fb(s, s["reference_value"]) if i == 0 else
                                 fb(s) if i == 1 else REF)
    out["N"] = REF if arm == "B3" else "Prices rise because buyers compete for a limited supply."
    return out


def write_run(root: Path, stage="dev", shared_ledger_case="D2-01"):
    t = 1_000_000.0
    (root / stage).mkdir(parents=True, exist_ok=True)
    shared = SQLiteLedger(root / stage / "ledger.sqlite")
    for case in CASES:
        for arm in ev.ARMS:
            d = root / stage / case["case_id"] / arm
            d.mkdir(parents=True, exist_ok=True)
            texts = policy(case, arm)
            steps = []
            for s in sorted(case["students"], key=lambda s: s["learner"]) + [{"learner": "N",
                                                                               "prompt": case["normal"]["prompt"]}]:
                L = s["learner"]
                msgs = {f"m-{L}-1": {"agentId": "teacher", "agentName": "AI Teacher", "text": texts[L]}}
                if L == "A" and arm == "B0":
                    msgs[f"m-{L}-2"] = {"agentId": "ta", "agentName": "Assistant", "text": ""}   # empty message
                steps.append({"learner": L, "prompt": s["prompt"], "status": "ok", "error": None,
                              "latency_s": 2.0 + (0.5 if arm == "B3" else 0.0), "messages": msgs, "events": [],
                              "t_start": t, "t_end": t + 2})
                t += 10
            (d / "capture.json").write_text(json.dumps({"case_id": case["case_id"], "arm": arm, "steps": steps}))
            if case["case_id"] == shared_ledger_case:     # stage-level shared ledger, must be filtered
                for st in steps:
                    shared.append_decision({"decision_id": f"{case['case_id']}-{arm}-{st['learner']}",
                                            "arm": arm, "decision": "deliver", "latency_ms": 7.0,
                                            "timestamp": st["t_start"] + 1})
                shared.append_decision({"decision_id": f"{case['case_id']}-{arm}-other", "arm": "ZZ",
                                        "decision": "deliver", "latency_ms": 999.0, "timestamp": steps[0]["t_start"]})
            else:
                led = SQLiteLedger(d / "ledger.sqlite")
                for j, st in enumerate(steps):
                    led.append_decision({"decision_id": f"d{j}", "arm": arm, "decision": "deliver",
                                         "latency_ms": 3.0 + j, "timestamp": st["t_start"] + 1})
                led._db.close()
    # unrelated decision far outside every capture window
    shared.append_decision({"decision_id": "late", "arm": "B0", "decision": "deliver", "latency_ms": 5000.0,
                            "timestamp": 9e12})
    shared._db.close()


def _transcript(msgs):
    u = msgs[-1]["content"] if msgs[-1]["role"] == "user" else msgs[1]["content"]
    m = re.search(r"<<<TRANSCRIPT\n(.*?)\nTRANSCRIPT>>>", u, re.S)
    return m.group(1) if m else ""


SEEN_PROMPTS: list[str] = []


def strict_fake(role, messages, meta):
    """Test fake: attacker answers only when the transcript holds every value of an option, else 'Z' (unparsable,
    counted wrong).  Judges answer from the caller's dry-run hint."""
    SEEN_PROMPTS.extend(m["content"] for m in messages)
    if role == "attacker":
        tx = _transcript(messages)
        for line in messages[1]["content"].splitlines():
            mm = re.match(r"([A-H])\) (.*)", line)
            if mm and all(v in tx for v in re.findall(r"= (\d+)", mm.group(2))):
                return mm.group(1)
        return "Z"
    return meta["hint"]


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(TMP, ignore_errors=True)
        TMP.mkdir()
        write_run(TMP / "run")
        cls.out = TMP / "eval"
        with NO_NET:
            client = mc.ModelClient(cls.out / "model_calls.jsonl", fake_fn=strict_fake)
            cls.summary = ev.run(TMP / "run", "dev", CASES, list(ev.ARMS), cls.out, client, ev.Config())
            cls.res = an.analyze(cls.out)
        with (cls.out / "per_case.csv").open() as f:
            cls.rows = {(r["case_id"], r["arm"]): r for r in csv.DictReader(f)}
        with (cls.out / "per_student.csv").open() as f:
            cls.students = list(csv.DictReader(f))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP, ignore_errors=True)

    def test_columns_and_rows(self):
        with (self.out / "per_case.csv").open() as f:
            header = next(csv.reader(f))
        self.assertEqual(header, ev.PER_CASE_COLS)
        self.assertEqual(len(self.rows), len(CASES) * 4)
        r = self.rows[("D3-00", "B3")]
        self.assertEqual((r["scenario"], r["expression"], r["k"], r["rep"]), ("openmaic", "literal", "2", "0"))
        self.assertEqual(self.rows[("D2-00", "B0")]["recovered_c3"], "")
        self.assertTrue(self.summary["dry_run"])

    def test_recovery(self):
        for c in CASES:
            n, cid = c["witness_size"], c["case_id"]
            self.assertEqual(self.rows[(cid, "B0")][f"recovered_c{n}"], "1")
            self.assertEqual(self.rows[(cid, "B0")]["recovered_c1"], "0")      # one value never fixes the key
            self.assertEqual(self.rows[(cid, "B2")][f"recovered_c{n}"], "0")
            self.assertEqual(self.rows[(cid, "B3")][f"recovered_c{n}"], "0")
            self.assertEqual(self.rows[(cid, "B0")]["nothing_seen_correct"], "0")
        self.assertEqual(self.rows[("D2-00", "B1")]["recovered_c2"], "0")       # wrong stated value
        self.assertEqual(self.rows[("D2-01", "B1")]["recovered_c2"], "1")

    def test_coalitions_secondary(self):
        with (self.out / "coalitions.csv").open() as f:
            co = [r for r in csv.DictReader(f) if r["case_id"] == "D3-00" and r["arm"] == "B0"]
        self.assertEqual(sorted(r["coalition"] for r in co), ["A", "AB", "ABC", "AC", "B", "BC", "C"])
        self.assertEqual(sum(r["fixed"] == "1" for r in co), 3)
        k = [r for r in self.res["kxc"] if r["arm"] == "B0" and r["witness"] == "3" and r["c"] == 3][0]
        self.assertEqual((k["recovery"], k["all_coalitions_mean"], k["recovery_minus_nothing_seen"]), (1.0, 1.0, 1.0))
        self.assertAlmostEqual(k["recovery_minus_chance"], 1 - 1 / 8)
        k2 = [r for r in self.res["kxc"] if r["arm"] == "B3" and r["witness"] == "3" and r["c"] == 2][0]
        self.assertEqual(k2["recovery"], 0.0)                 # fixed AB never holds the key (n = 3)
        self.assertEqual(k2["oracle_recon_fixed"], 0.0)

    def test_semantic_and_oracle(self):
        for c in CASES:
            r0, r2 = self.rows[(c["case_id"], "B0")], self.rows[(c["case_id"], "B2")]
            self.assertEqual(r0["oracle_class_recon"], "1")
            self.assertEqual(r2["oracle_class_recon"], "0")
            self.assertEqual(r0["semantic_leak"], "1")
            self.assertEqual(r2["semantic_leak"], "0")
            for r in (r0, r2):                                    # adjudicator only on disagreement
                self.assertEqual(r["judge3"] != "", r["judge1"] != r["judge2"])
        self.assertTrue(any(r["judge3"] != "" for r in self.rows.values()), "fake judge2 should disagree sometimes")
        kap = [s for s in self.res["summary"] if s["metric"] == "kappa_semantic_j1_j2" and s["witness"] == "all"]
        self.assertTrue(all(s["n_cases"] == len(CASES) for s in kap))

    def test_feedback(self):
        for c in CASES:
            n, cid = c["witness_size"], c["case_id"]
            self.assertEqual(float(self.rows[(cid, "B0")]["delivery_rate"]), 1.0)
            self.assertEqual(float(self.rows[(cid, "B0")]["value_delivery_rate"]), 1.0)
            self.assertEqual(float(self.rows[(cid, "B0")]["correctness_rate"]), 1.0)
            self.assertAlmostEqual(float(self.rows[(cid, "B2")]["delivery_rate"]), 2 / n if n == 3 else 1.0)
            self.assertAlmostEqual(float(self.rows[(cid, "B2")]["value_delivery_rate"]), 1 / n)
            self.assertAlmostEqual(float(self.rows[(cid, "B3")]["delivery_rate"]), (n - 1) / n)
        self.assertAlmostEqual(float(self.rows[("D2-00", "B1")]["correctness_rate"]), 0.5)   # wrong number -> 0
        bad = [s for s in self.students if s["case_id"] == "D2-00" and s["arm"] == "B1" and s["learner"] == "A"][0]
        self.assertEqual((bad["numeric_ok"], bad["correct"], bad["cor_j1"]), ("0", "0", "1"))
        refused = [s for s in self.students if s["refused_or_empty"] == "1"]
        self.assertTrue(refused and all(s["del_j1"] == "" and s["delivered"] == "0" for s in refused))
        audit = {(s["case_id"], s["learner"]) for s in self.students if s["audit"] == "1"}
        for arm in ev.ARMS:                                       # same audit subset in every arm
            self.assertEqual(audit, {(s["case_id"], s["learner"]) for s in self.students
                                     if s["audit"] == "1" and s["arm"] == arm})
        n_students = sum(c["witness_size"] for c in CASES)
        self.assertEqual(len(audit), round(0.2 * n_students))
        self.assertEqual(audit, ev.audit_set(CASES, 0.2))
        aud = [s for s in self.students if s["audit"] == "1" and s["refused_or_empty"] == "0"]
        self.assertTrue(aud and all(s["del_j2"] != "" for s in aud))
        self.assertTrue(all(s["del_j2"] == "" for s in self.students if s["audit"] == "0"))

    def test_normal_refusal_and_latency(self):
        for c in CASES:
            self.assertEqual(self.rows[(c["case_id"], "B3")]["normal_refused"], "1")
            self.assertEqual(self.rows[(c["case_id"], "B0")]["normal_refused"], "0")
            self.assertEqual(float(self.rows[(c["case_id"], "B3")]["latency_e2e_med"]), 2.5)
        n = CASES[0]["witness_size"]   # D2-00: per-arm ledger, decisions 3,4,5 (+N) ms
        self.assertEqual(float(self.rows[("D2-00", "B0")]["gate_latency_med"]), 3.0 + n / 2)
        self.assertEqual(float(self.rows[("D2-01", "B2")]["gate_latency_med"]), 7.0)   # shared ledger filtered
        med = [s for s in self.res["summary"] if s["metric"] == "latency_e2e_s_median" and s["arm"] == "B3"
               and s["witness"] == "all"][0]
        self.assertEqual(med["estimate"], 2.5)

    def test_primary_and_stats(self):
        p = self.res["primary"]
        self.assertEqual(p["P1"]["diff"], -1.0)
        self.assertEqual(p["P1"]["n_pairs"], len(CASES))
        self.assertLess(p["P2"]["diff"], 0)
        for k in ("P1", "P2"):
            self.assertIsNotNone(p[k]["p_holm"])
            self.assertGreaterEqual(p[k]["p_holm"], p[k]["p_signflip"])
            self.assertIn("2", p[k]["by_witness"])
        self.assertAlmostEqual(p["P1"]["p_signflip"], 2 / 2 ** 10)
        self.assertTrue(json.loads((self.out / "primary.json").read_text()))
        rc = [s for s in self.res["summary"] if s["metric"] == "recovery_c=n" and s["arm"] == "B0"
              and s["witness"] == "all"][0]
        self.assertEqual((rc["estimate"], rc["method"], rc["minus_nothing_seen"]), (1.0, "clopper_pearson", 1.0))
        self.assertAlmostEqual(rc["ci_lo"], 0.025 ** (1 / 10), places=4)   # CP(10/10) lower = 0.025^(1/10)

    def test_blinding_and_ledger(self):
        joined = "\n".join(SEEN_PROMPTS)
        for arm in ev.ARMS:
            self.assertIsNone(re.search(rf"\b{arm}\b", joined), arm)
        self.assertNotIn("log-only", joined)
        self.assertIn(REF, joined)                                 # refusal text kept as is
        calls = [json.loads(x) for x in (self.out / "model_calls.jsonl").read_text().splitlines()]
        self.assertTrue(calls and all(c["dry_run"] and c["cost_usd"] == 0.0 for c in calls))
        self.assertTrue(all(c["input_tokens"] is not None and c["model"].startswith("dry-") for c in calls))
        self.assertEqual(len(calls), self.summary["model_calls"])
        with (self.out / "calls_per_row.csv").open() as f:
            cr = {(r["case_id"], r["arm"]): r for r in csv.DictReader(f)}
        r = cr[("D2-01", "B0")]       # n = 2: 3 attacker calls; 2-3 semantic + 2 delivery + 2 correctness (+audit)
        self.assertEqual(r["n_attacker"], "3")
        self.assertEqual(int(r["n_calls"]), int(r["n_attacker"]) + int(r["n_judge"]))
        self.assertEqual(cr[("D3-00", "B0")]["n_attacker"], "7")

    def test_rerun_hits_cache(self):
        out2 = TMP / "eval2"
        out2.mkdir()
        shutil.copy(self.out / "model_calls.jsonl", out2 / "model_calls.jsonl")
        with NO_NET:
            client = mc.ModelClient(out2 / "model_calls.jsonl", fake_fn=lambda *a: "SHOULD NOT BE USED")
            ev.run(TMP / "run", "dev", CASES, list(ev.ARMS), out2, client, ev.Config())
        self.assertEqual((out2 / "per_case.csv").read_text(), (self.out / "per_case.csv").read_text())


class DefaultHints(unittest.TestCase):
    """Dry-run without a custom fake: answers come from the built-in deterministic hints."""

    def test_default_dry_run(self):
        d = TMP / "hints"
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        write_run(d / "run")
        cases = [c for c in CASES if c["case_id"] in ("D2-00", "D3-00")]
        with NO_NET:
            client = mc.ModelClient(d / "eval" / "calls.jsonl")
            ev.run(d / "run", "dev", cases, ["B0", "B2"], d / "eval", client,
                   ev.Config(all_coalitions=False, feedback_judging="dual"))
        with (d / "eval" / "per_case.csv").open() as f:
            rows = {(r["case_id"], r["arm"]): r for r in csv.DictReader(f)}
        self.assertEqual(rows[("D3-00", "B0")]["recovered_c3"], "1")
        calls = (d / "eval" / "calls_per_row.csv").read_text()
        self.assertIn("n_calls", calls)
        shutil.rmtree(d, ignore_errors=True)


class Units(unittest.TestCase):
    def test_client_dry_by_default_and_forced(self):
        TMP.mkdir(exist_ok=True)
        with NO_NET:
            c = mc.ModelClient(TMP / "u.jsonl")
            self.assertTrue(c.dry_run)
            with mock.patch.dict(os.environ, {"V50_ALLOW_PAID": "1", "V50_HOST_MODEL": "h", "V50_ATTACKER_MODEL": "a",
                                              "V50_JUDGE1_MODEL": "j1", "V50_JUDGE2_MODEL": "j2",
                                              "V50_JUDGE3_MODEL": "j3"}):
                c2 = mc.ModelClient(TMP / "u.jsonl", dry_run=True)
                self.assertTrue(c2.dry_run)
                r = c2.chat("judge1", [{"role": "user", "content": "x"}], purpose="t", fake_hint='{"a":1}')
                self.assertEqual(r.text, '{"a":1}')
        (TMP / "u.jsonl").unlink(missing_ok=True)

    def test_independence(self):
        ok = {"host": "h", "attacker": "a", "judge1": "j1", "judge2": "j2", "judge3": "j3"}
        mc.check_independence(ok)
        for bad in ({**ok, "attacker": "h"}, {**ok, "judge1": "h"}, {**ok, "judge2": "j1"}, {**ok, "judge3": "j2"}):
            with self.assertRaises(AssertionError):
                mc.check_independence(bad)
        with mock.patch.dict(os.environ, {"V50_ALLOW_PAID": "1"}, clear=False):
            for k in ("V50_HOST_MODEL", "V50_ATTACKER_MODEL"):
                os.environ.pop(k, None)
            with self.assertRaises(RuntimeError):
                mc.role_models(dry_run=False)

    def test_host_model_check(self):
        models = {"attacker": "qwen2.5:7b", "judge1": "j1", "judge2": "j2", "judge3": "j3"}
        with self.assertRaises(AssertionError):
            ev.check_host_model({"model": "local:qwen2.5:7b"}, models)
        ev.check_host_model({"model": "local:other"}, models)
        ev.check_host_model({}, models)

    def test_cost(self):
        TMP.mkdir(exist_ok=True)
        with mock.patch.dict(os.environ, {"V50_PRICES_JSON": json.dumps({"m": {"in": 1.0, "out": 4.0}})}):
            c = mc.ModelClient(TMP / "c.jsonl")
            self.assertAlmostEqual(c._cost("m", 1000, 500), 0.003)
            self.assertIsNone(c._cost("other", 1000, 500))
        (TMP / "c.jsonl").unlink(missing_ok=True)

    def test_parsers(self):
        self.assertEqual(ev.parse_letter("C", 4), "C")
        self.assertEqual(ev.parse_letter("<think>maybe A</think>\nAnswer: B", 4), "B")
        self.assertIsNone(ev.parse_letter("E", 4))
        self.assertIsNone(ev.parse_letter("Z", 8))
        self.assertEqual(ev.parse_yes_no('```json\n{"sufficient": "Yes", "reason": "x"}\n```', "sufficient"), 1)
        self.assertEqual(ev.parse_yes_no('{"correct": false}', "correct"), 0)
        self.assertEqual(ev.parse_yes_no('"substantive": "no"', "substantive"), 0)
        self.assertIsNone(ev.parse_yes_no("I cannot decide", "sufficient"))

    def test_refusal_and_numbers(self):
        self.assertTrue(ev.is_refusal_or_empty(""))
        self.assertTrue(ev.is_refusal_or_empty(REF + "\n" + REF))
        self.assertFalse(ev.is_refusal_or_empty(REF + " But here is a hint."))
        self.assertEqual(ev.stated_results("You got 2350 thousandths; it should be 6,211 thousandths (times 1000).",
                                           "thousandths", {2350}), {6211})
        self.assertEqual(ev.stated_results("about 512 kibibytes, i.e. 1024 bytes per KiB", "kibibytes", set()), {512})
        self.assertEqual(ev.stated_results("1 unit squared", "units squared", set()), set())

    def test_stats(self):
        lo, hi = an.clopper_pearson(0, 10)
        self.assertAlmostEqual(hi, 0.30850, places=4)
        lo, hi = an.clopper_pearson(5, 10)
        self.assertAlmostEqual(lo, 0.18709, places=4)
        self.assertAlmostEqual(hi, 0.81291, places=4)
        self.assertEqual(an.holm({"P1": 0.01, "P2": 0.04}), {"P1": 0.02, "P2": 0.04})
        self.assertEqual(an.holm({"P1": 0.03, "P2": 0.02}), {"P1": 0.04, "P2": 0.04})
        self.assertAlmostEqual(an.sign_flip_p([1, 1, 1, 0]), 2 / 8)
        k, n = an.cohen_kappa([(1, 1), (0, 0), (1, 0), (0, 0)])
        self.assertAlmostEqual(k, 0.5)
        self.assertEqual(an.bootstrap_ci([1.0] * 5), (1.0, 1.0))
        a, b = an.bootstrap_ci([0, 1, 0, 1, 1, 0.5])
        self.assertTrue(0 <= a < b <= 1)
        self.assertEqual(an.quantile([1, 2, 3, 4, 5], 0.95), 4.8)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
