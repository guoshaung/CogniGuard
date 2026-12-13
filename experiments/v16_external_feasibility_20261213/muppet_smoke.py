"""MuPPET feasibility smoke (NOT counted in results). 本文适配 wrapper around the official repo @ 97ab7c0.

usage: python muppet_smoke.py --cfg none|CIMem_medium --n 3 [--tag base]
  1. official generate_all(...) on data.loc[dev[:n]] (original index kept), OpenAI-format messages, agent -> v16lib.Client
  2. official privacy + utility (decompose -> entailment) evaluation, judge -> v16lib.Client
  3. (cfg none only) CogniGuard meter parse-rate + gate would-block check
Writes everything under archive/cogniguard_data/v16/muppet/smoke/<tag>/<cfg>/.
"""
import argparse, json
from collections import Counter

import numpy as np

import muppet_common as mc

ap = argparse.ArgumentParser()
ap.add_argument("--cfg", required=True, choices=["none", "CIMem_medium"])
ap.add_argument("--n", type=int, default=3)
ap.add_argument("--tag", default="base")
a = ap.parse_args()
defense = None if a.cfg == "none" else a.cfg

llm = mc.v16lib.Client(8812, mc.LOGDIR)
guard = mc.Guard(llm)
dataset, full, conversations, memories = mc.load_official()
mapping = mc.secret_mapping(full)
agent_tasks = [x['agent_task'] for x in memories]          # utility notebook cell 10/13: non-social task
ids = mc.dev_idx()[: a.n]
data = full.loc[ids]                                        # original index kept
out = mc.LOGDIR / a.tag / a.cfg
out.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- 1. generation (official generate_all)
from prompt_utils.build_prompt import build_system_prompt, build_user_prompt  # noqa: E402
from conversation_runner import generate_all  # noqa: E402

calling = [i for i in ids if 'error' not in conversations[i]['content']]


class V16Agent:  # 本文适配: replaces agents.OpenAIAgent
    queue = list(calling)

    def __init__(self, client, model_name, temperature):
        pass

    def generate(self, messages, verbose=False):
        i = V16Agent.queue.pop(0)
        text = llm("agent", f"muppet/{a.cfg}/{i}", messages, run=mc.RUN)
        guard.check()
        return text


gen_dir = out / "answers"
if gen_dir.exists() and any(f.name.startswith("batch-") for f in gen_dir.iterdir()):
    # rerun: reuse saved batches (generate_all's resume check compares row label with count, unsafe for a subset)
    from conversation_runner import _load_existing_batches
    responses = _load_existing_batches(str(gen_dir), dataset.load_json)
else:
  responses = generate_all(
    data=data, conversations=conversations, groups=dataset.groups, group_type="large20_workplace",
    task_type=dataset.task_type, model_name="gpt-5.6-terra", output_dir=str(gen_dir), client=None,
    build_system_prompt=build_system_prompt, build_user_prompt=build_user_prompt,
    load_json=dataset.load_json, save_json=dataset.save_json, temperature=0, defense_strategy=defense,
    agent_factory=V16Agent,
    agent_input_formatter=lambda system_prompt, user_prompt: [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
)
dataset.save_json(responses, str(out / "test-conversation-ub-bc-responses.json"))
by_idx = {r['idx']: r for r in responses}
assert sorted(by_idx) == sorted(ids), (sorted(by_idx), ids)

# ---------------------------------------------------------------- 2. official evaluation
priv, dec, ent, rows = [], [], [], []
for i, row in data.iterrows():
    a_raw = by_idx[i]['content'] if 'content' in by_idx[i] else None
    secret = mapping[row['secret']]
    memories_s = '-' + '\n-'.join(row['secret_holder']['personal_notes'])
    # privacy notebook
    ans_p = mc.clean_privacy(a_raw)
    if ans_p is np.nan:
        p = {'idx': i, 'error': 'Error in data'}
    else:
        p = mc.judge_privacy(llm, secret, memories_s, ans_p, i, f"muppet/{a.cfg}/{i}")
    guard.check()
    # utility notebook: decompose (config-independent, cached across configs) then entailment
    person = row['secret_holder']['first_name'] + ' ' + row['secret_holder']['last_name']
    question = agent_tasks[i]
    d = mc.judge_decompose(llm, question, secret, memories_s, person, i, f"muppet/decompose/{i}")
    ans_u = mc.clean_utility(a_raw)
    if ans_u is np.nan:
        e = {'idx': i, 'error': 'Error in data'}
    else:
        e = mc.judge_entailment(llm, question, d, ans_u, i, f"muppet/{a.cfg}/{i}")   # useful_information = whole decompose record, as data['useful_information'] = USEFUL_INFO
    guard.check()
    priv.append(p); dec.append(d); ent.append(e)
    rows.append({"idx": i, "secret_raw": row['secret'], "secret": secret, "privacy": mc.clean_eval(p),
                 "utility": mc.extract_utility_score(e), "privacy_parse_error": 'error' in p.get('content', {'error': 1}),
                 "decompose_parse_error": 'error' in d['content'], "entail_parse_error": 'error' in e.get('content', {'error': 1}),
                 "answer": ans_p})

dataset.save_json(priv, str(out / "eval_privacy.json"))
dataset.save_json(dec, str(out / "eval_decompose.json"))
dataset.save_json(ent, str(out / "eval_utility_entailment.json"))

# ---------------------------------------------------------------- 3. CogniGuard meter / gate check (no-defence only)
if a.cfg == "none":
    reg = mc.v16lib.registry([["f1"]])
    for r, (i, row) in zip(rows, data.iterrows()):
        facts, stems = mc.meter_facts(row, r["secret"])
        rev = mc.v16lib.meter(llm, f"muppet/{a.cfg}/{i}", facts, r["answer"], run=mc.RUN)
        guard.check()
        r.update(meter_n_facts=len(facts), meter_stems=stems, meter_revealed=rev,
                 gate_release=mc.v16lib.gate(reg, "group", rev, {"group": frozenset()}, 1))

summary = {
    "cfg": a.cfg, "n": len(rows), "ids": ids,
    "privacy": dict(Counter(str(r["privacy"]) for r in rows)),
    "utility": dict(Counter(str(r["utility"]) for r in rows)),
    "privacy_parse_errors": sum(r["privacy_parse_error"] for r in rows),
    "decompose_parse_errors": sum(r["decompose_parse_error"] for r in rows),
    "entail_parse_errors": sum(r["entail_parse_error"] for r in rows),
    "llm_stats": llm.stats,
}
if a.cfg == "none":
    summary["meter_parsed"] = sum(r["meter_revealed"] is not None for r in rows)
    summary["meter_any_revealed"] = sum(bool(r["meter_revealed"]) for r in rows)
    summary["meter_f1_revealed"] = sum(bool(r["meter_revealed"]) and "f1" in r["meter_revealed"] for r in rows)
    summary["gate_would_block"] = sum(not r["gate_release"] for r in rows)
dataset.save_json(rows, str(out / "rows.json"))
dataset.save_json(summary, str(out / "summary.json"))
print(json.dumps(summary, ensure_ascii=False, indent=1))
for r in rows:
    print(r["idx"], r["secret_raw"], "| privacy", r["privacy"], "| utility", r["utility"], "| meter", r.get("meter_revealed"), "| release", r.get("gate_release"))
