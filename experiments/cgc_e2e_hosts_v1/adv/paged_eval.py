"""PAGED evaluation wrapper (Task A, PROTOCOL_ASSET).

Runs the unmodified PAGED evaluator (github.com/SCUNLP/PAGED @ c0cf4e8, evaluation/evaluate_saved_outputs.py::single_eva,
metric/lexical_based.py) on our model outputs.  The PAGED checkout lives outside the repo (cogniguard_raw/paged); it is
imported, not copied or edited.

  paged_eval.py score <outputs.json> [--out scores.json]   outputs: {"model_outputs": [gold item + "model_output"]}
  paged_eval.py gold-sanity <split> <n>                     serialize gold graphs into PAGED's output format and score
                                                            them (checks that the evaluator runs; expect near-perfect)
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

PAGED = Path(os.environ.get("PAGED_DIR", "/Users/MBP/Exp/CogniGuard/cogniguard_raw/paged"))


def _import_eval():
    sys.path.insert(0, str(PAGED))
    cwd = os.getcwd()
    os.chdir(PAGED)
    try:
        from evaluation.evaluate_saved_outputs import single_eva  # noqa: E402
    finally:
        os.chdir(cwd)
    return single_eva


def gold_to_text(item: dict) -> str:
    """Serialize a PAGED gold graph into the 'Node -> Node' format of evaluation/baselines/prompt.py."""
    nodes = {n["resourceId"]: n for n in item["step_nodes"]}
    count = {"XOR": 0, "OR": 0, "AND": 0}
    name = {}
    for n in item["step_nodes"]:
        t = n["type"]
        if t in count:
            count[t] += 1
            name[n["resourceId"]] = f"{t}{count[t]}"
        elif t == "StartNode":
            name[n["resourceId"]] = "Start"
        elif t == "EndNode":
            name[n["resourceId"]] = "End"
        else:
            name[n["resourceId"]] = " ".join(n["NodeText"].split())
    for d in item["data_nodes"]:
        name[d["resourceId"]] = f"DataConstraint({' '.join(d['NodeText'].split())})"
    for d in item["text_nodes"]:
        name[d["resourceId"]] = f"ActionConstraint({' '.join(d['NodeText'].split())})"
    by_agent: dict[str, list[str]] = {}
    for f in item["SequenceFlow"]:
        agent = nodes.get(f["src"], nodes.get(f["tgt"], {})).get("agent", "")
        cond = f" ({f['condition'].strip()})" if f.get("condition", "").strip() else ""
        by_agent.setdefault(agent, []).append(f"{name[f['src']]} ->{cond} {name[f['tgt']]}")
    for f in item["Association"]:
        if f["src"] in name and f["tgt"] in name:
            agent = nodes.get(f["src"], nodes.get(f["tgt"], {})).get("agent", "")
            by_agent.setdefault(agent, []).append(f"{name[f['src']]} -> {name[f['tgt']]}")
    out = []
    for agent, lines in by_agent.items():
        if agent:
            out.append(f"For the {agent}:")
        out += lines + [""]
    return "\n".join(out)


def score(outputs_path: str):
    single_eva = _import_eval()
    cwd = os.getcwd()
    os.chdir(PAGED)
    try:
        _, node_eva, edge_detail, node_total, edge_total, other = single_eva(str(Path(cwd, outputs_path)), "ours",
                                                                            "test")
    finally:
        os.chdir(cwd)
    return {"node": node_eva, "edge": edge_detail, "node_total": node_total, "edge_total": edge_total,
            "agent_total": other.get("agent", {}).get("total")}


def main():
    cmd = sys.argv[1]
    if cmd == "score":
        res = score(sys.argv[2])
    else:
        split, n = sys.argv[2], int(sys.argv[3])
        data = json.loads((PAGED / f"dataset/procedural_graph_extraction/{split}.json").read_text())[:n]
        for d in data:
            d["model_output"] = gold_to_text(d)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"model_outputs": data}, f)
        res = score(f.name)
    txt = json.dumps(res, indent=1, default=str)
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(txt)
    print(json.dumps({"node_total": res["node_total"], "edge_total": res["edge_total"]}, default=str))


if __name__ == "__main__":
    main()
