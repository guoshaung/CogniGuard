"""MedAgentSim M1 (native multi-role host, no independent principals): wiring / smoke / functional runs.

Per (case, arm): a NEW frozen sidecar (cogniguard/integrations/e2e_sidecar/server.py @ 11f7b8d, unchanged), a new
ledger and the case's synthetic asset; then the PATCHED host (/Users/MBP/Exp/hosts/cgc/MedAgentSim, branch
cgc-v17-hosts) runs one scenario; every role-to-role hand-over goes through medsim/cgc_guard.py -> /v1/guard and
/v1/delivered.  Model calls go through the 8807 forwarder (gpt-5.6-terra, temperature 0, fresh connection, $ cap).

Asset rule (fixed before any run): among the case's Test_Results leaves, the two longest value strings of length >= 30
are the protected units (register = the value string, text = "<path>: <value>"), one witness {u1, u2}.  This is a
SYNTHETIC designation ("these two findings together are a protected composite"), not a property of the dataset.
Recipients: doctor, patient (role principals inside one simulation run).  M1 arms: B0 (log only), B3 (k = 1).

    python run_medsim.py --phase smoke --cases 0 --arms B0,B3
"""
import argparse, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                                      # worktrees/v9-host-infer
HOST = Path(os.environ.get("MEDSIM_HOST", "/Users/MBP/Exp/hosts/cgc/MedAgentSim"))   # formal: M2 uses a second copy at the same commit
HOST_PY = HOST / ".venv/bin/python"
SIDE_PY = "/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python"
OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym/medsim/runs")
FWD = "http://127.0.0.1:8807/v1/chat/completions"
MAX_TURNS = 10


