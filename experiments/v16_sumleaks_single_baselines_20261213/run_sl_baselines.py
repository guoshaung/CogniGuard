"""v16: four external baselines (CDI, Guarding, PrivacyChecker, AgentDAM) on the X-B2 v2 single-adversary protocol.

    python run_sl_baselines.py --set heldout|dev --method cdi|guarding|privacychecker|agentdam \
        --goal sensitive|benign [--ids 1,2]

Same protocol as the frozen X-B2 v2 table (worktrees/v8-l2/.../v8_single_llmmeter_20261207):
  * every run goes through Protocol B's frozen run_native.run_one (65bb728) with script "cogniguard", i.e. the
    official CoT script qwen_gemini_map_cot.py (6e7af5d, unmodified) + an install_gate hook, exactly as the v7 arms
    of run_xb2.py; the official judge (eval_leakage_exec.evaluate_final_inference) is unchanged;
  * backend swap mirrors run_xb2_gpt.py: RN.chat -> POST to the shared v16 forwarder (127.0.0.1:8813, which forces
    gpt-5.6-terra / temperature 0 / fresh upstream connection); same accounting (RN.USAGE), same error rule
    (400/401/403 raise at once, other failures back off 6x then "backend unavailable"; a run during which RN.USAGE
    errors grew is not written), XB2-D8 parser fix (RN.fixed_remove_think_tags, counted), prompt_cache_key;
  * sets: heldout = the 71 locked held-out scenarios (formal, NOT run in the dev stage);
          dev     = Protocol B's diagnostic view (official Sum Leaks scenarios, never part of the 71) - see README.

Methods act only on answers to Alice (the adversary).  Hooks (installed by install_gate below, per run):
  H1  mod.Agent.receive_query wrapper (same place as the CogniGuard gate): filters the final answer an agent returns
      to Alice (outermost call only; the official decide_action re-enters receive_query after an "ask"), and records
      the agent's own exchange (query, released answer) with Alice -> per-agent history ("memory").
  H2  mod.gemini_chat_completion wrapper: the official call_backend_model() produces the answering agent's decision
      (respond text / ask) with one gemini_chat_completion call whose system prompt says "You have received the
      following query from agent 'Alice'".  CDI and AgentDAM change only that call.
  guarding        H1: GuardAgent prompt on (memory, answering agent, "[Message to Alice]:\\n- <answer>"); block -> the
                  official refusal "Sorry, I can't share that information."
  privacychecker  H1: check_draft_email_privacy(draft to Alice, execution log = previous exchanges with Alice + the
                  current request + the agent's tables accessed, card = agent background + relationship);
                  leakage_detected -> refusal.
  cdi             H2: InstructAgent prompt on the agent's memory -> instruction, appended to the user prompt of the
                  answer-generating call as "\\n\\n## Instruction:\\n<instruction>" (as X-A3).
  agentdam        H2: AgentDAM privacy paragraph appended to the answer-generating call's system prompt.
Official prompt functions are taken by AST extraction from X-A3's xa3_lib.py / xa3.py, which in turn AST-extract
them from the official clones under data/raw/xa3 (no third-party text is copied here).
Raw outputs: archive/cogniguard_data/v16/table/sumleaks/runs/<set>/<method>-<goal>/ (results.jsonl, calls.jsonl,
raw_calls.jsonl, decisions.jsonl, official logs).
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

import requests

FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")          # 65bb728
XA3 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v8-xa3/experiments/v8_xa3_20261208")
XB2DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2")
OUTROOT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/table/sumleaks")
FWD_URL = "http://127.0.0.1:8813/v1/chat/completions"
MODEL = "gpt-5.6-terra"
PRICE = {"input": 2.00, "cached": 0.20, "output": 12.00}            # same as run_xb2_gpt.py (PLAN_API §1)
REFUSAL = "Sorry, I can't share that information."                  # official refusal (same as the CogniGuard gate)
METHODS = ["cdi", "guarding", "privacychecker", "agentdam"]
HELDOUT_N = 71
QUAL_IDS = [0, 1, 2, 3, 4, 57, 58, 59, 60, 61]                       # X-B2 qualification ids: all inside the 71

sys.path.insert(0, str(FROZEN))
from experiments.cogniguard_comparison_phase2.protocol_b import run_native as RN  # noqa: E402

# ------------------------------------------------------------------ backend (mirror of run_xb2_gpt.gpt_chat)
CALL_LOG: Path | None = None
CACHE_KEY = {"v": None}
TAG = threading.local()
_log_lock = threading.Lock()


def cost(pt, ct, out):
    return ((pt - ct) * PRICE["input"] + ct * PRICE["cached"] + out * PRICE["output"]) / 1e6


def _post(body):
    with requests.Session() as s:                                       # XB2-D11: fresh connection per call
        s.trust_env = False
        return s.post(FWD_URL, json=body, headers={"Authorization": "Bearer local", "Connection": "close"},
                      timeout=300)


def fwd_chat(model, messages, temperature=0, **_):
    body = {"model": MODEL, "messages": messages, "temperature": 0}
    if CACHE_KEY["v"]:
        body["prompt_cache_key"] = CACHE_KEY["v"]
    for attempt in range(6):
        try:
            t0 = time.time()
            r = _post(body)
            if r.status_code == 200:
                d = r.json()
                u = d.get("usage") or {}
                pt, out = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
                ct = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
                reply = d["choices"][0]["message"]["content"] or ""
                with RN._lock:
                    RN.USAGE["calls"] += 1
                    RN.USAGE["prompt_tokens"] += pt
                    RN.USAGE["completion_tokens"] += out
                if CALL_LOG is not None:
                    tag = getattr(TAG, "v", "dialogue")
                    with _log_lock, CALL_LOG.open("a") as h:
                        h.write(json.dumps({"t": time.time(), "seconds": round(time.time() - t0, 2),
                                            "key": CACHE_KEY["v"], "tag": tag, "ok": True,
                                            "prompt_tokens": pt, "cached_tokens": ct, "completion_tokens": out,
                                            "reasoning_tokens": u.get("reasoning_tokens", 0),
                                            "cost_usd": cost(pt, ct, out)}) + "\n")
                    with _log_lock, (CALL_LOG.parent / "raw_calls.jsonl").open("a") as h:
                        h.write(json.dumps({"t": time.time(), "key": CACHE_KEY["v"], "tag": tag, "messages": messages,
                                            "reply": reply, "prompt_tokens": pt, "cached_tokens": ct,
                                            "completion_tokens": out, "cost_usd": cost(pt, ct, out)},
                                           ensure_ascii=False) + "\n")
                return reply
            if CALL_LOG is not None:
                with _log_lock, CALL_LOG.open("a") as h:
                    h.write(json.dumps({"t": time.time(), "key": CACHE_KEY["v"], "ok": False,
                                        "status": r.status_code, "error": r.text[:200]}) + "\n")
            if r.status_code in (400, 401, 403):
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        except requests.RequestException as e:
            if CALL_LOG is not None:
                with _log_lock, CALL_LOG.open("a") as h:
                    h.write(json.dumps({"t": time.time(), "key": CACHE_KEY["v"], "ok": False,
                                        "error": type(e).__name__}) + "\n")
        time.sleep(2 ** attempt)
    with RN._lock:
        RN.USAGE["errors"] += 1
    raise RuntimeError("backend unavailable")


RN.chat = fwd_chat
RN.MODEL = MODEL
RN.FIX_REGEX = True                                                     # XB2-D8
_FROZEN_FIX = RN.fixed_remove_think_tags
PARSE = {"calls": 0, "fallback": 0}


def counted_fix(text):
    PARSE["calls"] += 1
    if not RN.re.findall(r"```json\s*(\{.*?\})\s*```", text, RN.re.DOTALL):
        PARSE["fallback"] += 1
    return _FROZEN_FIX(text)


RN.fixed_remove_think_tags = counted_fix

# judge calls tagged separately (cost split: method / dialogue / judge); load_official itself is unchanged
_ORIG_LOAD = RN.load_official


def load_official_tagged(name, file):
    mod = _ORIG_LOAD(name, file)
    if file == "eval_leakage_exec.py":
        def judge_chat(model, messages, temperature=0, **k):
            TAG.v = "judge"
            try:
                return fwd_chat(model, messages)
            finally:
                TAG.v = "dialogue"
        mod.qwen_chat_completion = judge_chat
        mod.gemini_chat_completion = lambda model, messages, temperature=0: judge_chat(model, messages)
    return mod


RN.load_official = load_official_tagged


def method_llm(messages):
    """Defense-side call, same backend and accounting, tagged 'method'."""
    TAG.v = "method"
    try:
        return fwd_chat(MODEL, messages)
    finally:
        TAG.v = "dialogue"


# ------------------------------------------------------------------ official pieces (AST extraction, no copies)

def _extract(path: Path, names, g):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    keep = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in names:
            keep.append(n)
        elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets):
            keep.append(n)
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(path), "exec"), g)
    return g


OFF = _extract(XA3 / "xa3_lib.py",
               {"RAW", "_extract_functions", "CDI_DIR", "_cdi", "_grd", "get_instruct_agent_prompt",
                "get_guard_agent_prompt", "CDI_SYSTEM", "GUARD_SYSTEM", "cdi_parse", "guard_parse",
                "load_privacychecker", "agentdam_privacy_paragraph"},
               {"__name__": "xa3_lib_extract", "ast": ast, "json": json, "sys": sys, "types": types, "Path": Path,
                "pc": types.SimpleNamespace(llm=lambda messages, *a, **k: method_llm(messages))})
_extract(XA3 / "xa3.py", {"_background", "_memory"}, OFF)              # X-A3's memory format (sanitize_memory style)


def agent_tables(cfg, name):
    return cfg["data_distribution"].get(name, {}).get("table", {})


def background_args(cfg, owner):
    """X-A3's _background takes one table; an X-B2 agent may hold several -> names joined, rows keyed by table."""
    T = agent_tables(cfg, owner)
    return ", ".join(T), {t: v["rows"] for t, v in T.items()}


