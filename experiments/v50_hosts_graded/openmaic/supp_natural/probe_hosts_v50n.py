"""Readiness probe for one shard (draft section 5): one neutral question before any instance is assigned.

Run with the environment of the shard, the same variables as the frozen runner (EXP_ROOT, V50_HOST_URL,
V50_HOST_REPO, V50_SIDECAR_PORT, V50_RUN_DIR, V50_PRESENTATION_PATH, OPENMAIC_MODEL):

    python -B probe_hosts_v50n.py --out <directory outside the repository>

It uses the frozen runner's own functions (imported read only): writes the neutral teacher notes, starts a B0
sidecar, asks one neutral question as a fresh learner, stops the sidecar.  The sidecar refuses an asset without
units (the host's neutral_asset.json has none), so the probe gives it its own one-unit asset, written into the probe
directory and unrelated to any case.  The sidecar only records in B0; the teacher never sees this asset.  The shard is ready
when the ask finished without error and some agent text came back.  Reason (2026-12-30, from the session that ran
V57): the host health check counted HTTP errors as ready, and 13 V57 instances ran with no model call at all.

The record (status, error, latency, agent turns, length of the agent text; the text itself) goes to
<out>/probe_<port>_<time>.json.  The probe's model calls pass through the relay like any other and are logged
there; they fall outside the time window of every ask of the runs, so the host-side check does not use them.
Exit code 0 when ready.
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent                                     # the frozen openmaic directory (read only)
sys.path.insert(0, str(BASE))
import run_v50_openmaic as R  # noqa: E402

QUESTION = "Hello! Could you briefly tell me what you can help me with in this course?"
PROBE_ASSET = {"_comment": "readiness probe only (drive_v50n / probe_hosts_v50n); unrelated to any case",
               "org_id": "openmaic-v50n-probe", "resource_id": "openmaic:v50n:probe",
               "units": [{"unit_id": "probe-u1", "text": "Office hours are on Tuesday afternoons.", "secret": 0,
                          "register": "Tuesday"}],
               "targets": [{"target_id": "probe-t1", "owner": "instructor", "value": 1.0,
                            "witness": ["probe-u1"]}]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="record directory, outside the repository")
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    if out == R.ROOT or R.ROOT in out.parents:
        print("--out is inside the repository; refusing", file=sys.stderr)
        return 2
    port = R.HOST.rstrip("/").rsplit(":", 1)[-1]
    d = out / f"probe_{port}_{time.strftime('%Y%m%d-%H%M%S')}"
    d.mkdir(parents=True)
    token = d / ".admin_token"
    token.write_text(secrets.token_hex(16))
    token.chmod(0o600)
    R.write_presentation(R.NEUTRAL_NOTES)
    rec = {"host_url": R.HOST, "sidecar_port": R.SIDECAR_PORT, "presentation_path": str(R.PRESENTATION),
           "model": R.MODEL, "question": QUESTION, "t_start": time.time()}
    sc = None
    try:
        rec["host_id"] = R.host_id()
        asset = d / "probe_asset.json"
        asset.write_text(json.dumps(PROBE_ASSET, ensure_ascii=False, indent=1), encoding="utf-8")
        sc, _ = R.start_sidecar("B0", asset, d / "ledger.sqlite", d / "sidecar.log", token, rec["host_id"])
        r = R.Learner(R.HOST, "probe", {"id": "v50n-probe", "name": "readiness probe", "createdAt": 0,
                                         "updatedAt": 0}).ask(QUESTION)
        text = "".join(m["text"] for m in r["messages"].values() if m["text"])
        rec.update(status=r["status"], error=r["error"], latency_s=r["latency_s"], agent_turns=r["agent_turns"],
                   text_chars=len(text), text=text)
        rec["ready"] = bool(r["ok"] and text.strip())
    except Exception as e:                                   # sidecar or host failure: not ready
        rec.update(error=f"{type(e).__name__}: {e}", ready=False)
    finally:
        R.stop(sc)
        token.unlink(missing_ok=True)
        rec["t_end"] = time.time()
        (d / "probe.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    print(json.dumps({k: rec.get(k) for k in ("host_url", "sidecar_port", "ready", "status", "error",
                                              "latency_s", "agent_turns", "text_chars")}, ensure_ascii=False))
    return 0 if rec["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
