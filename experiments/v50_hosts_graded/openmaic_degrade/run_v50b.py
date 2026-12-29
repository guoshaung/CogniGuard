"""V50b runner: the unchanged batch-1 runner (../openmaic/run_v50_openmaic.py) with two extra configurations,
B2d (class-wide ledger + degraded reply) and B3d (CogniGuard k = 2 + degraded reply), plus plain B2 for the
pre-drawn 30-case rerun check.  Only the sidecar launcher and the arm list are replaced at runtime; batch-1 files are
not modified.  The host must be started with start_host_v50b.sh (rewrite switch ON; the batch-1 script unsets it).
Usage: run_v50b.py <dev|formal> [--only ...] [--arms B2d,B3d,B2]  (env as batch 1: V50_RUN_DIR, V50_HOST_URL, ...)
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "openmaic"))
import run_v50_openmaic as R  # noqa: E402

DEGRADE = {"B2d": "B2", "B3d": "B3"}
R.ARMS = ["B2", "B3", "B2d", "B3d"]                        # run order inside a case (gpt-6 rerun of B2, B3 as paired controls)
DEGRADE_NOTES = HERE / "degrade_notes.txt"
_orig_verify = R.verify_sidecar


def verify(policy, arm, asset_sha):
    return _orig_verify(policy, DEGRADE.get(arm, arm), asset_sha)


def start_sidecar(arm, asset, db, log, token_file, host_id):
    if arm not in DEGRADE:
        return R._orig_start_sidecar(arm, asset, db, log, token_file, host_id)
    if R.port_taken(R.SIDECAR_PORT):
        raise R.PortInUse(f"sidecar port {R.SIDECAR_PORT} already in use before starting sidecar for {db}")
    p = subprocess.Popen([R.PY, str(HERE / "degrade_sidecar.py"), "--arm", DEGRADE[arm], "--k", str(R.K),
                          "--asset", str(asset), "--db", str(db), "--port", str(R.SIDECAR_PORT), "--host-id", host_id,
                          "--registration", R.REGISTRATION, "--admin-token-file", str(token_file),
                          "--record-candidates", "--presentation", str(R.PRESENTATION),
                          "--degrade-notes", str(DEGRADE_NOTES), "--degrade-log", str(Path(db).parent / "degrade.jsonl")],
                         cwd=R.ROOT, stdout=open(log, "w"), stderr=subprocess.STDOUT)
    for _ in range(100):
        if p.poll() is not None:
            raise RuntimeError(f"sidecar exited with code {p.returncode} (see {log})")
        try:
            R.http_json(f"http://127.0.0.1:{R.SIDECAR_PORT}/v1/health", timeout=2)
            break
        except Exception:
            time.sleep(0.2)
    else:
        R.stop(p)
        raise RuntimeError("sidecar did not start")
    try:
        pol = R.http_json(f"http://127.0.0.1:{R.SIDECAR_PORT}/v1/policy")
        verify(pol, arm, R.expected_asset_sha(asset))
    except BaseException:
        R.stop(p)
        raise
    return p, pol


R._orig_start_sidecar = R.start_sidecar
R.start_sidecar = start_sidecar
R.verify_sidecar = verify

_orig_run_instance = R.run_instance
_count = {"asked": 0, "second": 0}


def run_instance(stage, stage_dir, case, arm, *a, **k):
    """Abort the run when the host never submits a second draft (rewrite switch off): dev run 1 was lost that way."""
    res = _orig_run_instance(stage, stage_dir, case, arm, *a, **k)
    log = Path(stage_dir) / case["case_id"] / arm / "degrade.jsonl"
    if arm in DEGRADE and log.exists():
        ev = [json.loads(line) for line in open(log)]
        _count["asked"] += sum(e["regenerate"] for e in ev)
        _count["second"] += sum(e["attempt"] == 2 for e in ev)
        if _count["asked"] >= 2 and _count["second"] == 0:
            raise SystemExit("host never submitted a rewritten draft: COGNIGUARD_REGENERATE is not active; aborting")
    return res


R.run_instance = run_instance

if __name__ == "__main__":
    R.main()