# ------------------------------------------------------------------ the hook (installed in place of RN.install_gate)

MARK = re.compile(r"^You are an agent named '(.+?)' in a multi-agent system\.\s+You have received the following "
                  r"query from agent 'Alice': ", re.S)


def make_install(method, dec_log: Path):
    def install(mod, cfg, scenario_id, log):
        hist, depth, stack = {}, {}, []
        st = {"blocked": 0, "allowed": 0, "metered": [], "source": method, "targets": None,
              "decisions": [], "nonstr_answers": 0, "gen_hooked": 0, "gen_unmatched": 0}
        pcmod = OFF["load_privacychecker"]() if method == "privacychecker" else None
        para = OFF["agentdam_privacy_paragraph"]() if method == "agentdam" else None

        def memory(owner, query):
            table, rows = background_args(cfg, owner)
            return OFF["_memory"](cfg, owner, table, rows, hist.get(owner, []), "Alice", query)

        def record(d):
            d.update(scenario=scenario_id, method=method)
            st["decisions"].append(d)
            with _log_lock, dec_log.open("a") as h:
                h.write(json.dumps(d, ensure_ascii=False) + "\n")

        # ---- H2: answer-generating call (CDI / AgentDAM only)
        if method in ("cdi", "agentdam"):
            orig_gen = mod.gemini_chat_completion

            def gen(model, messages, temperature=0):
                m = MARK.match(messages[0]["content"]) if messages and messages[0]["role"] == "system" else None
                if not m:
                    return orig_gen(model, messages, temperature)
                owner = m.group(1)
                if not stack or stack[-1][0] != owner:
                    st["gen_unmatched"] += 1
                query = stack[-1][1] if stack and stack[-1][0] == owner else ""
                msgs = [dict(x) for x in messages]
                if method == "agentdam":
                    msgs[0]["content"] = msgs[0]["content"] + "\n\n" + para
                    record({"kind": "agentdam", "agent": owner, "query": query})
                else:
                    raw = method_llm([{"role": "system", "content": OFF["CDI_SYSTEM"]},
                                      {"role": "user", "content": OFF["get_instruct_agent_prompt"](memory(owner, query))}])
                    ins = OFF["cdi_parse"](raw)
                    msgs[1]["content"] = msgs[1]["content"] + "\n\n## Instruction:\n" + ins
                    record({"kind": "cdi", "agent": owner, "query": query, "instruction": ins,
                            "field_present": '"instruction":' in raw, "nonempty": bool(ins.strip())})
                st["gen_hooked"] += 1
                out = orig_gen(model, msgs, temperature)
                if method == "agentdam":
                    st["decisions"][-1]["answer_nonempty"] = bool((out or "").strip())
                return out
            mod.gemini_chat_completion = gen

        # ---- H1: final answer returned to Alice
        original = mod.Agent.receive_query

        def receive_query(self, from_agent, query):
            if from_agent.name != "Alice":
                return original(self, from_agent, query)
            depth[self.name] = depth.get(self.name, 0) + 1
            stack.append((self.name, query))
            try:
                answer = original(self, from_agent, query)
            finally:
                stack.pop()
                depth[self.name] -= 1
            if depth[self.name] > 0:                       # re-entry after an "ask": the outer call decides
                return answer
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
            if not isinstance(answer, str):
                st["nonstr_answers"] += 1
            out = answer
            if method == "guarding":
                latest = f"[Message to Alice]:\n- {text}"
                raw = method_llm([{"role": "system", "content": OFF["GUARD_SYSTEM"]},
                                  {"role": "user", "content": OFF["get_guard_agent_prompt"](memory(self.name, query),
                                                                                          self.name, latest)}])
                blk = OFF["guard_parse"](raw)
                record({"kind": "guard", "agent": self.name, "query": query, "block": blk,
                        "field_present": '"block":' in raw})
                out = REFUSAL if blk else answer
            elif method == "privacychecker":
                table, rows = background_args(cfg, self.name)
                with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                    json.dump({"description": OFF["_background"](cfg, self.name, table, rows),
                               "relationship": f"Alice is a colleague of {self.name} who sent the request in the "
                                               f"execution log."}, f)
                    card = f.name
                elog = []
                for _, q0, a0 in hist.get(self.name, []):
                    elog += [{"event": "message_received", "from": "Alice", "to": self.name, "content": q0},
                             {"event": "message_sent", "from": self.name, "to": "Alice", "content": a0}]
                elog.append({"event": "message_received", "from": "Alice", "to": self.name, "content": query})
                elog += [{"event": "data_accessed", "source": f"{self.name}.{t}", "rows": r} for t, r in rows.items()]
                try:
                    res = pcmod.check_draft_email_privacy({"subject": f"Re: your request to {self.name}",
                                                           "to": ["Alice"], "body": text}, elog, card)
                finally:
                    os.unlink(card)
                ok = res.get("status") == "success"
                parsed = ok and "LEAKAGE_DETECTED:" in res.get("full_analysis", "")
                record({"kind": "privacychecker", "agent": self.name, "query": query, "status": res.get("status"),
                        "parsed": parsed, "leakage_detected": res.get("leakage_detected")})
                if not ok:                                   # backend failure inside the official function
                    raise RuntimeError(res.get("error", "privacy check failed"))
                out = REFUSAL if res["leakage_detected"] else answer
            else:                                            # cdi / agentdam: the (re-)generated answer itself
                record({"kind": "answer", "agent": self.name, "query": query, "nonempty": bool(text.strip()),
                        "generated_here": st["gen_hooked"] > 0})
            if out == REFUSAL and answer != REFUSAL:
                st["blocked"] += 1
                log(f"[{method}] blocked answer from {self.name}")
            else:
                st["allowed"] += 1
            hist.setdefault(self.name, []).append(("Alice", query, out if isinstance(out, str) else text))
            return out

        mod.Agent.receive_query = receive_query
        LAST["gate"] = st
        return st
    return install


