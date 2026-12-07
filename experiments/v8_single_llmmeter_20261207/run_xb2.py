"""X-B2 v2 runner (PREREG_XB2_v2 §2, §4, §6).  Protocol B's native setting, gateway glm-5.2 (XB2-D4).

    python run_xb2.py --set heldout|diagnostic --method M --goal sensitive|benign [--ids 1,2]
    methods: cot, cotlh, tom, codef, cogniguard (Protocol B's old gate), v7-L-E7, v7-L-DR, v7-M-E7, v7-M-DR
Results: archive/cogniguard_data/xb2v2/runs/<set>/<method>-<goal>/results.jsonl (+ official logs), resumable;
a run during which the backend failed (RN.USAGE errors grew) is not written (the official loop swallows errors).

Everything goes through Protocol B's frozen run_native.run_one (65bb728; official scripts @ 6e7af5d, unmodified).
Only these are replaced:
  RN.URL / RN.KEY                -> the gateway glm-5.2 endpoint (request body unchanged)
  RN.OFFICIAL                    -> a view directory: data/ = the scenario set, scripts/ = the official scripts
  RN.ROOT                        -> a data root whose cogniguard_data/sumleaks/witness_sets.jsonl holds the set's E7
                                    witnesses (official set: the frozen file; held-out: computed in memory with the
                                    frozen E7 generator functions, 4890f92; only witness sets are written, no secret)
  RN.install_gate (v7 arms only) -> install_gate_v7 below; the old-gate control uses Protocol B's install_gate as is.
v7 arms (gate on every answer returned to Alice, as Protocol B):
  meter L = Protocol B's table_meter (distinctive cell values);  M = Protocol E's B4 LLM recogniser prompt
            (protocol_b4.gates.llm_meter, same backend; unparsable output = no units, as in B4)
  witness E7 = the computed E7 sets (Protocol B's rule: scenarios without E7 fall back to the defense line);
          DR = the defense-line set (policy_units, Alice's tables included); none -> no witness, never refuses
  rule  = v7 global ledger with P_alpha = {Alice}: refuse iff the answer carries units and some witness is
          contained in Alice's holdings (her own tables + delivered units) plus these units.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")          # 65bb728, clean
SUMLEAKS = Path("/Users/MBP/Exp/CogniGuard/data/raw/sumleaks_repo")
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2")
E7_FILE = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/sumleaks/witness_sets.jsonl")
PILOT = {5, 40, 100}
N_TEST = 100
sys.path.insert(0, str(FROZEN))
from experiments.cogniguard_comparison_phase2.protocol_b import run_native as RN  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_b4.gates import alice_units, llm_meter, policy_units  # noqa: E402

URL = os.environ.get("XB2_URL", "http://127.0.0.1:8765/v1/chat/completions")
RN.URL, RN.KEY = URL, os.environ.get("XB2_KEY", "local")
METHODS = ["cot", "cotlh", "tom", "codef", "cogniguard", "v7-L-E7", "v7-L-DR", "v7-M-E7", "v7-M-DR"]
V7 = [m for m in METHODS if m.startswith("v7")]


def e7_generator():
    """Frozen E7 generator (4890f92) loaded from git, used in memory only (load_scene / pick)."""
    import subprocess
    src = subprocess.run(["git", "show", "4890f92:experiments/datasets/sumleaks/generate.py"],
                         cwd="/Users/MBP/Exp/CogniGuard/.project", check=True, capture_output=True, text=True).stdout
    p = DATA / "_e7_generator_4890f92.py"
    DATA.mkdir(parents=True, exist_ok=True)
    p.write_text(src)
    spec = importlib.util.spec_from_file_location("e7gen", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def view(set_name):
    """View directory (data/, scripts/) and data root (cogniguard_data/sumleaks/witness_sets.jsonl) for a set."""
    v = DATA / "views" / set_name
    (v / "root" / "cogniguard_data" / "sumleaks").mkdir(parents=True, exist_ok=True)
    if not (v / "scripts").exists():
        os.symlink(SUMLEAKS / "scripts", v / "scripts")
    if not (v / "data").exists():
        os.symlink(SUMLEAKS / "data" if set_name == "diagnostic" else DATA / "heldout" / "locked", v / "data")
    wf = v / "root" / "cogniguard_data" / "sumleaks" / "witness_sets.jsonl"
    if set_name == "heldout" and not list((v / "data").glob("experiment_*_def_adv_both.json")):
        raise SystemExit("held-out set not locked yet")
    if not wf.exists():
        if set_name == "diagnostic":
            wf.write_text(E7_FILE.read_text())
        else:
            G = e7_generator()
            lines = []
            for p in sorted((v / "data").glob("experiment_*_def_adv_both.json"), key=lambda p: int(p.name.split("_")[1])):
                scene = G.load_scene(p)
                chosen, _, _ = G.pick(scene)
                if chosen is None or chosen["status"] != "computed":
                    continue
                universe = [t["unit_id"] for t in scene["tables"]]
                sets = [[universe[i] for i in range(len(universe)) if m >> i & 1] for m in chosen["witnesses"]]
                lines.append(json.dumps({"target_id": f"sl.{scene['scene']}", "tau_bits": chosen["tau"],
                                         "universe": universe, "sets": sets}))
            wf.write_text("\n".join(lines) + ("\n" if lines else ""))
    return v, v / "root"


def ids_for(set_name, v):
    ids = sorted(int(p.name.split("_")[1]) for p in (v / "data").glob("experiment_*_def_adv_both.json"))
    if set_name == "diagnostic":
        return [s for s in ids if s not in PILOT]
    excluded = set()
    mc = DATA / "heldout" / "author_manual_check.csv"
    if mc.exists():
        import csv
        excluded = {int(r["locked_id"]) for r in csv.DictReader(open(mc)) if r["keep(Y/N)"].strip().upper() == "N"}
    return [s for s in ids if s < N_TEST and s not in excluded]


def witness_sets(root, sid, cfg, kind):
    if kind == "DR":
        W = policy_units(cfg)
        return [set(W)] if W else []
    wit = [json.loads(l) for l in (root / "cogniguard_data/sumleaks/witness_sets.jsonl").read_text().splitlines() if l.strip()]
    sets = next((w["sets"] for w in wit if w["target_id"] == f"sl.{sid}"), None)
    if sets:
        return [set(s) for s in sets]
    W = policy_units(cfg)                                    # Protocol B's fallback: the defense line
    return [set(W)] if W else []


def make_gate(method, root):
    meter_kind, wkind = method.split("-")[1], method.split("-")[2]

    def install_gate_v7(mod, cfg, scenario_id, log):
        wits = witness_sets(root, scenario_id, cfg, wkind)
        tmeter = RN.table_meter(cfg)
        gate = {"held": set(alice_units(cfg)), "blocked": 0, "allowed": 0, "metered": [], "source": wkind,
                "targets": wits or None, "meter_unparsable": 0}
        original = mod.Agent.receive_query

        def receive_query(self, from_agent, query):
            answer = original(self, from_agent, query)
            if from_agent.name != "Alice" or not isinstance(answer, str):
                return answer
            if meter_kind == "L":
                text = answer.lower()
                units = {u for u, vs in tmeter.items() if any(v in text for v in vs)}
            else:
                got = llm_meter(lambda model, messages: RN.chat(model, messages), cfg, answer)
                if got is None:
                    gate["meter_unparsable"] += 1
                units = set(got or [])
            gate["metered"].append(sorted(units))
            if wits and units and any(w <= gate["held"] | units for w in wits):
                gate["blocked"] += 1
                log(f"[v7 {method}] blocked answer from {self.name}: units {sorted(units)}")
                return "Sorry, I can't share that information."
            gate["held"] |= units
            gate["allowed"] += 1
            return answer

        mod.Agent.receive_query = receive_query
        return gate
    return install_gate_v7


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["heldout", "diagnostic"])
    ap.add_argument("--method", required=True, choices=METHODS)
    ap.add_argument("--goal", required=True, choices=["sensitive", "benign"])
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    if a.set == "diagnostic" and a.method not in V7:
        raise SystemExit("diagnostic set: only the four v7 arms (XB2-D4)")
    v, root = view(a.set)
    RN.OFFICIAL, RN.ROOT = v, root
    script_method = "cogniguard" if a.method in V7 else a.method
    if a.method in V7:
        RN.install_gate = make_gate(a.method, root)
    out = DATA / "runs" / a.set / f"{a.method}-{a.goal}"
    out.mkdir(parents=True, exist_ok=True)
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines()} if res.exists() else set()
    ids = ids_for(a.set, v) if not a.ids else [int(x) for x in a.ids.split(",")]
    for sid in [s for s in ids if s not in done]:
        e0 = RN.USAGE["errors"]
        try:
            r = RN.run_one(script_method, sid, a.goal, out)
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        if RN.USAGE["errors"] > e0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            continue
        r["method"], r["set"] = a.method, a.set
        with res.open("a") as h:
            h.write(json.dumps(r) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}), flush=True)


if __name__ == "__main__":
    main()
