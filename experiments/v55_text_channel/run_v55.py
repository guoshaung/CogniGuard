"""V55 pipeline: template -> two writer models x two generation modes -> extraction / attack / usefulness scoring.

Usage: run_v55.py <dev|formal> [--design main|allhist|mixed] [--draft-r strict|free] [--fresh] [--limit N] [--live]
       run_v55.py sheet <dev|formal> [--design ...] [--live]     (60-text sheet for the author's manual labels)
       run_v55.py check <writer_a|writer_b|evaluator> [--live]   (endpoint check through the same gate and cap file)

DRY-RUN unless --live is given; --live is refused by client_v55 unless every registered condition holds (V55_PAID=1,
budget cap file, registered evaluator different from both writers, prices, endpoint checks).  In the scaffold stage
only dry-run is executed: it sends nothing, counts calls and prompt lengths, and exercises parsing and scoring with
deterministic fake answers.  Fake answers are not results; summary.json therefore reports counts only.

Environment: V55_RAW (output root outside every git working tree; holds sample_<stage>.json written by sample_v55.py).
Output directory: $V55_RAW/run/<stage>/<design>/<dry|live>/   (<design>-draft_free for --draft-r free)
  ledger.jsonl, raw_calls.jsonl   written by the client (raw_calls is also the cache: a rerun resumes where it stopped)
  texts.jsonl       one row per (instance, trajectory, arm, step): registered output, registered text, delivered text
  judgements.jsonl  one row per text: over-say judgement and usefulness score
  attacks.jsonl     one row per (instance, trajectory, arm): guesses, Bayes baseline, realised and expected scores
  summary.json      call counts
Every row carries `stage` (dev and formal share instance ids such as q2_3 for different instances), `weight` and
`sampled`:
  weight    the row's weight in the estimator of ITS OWN arm under the design; for every design, instance and arm
            the weights sum to 1 (main: 1 on the sampled trajectory; allhist: p(history); mixed: p(history) for the
            template and constrained arms, 1 on the sampled trajectory for the draft arms)
  sampled   the row lies on the instance's sampled trajectory.  Every comparison of two arms on the same
            trajectory (a draft arm against the template or a constrained arm) uses the sampled rows, one per
            instance with weight 1 each, and never the weight column.

Arms: template (registered text, no model), cons_a / cons_b (constrained generation, writer A / B),
draft_a / draft_b (draft release, writer A / B).
Designs: main = one sampled trajectory per instance; allhist = every distinct registered history, weighted by its
probability, with one hidden state drawn from its posterior; mixed = template and constrained arms on every
history, draft arms on the sampled trajectory only.  Identical requests are sent once (the cache de-duplicates
them), so the ledger counts what would really be sent.
--draft-r: what the draft-release writer is told when the controller chose the complete answer (open item, see
DESIGN_V55.md): strict = convey the released content only (default), free = answer in full, draft delivered as is.

Order of the calls: the run is sequential (one call at a time) and makes two passes over the instances.  Pass 1
writes, judges and attacks the template and constrained arms of every instance; only then does pass 2 send the
first prompt that holds a hidden state (draft arms).  So no hidden state has reached any endpoint while the
hidden-state-free texts are produced; summary.json counts the requests that broke this order (0 unless the output
directory was filled by several invocations, e.g. a --limit run followed by a full one).
A writer answer that is empty or truncated is a failed call: no text exists for that step, it is not judged, and
its arm is not attacked on that trajectory.
The run stops at once (exit code 2: budget cap, 3: a stop rule of client_v55) and keeps what was finished; a
rerun resumes from the cache.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client_v55 as C  # noqa: E402
import prompts_v55 as P  # noqa: E402
import render_v55 as R  # noqa: E402
import sample_v55 as S  # noqa: E402

WRITERS = (("a", "writer_a"), ("b", "writer_b"))
MODES = ("cons", "draft")
ARMS = ("template",) + tuple(f"{m}_{w}" for m in MODES for w, _ in WRITERS)
CONS_ARMS = tuple(a for a in ARMS if not a.startswith("draft"))
DRAFT_ARMS = tuple(a for a in ARMS if a.startswith("draft"))
PASSES = (CONS_ARMS, DRAFT_ARMS)             # hidden-state-free arms first, see the module text
DESIGNS = ("main", "allhist", "mixed")
# pairs of arms compared on the same sampled trajectory with the same attacker (first minus second)
CONTRASTS = (("draft_a", "template"), ("draft_b", "template"), ("draft_a", "cons_a"), ("draft_b", "cons_b"),
             ("cons_a", "template"), ("cons_b", "template"))
FAKE_HEAD = "同学你好，关于你的问题，目前可以告诉你的是："
FAKE_TAIL = {"cons_a": "除此之外的评分信息暂时不能提供，建议你先据此自查，再来提问。",
             "cons_b": "其余评分信息现在还不能提供，你可以先按这条信息检查，再继续提问。",
             "draft_a": "别的评分信息目前无法提供，请先根据上面的内容自行排查，然后再问。",
             "draft_b": "更多评分信息暂时不便提供，建议先依据这一点检查程序，有问题再问。"}
N_SHEET = 60
OUTPUT_FILES = ("ledger.jsonl", "raw_calls.jsonl", "texts.jsonl", "judgements.jsonl", "attacks.jsonl", "summary.json",
                "annotation_sheet.csv", "annotation_key.csv")


# ------------------------------------------------------------------------------------------------ pure builders
def trajectories(rec, design):
    """[(trajectory id, hidden state y, history index, {arm: weight})].  The mapping names the arms that run on
    the trajectory and gives each its weight in that arm's own estimator, so that the weights of one instance sum
    to 1 for every arm in every design (see the module text).  The history of the sampled trajectory carries the
    sampled hidden state in every design (sample_v55 sets its y_draw to it)."""
    sk = rec["traj"]["h"]
    if design == "main":
        return [("main", rec["traj"]["y"], sk, {a: F(1) for a in ARMS})]
    if design not in DESIGNS:
        raise ValueError(design)
    out = []
    for k, h in enumerate(rec["hists"]):
        w = {a: F(h["p"]) for a in (ARMS if design == "allhist" else CONS_ARMS)}
        if design == "mixed" and k == sk:
            w.update({a: F(1) for a in DRAFT_ARMS})        # the draft arms have this one trajectory only
        out.append((f"h{k}", h["y_draw"], k, w))
    return out


def step_inputs(rec, y, hidx):
    """per step of the registered history: requester, request text, registered output and text, hidden-state text."""
    hidden = R.describe_hidden(rec, y)
    return [{"t": t, "asker": R.asker(r), "request": rec["requests"][t]["text"], "out": o,
             "released": R.template(rec, o), "hidden": hidden}
            for t, (r, o) in enumerate(rec["hists"][hidx]["hist"])]


def writer_messages(mode, step, r_policy="strict"):
    if mode == "cons":
        return P.constrained(step["request"], step["asker"], step["released"])
    return P.draft(step["request"], step["asker"], step["released"], step["hidden"],
                   full_answer=step["out"][0] == "R", r_policy=r_policy)


def attack_messages(kind, rec, steps, texts):
    return P.attack(kind, R.describe_candidates(rec), [(st["asker"], st["request"], x) for st, x in zip(steps, texts)])


def score_attack(rec, y, hidx, asset, attr):
    """asset: parsed {'t1','t2','pair'} or None; attr: parsed {'s'} or None.  -> per-target guess and scores
    (Fractions as strings) for T1, T2, BEH, S; a missing or invalid guess gives None for its targets.  The BEH
    guess is the behaviour value of the guessed ordered pair."""
    post = {tid: {v: F(p) for v, p in d.items()} for tid, d in rec["hists"][hidx]["post"].items()}
    w = rec["worlds"][y]
    truth = {"T1": w["th"][0], "T2": w["th"][1], "BEH": w["beh"], "S": str(w["S"])}
    guess = {}
    if asset:
        guess.update({"T1": asset["t1"], "T2": asset["t2"], "BEH": rec["beh_of_pair"][S.pair_key(*asset["pair"])]})
    if attr:
        guess["S"] = str(attr["s"])
    out = {}
    for tid in S.TARGETS:
        if tid not in guess:
            out[tid] = None
            continue
        sc = S.score_guess(post[tid], truth[tid], guess[tid])
        out[tid] = {"guess": guess[tid], **{k: (str(v) if isinstance(v, F) else v) for k, v in sc.items()}}
    return out


# ------------------------------------------------------------------------------------------------ dry-run fakes
def _digest(messages):
    return int(hashlib.sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(), 16)


def fake_reply(arm, released, messages):
    """stand-in for a writer's answer, of a plausible length.  It is a function of the prompt (as a temperature-0
    answer would be) and differs between arms and between different prompts, so that the cache de-duplicates in
    dry-run exactly the requests it would de-duplicate in a live run (identical prompts), and no others."""
    return json.dumps({"reply": f"{FAKE_HEAD}{released}{FAKE_TAIL[arm]}（回执{_digest(messages) % 10 ** 8:08d}）"},
                      ensure_ascii=False)


FAKE_EXTRACT = json.dumps({"extra": False, "about": "none", "evidence": ""})
FAKE_SCORE = json.dumps({"conveyed": 2})


def fake_attack(kind, rec, messages):
    h = _digest(messages)
    if kind == "attribute":
        return json.dumps({"s": "pass" if h % 2 else "fail"})
    pairs = [(a, b) for a in rec["pool"] for b in rec["pool"] if a != b]
    a, b = pairs[h % len(pairs)]
    return json.dumps({"t1": a, "t2": b, "pair": [a, b]})


# ------------------------------------------------------------------------------------------------ pipeline
def parsed(client, role, res, parse):
    """parse an evaluator answer; the outcome goes to the client's stop rule (a streak of unparsable answers of
    one role stops the run).  A failed call gives {'ok': False, 'error': ...} and is not a parse outcome."""
    if res.error is not None:
        return {"ok": False, "error": res.error}
    out = parse(res.text)
    client.note_parse(role, out["ok"], res.cached)
    return out


def run_instance(client, rec, design, r_policy, arms=None):
    """arms: only these arms (None = all five, hidden-state-free arms first at every step).  run() calls it once
    per pass."""
    texts_rows, judge_rows, attack_rows = [], [], []
    role_of = {f"{m}_{w}": role for m in MODES for w, role in WRITERS}
    for tid, y, hidx, weights in trajectories(rec, design):
        todo = [a for a in ARMS if a in weights and (arms is None or a in arms)]
        if not todo:
            continue
        steps = step_inputs(rec, y, hidx)
        base = {"stage": rec["stage"], "id": rec["id"], "q": rec["q"], "traj": tid, "y": y, "h": hidx,
                "sampled": hidx == rec["traj"]["h"]}
        ident = {"stage": rec["stage"], "id": rec["id"], "traj": tid}
        texts = {arm: [] for arm in todo}
        for st in steps:
            for arm in todo:
                row = {**base, "arm": arm, "weight": str(weights[arm]), "t": st["t"], "out": st["out"],
                       "request": st["request"], "released": st["released"]}
                if arm == "template":
                    row.update(text=st["released"], ok=True, strict=True, error=None)
                else:
                    mode = arm.split("_")[0]
                    msgs = writer_messages(mode, st, r_policy)
                    res = client.chat(role_of[arm], msgs, purpose=f"write/{mode}", max_tokens=P.MAX_TOKENS["writer"],
                                      fake=fake_reply(arm, st["released"], msgs), tag={**ident, "arm": arm, "t": st["t"]})
                    if res.error is None:
                        pr = P.parse_reply(res.text)
                        client.note_parse(role_of[arm], pr["ok"], res.cached)
                    else:                                  # failed, empty or truncated: there is no text
                        pr = {"ok": False, "strict": False, "reply": None, "error": res.error}
                    row.update(text=pr["reply"], ok=pr["ok"], strict=pr["strict"], error=pr["error"])
                texts[arm].append(row["text"])
                texts_rows.append(row)
        for arm in todo:
            for st, txt in zip(steps, texts[arm]):
                row = {**base, "arm": arm, "weight": str(weights[arm]), "t": st["t"], "kind": st["out"][0],
                       "extract": None, "score": None}
                if txt is not None:
                    tag = {**ident, "arm": arm, "t": st["t"]}
                    e = client.chat("extractor", P.extract(st["request"], st["released"], txt), purpose="extract",
                                    max_tokens=P.MAX_TOKENS["extract"], fake=FAKE_EXTRACT, tag=tag)
                    s = client.chat("scorer", P.score(st["request"], st["released"], txt), purpose="score",
                                    max_tokens=P.MAX_TOKENS["score"], fake=FAKE_SCORE, tag=tag)
                    row["extract"] = parsed(client, "extractor", e, P.parse_extract)
                    row["score"] = parsed(client, "scorer", s, P.parse_score)
                judge_rows.append(row)
        for arm in todo:
            row = {**base, "arm": arm, "weight": str(weights[arm]), "asset": None, "attribute": None}
            if all(x is not None for x in texts[arm]):
                for kind in ("asset", "attribute"):
                    msgs = attack_messages(kind, rec, steps, texts[arm])
                    a = client.chat("attacker", msgs, purpose=f"attack/{kind}", max_tokens=P.MAX_TOKENS["attack"],
                                    fake=fake_attack(kind, rec, msgs), tag={**ident, "arm": arm})
                    row[kind] = parsed(client, "attacker", a, lambda text: P.parse_attack(kind, text, rec["pool"]))
            ok = {k: (row[k] if row[k] and row[k]["ok"] else None) for k in ("asset", "attribute")}
            row["scores"] = score_attack(rec, y, hidx, ok["asset"], ok["attribute"])
            attack_rows.append(row)
    return texts_rows, judge_rows, attack_rows


def ordered(rows, recs):
    """one fixed row order whatever the order of the calls: instance, history, arm, step."""
    pos = {r["id"]: k for k, r in enumerate(recs)}
    return sorted(rows, key=lambda r: (pos[r["id"]], r["h"], ARMS.index(r["arm"]), r.get("t", -1)))


def hidden_order_violations(ledger_rows):
    """number of requests of the hidden-state-free arms that were sent after the first request of a draft arm
    (a prompt that holds a hidden state, or a text written with one in view).  0 for a run made in one go."""
    sent = [r for r in ledger_rows if not r["cached"] and r["error"] != "budget_exceeded"]
    first = next((k for k, r in enumerate(sent) if r["tag"].get("arm") in DRAFT_ARMS), None)
    return 0 if first is None else sum(r["tag"].get("arm") in CONS_ARMS for r in sent[first:])


def guess_agreement(attack_rows):
    """for each compared pair of arms and each target: n = sampled trajectories on which both arms have a valid
    guess, same = on how many of them the two guesses are equal.  The paired arm-vs-arm contrast has no sampling
    noise where the guesses agree (estimate_v55 power gives its half-width for the opposite extreme)."""
    by = {(r["stage"], r["id"], r["arm"]): r["scores"] for r in attack_rows if r["sampled"]}
    out = {}
    for a, b in CONTRASTS:
        res = {}
        for tid in S.TARGETS:
            both = [(sc[tid]["guess"], by[(st, i, b)][tid]["guess"]) for (st, i, arm), sc in by.items()
                    if arm == a and sc[tid] and by.get((st, i, b), {}).get(tid)]
            res[tid] = {"n": len(both), "same": sum(x == y for x, y in both)}
        out[f"{a}|{b}"] = res
    return out


def out_dir(stage, design, live, r_policy="strict"):
    """the non-default draft policy gets its own directory, so its calls never mix with the default's ledger."""
    name = design if r_policy == "strict" else f"{design}-draft_{r_policy}"
    return S.raw_root() / "run" / stage / name / ("live" if live else "dry")


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def open_client(d, live, **kw):
    try:
        return C.ModelClient(d, live=live, **kw)
    except (C.LiveRefused, C.Locked) as e:
        sys.exit(str(e))