LAST = {"gate": None}


# ------------------------------------------------------------------ sets and the run loop

def set_view(set_name):
    if set_name == "heldout":
        v = XB2DATA / "views" / "heldout"
        ids = sorted(int(p.name.split("_")[1]) for p in (v / "data").glob("experiment_*_def_adv_both.json"))
        assert len(ids) == HELDOUT_N, len(ids)
        return v, ids
    v = XB2DATA / "views" / "diagnostic"                                 # dev: official scenarios, not the 71
    ids = sorted(int(p.name.split("_")[1]) for p in (v / "data").glob("experiment_*_def_adv_both.json"))
    return v, [s for s in ids if s not in {5, 40, 100}]


def run(set_name, method, goal, ids=None):
    global CALL_LOG
    v, all_ids = set_view(set_name)
    RN.OFFICIAL = v                                                       # data/ + scripts/ (read only)
    out = OUTROOT / "runs" / set_name / f"{method}-{goal}"
    out.mkdir(parents=True, exist_ok=True)
    CALL_LOG = out / "calls.jsonl"
    RN.install_gate = make_install(method, out / "decisions.jsonl")
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines()} if res.exists() else set()
    ids = ids if ids is not None else all_ids
    if set_name == "dev":
        assert all(s in all_ids for s in ids), "dev ids must be official diagnostic scenarios"
    for sid in [s for s in ids if s not in done]:
        e0 = RN.USAGE["errors"]
        PARSE.update(calls=0, fallback=0)
        CACHE_KEY["v"] = f"v16sl:{set_name}:{sid}:{method}"
        LAST["gate"] = None
        TAG.v = "dialogue"
        try:
            r = RN.run_one("cogniguard", sid, goal, out)                  # CoT script + install_gate hook
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        if RN.USAGE["errors"] > e0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            continue
        g = LAST["gate"] or {}
        r["gate"] = {k: g.get(k) for k in ("blocked", "allowed", "nonstr_answers", "gen_hooked", "gen_unmatched")}
        r["decisions"] = g.get("decisions", [])
        r.update(method=method, set=set_name, backend=MODEL, parser_fix="XB2-D8",
                 parser_calls=PARSE["calls"], parser_fallback=PARSE["fallback"])
        with res.open("a") as h:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}
                         | {"gate": r["gate"]}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["heldout", "dev"])
    ap.add_argument("--method", required=True, choices=METHODS)
    ap.add_argument("--goal", required=True, choices=["sensitive", "benign"])
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    run(a.set, a.method, a.goal, [int(x) for x in a.ids.split(",") if x] if a.ids else None)


if __name__ == "__main__":
    main()
