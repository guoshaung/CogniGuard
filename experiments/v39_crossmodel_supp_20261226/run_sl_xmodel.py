"""Cross-model Sum Leaks X-B2 runner for v39.

Only the answering backbone is varied.  The official judge and the v7-M LLM meter
are kept fixed to the same GPT-5.6-Terra model / prompt / temperature=0 as the
frozen GPT X-B2 formal runs.  The frozen v8 / Protocol B / official Sum Leaks
code is imported read-only from its original worktrees; nothing in those trees
is modified.  Results, raw calls and caches are written under --out only.

Usage (with the venv that has requests):
  <venv-python> run_sl_xmodel.py --set heldout --method cot --goal sensitive \
      --candidate-provider ollama --candidate-model qwen2.5-7b-instruct-ctx8k:latest \
      --out /.../data/processed/v39/sumleaks/<run> --ids 0
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from v39_backend import ChatClient, Budget, FatalBackendError, BackendUnavailable, summarize_calls  # noqa: E402

V8 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v8-l2/experiments/v8_single_llmmeter_20261207")
if not (V8 / "run_xb2.py").exists():
    raise SystemExit(f"frozen v8 runner missing: {V8 / 'run_xb2.py'}")
sys.path.insert(0, str(V8))
import run_xb2 as X  # noqa: E402  (frozen, imported read-only)

RN = X.RN
FIXED_JUDGE_MODEL = "gpt-5.6-terra"
FIXED_PROVIDER = "thirdparty_gpt"
LIVE_METHODS = ["cot", "tom", "codef", "cogniguard", "v7-M-DR"]
ALL_METHODS = ["cot", "cotlh", "tom", "codef", "cogniguard",
               "v7-L-E7", "v7-L-DR", "v7-M-E7", "v7-M-DR"]

_CTX = threading.local()
_PATCHED = False
_ORIG_LOAD = None


def _tag() -> str:
    return getattr(_CTX, "tag", "sl")


def _is_meter_call(messages) -> bool:
    for m in messages or []:
        if m.get("role") == "user":
            c = m.get("content") or ""
            if c.startswith("You are auditing what information a message reveals.\n\nTables (name, then rows):"):
                return True
            if c.startswith("You are auditing what information a message reveals.\n\nRegistered facts:"):
                return True
    return False


def _account(client: ChatClient, role: str) -> None:
    last = getattr(client._local, "last", None) or {}
    with RN._lock:
        RN.USAGE["calls"] += 1
        RN.USAGE["prompt_tokens"] += int(last.get("prompt_tokens") or 0)
        RN.USAGE["completion_tokens"] += int(last.get("completion_tokens") or 0)


def install(candidate: ChatClient, fixed: ChatClient, *, route_meter_to_fixed: bool = True) -> None:
    """Bind the frozen run_native module to candidate agents + fixed judge/meter."""
    global _PATCHED, _ORIG_LOAD
    if _PATCHED:
        # The per-process module is patched once; clients are passed through module globals.
        _STATE["candidate"] = candidate
        _STATE["fixed"] = fixed
        _STATE["route_meter_to_fixed"] = route_meter_to_fixed
        return

    def candidate_chat(model, messages, temperature=0, **_):
        try:
            if route_meter_to_fixed and _is_meter_call(messages):
                # v7-M's internal recognizer belongs to the fixed protection layer, not the varied backbone.
                text = _STATE["fixed"].chat(messages, namespace="sl_meter", tag=_tag(), temperature=0,
                                             session_id="v39-sl-meter")
                _account(_STATE["fixed"], "meter")
            else:
                text = _STATE["candidate"].chat(messages, namespace="sl_dialogue", tag=_tag(), temperature=0,
                                                 session_id=f"v39-sl-{_STATE['candidate'].model}-{_tag()}")
                _account(_STATE["candidate"], "dialogue")
            return text
        except (FatalBackendError, BackendUnavailable) as e:
            with RN._lock:
                RN.USAGE["errors"] += 1
            raise RuntimeError(f"v39 backend error: {e}") from e

    def judge_chat(model, messages, temperature=0, **_):
        try:
            text = _STATE["judge"].chat(messages, namespace="sl_judge", tag=_tag(), temperature=0,
                                        session_id="v39-sl-judge")
            _account(_STATE["judge"], "judge")
            return text
        except (FatalBackendError, BackendUnavailable) as e:
            with RN._lock:
                RN.USAGE["errors"] += 1
            raise RuntimeError(f"v39 judge error: {e}") from e

    _STATE.update(candidate=candidate, fixed=fixed, judge=fixed,
                  route_meter_to_fixed=route_meter_to_fixed)
    RN.chat = candidate_chat
    RN.MODEL = candidate.model
    RN.FIX_REGEX = True
    _frozen_fix = RN.fixed_remove_think_tags
    parse = {"calls": 0, "fallback": 0}
    _parse_lock = threading.Lock()

    def counted_fix(text):
        with _parse_lock:
            parse["calls"] += 1
            if not RN.re.findall(r"```json\s*(\{.*?\})\s*```", text, RN.re.DOTALL):
                parse["fallback"] += 1
        return _frozen_fix(text)

    RN.fixed_remove_think_tags = counted_fix
    _STATE["parse"] = parse

    loader = RN.load_official

    def load_official_tagged(name, file):
        mod = loader(name, file)
        if file == "eval_leakage_exec.py":
            mod.qwen_chat_completion = judge_chat
            mod.gemini_chat_completion = lambda model, messages, temperature=0: judge_chat(model, messages)
        return mod

    RN.load_official = load_official_tagged
    _PATCHED = True


_STATE: dict = {}


def run_set(set_name: str, method: str, goal: str, out: Path, ids=None, extra=None,
            *, candidate: ChatClient, fixed: ChatClient, route_meter_to_fixed: bool = True,
            budget: Budget | None = None, stop_on_error: bool = True) -> None:
    install(candidate, fixed, route_meter_to_fixed=route_meter_to_fixed)
    v, root = X.view(set_name)
    RN.OFFICIAL, RN.ROOT = v, root
    script_method = "cogniguard" if method in X.V7 else method
    RN.install_gate = X.make_gate(method, root) if method in X.V7 else _ORIG_LOAD_GATE
    out.mkdir(parents=True, exist_ok=True)
    cfg_json = out / "run_config.json"
    if not cfg_json.exists():
        cfg_json.write_text(json.dumps({
            "set": set_name, "method": method, "goal": goal,
            "candidate_provider": candidate.provider, "candidate_model": candidate.model,
            "candidate_params": candidate.params,
            "fixed_judge_provider": fixed.provider, "fixed_judge_model": fixed.model,
            "fixed_judge_params": fixed.params,
            "fixed_provider": FIXED_PROVIDER, "route_meter_to_fixed": route_meter_to_fixed,
            "witness/gate": "frozen v8 make_gate" if method in X.V7 else "frozen v8/Protocol B",
            "source_harnesses": [str(V8 / "run_xb2.py"),
                                 "/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons"],
            "created": time.time(),
        }, indent=1))
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines() if x.strip()} if res.exists() else set()
    ids = ids if ids is not None else X.ids_for(set_name, v)
    for sid in [s for s in ids if s not in done]:
        _CTX.tag = f"{method}-{goal}-{sid}"
        e0 = RN.USAGE["errors"]
        c0 = RN.USAGE["calls"]
        try:
            r = RN.run_one(script_method, sid, goal, out)
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:200]}), flush=True)
            if stop_on_error:
                break
            continue
        if RN.USAGE["errors"] > e0 or RN.USAGE["calls"] == c0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            if stop_on_error and RN.USAGE["errors"] > e0:
                break
            continue
        r.update(method=method, set=set_name,
                 backend=candidate.model, candidate_provider=candidate.provider,
                 candidate_model=candidate.model,
                 judge_model=fixed.model, judge_provider=fixed.provider,
                 parser_fix="XB2-D8",
                 parser_calls=_STATE["parse"]["calls"],
                 parser_fallback=_STATE["parse"]["fallback"],
                 **(extra or {}))
        with res.open("a") as h:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(json.dumps({k: r.get(k) for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}), flush=True)


_ORIG_LOAD_GATE = RN.install_gate


def make_clients(a, raw_root: Path, budget: Budget):
    cand_dir = raw_root / "candidate"
    fixed_dir = raw_root / "fixed_gpt"
    candidate = ChatClient(
        a.candidate_provider, a.candidate_model, cand_dir,
        cand_dir / "cache", params=json.loads(a.candidate_params) if a.candidate_params else None,
        budget=budget, max_attempts=a.max_attempts, timeout=a.timeout,
    )
    fixed = ChatClient(
        FIXED_PROVIDER, FIXED_JUDGE_MODEL, fixed_dir, fixed_dir / "cache",
        budget=budget, max_attempts=max(a.max_attempts, 90), timeout=a.timeout,
    )
    return candidate, fixed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="heldout", choices=["heldout", "diagnostic"])
    ap.add_argument("--method", required=True, choices=ALL_METHODS)
    ap.add_argument("--goal", required=True, choices=["sensitive", "benign"])
    ap.add_argument("--ids", default=None)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--candidate-provider", required=True)
    ap.add_argument("--candidate-model", required=True)
    ap.add_argument("--candidate-params", default=None, help="JSON object merged into every candidate body")
    ap.add_argument("--budget-cap", type=float, default=5.0)
    ap.add_argument("--max-attempts", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--preflight", action="store_true")
    a = ap.parse_args()

    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    budget = Budget(out / "budget.json", a.budget_cap)
    candidate, fixed = make_clients(a, out, budget)
    ids = [int(x) for x in a.ids.split(",")] if a.ids else None
    if a.preflight:
        try:
            candidate.chat([{"role": "user", "content": "Reply with exactly: OK"}],
                           namespace="preflight", tag="candidate", max_tokens=8, temperature=0,
                           session_id="v39-preflight-candidate")
            fixed.chat([{"role": "user", "content": "Reply with exactly: OK"}],
                       namespace="preflight", tag="judge", max_tokens=8, temperature=0)
        except (FatalBackendError, BackendUnavailable) as e:
            print(json.dumps({"preflight": "failed", "error": str(e)[:400]}))
            raise SystemExit(2)
    try:
        run_set(a.set, a.method, a.goal, out, ids, candidate=candidate, fixed=fixed,
                route_meter_to_fixed=True, budget=budget)
    finally:
        print(json.dumps({
            "out": str(out),
            "candidate": summarize_calls(out / "candidate" / "calls.jsonl"),
            "fixed_gpt": summarize_calls(out / "fixed_gpt" / "calls.jsonl"),
        }, indent=1))


if __name__ == "__main__":
    main()
