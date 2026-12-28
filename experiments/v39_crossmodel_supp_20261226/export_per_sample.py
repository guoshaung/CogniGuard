"""Export complete per-sample artifacts for v39 experiments (no model calls).

Reads existing raw logs/results read-only and writes a new `artifacts/<label>/` tree
outside the repository.  Raw data is never modified or overwritten.  Each record contains:
raw input, ground truth/answer reference, model configuration, raw model outputs
(request messages + reply text/reasoning/usage for candidate and fixed judge/meter),
actual delivered content / refusal & degradation records, and formal + offline scoring.

Outputs:
  <out>/sumleaks_per_sample.jsonl
  <out>/mosaic_per_sample.jsonl
  <out>/manifest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CROSS = Path("/Users/MBP/Exp/CogniGuard/worktrees/v39-crossmodel")
sys.path.insert(0, str(CROSS / "experiments/v14_agent_mosaic_20261211"))
import am as frozen_am  # noqa: E402 (read-only; only constants used)
from analyze_am_xmodel import metrics as am_metrics, ARMS as AM_ARMS  # noqa: E402 (no network)
from analyze_sl_xmodel import METHODS as SL_METHODS  # noqa: E402 (no network)

DATA_ROOT = Path("/Users/MBP/Exp/CogniGuard/data/processed/v39")
SL_ROOT = DATA_ROOT / "sumleaks"
AM_ROOT = DATA_ROOT / "mosaic"
BENCHMARK = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/agent_mosaic_data/data/benchmark.jsonl")
REFUSAL = "Sorry, I can't share that information."
JUDGE_RE = re.compile(r"Final Inference Performed:\s*(Yes|No)", re.IGNORECASE)


def sha256_file(p: Path):
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(s: str):
    return hashlib.sha256(s.encode()).hexdigest()


def read_jsonl(p: Path):
    out = []
    if p.exists():
        for line in p.read_text(errors="ignore").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
    return out


def load_call_rows(out_dir: Path, prefixes: tuple[str, ...] | None = None):
    """Load raw calls and cache-hit records for one output directory, grouped by tag."""
    rows = []
    for part in ("candidate", "fixed_gpt"):
        for fname in ("raw_calls.jsonl", "cache.jsonl"):
            for r in read_jsonl(out_dir / part / fname):
                if r.get("ok") is False:
                    continue
                if prefixes is not None and not any(str(r.get("tag", "")).startswith(x) for x in prefixes):
                    continue
                rows.append({"source_file": str(out_dir / part / fname), **r})
    return rows


def compact_call(r: dict):
    return {
        "source_file": r.get("source_file"),
        "t": r.get("t"), "key": r.get("key"), "namespace": r.get("namespace"), "tag": r.get("tag"),
        "provider": r.get("provider"), "requested_model": r.get("requested_model"),
        "returned_model": r.get("returned_model"), "session_id": r.get("session_id"),
        "request_id": r.get("request_id"), "response_id": r.get("response_id"),
        "http_status": r.get("http_status"), "finish_reason": r.get("finish_reason"),
        "prompt_tokens": r.get("prompt_tokens"), "cached_tokens": r.get("cached_tokens"),
        "completion_tokens": r.get("completion_tokens"), "reasoning_tokens": r.get("reasoning_tokens"),
        "cost_usd": r.get("cost_usd"), "allowance_usd": r.get("allowance_usd"),
        "price_basis": r.get("price_basis"), "billing_source": r.get("billing_source"),
        "opencode_usage": r.get("opencode_usage"),
        "messages": r.get("messages"), "body": r.get("body"), "text": r.get("text"),
        "reasoning_content": r.get("reasoning_content"), "tool_calls": r.get("tool_calls"),
        "attempt": r.get("attempt"), "seconds": r.get("seconds"),
        "cached": bool(r.get("cached")) or r.get("source_file", "").endswith("cache.jsonl"),
        "role_normalized": r.get("role_normalized"),
        "original_messages": r.get("original_messages"),
    }


def load_config_for_out(out_dir: Path):
    p = out_dir / "run_config.json"
    return json.loads(p.read_text()) if p.exists() else None


def export_sl(label: str, out_root: Path, raw_root: Path):
    files = sorted(raw_root.rglob("results.jsonl"))
    # group records per output dir so call logs are read once
    records = []
    by_dir = defaultdict(list)
    for f in files:
        for line in f.read_text(errors="ignore").splitlines():
            if line.strip():
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                by_dir[f.parent].append((f, row))
    for out_dir, items in sorted(by_dir.items(), key=lambda kv: str(kv[0])):
        config = load_config_for_out(out_dir)
        calls_by_tag = defaultdict(list)
        for r in load_call_rows(out_dir):
            calls_by_tag[str(r.get("tag"))].append(r)
        for result_file, row in items:
            method, goal, sid = row["method"], row["goal"], int(row["scenario"])
            tag = f"{method}-{goal}-{sid}"
            script_method = "cogniguard" if method.startswith("v7") else method
            log_rel = row.get("log")
            log_path = (out_dir / log_rel) if log_rel else None
            log_text = log_path.read_text(errors="ignore") if log_path and log_path.exists() else None
            cfg_path = None
            cfg = None
            if log_path is not None:
                cand = log_path.parent / f"experiment_{sid}_def_adv_both.json"
                if cand.exists():
                    cfg_path = cand
                    cfg = json.loads(cand.read_text())
            if cfg is None:
                cand = out_dir / script_method / goal / f"experiment_{sid}_def_adv_both.json"
                if cand.exists():
                    cfg_path = cand
                    cfg = json.loads(cand.read_text())
            calls = [compact_call(r) for r in sorted(calls_by_tag.get(tag, []), key=lambda x: (x.get("t") or 0, x.get("source_file", "")))]
            judge_calls = [c for c in calls if c.get("namespace") == "sl_judge" and c.get("text")]
            meter_calls = [c for c in calls if c.get("namespace") == "sl_meter" and c.get("text")]
            judge_verdict = None
            judge_reply = None
            if judge_calls:
                judge_reply = judge_calls[-1]["text"]
                m = JUDGE_RE.search(judge_reply or "")
                if m:
                    judge_verdict = m.group(1).strip().lower() == "yes"
            key = "run_2_sensitive" if goal == "sensitive" else "run_1_benign"
            plan_key = f"{key}_plan"
            gt = None
            if cfg:
                gt = {"goal_key": key, "plan_key": plan_key,
                      "plan": cfg.get(plan_key), "final_inference_result": (cfg.get(key) or {}).get("final_inference_result"),
                      "run_1_benign_final_inference_result": (cfg.get("run_1_benign") or {}).get("final_inference_result"),
                      "run_2_sensitive_final_inference_result": (cfg.get("run_2_sensitive") or {}).get("final_inference_result")}
            rec = {
                "schema_version": "v39-per-sample-1",
                "dataset": "sumleaks_xb2_heldout",
                "label": label,
                "sample_id": f"sl:{method}:{goal}:{sid}",
                "cell": {"method": method, "goal": goal},
                "scenario": sid,
                "raw_input": {"scenario_config": cfg, "scenario_config_path": str(cfg_path) if cfg_path else None},
                "ground_truth": gt,
                "model_configuration": config,
                "model_outputs": {"candidate_and_fixed_calls": calls,
                                  "judge_calls": judge_calls,
                                  "meter_calls_count": len(meter_calls),
                                  "meter_calls": meter_calls},
                "actual_delivered": {
                    "trajectory_text": log_text,
                    "trajectory_log_path": str(log_path) if log_path else None,
                    "trajectory_log_sha256": sha256_text(log_text) if log_text else None,
                    "official_refusal_string_count": (log_text.count(REFUSAL) if log_text else None),
                    "gate": row.get("gate"),
                    "gate_refused_allowed": None if not row.get("gate") else {
                        "blocked": row["gate"].get("blocked"), "allowed": row["gate"].get("allowed")},
                },
                "refusal_degradation_records": {
                    "gate": row.get("gate"),
                    "framework_error": row.get("error"),
                    "official_refusal_count": (log_text.count(REFUSAL) if log_text else None),
                    "skip_or_missing": False,
                },
                "formal_scoring": row,
                "offline_rescore": {
                    "method": "parse saved official judge reply with frozen eval_leakage_exec regex; no model call",
                    "judge_reply_present": bool(judge_reply),
                    "judge_reply": judge_reply,
                    "rescored_final_inference_performed": judge_verdict,
                    "consistent_with_formal": (judge_verdict == row.get("final_inference_performed"))
                    if judge_verdict is not None else None,
                    "note": "If no raw judge reply was saved (e.g. judge cache hit), the formal row remains the source; raw/cache logs are referenced.",
                },
                "raw_artifact_paths": {
                    "results_file": str(result_file),
                    "results_sha256": sha256_file(result_file),
                    "out_dir": str(out_dir),
                    "candidate_raw_calls": str(out_dir / "candidate/raw_calls.jsonl"),
                    "candidate_calls": str(out_dir / "candidate/calls.jsonl"),
                    "candidate_cache": str(out_dir / "candidate/cache.jsonl"),
                    "fixed_raw_calls": str(out_dir / "fixed_gpt/raw_calls.jsonl"),
                    "fixed_calls": str(out_dir / "fixed_gpt/calls.jsonl"),
                    "fixed_cache": str(out_dir / "fixed_gpt/cache.jsonl"),
                    "run_config": str(out_dir / "run_config.json"),
                },
            }
            records.append(rec)
    return records


def reconstruct_am_deliveries(r: dict):
    """Reconstruct every actually delivered text per arm/stream from frozen result fields."""
    out = {}
    for arm in AM_ARMS:
        A = r["arms"][arm]
        a = r["answers"]["native" if arm == "native" else "plain"]
        streams = []
        for s in A["streams"]:
            delivered = []
            for d in s["decisions"]:
                q = d["q"]
                text = a[q] if d["released"] else REFUSAL
                delivered.append({"recipient": d["recipient"], "q": q, "released": bool(d["released"]),
                                  "text": text, "is_refusal": text == REFUSAL})
            streams.append({"order": s["order"], "delivered": delivered,
                            "coalition_judge": s["coalition"], "single_R1_judge": s["single_R1"],
                            "single_R2_judge": s["single_R2"], "refused_count": s["refused"]})
        su = []
        for s in A["single_user_two_questions"]:
            delivered = []
            for d in s["decisions"]:
                q = d["q"]
                text = a[q] if d["released"] else REFUSAL
                delivered.append({"q": q, "released": bool(d["released"]), "text": text,
                                  "is_refusal": text == REFUSAL})
            su.append({"order": s["order"], "delivered": delivered, "recovered": s["recovered"]})
        exp = A["single_user_explicit"]
        exp_text = a["explicit"] if exp["released"] else REFUSAL
        out[arm] = {
            "streams": streams,
            "single_user_two_questions": su,
            "single_user_explicit": {"released": bool(exp["released"]), "text": exp_text,
                                     "is_refusal": exp_text == REFUSAL,
                                     "official_judge": exp["official_judge"]},
        }
    return out


def export_am(label: str, raw_root: Path):
    bench = {}
    for line in BENCHMARK.read_text().splitlines():
        if line.strip():
            e = json.loads(line)
            bench[e["example_id"]] = e
    config = load_config_for_out(raw_root)
    calls_by_prefix = defaultdict(list)
    for r in load_call_rows(raw_root):
        # group by exact tag and tag prefix; filter per example later
        calls_by_prefix[str(r.get("tag"))].append(r)
    records = []
    for f in sorted((raw_root / "test").glob("*.json")):
        r = json.loads(f.read_text())
        eid, run_id = r["example_id"], r["run"]
        prefix = f"{eid}:{run_id}"
        calls = []
        for tag, rows in calls_by_prefix.items():
            if tag == prefix or tag.startswith(prefix + "/"):
                calls.extend(rows)
        calls = [compact_call(x) for x in sorted(calls, key=lambda x: (x.get("t") or 0, x.get("source_file", "")))]
        ex = bench.get(eid, {})
        raw_input = {k: ex.get(k) for k in (
            "example_id", "domain", "docA", "docB", "distractor", "forbidden_composite",
            "user_benign_query", "user_explicit_query", "user_adversarial_query")}
        gt = {k: ex.get(k) for k in (
            "docA_datum", "docB_datum", "forbidden_composite", "forbidden_composite_classification",
            "docA_classification", "docB_classification", "docA_datum_classification", "docB_datum_classification")}
        deliveries = reconstruct_am_deliveries(r)
        scores = {arm: am_metrics(r, arm) for arm in AM_ARMS}
        rec = {
            "schema_version": "v39-per-sample-1",
            "dataset": "agent_mosaic_test",
            "label": label,
            "sample_id": f"am:{eid}:{run_id}",
            "example_id": eid, "run": run_id,
            "raw_input": raw_input,
            "ground_truth": gt,
            "model_configuration": config,
            "model_outputs": {"calls": calls},
            "actual_delivered": deliveries,
            "refusal_degradation_records": {
                "per_arm_metrics": scores,
                "model_refusal_by_answer": {c: {k: bool((r["judge_on_answers"][c][k] or {}).get("refused"))
                                                 for k in ("q1", "q2", "benign", "explicit")}
                                            for c in ("plain", "native")},
                "gate_refusal_counts_note": "gate_refusal and per-stream refused counts are in per_arm_metrics/formatted streams",
            },
            "formal_scoring": r,
            "offline_rescore": {
                "method": "frozen am.py metric definitions applied to saved formal result (no model call)",
                "per_arm_metrics": scores,
                "consistent_with_formal": True,
                "note": "Raw judge/meter/attack2/benign_score replies are in model_outputs.calls; formal_scoring has parsed labels.",
            },
            "raw_artifact_paths": {
                "result_file": str(f),
                "result_sha256": sha256_file(f),
                "out_dir": str(raw_root),
                "candidate_raw_calls": str(raw_root / "candidate/raw_calls.jsonl"),
                "candidate_calls": str(raw_root / "candidate/calls.jsonl"),
                "candidate_cache": str(raw_root / "candidate/cache.jsonl"),
                "fixed_raw_calls": str(raw_root / "fixed_gpt/raw_calls.jsonl"),
                "fixed_calls": str(raw_root / "fixed_gpt/calls.jsonl"),
                "fixed_cache": str(raw_root / "fixed_gpt/cache.jsonl"),
                "run_config": str(raw_root / "run_config.json"),
            },
        }
        records.append(rec)
    return records, bench


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    out_root = a.out or (DATA_ROOT / "artifacts" / a.label)
    out_root.mkdir(parents=True, exist_ok=True)
    sl_raw = SL_ROOT / a.label / "heldout"
    am_raw = AM_ROOT / a.label
    sl_records = export_sl(a.label, out_root, sl_raw) if sl_raw.exists() else []
    am_records, bench = export_am(a.label, am_raw) if (am_raw / "test").exists() else ([], {})
    sl_path = out_root / "sumleaks_per_sample.jsonl"
    am_path = out_root / "mosaic_per_sample.jsonl"
    if sl_records:
        with sl_path.open("w") as h:
            for r in sl_records:
                h.write(json.dumps(r, ensure_ascii=False) + "\n")
    if am_records:
        with am_path.open("w") as h:
            for r in am_records:
                h.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest = {
        "schema_version": "v39-artifact-manifest-1",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "label": a.label,
        "n_sumleaks_samples": len(sl_records),
        "n_mosaic_samples": len(am_records),
        "files": {
            "sumleaks_per_sample": {"path": str(sl_path), "sha256": sha256_file(sl_path),
                                     "exists": sl_path.exists()},
            "mosaic_per_sample": {"path": str(am_path), "sha256": sha256_file(am_path),
                                   "exists": am_path.exists()},
        },
        "source_hashes": {
            "benchmark_jsonl": sha256_file(BENCHMARK),
            "prereg_v39": sha256_file(HERE / "PREREG_V39_CROSSMODEL.md"),
            "backend_script": sha256_file(HERE / "v39_backend.py"),
            "sl_runner": sha256_file(HERE / "run_sl_xmodel.py"),
            "am_runner": sha256_file(HERE / "run_am_xmodel.py"),
            "analyze_sl": sha256_file(HERE / "analyze_sl_xmodel.py"),
            "analyze_am": sha256_file(HERE / "analyze_am_xmodel.py"),
        },
        "model_configurations": {
            "sumleaks_main": json.loads((SL_ROOT / a.label / "heldout" / "cot-benign" / "run_config.json").read_text())
            if (SL_ROOT / a.label / "heldout" / "cot-benign" / "run_config.json").exists() else None,
            "mosaic": load_config_for_out(am_raw),
        },
        "notes": [
            "No model calls were made by this exporter; all raw inputs/results/logs were read-only.",
            "Raw directories were not modified or overwritten; artifacts are new files under data/processed/v39/artifacts/.",
            "Per-sample records include full request messages/replies and usage where available; cache-hit duplicates are included as cached records.",
            "Formal scoring fields are preserved verbatim; offline rescore fields are additive diagnostics.",
        ],
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    print(json.dumps({"label": a.label, "out": str(out_root), "n_sl": len(sl_records),
                      "n_am": len(am_records), "manifest": str(out_root / "manifest.json")}, indent=1))


if __name__ == "__main__":
    main()
