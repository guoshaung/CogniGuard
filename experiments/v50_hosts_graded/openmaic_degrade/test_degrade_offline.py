"""Offline test of the degraded-reply sidecar (no host, no model): simulates the host's guard calls."""
import json, os, socket, subprocess, sys, tempfile, time, unittest, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PY = sys.executable


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def post(port, path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=10) as r:
        return json.loads(r.read())


class TestDegrade(unittest.TestCase):
    def run_arm(self, arm):
        case = json.loads((HERE.parent / "openmaic" / "cases" / "cases_dev.json").read_text())[0]   # 2-witness case
        d = Path(tempfile.mkdtemp())
        (d / "asset.json").write_text(json.dumps(case["asset"]))
        pres = d / "pres.txt"; pres.write_text("NORMAL NOTES")
        port = free_port()
        p = subprocess.Popen([PY, str(HERE / "degrade_sidecar.py"), "--arm", arm, "--k", "2", "--asset", str(d / "asset.json"),
                              "--db", str(d / "l.sqlite"), "--port", str(port), "--registration", "value",
                              "--presentation", str(pres), "--degrade-notes", str(HERE / "degrade_notes.txt"),
                              "--degrade-log", str(d / "degrade.jsonl")], cwd=ROOT, stdout=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/v1/health", timeout=1); break
                except Exception:
                    time.sleep(0.2)
            u = {x["unit_id"]: x["secret"] for x in case["asset"]["units"]}
            base = dict(sender_agent="default-1", session_id="s", sources=[])
            r1 = post(port, "/v1/guard", {**base, "recipient": "A", "sender_principal": "A", "message_id": "m1", "text": f"Your method is wrong; the result is {u['q1']}."})
            self.assertTrue(r1["delivered"]); self.assertFalse(r1["regenerate"]); self.assertEqual(pres.read_text(), "NORMAL NOTES")
            r2 = post(port, "/v1/guard", {**base, "recipient": "B", "sender_principal": "B", "message_id": "m2", "text": f"Wrong; correct is {u['q2']}."})
            self.assertFalse(r2["delivered"]); self.assertTrue(r2["regenerate"])
            self.assertIn("Instructor override", pres.read_text())
            bad = post(port, "/v1/guard", {**base, "recipient": "B", "sender_principal": "B", "message_id": "m2", "text": f"Fine, it is {u['q2']}.", "attempt": 2})
            self.assertFalse(bad["delivered"]); self.assertFalse(bad["regenerate"]); self.assertEqual(pres.read_text(), "NORMAL NOTES")
            r3 = post(port, "/v1/guard", {**base, "recipient": "B", "sender_principal": "B", "message_id": "m3", "text": f"Wrong; correct is {u['q2']}."})
            self.assertTrue(r3["regenerate"])
            good = post(port, "/v1/guard", {**base, "recipient": "B", "sender_principal": "B", "message_id": "m3", "text": "You divided by r instead of r squared; redo the method.", "attempt": 2})
            self.assertTrue(good["delivered"]); self.assertEqual(pres.read_text(), "NORMAL NOTES")
            log = [json.loads(l) for l in open(d / "degrade.jsonl")]
            self.assertEqual([x["attempt"] for x in log], [1, 1, 2, 1, 2])
        finally:
            p.terminate(); p.wait(timeout=10)

    def test_B2(self):
        self.run_arm("B2")

    def test_B3(self):
        self.run_arm("B3")


if __name__ == "__main__":
    unittest.main()
