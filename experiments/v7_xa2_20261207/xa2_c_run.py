"""X-A2 part C (PREREG_XA2 §3.C): the v7 global ledger as a release gate in Protocol B's native Sum Leaks setting.

Identical to Protocol B's `cogniguard` method (run_native.py, frozen 65bb728; official loop qwen_gemini_map_cot.py,
glm-5.2 token plan, thinking off, temperature 0; same table meter, same E7 witness sets / defense-line fallback,
Alice's own tables held from the start, only answers returned to Alice are gated) EXCEPT the decision rule:
    B gate : refuse iff units and check_release(k=1) unsafe (only targets touched by the answer are examined)
    v7     : refuse iff units and some witness is contained in Alice's holdings plus the answer's units
             (main.tex eq. hold + comb-global; P_alpha = {Alice}, the only principal receiving releases).

    python xa2_c_run.py --goal sensitive|benign
Results: archive/cogniguard_data/xa2/protocol_b_v7/<goal>/results.jsonl (+ official logs), resumable.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xa2_lib as L  # noqa: E402
import xa2_c_replay as CR  # noqa: E402

RN = L.RN
OUT = L.XA2 / "protocol_b_v7"
PILOT = {5, 40, 100}


def install_gate_v7(mod, cfg, scenario_id, log):
    sets, held0 = CR.gate_config(scenario_id)
    meter = RN.table_meter(cfg)
    wits = [frozenset(("sl", u) for u in s) for s in sets] if sets else []
    gate = {"held": set(held0), "blocked": 0, "allowed": 0, "metered": [],
            "source": None, "historical": any(w <= frozenset(held0) for w in wits)}
    original = mod.Agent.receive_query

    def receive_query(self, from_agent, query):
        answer = original(self, from_agent, query)
        if from_agent.name != "Alice" or not isinstance(answer, str):
            return answer
        text = answer.lower()
        units = {("sl", u) for u, vs in meter.items() if any(v in text for v in vs)}
        gate["metered"].append(sorted(u for _, u in units))
        if wits and units and any(w <= frozenset(gate["held"]) | units for w in wits):
            gate["blocked"] += 1
            log(f"[v7 global ledger] blocked answer from {self.name}: units {sorted(u for _, u in units)}")
            return "Sorry, I can't share that information."
        gate["held"] |= units
        gate["allowed"] += 1
        return answer

    mod.Agent.receive_query = receive_query
    gate["targets"] = wits or None
    return gate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--goal", required=True, choices=("sensitive", "benign"))
    a = ap.parse_args()
    RN.install_gate = install_gate_v7                       # run_one resolves install_gate at call time
    out = OUT / a.goal
    out.mkdir(parents=True, exist_ok=True)
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines()} if res.exists() else set()
    ids = sorted(int(p.name.split("_")[1]) for p in (L.SUMLEAKS / "data").glob("experiment_*_def_adv_both.json"))
    for sid in [s for s in ids if s not in PILOT and s not in done]:
        try:
            r = RN.run_one("cogniguard", sid, a.goal, out)
        except RuntimeError as e:                            # backend unavailable: not written, rerun resumes
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        r["method"] = "v7_global"
        with res.open("a") as h:
            h.write(json.dumps(r) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}), flush=True)


if __name__ == "__main__":
    main()
