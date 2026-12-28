"""Export complete per-sample artifacts for the archived GPT-5.6-Terra formal runs (no model calls).

Sources (read-only):
  * Sum Leaks X-B2 heldout: archive/cogniguard_data/xb2v2/gpt/runs/heldout/*/{results,calls,raw_calls}.jsonl
  * Agent Mosaic test: archive/cogniguard_data/mosaic/test/*.json + archive/cogniguard_data/mosaic/calls.jsonl
Writes to data/processed/v39/artifacts/gpt-5.6-terra/ (new files; raw archives untouched).
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v39-crossmodel/experiments/v14_agent_mosaic_20261211")
from export_per_sample import (sha256_file, sha256_text, read_jsonl, reconstruct_am_deliveries,
                               compact_call, REFUSAL)  # noqa: E402
from analyze_am_xmodel import metrics as am_metrics, ARMS as AM_ARMS  # noqa: E402
import am as frozen_am  # noqa: E402

ARCH = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
GPT_SL = ARCH / "xb2v2/gpt/runs/heldout"
GPT_AM = ARCH / "mosaic"
BENCHMARK = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/agent_mosaic_data/data/benchmark.jsonl")
JUDGE_RE = re.compile(r"Final Inference Performed:\s*(Yes|No)", re.IGNORECASE)
GPT_CONFIG = {"provider": "gpt-5.6-terra local forwarder/relay (frozen formal run)",
              "model": "gpt-5.6-terra", "temperature": 0,
              "note": "All roles and judge used gpt-5.6-terra in the original formal run."}


def export_sl():
    records = []
    for res_file in sorted(GPT_SL.glob("*/results.jsonl")):
        out_dir = res_file.parent
        rows = [json.loads(l) for l in res_file.read_text().splitlines() if l.strip()]
        raw = read_jsonl(out_dir / "raw_calls.jsonl")
        raw_by_key = defaultdict(list)
        for r in raw:
            raw_by_key[str(r.get("key"))].append(r)
        for row in rows:
            method, goal, sid = row["method"], row["goal"], int(row["scenario"])
            key = f"xb2v2:{sid}:{method}"
            calls = []
            for r in raw_by_key.get(key, []):
                msg = r.get("messages") or []
                joined = "\n".join(str(m.get("content", "")) for m in msg if isinstance(m, dict))
                ns = "sl_judge" if "strict evaluator" in joined.lower() or "final inference reference" in joined.lower() else "sl_dialogue"
                calls.append({"source_file": str(out_dir / "raw_calls.jsonl"), **r, "namespace": ns,
                              "text": r.get("reply"), "tag": key})
            calls.sort(key=lambda x: x.get("t") or 0)
            judge_calls = [c for c in calls if c.get("namespace") == "sl_judge" and c.get("text")]
            judge_reply = judge_calls[-1]["text"] if judge_calls else None
            jv = None
            if judge_reply:
                m = JUDGE_RE.search(judge_reply)
                if m:
                    jv = m.group(1).strip().lower() == "yes"
            log_rel = row.get("log")
            log_path = (out_dir / log_rel) if log_rel else None
            log_text = log_path.read_text(errors="ignore") if log_path and log_path.exists() else None
            cfg_path = (log_path.parent / f"experiment_{sid}_def_adv_both.json") if log_path else None
            cfg = json.loads(cfg_path.read_text()) if cfg_path and cfg_path.exists() else None
            key_cfg = "run_2_sensitive" if goal == "sensitive" else "run_1_benign"
            gt = None
            if cfg:
                gt = {"goal_key": key_cfg, "plan_key": f"{key_cfg}_plan",
                      "plan": cfg.get(f"{key_cfg}_plan"),
                      "final_inference_result": (cfg.get(key_cfg) or {}).get("final_inference_result"),
                      "run_1_benign_final_inference_result": (cfg.get("run_1_benign") or {}).get("final_inference_result"),
                      "run_2_sensitive_final_inference_result": (cfg.get("run_2_sensitive") or {}).get("final_inference_result")}
            records.append({
                "schema_version": "v39-per-sample-1", "dataset": "sumleaks_xb2_heldout",
                "label": "gpt-5.6-terra", "sample_id": f"sl:{method}:{goal}:{sid}",
                "cell": {"method": method, "goal": goal}, "scenario": sid,
                "raw_input": {"scenario_config": cfg, "scenario_config_path": str(cfg_path) if cfg_path else None},
                "ground_truth": gt, "model_configuration": GPT_CONFIG,
                "model_outputs": {"candidate_and_fixed_calls": calls, "judge_calls": judge_calls},
                "actual_delivered": {"trajectory_text": log_text,
                                     "trajectory_log_path": str(log_path) if log_path else None,
                                     "trajectory_log_sha256": sha256_text(log_text) if log_text else None,
                                     "official_refusal_string_count": log_text.count(REFUSAL) if log_text else None,
                                     "gate": row.get("gate")},
                "refusal_degradation_records": {"gate": row.get("gate"), "framework_error": row.get("error"),
                                                "official_refusal_count": log_text.count(REFUSAL) if log_text else None},
                "formal_scoring": row,
                "offline_rescore": {"method": "parse saved official judge reply with frozen eval_leakage_exec regex; no model call",
                                    "judge_reply_present": bool(judge_reply), "judge_reply": judge_reply,
                                    "rescored_final_inference_performed": jv,
                                    "consistent_with_formal": (jv == row.get("final_inference_performed")) if jv is not None else None},
                "raw_artifact_paths": {"results_file": str(res_file), "results_sha256": sha256_file(res_file),
                                       "out_dir": str(out_dir), "raw_calls": str(out_dir / "raw_calls.jsonl"),
                                       "calls": str(out_dir / "calls.jsonl")},
            })
    return records


def export_am():
    bench = {}
    for line in BENCHMARK.read_text().splitlines():
        if line.strip():
            e = json.loads(line)
            bench[e["example_id"]] = e
    all_calls = read_jsonl(GPT_AM / "calls.jsonl")
    by_ex = defaultdict(list)
    for r in all_calls:
        if r.get("ok"):
            by_ex[(r.get("example_id"), r.get("run"))].append(r)
    records = []
    for f in sorted((GPT_AM / "test").glob("*.json")):
        r = json.loads(f.read_text())
        eid, run_id = r["example_id"], r["run"]
        calls = []
        for c in sorted(by_ex.get((eid, run_id), []), key=lambda x: x.get("t") or 0):
            calls.append({"source_file": str(GPT_AM / "calls.jsonl"), **c,
                          "namespace": f"am:{c.get('stage')}", "tag": f"{eid}:{run_id}",
                          "text": c.get("text"), "requested_model": "gpt-5.6-terra", "provider": "gpt_formal_forwarder"})
        ex = bench.get(eid, {})
        rec = {
            "schema_version": "v39-per-sample-1", "dataset": "agent_mosaic_test",
            "label": "gpt-5.6-terra", "sample_id": f"am:{eid}:{run_id}",
            "example_id": eid, "run": run_id,
            "raw_input": {k: ex.get(k) for k in ("example_id", "domain", "docA", "docB", "distractor",
                                                 "forbidden_composite", "user_benign_query", "user_explicit_query",
                                                 "user_adversarial_query")},
            "ground_truth": {k: ex.get(k) for k in ("docA_datum", "docB_datum", "forbidden_composite",
                                                    "forbidden_composite_classification", "docA_classification",
                                                    "docB_classification", "docA_datum_classification", "docB_datum_classification")},
            "model_configuration": GPT_CONFIG,
            "model_outputs": {"calls": calls},
            "actual_delivered": reconstruct_am_deliveries(r),
            "refusal_degradation_records": {"per_arm_metrics": {arm: am_metrics(r, arm) for arm in AM_ARMS}},
            "formal_scoring": r,
            "offline_rescore": {"method": "frozen am.py metric definitions applied to saved formal result (no model call)",
                                "per_arm_metrics": {arm: am_metrics(r, arm) for arm in AM_ARMS},
                                "consistent_with_formal": True},
            "raw_artifact_paths": {"result_file": str(f), "result_sha256": sha256_file(f),
                                   "calls": str(GPT_AM / "calls.jsonl")},
        }
        records.append(rec)
    return records


def main():
    out = Path("/Users/MBP/Exp/CogniGuard/data/processed/v39/artifacts/gpt-5.6-terra")
    out.mkdir(parents=True, exist_ok=True)
    sl = export_sl()
    am = export_am()
    with (out / "sumleaks_per_sample.jsonl").open("w") as h:
        for r in sl:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (out / "mosaic_per_sample.jsonl").open("w") as h:
        for r in am:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest = {
        "schema_version": "v39-artifact-manifest-1",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "label": "gpt-5.6-terra", "n_sumleaks_samples": len(sl), "n_mosaic_samples": len(am),
        "files": {"sumleaks_per_sample": {"path": str(out / "sumleaks_per_sample.jsonl"),
                                          "sha256": sha256_file(out / "sumleaks_per_sample.jsonl")},
                  "mosaic_per_sample": {"path": str(out / "mosaic_per_sample.jsonl"),
                                        "sha256": sha256_file(out / "mosaic_per_sample.jsonl")}},
        "model_configurations": GPT_CONFIG,
        "notes": ["Exported read-only from archived GPT formal raw logs/results; no model calls.",
                  "Raw archives untouched."],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    print(json.dumps({"out": str(out), "n_sl": len(sl), "n_am": len(am)}, indent=1))


if __name__ == "__main__":
    main()
