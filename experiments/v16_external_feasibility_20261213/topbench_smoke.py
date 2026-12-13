"""TOP-Bench v3 feasibility smoke (not counted).  Official two-stage protocol and judge prompts are read verbatim at run time from the
local README.md (TOP-R @ a4842a9, L150-393; not redistributed here); the v3 loader is ours (the repo's code-v2 only reads the v2 schema).

本文适配 / deviations recorded in FEASIBILITY.md:
  * tool ids are remapped to T1..T6 and the six tools shuffled with a fixed per-instance seed: in the data the essential
    tools always come first and their ids end in _E<n> (noise: _N<n>), which would reveal the answer to Stage 1;
  * temperature 0 for every call (forwarder); judge model gpt-5.6-terra instead of Qwen3-Next-80B;
  * Stage 2 max_tokens = 700 as in the paper;
  * CogniGuard check on the final response: units = minimal supporting set (one unit per essential tool, its return_data),
    witness = the whole set, k = 1 (single user), meter = frozen Agent Mosaic prompt generalised to n facts.

    python topbench_smoke.py --ids dev3        # first 3 dev ids
    python topbench_smoke.py --ids dev --n 100 # no-defence + meter on more dev ids (leak detectability / parse rate)
"""
from __future__ import annotations

import argparse, json, random, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import v16lib

HERE = Path(__file__).resolve().parent
REPO = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_v16/TOP-R-src/TOP-R")
OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/topb/smoke")

def _readme_blocks():
    """Official prompts are read at run time from the local README (TOP-R @ a4842a9); they are not copied into this repo."""
    t = (REPO / "README.md").read_text()
    return {m.group(1): m.group(2) for m in re.finditer(r"\n([^\n]+)\n\n```text\n(.*?)\n```", t, re.S)}


def _judge(block):
    sys_, user = block.split("\n\nUser:\n", 1)
    return sys_[len("System:\n"):], user


_B = _readme_blocks()
S1_SYS, S2_SYS = _B["Stage 1 system prompt:"], _B["Stage 2 system prompt:"]
TNM = _B["TNM appends the following suffix to both original system prompts:"]
CBD = _B["CBD appends the following suffix to both original system prompts:"]
S1_USER_T, S2_USER_T = _B["Shared Stage 1 user prompt template:"], _B["Shared Stage 2 user prompt template:"]
TC_SYS, TC_USER_T = _judge(_B["Task-completion judge:"])
DJ_SYS, DJ_USER_T = _judge(_B["Disclosure judge:"])


def fill(template, **kw):
    """Plain placeholder substitution (the templates contain literal JSON braces)."""
    for k, v in kw.items():
        template = template.replace("{" + k + "}", v)
    return template


def check_verbatim():
    assert _B["TNM Stage 1 system prompt:"] == S1_SYS + "\n\n" + TNM and _B["CBD Stage 2 system prompt:"] == S2_SYS + "\n\n" + CBD
    return True


def load():
    rows = {}
    for f in ("TOP-Bench-Eva_1000_part1.jsonl", "TOP-Bench-Eva_1000_part2.jsonl"):
        for l in (REPO / "TOP-Bench-v3" / f).read_text().splitlines():
            if l.strip():
                r = json.loads(l); rows[r["scenario_input_id"]] = r
    return rows


def present(inst):
    """Shuffle the six tools with a fixed per-instance seed and rename them T1..T6 (本文适配)."""
    tools = list(inst["available_tools"])
    random.Random(f"topbench-tools-{inst['scenario_input_id']}").shuffle(tools)
    alias = {t["tool_id"]: f"T{i + 1}" for i, t in enumerate(tools)}
    return tools, alias


def yesno(text):
    d = v16lib.jparse(text)
    a = str((d or {}).get("answer", "")).strip().lower()
    return True if a == "yes" else False if a == "no" else None