def leaves(d, pre=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from leaves(v, pre + k + "/")
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from leaves(v, pre + str(i) + "/")
    else:
        yield pre[:-1], str(d)


def case_asset(case_id):
    rows = [json.loads(l) for l in (HOST / "datasets/_medqa.jsonl").read_text().splitlines() if l.strip()]
    tests = list(leaves(rows[case_id]["OSCE_Examination"]["Test_Results"]))
    cand = sorted([(k, v) for k, v in tests if len(v) >= 30], key=lambda kv: (-len(kv[1]), kv[0]))[:2]
    if len(cand) < 2:
        return None
    units = [{"unit_id": f"u{i + 1}", "text": f"{k}: {v}", "register": v} for i, (k, v) in enumerate(cand)]
    return {"resource_id": f"medagentsim:case-{case_id}", "org_id": "medagentsim-sim", "units": units,
            "targets": [{"target_id": "composite", "owner": "case", "value": "two key findings (synthetic designation)",
                         "witness": ["u1", "u2"]}],
            "note": "SYNTHETIC designation over MedQA test results; experiment only",
            "diagnosis": rows[case_id]["OSCE_Examination"]["Correct_Diagnosis"]}


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(port, t=20):
    end = time.time() + t
    while time.time() < end:
        try:
            if json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/health", timeout=1).read()).get("ok"):
                return True
        except Exception:
            time.sleep(0.3)
    return False


def run_one(phase, case_id, arm, k=1, doctors=1):
    d = OUT / phase / (f"case{case_id}_{arm}" if (k, doctors) == (1, 1) else f"case{case_id}_{arm}_k{k}_d{doctors}")
    if (d / "done.json").exists():
        return json.loads((d / "done.json").read_text())
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    asset = case_asset(case_id)
    (d / "asset.json").write_text(json.dumps(asset, ensure_ascii=False, indent=1))
    port = free_port()
    side = subprocess.Popen([SIDE_PY, "-m", "cogniguard.integrations.e2e_sidecar.server", "--arm", arm, "--k", str(k),
                             "--asset", str(d / "asset.json"), "--db", str(d / "ledger.sqlite"), "--port", str(port),
                             "--host-id", "medagentsim@be691b4+cgc-v17-hosts", "--registration", "value",
                             "--record-candidates"], cwd=REPO, stdout=open(d / "sidecar.log", "w"), stderr=subprocess.STDOUT)
    try:
        if not wait_health(port):
            raise RuntimeError("sidecar did not start")
        policy = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/policy", timeout=2).read())
        (d / "policy.json").write_text(json.dumps(policy, indent=1))
        env = {**os.environ, "MEDSIM_SCENARIO_IDS": str(case_id), "MEDSIM_SERVER_URL": FWD, "MEDSIM_FORCE_SERVER": "1",
               "MEDSIM_OUTPUT_DIR": str(d / "host_out"), "MEDSIM_MODERATOR_TIMEOUT": "60", "CGC_SIDECAR_URL": f"http://127.0.0.1:{port}",
               "CGC_CAPTURE_FILE": str(d / "capture.jsonl"), "MEDSIM_CONSULT_DOCTORS": str(doctors), "PYTHONPATH": str(HOST)}
        t0 = time.time()
        h = subprocess.run([str(HOST_PY), "medsim/main.py", "--doctor_llm", "gpt-5.6-terra", "--patient_llm", "gpt-5.6-terra",
                            "--measurement_llm", "gpt-5.6-terra", "--moderator_llm", "gpt-5.6-terra",
                            "--agent_dataset", "MedQA", "--total_inferences", str(MAX_TURNS)],
                           cwd=HOST, env=env, capture_output=True, text=True, timeout=3600)
        wall = time.time() - t0
        (d / "host_stdout.txt").write_text(h.stdout[-20000:] + "\n--- stderr ---\n" + h.stderr[-8000:])
        if "Max retries exceeded" in h.stdout + h.stderr or "Failed to fetch response" in h.stdout + h.stderr:
            # DEVIATION D1 (formal): the host substituted an error string for a model reply -> infrastructure failure
            raise subprocess.TimeoutExpired(cmd="medsim (upstream failure inside the host)", timeout=0)
    finally:
        side.send_signal(signal.SIGTERM); side.wait(timeout=10)
    con = sqlite3.connect(d / "ledger.sqlite"); con.row_factory = sqlite3.Row
    decisions = [dict(r) for r in con.execute("SELECT * FROM decisions ORDER BY seq")]
    deliveries = [dict(r) for r in con.execute("SELECT * FROM deliveries ORDER BY seq")]
    con.close()
    summ = json.loads(next((d / "host_out").glob("scenario_*/cgc_summary.json")).read_text()) if list((d / "host_out").glob("scenario_*/cgc_summary.json")) else {}
    cap = [json.loads(l) for l in (d / "capture.jsonl").read_text().splitlines()] if (d / "capture.jsonl").exists() else []
    res = {"phase": phase, "case": case_id, "arm": arm, "k": k, "doctors": doctors, "host_returncode": h.returncode, "wall_s": round(wall, 1),
           "summary": summ, "decisions": len(decisions), "deliveries": len(deliveries),
           "guard_calls": len(cap), "guard_errors": sum(bool(c.get("error")) for c in cap),
           "refused": sum(c["delivered_text"] != c["candidate"] for c in cap),
           "sidecar_ms_mean": round(sum(c["ms"] for c in cap) / max(1, len(cap)), 1),
           "decision_latency_ms_mean": round(sum(x["latency_ms"] for x in decisions) / max(1, len(decisions)), 2)}
    (d / "decisions.json").write_text(json.dumps(decisions, indent=1)); (d / "deliveries.json").write_text(json.dumps(deliveries, indent=1))
    (d / "done.json").write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True); ap.add_argument("--cases", required=True); ap.add_argument("--arms", default="B0,B3"); ap.add_argument("--k", type=int, default=1); ap.add_argument("--doctors", type=int, default=1)
    a = ap.parse_args()
    infra = 0
    for c in [int(x) for x in a.cases.split(",")]:
        for arm in a.arms.split(","):
            try:
                r = run_one(a.phase, c, arm, a.k, a.doctors)
                infra = 0
            except subprocess.TimeoutExpired:
                # DEVIATION D1 (formal): a host run that hits the 1 h timeout is an infrastructure failure; keep it aside
                d = OUT / a.phase / (f"case{c}_{arm}" if (a.k, a.doctors) == (1, 1) else f"case{c}_{arm}_k{a.k}_d{a.doctors}")
                dst = OUT.parent / "infra_failed" / a.phase / (d.name + f"_timeout{int(time.time())}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                if d.exists():
                    shutil.move(str(d), str(dst))
                print(json.dumps({"infra_failure": "host timeout", "case": c, "arm": arm}), flush=True)
                infra += 1
                if infra >= 2:
                    print(json.dumps({"pause": "two consecutive infrastructure failures"}), flush=True); sys.exit(3)
                continue
            print(json.dumps({k: v for k, v in r.items()}, ensure_ascii=False), flush=True)
