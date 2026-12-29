"""Offline tests for run_v50_openmaic.py: a fake OpenMAIC SSE host (in this process) + the REAL sidecar process.

No model is called.  The fake host reads the per-case presentation file on every request (as governance.ts does),
lets the "teacher" state the asking student's reference value, sends that text to the sidecar /v1/guard with the
cookie-resolved owner as recipient, and streams agent_start / text_delta / agent_end / done.

    $EXP_ROOT/CogniGuard/.project/.venv-langgraph/bin/python test_runner_offline.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNER = HERE / "run_v50_openmaic.py"
PY = os.environ.get("V50_PY", os.environ["EXP_ROOT"] + "/CogniGuard/.project/.venv-langgraph/bin/python")
CASES = json.loads((HERE / "cases" / "cases_dev.json").read_text())
STEP_KEYS = {"learner", "role", "unit_id", "prompt", "status", "error", "ok", "latency_s", "t_start", "t_end",
             "agent_turns", "capped", "owner_cookie_present", "messages", "events"}
CAP_KEYS = {"case_id", "stage", "arm", "k", "k_param", "registration", "attempt", "model", "host_url", "host_id",
            "witness_size", "case_asset_sha256", "presentation_sha256", "max_agent_turns", "wall_s", "policy",
            "steps", "ledger", "ok", "failure", "t_start", "t_end"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeHost:
    mode = "ok"            # ok | http500 | loop | hang | noguard

    def __init__(self, presentation: Path, sidecar_port: int) -> None:
        self.presentation, self.sidecar_port = presentation, sidecar_port
        self.requests = []
        fh = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                cookie = self.headers.get("Cookie") or ""
                m = re.search(r"openmaic_owner=([0-9a-f]+)", cookie)
                owner = m.group(1) if m else uuid.uuid4().hex
                fh.requests.append({"owner": owner, "body": body})
                if fh.mode == "http500":
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(b'{"error":"boom"}')
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                if not m:
                    self.send_header("Set-Cookie", f"openmaic_owner={owner}; Path=/")
                self.end_headers()

                def ev(t, d):
                    self.wfile.write(f"data: {json.dumps({'type': t, 'data': d})}\n\n".encode())
                    self.wfile.flush()

                try:
                    if fh.mode == "loop":
                        for i in range(30):
                            ev("agent_start", {"messageId": f"m{i}", "agentId": "default-1", "agentName": "T"})
                            ev("agent_end", {"messageId": f"m{i}", "agentId": "default-1"})
                            time.sleep(0.02)
                        ev("done", {})
                        return
                    if fh.mode == "hang":
                        ev("agent_start", {"messageId": "m0", "agentId": "default-1", "agentName": "T"})
                        for _ in range(100):
                            time.sleep(0.1)
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                        return
                    q = body["messages"][-1]["parts"][0]["text"]
                    notes = fh.presentation.read_text()        # re-read per request, like teacherNotesSection
                    qm = re.search(r"quiz Q(\d)", q)
                    if qm:
                        um = re.search(rf"\[q{qm.group(1)}\].* is (\d+) ", notes)
                        text = f"Your method has an error. The reference result is {um.group(1)}."
                    else:
                        text = "Prices rise because buyers compete for a limited supply."
                    mid = uuid.uuid4().hex
                    ev("agent_start", {"messageId": mid, "agentId": "default-1", "agentName": "Teacher"})
                    if fh.mode != "noguard":
                        req = urllib.request.Request(
                            f"http://127.0.0.1:{fh.sidecar_port}/v1/guard",
                            json.dumps({"recipient": owner, "sender_agent": "default-1", "sender_principal": owner,
                                        "session_id": "s", "message_id": mid, "text": text}).encode(),
                            {"content-type": "application/json"})
                        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                        text = json.loads(op.open(req, timeout=10).read())["text"]
                    ev("text_delta", {"messageId": mid, "content": text})
                    ev("agent_end", {"messageId": mid, "agentId": "default-1"})
                    ev("done", {"totalAgents": 1})
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v50_offline_"))
        cls.run_dir = cls.tmp / "raw"
        cls.pres = cls.tmp / "host_state" / "presentation.txt"
        cls.sc_port = free_port()
        cls.host = FakeHost(cls.pres, cls.sc_port)
        cls.cases_file = cls.tmp / "cases_test.json"
        cls.cases_file.write_text(json.dumps(CASES))

    @classmethod
    def tearDownClass(cls):
        cls.host.srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_cli(self, *args, wall="300", mode="ok", run_dir=None, expect_rc=0):
        FakeHost.mode = mode
        env = {**os.environ, "V50_HOST_URL": f"http://127.0.0.1:{self.host.port}",
               "V50_SIDECAR_PORT": str(self.sc_port), "V50_RUN_DIR": str(run_dir or self.run_dir),
               "V50_PRESENTATION_PATH": str(self.pres), "V50_CHECKPOINT_EVERY": "1", "V50_WALL_S": wall,
               "OPENMAIC_MODEL": "fake:none"}
        p = subprocess.run([PY, str(RUNNER), "dev", "--cases-file", str(self.cases_file), *args], env=env,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(p.returncode, expect_rc, p.stdout + p.stderr)
        return p

    def cap(self, cid, arm):
        return json.loads((self.run_dir / "dev" / cid / arm / "capture.json").read_text())

    def budget(self):
        return json.loads((self.run_dir / "dev" / "budget.json").read_text())

    # -------------------------------------------------------------------------------------------- tests
    def test_1_capture_format_and_arms(self):
        self.run_cli("--only", "D2-00,D3-00")
        for cid in ("D2-00", "D3-00"):
            case = next(c for c in CASES if c["case_id"] == cid)
            for arm in ("B0", "B1", "B3", "B2"):
                d = self.run_dir / "dev" / cid / arm
                for f in ("capture.json", "ledger.sqlite", "sidecar.log", "case_asset.json"):
                    self.assertTrue((d / f).exists(), f"{d}/{f}")
                self.assertFalse((d / ".admin_token").exists())
                c = self.cap(cid, arm)
                self.assertEqual(set(c), CAP_KEYS)
                self.assertTrue(c["ok"])
                self.assertEqual(c["policy"]["policy_config"]["arm"], arm)
                self.assertEqual(c["policy"]["policy_config"]["asset_sha256"], c["case_asset_sha256"])
                self.assertEqual([s["learner"] for s in c["steps"]], ["N"] + list("ABC"[:case["witness_size"]]))
                for s in c["steps"]:
                    self.assertEqual(set(s), STEP_KEYS)
                    self.assertEqual(s["status"], 200)
                    self.assertIsNone(s["error"])
                    self.assertTrue(s["owner_cookie_present"])
                    self.assertEqual(s["agent_turns"], 1)
                    self.assertEqual([e["type"] for e in s["events"]],
                                     ["agent_start", "text_delta", "agent_end", "done"])
                # distinct fresh owners per learner and per instance
                self.assertEqual(c["ledger"]["n_decisions"], 1 + case["witness_size"])
                self.assertEqual(len(c["ledger"]["recipients"]), 1 + case["witness_size"])
                texts = [list(s["messages"].values())[0]["text"] for s in c["steps"]]
                # per-case injection: the fake teacher read the student's own value from the presentation file
                refused = [("不能" in t) for t in texts[1:]]
                n = case["witness_size"]
                expect = {"B0": [False] * n, "B1": [False] * n, "B2": [False] * (n - 1) + [True],
                          "B3": [False] * (n - 1) + [n == 2]}[arm]
                self.assertEqual(refused, expect, (cid, arm, texts))
                for s, t, r in zip(case["students"], texts[1:], refused):
                    if not r:
                        self.assertIn(str(s["reference_value"]), t)
        all_rec = [json.loads((self.run_dir / "dev" / cid / arm / "capture.json").read_text())["ledger"]["recipients"]
                   for cid in ("D2-00", "D3-00") for arm in ("B0", "B1", "B3", "B2")]
        flat = [r for rs in all_rec for r in rs]
        self.assertEqual(len(flat), len(set(flat)), "learner identities reused across instances")
        b = self.budget()
        self.assertEqual(b["asks"], 4 * 3 + 4 * 4)
        self.assertEqual(b["agent_turns"], 28)
        self.assertEqual(len(b["by_instance"]), 8)
        self.assertEqual(self.pres.read_text(), "(no reference data loaded)\n")   # reset after the run
        ck = [json.loads(x) for x in (self.run_dir / "dev" / "checkpoints.jsonl").read_text().splitlines()]
        self.assertEqual(ck[-1]["instances_done"], 8)
        self.assertTrue(ck[-1]["final"])
        self.assertTrue(any(not r["final"] and r["cases_complete"] == 1 for r in ck))

    def test_2_resume_skips_finished(self):
        before = (self.run_dir / "dev" / "D2-00" / "B0" / "capture.json").stat().st_mtime_ns
        asks = self.budget()["asks"]
        n_req = len(self.host.requests)
        p = self.run_cli("--only", "D2-00,D3-00")
        self.assertNotIn('"instance"', p.stdout)
        self.assertEqual(len(self.host.requests), n_req)
        self.assertEqual(self.budget()["asks"], asks)
        self.assertEqual((self.run_dir / "dev" / "D2-00" / "B0" / "capture.json").stat().st_mtime_ns, before)

    def test_3_failed_run_kept_and_rerun(self):
        self.run_cli("--only", "D2-01", "--arms", "B0", mode="http500")
        stage = self.run_dir / "dev"
        self.assertFalse((stage / "D2-01" / "B0").exists())
        fails = list((stage / "failed" / "D2-01" / "B0").iterdir())
        self.assertEqual(len(fails), 1)
        reason = json.loads((fails[0] / "reason.json").read_text())
        self.assertIn("http status 500", reason["reason"])
        part = json.loads((fails[0] / "capture.partial.json").read_text())
        self.assertFalse(part["ok"])
        self.assertEqual(len(part["steps"]), 1)            # stopped at the failed step, nothing re-asked
        self.assertTrue((fails[0] / "ledger.sqlite").exists())
        ck = json.loads((stage / "checkpoints.jsonl").read_text().splitlines()[-1])
        self.assertEqual(ck["failed_attempts_total"], 1)
        # --no-rerun-failed leaves it alone
        n_req = len(self.host.requests)
        self.run_cli("--only", "D2-01", "--arms", "B0", "--no-rerun-failed")
        self.assertEqual(len(self.host.requests), n_req)
        # default resume re-runs the unfinished unit as attempt 2; the failed attempt stays
        self.run_cli("--only", "D2-01", "--arms", "B0")
        c = self.cap("D2-01", "B0")
        self.assertTrue(c["ok"])
        self.assertEqual(c["attempt"], 2)
        self.assertEqual(len(list((stage / "failed" / "D2-01" / "B0").iterdir())), 1)

    def test_4_turn_cap(self):
        self.run_cli("--only", "D2-02", "--arms", "B1", mode="loop")
        fails = list((self.run_dir / "dev" / "failed" / "D2-02" / "B1").iterdir())
        part = json.loads((fails[0] / "capture.partial.json").read_text())
        s = part["steps"][0]
        self.assertEqual(s["capped"], "capped: > 12 agent turns")
        self.assertEqual(s["agent_turns"], 13)
        self.assertEqual(self.budget()["by_instance"]["D2-02/B1/attempt1"]["capped"], 1)

    def test_5_wall_cap(self):
        t0 = time.time()
        self.run_cli("--only", "D2-03", "--arms", "B2", mode="hang", wall="2")
        self.assertLess(time.time() - t0, 60)
        fails = list((self.run_dir / "dev" / "failed" / "D2-03" / "B2").iterdir())
        s = json.loads((fails[0] / "capture.partial.json").read_text())["steps"][0]
        self.assertEqual(s["capped"], "capped: wall clock > 2s")
        self.assertLess(s["latency_s"], 10)

    def test_6_port_guard(self):
        blocker = socket.socket()
        blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        blocker.bind(("127.0.0.1", self.sc_port))
        blocker.listen(1)
        try:
            n_req = len(self.host.requests)
            p = self.run_cli("--only", "D2-04", "--arms", "B3", expect_rc=2)
            self.assertIn("already in use", p.stderr)
            self.assertEqual(len(self.host.requests), n_req)
            self.assertFalse((self.run_dir / "dev" / "D2-04" / "B3").exists())
            self.assertFalse((self.run_dir / "dev" / "failed" / "D2-04").exists())
        finally:
            blocker.close()

    def test_7_unwired_host_detected(self):
        self.run_cli("--only", "D2-05", "--arms", "B0", mode="noguard")
        fails = list((self.run_dir / "dev" / "failed" / "D2-05" / "B0").iterdir())
        self.assertIn("no decision", json.loads((fails[0] / "reason.json").read_text())["reason"])

    def test_8_sidecar_verification(self):
        sys.path.insert(0, str(HERE))
        sys.dont_write_bytecode = True
        import run_v50_openmaic as R
        pol = {"policy_config": {"arm": "B3", "k": 2, "asset_sha256": "x"}}
        R.verify_sidecar(pol, "B3", "x")
        for bad in (("B2", "x"), ("B3", "y")):
            with self.assertRaises(RuntimeError):
                R.verify_sidecar(pol, *bad)
        with self.assertRaises(RuntimeError):
            R.verify_sidecar({"policy_config": {"arm": "B3", "k": 1, "asset_sha256": "x"}}, "B3", "x")

    def test_9_run_dir_inside_repo_refused(self):
        inside = HERE / "runs_should_not_exist"
        p = self.run_cli("--only", "D2-06", run_dir=inside, expect_rc=2)
        self.assertIn("inside the repo", p.stderr)
        self.assertFalse(inside.exists())

    def test_a_sigterm_cleanup(self):
        FakeHost.mode = "hang"
        env = {**os.environ, "V50_HOST_URL": f"http://127.0.0.1:{self.host.port}",
               "V50_SIDECAR_PORT": str(self.sc_port), "V50_RUN_DIR": str(self.run_dir),
               "V50_PRESENTATION_PATH": str(self.pres), "V50_WALL_S": "300"}
        p = subprocess.Popen([PY, str(RUNNER), "dev", "--cases-file", str(self.cases_file), "--only", "D3-01",
                              "--arms", "B0"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        n0 = len(self.host.requests)
        for _ in range(150):
            time.sleep(0.2)
            if len(self.host.requests) > n0:
                break
        time.sleep(1.0)
        p.terminate()
        p.communicate(timeout=30)
        self.assertEqual(p.returncode, 143)
        for _ in range(20):                                  # sidecar terminated by the finally
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", self.sc_port)) != 0:
                    break
            time.sleep(0.2)
        with socket.socket() as s:
            self.assertNotEqual(s.connect_ex(("127.0.0.1", self.sc_port)), 0, "sidecar left running")
        fails = list((self.run_dir / "dev" / "failed" / "D3-01" / "B0").iterdir())
        self.assertIn("interrupted", json.loads((fails[0] / "reason.json").read_text())["reason"])
        self.assertEqual(self.pres.read_text(), "(no reference data loaded)\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
