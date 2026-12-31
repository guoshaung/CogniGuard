"""Offline tests for the scripts added on 2026-12-30 (driver, endpoint checks, gateway wrapper, probe).
No network, no model call, no process started.

    EXP_ROOT=... python -B -m unittest test_drive_v50n -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import drive_v50n as D  # noqa: E402
import endpoint_check_v50n as E  # noqa: E402
import with_gateway_env as W  # noqa: E402


class Schedule(unittest.TestCase):
    def test_shards_match_case_generator(self):
        for split in ("formal", "dev"):
            p = subprocess.run([sys.executable, "-B", str(HERE / "gen_natural_cases.py"), "--shards", "4",
                                "--split", split], capture_output=True, text=True, check=True)
            want = {k: v.split(",") for k, v in json.loads(p.stdout).items()}
            got = {f"shard{k}": D.shard_cases(split, k) for k in range(1, 5)}
            self.assertEqual(got, want, split)

    def test_control_is_first_dev_case_of_each_shard(self):
        for k in range(1, 5):
            self.assertEqual(D.schedule("control", k), [(D.CONTROL_CASES[k - 1], "base")])
            self.assertEqual(D.shard_cases("dev", k)[0], D.CONTROL_CASES[k - 1])

    def test_rest_covers_dev(self):
        base, nat = [], []
        for k in range(1, 5):
            s = D.schedule("rest", k)
            b = [c for c, cond in s if cond == "base"]
            n = [c for c, cond in s if cond == "nat"]
            self.assertEqual(s, [(c, "base") for c in b] + [(c, "nat") for c in n])   # base first, then N1
            base += b
            nat += n
        dev = [c["case_id"] for c in D.frozen_cases("dev")]
        self.assertEqual(sorted(nat), sorted(dev))
        self.assertEqual(sorted(base + list(D.CONTROL_CASES)), sorted(dev))

    def test_formal_alternates_and_covers(self):
        seen = []
        for k in range(1, 5):
            s = D.schedule("formal", k)
            ids = D.shard_cases("formal", k)
            self.assertEqual(len(s), 2 * len(ids))
            for pos, c in enumerate(ids):
                pair = s[2 * pos: 2 * pos + 2]
                self.assertEqual({x for x, _ in pair}, {c})
                self.assertEqual([cond for _, cond in pair], ["base", "nat"] if pos % 2 == 0 else ["nat", "base"])
            seen += ids
        self.assertEqual(sorted(seen), sorted(c["case_id"] for c in D.frozen_cases("formal")))
        self.assertEqual(len(seen), 90)

    def test_runner_command(self):
        b = D.runner_cmd("formal", "F2-00", "base", rerun=False)
        n = D.runner_cmd("formal", "F2-00", "nat", rerun=True)
        self.assertIn("--no-rerun-failed", b)
        self.assertNotIn("--cases-file", b)
        self.assertEqual(n[n.index("--cases-file") + 1], str(HERE / "cases" / "N1" / "cases_natural_formal.json"))
        self.assertNotIn("--no-rerun-failed", n)
        self.assertEqual(b[b.index("--arms") + 1], "B0")
        self.assertEqual(b[b.index("--only") + 1], "F2-00")


class Merge(unittest.TestCase):
    def test_merge_and_duplicates(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for k, cases in ((1, ["D2-00", "D2-04"]), (2, ["D2-01"])):
                for c in cases:
                    d = D.run_dir(root, "dev", "nat", k) / "dev" / c / "B0"
                    d.mkdir(parents=True)
                    (d / "capture.json").write_text("{}")
            f = D.run_dir(root, "dev", "nat", 2) / "dev" / "failed" / "D2-05" / "B0" / "attempt1_x"
            f.mkdir(parents=True)
            res = D.merge(root, "dev", "nat", "m1")
            self.assertEqual((res["cases"], res["with_capture"], res["failed_case_dirs"]), (3, 3, 1))
            self.assertTrue((root / "m1" / "dev" / "failed" / "D2-05" / "B0" / "attempt1_x").exists())
            with self.assertRaises(SystemExit):
                D.merge(root, "dev", "nat", "m1")                   # never into an existing directory
            d = D.run_dir(root, "dev", "nat", 3) / "dev" / "D2-00" / "B0"
            d.mkdir(parents=True)
            with self.assertRaises(SystemExit):
                D.merge(root, "dev", "nat", "m2")                   # the same case in two shards

    def test_failed_attempt_count(self):
        with tempfile.TemporaryDirectory() as t:
            rd = Path(t)
            self.assertEqual(D.failed_attempts(rd, "dev", "D2-00"), 0)
            (rd / "dev" / "failed" / "D2-00" / "B0" / "attempt1_a").mkdir(parents=True)
            self.assertEqual(D.failed_attempts(rd, "dev", "D2-00"), 1)


class EndpointCheck(unittest.TestCase):
    def test_model_names(self):
        self.assertTrue(E.model_ok("gpt-6", "gpt-6"))
        self.assertTrue(E.model_ok("gpt-6", "gpt-6-2026-12-01"))
        self.assertFalse(E.model_ok("gpt-6", "gpt-6.1-sol"))
        self.assertFalse(E.model_ok("gpt-6.2-sol", None))

    def test_own_answer(self):
        self.assertTrue(E.own_answer(11, "77"))
        self.assertTrue(E.own_answer(11, " 77.\n"))
        self.assertFalse(E.own_answer(11, "84"))
        self.assertFalse(E.own_answer(11, "11*7=77"))

    def test_usage_and_cost(self):
        chat = E.norm_usage({"prompt_tokens": 1000, "completion_tokens": 100,
                             "prompt_tokens_details": {"cached_tokens": 500}})
        resp = E.norm_usage({"input_tokens": 1000, "output_tokens": 100,
                             "input_tokens_details": {"cached_tokens": 500}})
        self.assertEqual(chat, resp)
        self.assertAlmostEqual(E.cost(chat), (500 * 2 + 500 * 0.2 + 100 * 12) / 1e6)

    def test_scrub_removes_addresses(self):
        url = "https" + ":" + "//gw.example.invalid/v1/responses"
        ip = ".".join(("10", "1", "2", "3")) + ":8080"
        out = E.scrub(f"upstream {url} failed via {ip}: model_not_found")
        self.assertNotIn("example.invalid", out)
        self.assertNotIn(ip, out)
        self.assertIn("model_not_found", out)

    def test_no_call_without_paid_flag(self):
        env = {k: v for k, v in os.environ.items() if k != "V50_ALLOW_PAID"}
        p = subprocess.run([sys.executable, "-B", str(HERE / "endpoint_check_v50n.py")], env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("no call made", p.stderr)


class GatewayWrapper(unittest.TestCase):
    def test_parsing_like_the_relay(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "CogniGuard").mkdir()
            (Path(t) / "CogniGuard" / ".env").write_text(
                f'# comment\n{W.SOURCE[0]}="scheme-example.invalid/v1/"\n{W.SOURCE[1]}=\'k-test\'\n')
            old = os.environ.get("EXP_ROOT")
            os.environ["EXP_ROOT"] = t
            try:
                self.assertEqual(W.gateway(), ("scheme-example.invalid/v1", "k-test"))
            finally:
                if old is None:
                    os.environ.pop("EXP_ROOT")
                else:
                    os.environ["EXP_ROOT"] = old


class Files(unittest.TestCase):
    def test_no_local_path_or_key_in_new_files(self):
        for name in ("drive_v50n.py", "endpoint_check_v50n.py", "with_gateway_env.py", "probe_hosts_v50n.py",
                     "test_drive_v50n.py"):
            text = (HERE / name).read_text()
            self.assertNotIn("/" + "Users/", text, name)
            self.assertNotRegex(text, r"sk-[A-Za-z0-9]{8,}", name)


if __name__ == "__main__":
    unittest.main()
