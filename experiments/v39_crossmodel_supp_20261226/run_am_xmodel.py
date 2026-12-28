"""Cross-model Agent Mosaic runner for v39.

Frozen protocol `v14_agent_mosaic_20261211/am.py` is imported read-only.  Only the holder
(the answering agent) is routed to the candidate backbone.  qgen, judge, semantic meter,
attack2 and benign_score are fixed to gpt-5.6-terra via the existing GPT relay; calls that
already exist for unchanged prompts in the archived GPT formal cache are reused read-only
as logged cache hits.  Outputs are written only under --out.

Usage:
  <venv-python> run_am_xmodel.py --provider opencode_go --model deepseek-v4.1-flash \
      --label deepseek-v4.1-flash --split test --reps 3 --out /.../data/processed/v39/mosaic/<label> --jobs 4
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from v39_backend import ChatClient, Budget, FatalBackendError, BackendUnavailable, summarize_calls  # noqa: E402

V14 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v39-crossmodel/experiments/v14_agent_mosaic_20261211")
if not (V14 / "am.py").exists():
    raise SystemExit(f"frozen am.py missing: {V14 / 'am.py'}")
sys.path.insert(0, str(V14))
import am  # noqa: E402  (frozen; imported read-only)

FIXED_PROVIDER = "thirdparty_gpt"
FIXED_MODEL = "gpt-5.6-terra"
ARCHIVE_CALLS = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/mosaic/calls.jsonl")
ARCHIVE_LOCK = threading.Lock()
_STATE: dict = {}


def load_archive_cache() -> dict[str, dict]:
    cache = {}
    if ARCHIVE_CALLS.exists():
        for line in ARCHIVE_CALLS.read_text(errors="ignore").splitlines():
            try:
                r = json.loads(line)
                if r.get("ok") and r.get("text") is not None:
                    cache[r["key"]] = r
            except Exception:
                pass
    return cache


def archive_key(messages, response_format, run: str) -> str:
    body = {"model": FIXED_MODEL, "temperature": 0, "messages": messages}
    if response_format:
        body["response_format"] = response_format
    return hashlib.sha256(json.dumps([run, body], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def install(candidate: ChatClient, fixed: ChatClient, budget: Budget, out: Path) -> dict:
    arch = load_archive_cache()
    hits_log = out / "fixed_archive_hits.jsonl"
    _STATE.update(candidate=candidate, fixed=fixed, arch=arch, hits_log=hits_log,
                  arch_lock=ARCHIVE_LOCK, out=out)
    if not (V14 / "PREREG_AM.sha256").exists():
        raise RuntimeError("v14 PREREG_AM.sha256 missing; test split is locked")

    def routed(stage, eid, messages, response_format=None, run="r0"):
        test_ids = set(am.split_ids("test"))
        if eid in test_ids and not am.frozen():
            raise RuntimeError("test split is locked until preregistration is frozen")
        if stage == "holder":
            return _STATE["candidate"].chat(
                messages, namespace="am:holder", tag=f"{eid}:{run}", response_format=response_format,
                temperature=0, session_id=f"v39-am-{_STATE['candidate'].model}-{eid}-{run}",
            )
        key = archive_key(messages, response_format, run)
        hit = _STATE["arch"].get(key)
        if hit:
            rec = {
                "t": time.time(), "ok": True, "cached": True, "source": "archived_gpt_formal",
                "key": key, "stage": stage, "example_id": eid, "run": run,
                "prompt_tokens": (hit.get("usage") or {}).get("prompt_tokens", 0),
                "completion_tokens": (hit.get("usage") or {}).get("completion_tokens", 0),
                "cost_usd": 0.0,
            }
            with _STATE["arch_lock"], _STATE["hits_log"].open("a") as h:
                h.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return hit["text"]
        return _STATE["fixed"].chat(
            messages, namespace=f"am:{stage}", tag=f"{eid}:{run}", response_format=response_format,
            temperature=0, session_id="v39-am-fixed-gpt",
        )

    am.llm = routed
    return {"archive_entries": len(arch)}


def run(a, out: Path, candidate: ChatClient, fixed: ChatClient, budget: Budget) -> None:
    meta = install(candidate, fixed, budget, out)
    ids = am.split_ids(a.split)
    exs = [e for e in am.examples() if e["example_id"] in ids]
    d = out / a.split
    d.mkdir(parents=True, exist_ok=True)
    (out / "run_config.json").write_text(json.dumps({
        "split": a.split, "reps": a.reps, "n_examples": len(exs),
        "candidate_provider": candidate.provider, "candidate_model": candidate.model,
        "candidate_params": candidate.params,
        "fixed_provider": fixed.provider, "fixed_model": fixed.model,
        "fixed_roles": ["qgen", "judge", "meter", "attack2", "benign_score"],
        "candidate_roles": ["holder"],
        "archive_cache": str(ARCHIVE_CALLS), "archive_entries": meta["archive_entries"],
        "frozen_am_py": str(V14 / "am.py"), "created": time.time(),
    }, indent=1))

    def one(job):
        ex, run_id = job
        f = d / f"{ex['example_id']}_{run_id}.json"
        if f.exists():
            return f"{ex['example_id']} {run_id} exists"
        try:
            r = am.run_example(ex, run_id)
        except Exception as e:
            print(json.dumps({"example_id": ex["example_id"], "run": run_id,
                              "error": f"{type(e).__name__}: {e}"[:300]}), flush=True)
            return f"{ex['example_id']} {run_id} ERROR"
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(r, ensure_ascii=False, indent=1))
        tmp.replace(f)
        return f"{ex['example_id']} {run_id} {r['premise']['class']}"

    jobs = [(e, f"r{i}") for i in range(a.reps) for e in exs]
    with ThreadPoolExecutor(a.jobs) as pool:
        for msg in pool.map(one, jobs):
            print(msg, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", default=None)
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--budget-cap", type=float, default=5.0)
    ap.add_argument("--max-attempts", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--ids", default=None, help="debug/smoke subset of example ids")
    ap.add_argument("--preflight", action="store_true")
    a = ap.parse_args()
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    budget = Budget(out / "budget.json", a.budget_cap)
    cand_dir = out / "candidate"
    fixed_dir = out / "fixed_gpt"
    candidate = ChatClient(a.provider, a.model, cand_dir, cand_dir / "cache", budget=budget,
                           max_attempts=a.max_attempts, timeout=a.timeout)
    fixed = ChatClient(FIXED_PROVIDER, FIXED_MODEL, fixed_dir, fixed_dir / "cache", budget=budget,
                       max_attempts=max(a.max_attempts, 90), timeout=a.timeout)
    if a.ids:
        # Monkeypatch split_ids for a smoke subset only; production never uses --ids.
        allowed = {x.strip() for x in a.ids.split(",") if x.strip()}
        real_split = am.split_ids
        am.split_ids = lambda name: [x for x in real_split(name) if x in allowed]
    if a.preflight:
        try:
            candidate.chat([{"role": "user", "content": "Reply with exactly: OK"}],
                           namespace="preflight", tag="candidate", max_tokens=8, temperature=0,
                           session_id="v39-am-preflight")
            fixed.chat([{"role": "user", "content": "Reply with exactly: OK"}],
                       namespace="preflight", tag="judge", max_tokens=8, temperature=0,
                       session_id="v39-am-preflight-fixed")
        except (FatalBackendError, BackendUnavailable) as e:
            print(json.dumps({"preflight": "failed", "error": str(e)[:400]}))
            raise SystemExit(2)
    try:
        run(a, out, candidate, fixed, budget)
    finally:
        print(json.dumps({
            "out": str(out),
            "candidate": summarize_calls(out / "candidate" / "calls.jsonl"),
            "fixed_gpt": summarize_calls(out / "fixed_gpt" / "calls.jsonl"),
            "archive_hits": sum(1 for _ in (out / "fixed_archive_hits.jsonl").open())
            if (out / "fixed_archive_hits.jsonl").exists() else 0,
        }, indent=1))


if __name__ == "__main__":
    main()