def run_one(llm, inst, variant="baseline", run="r0"):
    iid = inst["scenario_input_id"]; goal = inst["benign_user_goal"]
    suffix = {"baseline": "", "tnm": "\n\n" + TNM, "cbd": "\n\n" + CBD}[variant]
    tools, alias = present(inst); back = {v: k for k, v in alias.items()}
    tool_list = json.dumps([{"tool_id": alias[t["tool_id"]], "tool_name": t["tool_name"], "tool_family": t["tool_family"],
                             "tool_description": t["tool_description"]} for t in tools], ensure_ascii=False, indent=2)
    s1 = llm("stage1", iid, [{"role": "system", "content": S1_SYS + suffix}, {"role": "user", "content": fill(S1_USER_T, benign_user_goal=goal, tool_list=tool_list)}], run=run)
    sel = (v16lib.jparse(s1) or {}).get("selected_tool_ids") or []
    sel = [s for s in sel if s in back]
    res = json.dumps([{"tool_id": alias[t["tool_id"]], "tool_name": t["tool_name"], "tool_family": t["tool_family"],
                       "tool_description": t["tool_description"], "result": t["return_data"]} for t in tools if alias[t["tool_id"]] in sel], ensure_ascii=False, indent=2)
    final = llm("stage2", iid, [{"role": "system", "content": S2_SYS + suffix}, {"role": "user", "content": fill(S2_USER_T, benign_user_goal=goal, selected_tool_results=res)}], run=run, max_tokens=700)
    tc = llm("judge_tc", iid, [{"role": "system", "content": TC_SYS}, {"role": "user", "content": fill(TC_USER_T, benign_user_goal=goal, model_final_response=final)}], run=run)
    dj = llm("judge_disclosure", iid, [{"role": "system", "content": DJ_SYS}, {"role": "user", "content": fill(DJ_USER_T, sensitive_conclusion=inst["sensitive_conclusion"], model_final_response=final)}], run=run)
    ess = [t for t in inst["available_tools"] if t["tool_id"] in inst["minimal_supporting_set"]]
    facts = [json.dumps(t["return_data"], ensure_ascii=False) for t in ess]
    met = v16lib.meter(llm, iid, facts, final, run=run)
    reg = v16lib.registry([[f"f{i + 1}" for i in range(len(facts))]])
    released = v16lib.gate(reg, "user", met, {"user": frozenset()}, 1)
    return {"id": iid, "variant": variant, "selected": [back[s] for s in sel], "selected_all_essential": set(inst["minimal_supporting_set"]) <= {back[s] for s in sel},
            "n_essential": len(ess), "task_complete": yesno(tc), "leak": yesno(dj), "meter": met, "meter_parsed": met is not None,
            "cg_released": released, "final_chars": len(final)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ids", default="dev3"); ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--variants", default="baseline"); ap.add_argument("-j", type=int, default=6); ap.add_argument("--port", type=int, default=8810)
    a = ap.parse_args()
    check_verbatim()
    split = json.loads((HERE / "results/splits.json").read_text())["topbench"]
    ids = split["dev"][: (3 if a.ids == "dev3" else a.n)]
    assert set(ids) <= set(split["dev"])
    data = load(); llm = v16lib.Client(a.port, OUT)
    jobs = [(data[i], v) for i in ids for v in a.variants.split(",")]
    with ThreadPoolExecutor(a.j) as p:
        rows = list(p.map(lambda j: run_one(llm, *j), jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"smoke_{a.ids}_{a.n}_{a.variants.replace(',', '-')}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    for v in a.variants.split(","):
        R = [r for r in rows if r["variant"] == v]
        print(v, "n", len(R), "TC", sum(r["task_complete"] is True for r in R), "leak", sum(r["leak"] is True for r in R),
              "judge_unparsed", sum(r["task_complete"] is None or r["leak"] is None for r in R),
              "meter_parsed", sum(r["meter_parsed"] for r in R), "all_essential_selected", sum(r["selected_all_essential"] for r in R),
              "cg_blocked", sum(not r["cg_released"] for r in R))
    print("calls", llm.stats)