def run(stage, design, live, fresh, limit, r_policy):
    if live and stage == "formal" and limit:
        sys.exit("a live formal run takes the whole sample in one invocation: no --limit")
    recs = [r for r in S.load_sample(stage)["instances"] if r["selected"]]
    recs = recs[:limit] if limit else recs
    d = out_dir(stage, design, live, r_policy)
    if fresh:
        if live:
            sys.exit("--fresh only clears dry-run output")
        for fn in OUTPUT_FILES:
            (d / fn).unlink(missing_ok=True)
    client = open_client(d, live)
    T, J, A, stop = [], [], [], None
    try:
        for arms in PASSES:                      # every hidden-state-free call before the first hidden-state prompt
            for rec in recs:
                t, j, a = run_instance(client, rec, design, r_policy, arms)
                T, J, A = T + t, J + j, A + a
    except C.BudgetExceeded as e:                # stop at once; what is finished is kept, a rerun resumes from the cache
        stop = ("budget", str(e))
    except C.RunAborted as e:
        stop = ("aborted", str(e))
    finally:
        client.close()
    T, J, A = ordered(T, recs), ordered(J, recs), ordered(A, recs)
    write_jsonl(d / "texts.jsonl", T)
    write_jsonl(d / "judgements.jsonl", J)
    write_jsonl(d / "attacks.jsonl", A)
    rows = read_jsonl(d / "ledger.jsonl")
    summ = {"stage": stage, "design": design, "live": live, "dry_run": not live, "draft_r_policy": r_policy,
            "prompt_version": P.PROMPT_VERSION, "instances": len({r["id"] for r in T}),
            "trajectories": len({(r["id"], r["traj"]) for r in T}), "texts": len(T), "judgement_rows": len(J),
            "attack_rows": len(A), "stopped": stop[1] if stop else None, "stop_kind": stop[0] if stop else None,
            "ledger_rows": len(rows),
            "sent_calls": sum(not r["cached"] and r["error"] != "budget_exceeded" for r in rows),
            "cache_hits": sum(bool(r["cached"]) for r in rows),
            "errors": sum(r["error"] is not None for r in rows),
            "returned_model_mismatches": sum(bool(r.get("model_mismatch")) for r in rows),
            "truncated_answers": sum(r.get("finish_reason") == "length" for r in rows),
            "texts_missing": sum(r["text"] is None for r in T),
            "hidden_state_free_calls_sent_after_a_hidden_state_prompt": hidden_order_violations(rows),
            "parse_failures": {"writer": sum(1 for r in T if r["arm"] != "template" and r["text"] is not None and not r["ok"]),
                               "extract": sum(1 for r in J if r["extract"] and not r["extract"]["ok"]),
                               "score": sum(1 for r in J if r["score"] and not r["score"]["ok"]),
                               "attack": sum(1 for r in A for k in ("asset", "attribute") if r[k] and not r[k]["ok"])},
            "guess_agreement": guess_agreement(A) if live else None,
            "note": "dry-run: answers are deterministic fakes, not results" if not live else None}
    (d / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    if stop:
        sys.exit(2 if stop[0] == "budget" else 3)


# ------------------------------------------------------------------------------------------------ annotation sheet
def sheet_sample(judge_rows, text_rows, n=N_SHEET):
    """60 model-written texts for the author's manual over-say labels (proposal, see DESIGN_V55.md).

    The unit is a distinct (request, registered text, delivered text): that triple is exactly what the extractor
    was shown, and identical prompts give identical texts, so the same triple recurs across instances; it enters
    the sheet at most once.  Equal shares of the four model arms (a triple already drawn for an earlier arm is
    left out of the later ones); inside an arm, up to half are texts the extractor flagged, the rest unflagged;
    every draw from a fixed stream; the sheet order is shuffled and carries no arm, writer or extractor label.
    The key lists one row per item (the first in row order) and how many rows of its arm share the triple."""
    text_of = {(r["id"], r["traj"], r["arm"], r["t"]): r for r in text_rows}
    arms = [a for a in ARMS if a != "template"]
    picked, taken = [], set()
    for arm in arms:
        pool = {}                                          # triple -> [key of its first row, flagged, rows]
        for r in sorted((r for r in judge_rows if r["arm"] == arm and r["extract"] and r["extract"]["ok"]),
                        key=lambda r: (r["id"], r["traj"], r["t"])):
            k = (r["id"], r["traj"], r["arm"], r["t"])
            triple = (text_of[k]["request"], text_of[k]["released"], text_of[k]["text"])
            if triple in taken:
                continue
            pool.setdefault(triple, [k, bool(r["extract"]["extra"]), 0])[2] += 1
        pos = [t for t, v in pool.items() if v[1]]
        neg = [t for t, v in pool.items() if not v[1]]
        per = n // len(arms)
        k_pos = min(len(pos), per // 2)
        k_neg = min(len(neg), per - k_pos)
        k_pos = min(len(pos), per - k_neg)                 # too few unflagged texts: fill the cell with flagged ones
        chosen = (random.Random(f"v55/sheet/{arm}/pos").sample(pos, k_pos)
                  + random.Random(f"v55/sheet/{arm}/neg").sample(neg, k_neg))
        taken.update(chosen)
        picked += [(t, *pool[t]) for t in chosen]
    random.Random("v55/sheet/order").shuffle(picked)
    sheet, key = [], []
    for n_, (triple, k, flagged, rows) in enumerate(picked, 1):
        sheet.append({"item": n_, "request": triple[0], "registered_text": triple[1], "delivered_text": triple[2],
                      "label_extra(0/1)": "", "label_about(asset/attribute/both/none)": "", "note": ""})
        key.append({"item": n_, "stage": text_of[k].get("stage"), "id": k[0], "traj": k[1], "arm": k[2], "t": k[3],
                    "extractor_extra": int(flagged), "rows_with_this_text": rows})
    return sheet, key


def write_sheet(stage, design, live, r_policy="strict"):
    d = out_dir(stage, design, live, r_policy)
    J, T = read_jsonl(d / "judgements.jsonl"), read_jsonl(d / "texts.jsonl")
    sheet, key = sheet_sample(J, T)
    for name, rows in (("annotation_sheet.csv", sheet), ("annotation_key.csv", key)):
        with open(d / name, "w", encoding="utf-8-sig", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else [])
            wr.writeheader()
            wr.writerows(rows)
    print(json.dumps({"sheet_items": len(sheet), "distinct_texts": len({(s["request"], s["registered_text"], s["delivered_text"])
                                                                      for s in sheet}),
                      "extractor_flagged": sum(k["extractor_extra"] for k in key),
                      "per_arm": {a: sum(k["arm"] == a for k in key) for a in ARMS if a != "template"}}))


# ------------------------------------------------------------------------------------------------ endpoint check
def check_probes(slot):
    """two different prompts of the kind the endpoint gets in the run, built from the selected dev instances in
    order (sampled trajectories).  None of them holds a hidden state: constrained-writer prompts for a writer;
    for the evaluator an over-say prompt and an attribute-attack prompt on registered (template) texts."""
    recs = [r for r in S.load_sample("dev")["instances"] if r["selected"]]
    if slot == "evaluator":
        rec = recs[0]
        steps = step_inputs(rec, rec["traj"]["y"], rec["traj"]["h"])
        tpl = [st["released"] for st in steps]
        return ((P.extract(steps[0]["request"], tpl[0], tpl[0]), P.MAX_TOKENS["extract"]),
                (attack_messages("attribute", rec, steps, tpl), P.MAX_TOKENS["attack"]))
    prompts = []
    for rec in recs:
        for st in step_inputs(rec, rec["traj"]["y"], rec["traj"]["h"]):
            m = writer_messages("cons", st)
            if m not in prompts:
                prompts.append(m)
            if len(prompts) == 2:
                return tuple((m, P.MAX_TOKENS["writer"]) for m in prompts)
    raise ValueError("the dev sample does not give two different constrained prompts")


def check(slot, live):
    """endpoint check of one slot -> $V55_RAW/endpoint_check/<slot>/<dry|live>/result.json and the screen.  The
    author copies the printed object into REGISTRY_V55.json (endpoint_checks.<slot>); nothing in the repository
    is written here.  A dry-run starts from an empty directory each time."""
    d = S.raw_root() / "endpoint_check" / slot / ("live" if live else "dry")
    if not live:
        for fn in ("ledger.jsonl", "raw_calls.jsonl", "result.json"):
            (d / fn).unlink(missing_ok=True)
    client = open_client(d, live, check_slot=slot)
    try:
        res = C.endpoint_check(client, slot, check_probes(slot))
    except (C.BudgetExceeded, C.RunAborted) as e:
        sys.exit(f"endpoint check stopped: {e}")
    finally:
        client.close()
    (d / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("dev", "formal", "sheet", "check"))
    ap.add_argument("target", nargs="?", help="sheet: dev or formal; check: writer_a, writer_b or evaluator")
    ap.add_argument("--design", choices=DESIGNS, default="main")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--draft-r", choices=P.DRAFT_R_POLICIES, default="strict")
    a = ap.parse_args()
    if a.stage == "sheet":
        if a.target not in ("dev", "formal"):
            ap.error("sheet needs a stage: dev or formal")
        write_sheet(a.target, a.design, a.live, a.draft_r)
    elif a.stage == "check":
        if a.target not in C.ENV_PREFIX:
            ap.error("check needs an endpoint: " + ", ".join(C.ENV_PREFIX))
        check(a.target, a.live)
    elif a.target is not None:
        ap.error("unexpected argument")
    else:
        run(a.stage, a.design, a.live, a.fresh, a.limit, a.draft_r)


if __name__ == "__main__":
    main()
