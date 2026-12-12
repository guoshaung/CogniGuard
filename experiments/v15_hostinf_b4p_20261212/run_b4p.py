"""X-HOSTINF addendum B4P driver.   run_b4p.py <smoke_b4p|addendum_b4p> [--only S-C,S-P] [--reps 20]

Wraps the frozen driver: every instance is ``run_hostinf.run_instance(out, "B4", scen, rep, host_id)`` (accounts
first, fresh secret seed, same learner client, same schedule, same host), with one substitution: the sidecar process
is ``experiments.v15_hostinf_b4p_20261212.sidecar_b4p`` (B4 + frozen switch no_comb) instead of
``cogniguard.integrations.e2e_sidecar.server``; its command-line arguments are the ones the frozen driver builds for
arm B4.  ``variant.json`` in each instance directory records the variant (capture.json keeps the frozen driver's
format; its policy block carries policy_id cgc-e2e/B4P).
Raw data: archive/cogniguard_data/hostinf/runs/<stage>/<scenario>/B4P_k2/rep<r>/ (outside the repository).
Stops: the frozen stop rules (STOP_HOSTINF, STOP_ALL, failure rate > 10% after >= 20 calls of this stage) plus
this item's spend cap: forwarder cost of tags <stage>/... above CAP_USD (smoke and addendum counted together).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v9_host_infer_20261208 import run_hostinf as RH  # noqa: E402

SIDECAR_MODULE = "experiments.v15_hostinf_b4p_20261212.sidecar_b4p"
STAGES = ("smoke_b4p", "addendum_b4p")
CAP_USD = 5.0
ARM_DIR = "B4P"


def start_sidecar_b4p(arm, out: Path, token_file: Path, host_id: str, recipients=None, seed_file=None):
    """Frozen run_hostinf.start_sidecar for arm B4, with the sidecar module replaced."""
    assert arm == "B4"
    cmd = [RH.PY, "-m", SIDECAR_MODULE, "--arm", "B4", "--k", str(RH.K), "--asset", str(RH.ASSET),
           "--db", str(out / "ledger.sqlite"), "--port", str(RH.SIDECAR_PORT), "--host-id", host_id,
           "--registration", "value", "--admin-token-file", str(token_file), "--record-candidates",
           "--boundary", "--recipients", ",".join(recipients), "--b4-seed-file", str(seed_file)]
    p = subprocess.Popen(cmd, cwd=ROOT, stdout=open(out / "sidecar.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            RH.http_json(f"http://127.0.0.1:{RH.SIDECAR_PORT}/v1/health")
            pol = RH.http_json(f"http://127.0.0.1:{RH.SIDECAR_PORT}/v1/policy")
            if pol["policy_id"] != "cgc-e2e/B4P" or pol["policy_config"]["b4"].get("flags") != ["no_comb"]:
                p.kill()
                raise RuntimeError(f"sidecar is not B4P: {pol['policy_id']}")
            return p
        except RuntimeError:
            raise
        except Exception:
            if p.poll() is not None:
                raise RuntimeError("sidecar exited: " + (out / "sidecar.log").read_text()[-500:])
            time.sleep(0.2)
    p.kill()
    raise RuntimeError("sidecar did not start")


def spend(prefixes) -> tuple[int, float]:
    fw = RH.DATA / "forwarder" / "raw_calls.jsonl"
    if not fw.exists():
        return 0, 0.0
    cs = [json.loads(l) for l in fw.read_text().splitlines() if l.strip()]
    cs = [c for c in cs if any(str(c.get("tag", "")).startswith(p + "/") for p in prefixes)]
    return len(cs), sum(c.get("cost_usd", 0) or 0 for c in cs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=STAGES)
    ap.add_argument("--only", default="S-C,S-P")
    ap.add_argument("--reps", type=int, default=20)
    a = ap.parse_args()
    RH.start_sidecar = start_sidecar_b4p                         # the only substitution
    host_id = RH.host_identity()
    print(json.dumps({"host_id": host_id}), flush=True)
    scens = a.only.split(",")
    for s in scens:
        assert s in ("S-C", "S-P"), "B4P new runs are S-C and S-P only (S-J, S0 reuse B4)"
    base = RH.DATA / "runs" / a.stage
    for rep in range(a.reps):
        for scen in scens:
            out = base / scen / f"{ARM_DIR}_k{RH.K}" / f"rep{rep}"
            if (out / "capture.json").exists():
                continue
            why = RH.stop_reason(a.stage)
            n, usd = spend(STAGES)
            if not why and usd > CAP_USD:
                why = f"B4P spend cap: {usd:.3f} > {CAP_USD} USD over {n} calls"
            if why:
                print(json.dumps({"stopped": why, "next": str(out.relative_to(RH.DATA))}), flush=True)
                return
            t0 = time.time()
            (RH.DATA / "forwarder" / "current_tag.txt").write_text(f"{a.stage}/{scen}/{ARM_DIR}_k{RH.K}/rep{rep}")
            out.mkdir(parents=True, exist_ok=True)
            (out / "variant.json").write_text(json.dumps({"arm": "B4P", "base_arm": "B4", "flags": ["no_comb"],
                                                          "sidecar_module": SIDECAR_MODULE}))
            RH.run_instance(out, "B4", scen, rep, host_id)
            print(json.dumps({"done": str(out.relative_to(RH.DATA)), "s": round(time.time() - t0, 1),
                              "b4p_usd": round(spend(STAGES)[1], 4)}), flush=True)


if __name__ == "__main__":
    main()
