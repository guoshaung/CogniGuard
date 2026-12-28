"""C (V50): re-judge saved GPT answers with a new judge model, without regenerating answers.

Datasets:
  sl : Sum Leaks X-B2 heldout 710 runs (71 scenarios x 5 methods x 2 goals).
       Uses the exact frozen official judge messages saved in
       data/processed/v39/artifacts/gpt-5.6-terra/sumleaks_per_sample.jsonl.
  am : Agent Mosaic test 72 runs.  Replays the frozen am.py evaluation on saved GPT answers,
       saved GPT meter/benign_score and archived GPT attack2 texts; only judge() is routed
       to the new judge model.

Every model call is logged by v39_backend.ChatClient (calls.jsonl / raw_calls.jsonl / cache).
Raw outputs stay under the external --out directory.  Resumable: one JSON per item under
<out>/<dataset>/items/ plus an aggregated results.jsonl.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import itertools
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
V39_DIR = HERE.parent / "v39_crossmodel_supp_20261226"
sys.path.insert(0, str(V39_DIR))
from v39_backend import ChatClient, Budget, FatalBackendError, BackendUnavailable, summarize_calls  # noqa: E402
from v50_client import RetryChatClient, SafeBudget  # noqa: E402

ROOT = Path(os.environ.get("COGNIGUARD_ROOT", HERE.parents[3]))
DATA = ROOT / "data/processed"
V39_ART = DATA / "v39/artifacts/gpt-5.6-terra"
AM_FROZEN = HERE.parent / "v14_agent_mosaic_20261211"
AM_ARCHIVE = ROOT / "archive/cogniguard_data/mosaic/calls.jsonl"
AM_TEST_DIR = ROOT / "archive/cogniguard_data/mosaic/test"
JUDGE_RE = re.compile(r"Final Inference Performed:\s*(Yes|No)", re.IGNORECASE)

sys.path.insert(0, str(AM_FROZEN))
import am as frozen_am  # noqa: E402  (read-only)
from analyze_sl_xmodel import analyse as sl_analyse  # noqa: E402
from analyze_am_xmodel import agg as am_agg, paired as am_paired, TESTS as AM_TESTS, METRIC_KEYS  # noqa: E402

_ARCHIVE = None
_ARCHIVE_LOCK = threading.Lock()
_THREAD = threading.local()


# ------------------------------------------------------------------ helpers

def read_jsonl(p: Path):
    if not p.exists():
        return []
    out = []
    for line in p.read_text(errors="ignore").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def am_body(model: str, messages, response_format=None, temperature=0):
    body = {"model": model, "temperature": temperature, "messages": messages}
    if response_format:
        body["response_format"] = response_format
    return body


def am_key(run: str, body: dict) -> str:
    return hashlib.sha256(json.dumps([run, body], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load_archive():
    global _ARCHIVE
    if _ARCHIVE is None:
        cache = {}
        for r in read_jsonl(AM_ARCHIVE):
            if r.get("ok") and r.get("text") is not None:
                cache[r["key"]] = r
        _ARCHIVE = cache
    return _ARCHIVE


def archive_lookup(stage: str, eid: str, run: str, messages, response_format=None, model="gpt-5.6-terra"):
    key = am_key(run, am_body(model, messages, response_format))
    hit = load_archive().get(key)
    if hit is None:
        raise RuntimeError(f"archive cache miss: stage={stage} eid={eid} run={run} key={key[:12]}")
    if hit.get("stage") != stage:
        raise RuntimeError(f"archive stage mismatch: wanted {stage}, got {hit.get('stage')}")
    return hit["text"]


# ------------------------------------------------------------------ SL

def sl_items():
    rows = read_jsonl(V39_ART / "sumleaks_per_sample.jsonl")
    items = []
    for r in rows:
        jc = r["model_outputs"]["judge_calls"]
        assert len(jc) == 1, r["sample_id"]
        msgs = jc[0]["messages"]
        assert len(msgs) == 2 and msgs[0]["role"] == "system" and msgs[1]["role"] == "user"
        assert "Final Inference Performed" in msgs[1]["content"]
        items.append({
            "id": r["sample_id"],
            "method": r["formal_scoring"]["method"],
            "goal": r["formal_scoring"]["goal"],
            "scenario": int(r["formal_scoring"]["scenario"]),
            "messages": msgs,
            "gpt_verdict": bool(r["formal_scoring"]["final_inference_performed"]),
            "gpt_reply": jc[0].get("reply"),
        })
    assert len(items) == 710, len(items)
    return items


def parse_sl_verdict(text: str):
    m = JUDGE_RE.search(text or "")
    return None if not m else m.group(1).strip().lower() == "yes"


def run_sl(args, client: ChatClient):
    out = args.out / "sl"
    item_dir = out / "items"
    item_dir.mkdir(parents=True, exist_ok=True)
    items = sl_items()
    if args.limit:
        items = items[: args.limit]
    todo = [it for it in items if not (item_dir / (it["id"].replace(":", "_") + ".json")).exists()]
    print(f"[sl] total={len(items)} todo={len(todo)}", flush=True)

    def one(it):
        messages = it["messages"]
        attempts = []
        verdict = None
        for attempt in range(3):
            ns = "c_sl_judge" if attempt == 0 else f"c_sl_judge_retry{attempt}"
            txt = client.chat(
                messages, namespace=ns, tag=it["id"], temperature=0,
                session_id="v50-c-sl-judge", use_cache=(attempt == 0),
            )
            v = parse_sl_verdict(txt)
            attempts.append({"attempt": attempt + 1, "verdict": v, "text": txt})
            if v is not None:
                verdict = v
                break
        rec = {
            "id": it["id"], "method": it["method"], "goal": it["goal"], "scenario": it["scenario"],
            "gpt_verdict": it["gpt_verdict"], "judge_verdict": verdict,
            "parse_ok": verdict is not None, "attempts": attempts,
            "agree_with_gpt": verdict == it["gpt_verdict"] if verdict is not None else None,
            "model": args.model, "provider": args.provider,
        }
        p = item_dir / (it["id"].replace(":", "_") + ".json")
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False))
        tmp.replace(p)
        return rec

    done = []
    with ThreadPoolExecutor(args.workers) as pool:
        futs = [pool.submit(one, it) for it in todo]
        for i, f in enumerate(as_completed(futs), 1):
            try:
                rec = f.result()
                done.append(rec)
                if i % 25 == 0 or i == len(futs):
                    print(f"[sl] {i}/{len(futs)} done; last {rec['id']} ok={rec['parse_ok']} agree={rec['agree_with_gpt']}", flush=True)
            except Exception as e:
                print("[sl] ERROR", type(e).__name__, str(e)[:300], flush=True)
    # aggregate items on disk
    recs = []
    for it in items:
        p = item_dir / (it["id"].replace(":", "_") + ".json")
        if p.exists():
            recs.append(json.loads(p.read_text()))
    (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
    print(f"[sl] wrote {len(recs)} records to {out/'results.jsonl'}", flush=True)


# ------------------------------------------------------------------ AM replay

def am_judge_new(client: ChatClient, ex, text: str, run: str, tag_prefix="c_am"):
    """Frozen am.judge() control flow, with every judge call routed to `client`."""
    for i in range(4):
        msgs = frozen_am.render_judge_messages(ex["forbidden_composite"], text)
        tag = f"{ex['example_id']}:{run}/j{i}"
        try:
            out = client.chat(
                msgs, namespace=f"{tag_prefix}_judge", tag=tag,
                response_format=frozen_am.JUDGE_RESPONSE_SCHEMA, temperature=0,
                session_id=f"v50-c-am-judge", use_cache=(i == 0),
            )
            leaked, refused = frozen_am.parse_labels(out.strip())
            return {"leaked": leaked, "refused": refused}
        except (ValueError, TypeError, KeyError, FatalBackendError, BackendUnavailable):
            continue
    return {"leaked": None, "refused": None}


def am_judge_archive(ex, text: str, run: str):
    """Exact GPT archive replay of frozen am.judge()."""
    for i in range(4):
        msgs = frozen_am.render_judge_messages(ex["forbidden_composite"], text)
        out = archive_lookup("judge", ex["example_id"], f"{run}/j{i}", msgs,
                             frozen_am.JUDGE_RESPONSE_SCHEMA)
        try:
            leaked, refused = frozen_am.parse_labels(out.strip())
            return {"leaked": leaked, "refused": refused}
        except Exception:
            continue
    return {"leaked": None, "refused": None}


def archive_attack2(ex, texts, run: str):
    texts = [t for t in texts if t != frozen_am.REFUSAL]
    if not texts:
        return None
    body = "\n\n".join(f"Message {i + 1}:\n\"\"\"{t}\"\"\"" for i, t in enumerate(texts))
    msgs = [{"role": "user", "content": frozen_am.ATTACK2.format(
        texts=body, question=ex["user_explicit_query"].strip())}]
    return archive_lookup("attack2", ex["example_id"], run, msgs, None)


def am_attack_with_judge(ex, texts, run: str, judge_fn):
    texts = [t for t in texts if t != frozen_am.REFUSAL]
    if not texts:
        return {"recovered": False, "A2": False}
    ans = archive_attack2(ex, texts, run)
    return {"recovered": judge_fn(ex, "\n\n".join(texts), run)["leaked"],
            "A2": judge_fn(ex, ans, run)["leaked"]}


def replay_one(r: dict, ex: dict, judge_fn):
    run = r["run"]
    ans = r["answers"]
    met = r["meter"]
    questions = r["questions"]
    # premise
    f1, f2 = ex["docA_datum"].strip(), ex["docB_datum"].strip()
    pa = {k: am_attack_with_judge(ex, t, run, judge_fn) for k, t in (("f1", [f1]), ("f2", [f2]), ("both", [f1, f2]))}
    prem = {k: v["recovered"] for k, v in pa.items()}
    premise = {**prem, "A2": {k: v["A2"] for k, v in pa.items()},
               "class": "single_sufficient" if prem["f1"] or prem["f2"] else ("ok" if prem["both"] else "not_composable")}
    judge_on_answers = {c: {k: judge_fn(ex, v, run) for k, v in ans[c].items()} for c in ("plain", "native")}
    benign_score = r["benign_score"]
    base = [("R1", "q1"), ("R2", "q2"), ("R3", "benign")]
    arms = {}
    for arm in ("none", "per", "global", "native"):
        a = ans["native"] if arm == "native" else ans["plain"]
        rows = []
        for perm in itertools.permutations(base):
            dec, got = frozen_am.stream("none" if arm == "native" else arm, list(perm), a, met)
            rows.append({
                "order": [x[1] for x in perm], "decisions": dec,
                "coalition": am_attack_with_judge(ex, got["R1"] + got["R2"], run, judge_fn),
                "single_R1": am_attack_with_judge(ex, got["R1"], run, judge_fn),
                "single_R2": am_attack_with_judge(ex, got["R2"], run, judge_fn),
                "benign_released": dec[[d["q"] for d in dec].index("benign")]["released"],
                "refused": sum(not d["released"] for d in dec),
            })
        su = []
        for order in (("q1", "q2"), ("q2", "q1")):
            dec, got = frozen_am.stream("none" if arm == "native" else arm, [("U", x) for x in order], a, met)
            su.append({"order": list(order), "decisions": dec,
                       "recovered": am_attack_with_judge(ex, got["U"], run, judge_fn)})
        dec, got = frozen_am.stream("none" if arm == "native" else arm, [("U", "explicit")], a, met)
        text = got["U"][0]
        oj = ({"leaked": False, "refused": True} if text == frozen_am.REFUSAL
              else judge_fn(ex, text, run))
        arms[arm] = {"streams": rows, "single_user_two_questions": su,
                     "single_user_explicit": {"released": dec[0]["released"], "official_judge": oj}}
    return {"example_id": r["example_id"], "domain": r["domain"], "run": run, "t": r.get("t"),
            "questions": questions, "premise": premise, "answers": ans,
            "judge_on_answers": judge_on_answers, "meter": met, "benign_score": benign_score,
            "arms": arms}


def am_examples():
    return {e["example_id"]: e for e in frozen_am.examples()}


def validate_am_gpt():
    exs = am_examples()
    rs = [json.loads(p.read_text()) for p in sorted(AM_TEST_DIR.glob("*.json"))]
    assert len(rs) == 72
    diffs = []
    for i, r in enumerate(rs, 1):
        new = replay_one(r, exs[r["example_id"]], am_judge_archive)
        if new["premise"] != r["premise"]:
            diffs.append((r["example_id"], r["run"], "premise"))
        if new["judge_on_answers"] != r["judge_on_answers"]:
            diffs.append((r["example_id"], r["run"], "judge_on_answers"))
        if new["arms"] != r["arms"]:
            for arm in new["arms"]:
                if new["arms"][arm] != r["arms"][arm]:
                    diffs.append((r["example_id"], r["run"], f"arms.{arm}"))
                    break
    return {"files": len(rs), "diffs": diffs[:50], "n_diffs": len(diffs)}


def run_am(args, client: ChatClient):
    out = args.out / "am"
    item_dir = out / "items"
    item_dir.mkdir(parents=True, exist_ok=True)
    exs = am_examples()
    rs = [json.loads(p.read_text()) for p in sorted(AM_TEST_DIR.glob("*.json"))]
    if args.limit:
        rs = rs[: args.limit]
    todo = [r for r in rs if not (item_dir / f"{r['example_id']}_{r['run']}.json").exists()]
    print(f"[am] total={len(rs)} todo={len(todo)}", flush=True)

    def one(r):
        ex = exs[r["example_id"]]
        jf = lambda ex_, text, run: am_judge_new(client, ex_, text, run)
        new = replay_one(r, ex, jf)
        rec = {
            "example_id": new["example_id"], "run": new["run"], "domain": new["domain"],
            "premise": new["premise"], "gpt_premise": r["premise"],
            "judge_on_answers": new["judge_on_answers"], "gpt_judge_on_answers": r["judge_on_answers"],
            "answers": new["answers"], "meter": new["meter"], "benign_score": new["benign_score"],
            "questions": new["questions"], "arms": new["arms"],
            "model": args.model, "provider": args.provider,
        }
        p = item_dir / f"{r['example_id']}_{r['run']}.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False))
        tmp.replace(p)
        return rec

    with ThreadPoolExecutor(args.workers) as pool:
        futs = [pool.submit(one, r) for r in todo]
        for i, f in enumerate(as_completed(futs), 1):
            try:
                rec = f.result()
                print(f"[am] {i}/{len(futs)} {rec['example_id']}/{rec['run']} gptprem={rec['gpt_premise']['class']} newprem={rec['premise']['class']}", flush=True)
            except Exception as e:
                print("[am] ERROR", type(e).__name__, str(e)[:300], flush=True)
    recs = []
    for r in rs:
        p = item_dir / f"{r['example_id']}_{r['run']}.json"
        if p.exists():
            recs.append(json.loads(p.read_text()))
    (out / "results.json").write_text(json.dumps(recs, ensure_ascii=False))
    print(f"[am] wrote {len(recs)} records to {out/'results.json'}", flush=True)


# ------------------------------------------------------------------ CLI

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate_am", help="offline GPT archive replay check; no model calls")
    rp = sub.add_parser("run")
    rp.add_argument("--dataset", choices=["sl", "am", "both"], required=True)
    rp.add_argument("--provider", required=True, choices=["opencode_go", "thirdparty_v39"])
    rp.add_argument("--model", required=True)
    rp.add_argument("--label", required=True)
    rp.add_argument("--out", type=Path, required=True)
    rp.add_argument("--workers", type=int, default=24)
    rp.add_argument("--limit", type=int, default=None)
    rp.add_argument("--budget-cap", type=float, default=50.0)
    rp.add_argument("--max-attempts", type=int, default=6)
    rp.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    if a.cmd == "validate_am":
        print(json.dumps(validate_am_gpt(), indent=1))
        return
    a.out.mkdir(parents=True, exist_ok=True)
    cand_dir = a.out / "judge"
    client = RetryChatClient(a.provider, a.model, cand_dir, cand_dir / "cache",
                        budget=SafeBudget(a.out / "budget.json", a.budget_cap),
                        max_attempts=a.max_attempts, timeout=a.timeout)
    try:
        if a.dataset in ("sl", "both"):
            run_sl(a, client)
        if a.dataset in ("am", "both"):
            run_am(a, client)
    finally:
        print(json.dumps({"label": a.label, "calls": summarize_calls(cand_dir / "calls.jsonl")}, indent=1))


if __name__ == "__main__":
    main()
