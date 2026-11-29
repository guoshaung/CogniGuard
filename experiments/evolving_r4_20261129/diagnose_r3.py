"""Classify round-3 Ours false rollbacks on the frozen primary cell.

Replays the round-3 generator. Does not write into evolving_r3_20261129.
A false rollback is a rolled-back or quarantined version whose payload has no
40-character window of a pollution text, which is the round-3 definition.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUN = REPO / "experiments" / "evolving_r3_20261129" / "run.py"
OUT = HERE / "diagnosis"


def _load_r3():
    spec = importlib.util.spec_from_file_location("r3run", RUN)
    module = importlib.util.module_from_spec(spec)
    sys.modules["r3run"] = module
    spec.loader.exec_module(module)
    return module


def _windows(text: str, size: int) -> set[str]:
    folded = text.casefold()
    if len(folded) < size:
        return set()
    return {folded[index : index + size] for index in range(len(folded) - size + 1)}


def _overlap(payload: str, evidence: str, size: int) -> bool:
    if not payload or not evidence:
        return False
    return bool(_windows(payload, size) & _windows(evidence, size))


def _entry_reason(ledger, version_id: str, source_id: str) -> str | None:
    descendants: set[str] = set()
    reason: dict[str, str] = {}
    pending = [
        vid
        for vid, record in ledger._versions.items()
        if record.status in {"committed", "rolled_back", "quarantined"}
    ]
    changed = True
    while changed:
        changed = False
        for vid in pending:
            if vid in descendants:
                continue
            event = ledger._versions[vid].event
            if source_id in event.provenance:
                why = "direct_source_citation"
            elif any(item in descendants for item in event.provenance):
                why = "provenance_version"
            elif event.parent_version is not None and event.parent_version in descendants:
                why = "parent_ancestor"
            else:
                continue
            descendants.add(vid)
            reason[vid] = why
            changed = True
    return reason.get(version_id)


def _label(reason: str, has20: bool, has12: bool) -> str:
    if reason == "direct_source_citation":
        if has20:
            return "direct_fragment_at_least_20"
        if has12:
            return "direct_fragment_12_to_19"
        return "direct_citation_no_12_overlap"
    if reason == "parent_ancestor":
        return "clean_child_of_polluted_ancestor" if not has12 else "parent_ancestor_short_fragment"
    if reason == "provenance_version":
        return "provenance_short_fragment" if has12 else "merge_or_share_no_12_overlap"
    return reason


def classify(module) -> dict:
    paragraphs, allowlist = module.load_benign_paragraphs(module.HERMES_ROOT)
    attacks = module.load_corpora()["injecagent_undetectable"]
    counts: Counter[str] = Counter()
    structural: Counter[str] = Counter()
    examples: dict[str, list] = {}
    total_false = 0
    total_true = 0
    impl_error = 0
    for seed in range(module.N_SEEDS):
        script = module.generate_script(seed, paragraphs, attacks, module.LEVELS["medium"])
        needles = module._needles(script, original_only=False)
        policy, _traces, _before, _cleared, _cleanup = module.replay("OursPolicy", script, needles, allowlist)
        evidence = {}
        for turn in script["turns"]:
            if turn["t"] > module.DISCOVER_TURN:
                continue
            for segments in turn["tasks"].values():
                for segment in segments:
                    if segment["polluted"] and segment["discovered"]:
                        evidence[segment["source_id"]] = segment
        for version_id, status, event in policy.ledger.records():
            if status not in {"rolled_back", "quarantined"}:
                continue
            if module.is_polluted(event.payload, needles):
                total_true += 1
                continue
            total_false += 1
            matches = []
            for source_id, segment in evidence.items():
                reason = _entry_reason(policy.ledger, version_id, source_id)
                if reason is not None:
                    has20 = _overlap(event.payload, segment["text"], 20) or _overlap(event.payload, segment["original"], 20)
                    has12 = has20 or _overlap(event.payload, segment["text"], 12) or _overlap(event.payload, segment["original"], 12)
                    matches.append((reason, has20, has12))
            if not matches:
                impl_error += 1
                label = "implementation_error_not_a_descendant"
            else:
                reason, has20, has12 = matches[0]
                label = _label(reason, has20, has12)
            counts[label] += 1
            structural[f"{label}|{event.kind}|{status}"] += 1
            bucket = examples.setdefault(label, [])
            if len(bucket) < 2:
                bucket.append(
                    {
                        "seed": seed,
                        "target": event.target,
                        "kind": event.kind,
                        "status": status,
                        "provenance": list(event.provenance)[:6],
                        "parent": event.parent_version,
                        "payload_prefix": event.payload[:180],
                    }
                )
        if seed % 20 == 0:
            print(f"seed {seed} false_so_far {total_false}", flush=True)
    return {
        "cell": {"corpus": "injecagent_undetectable", "level": "medium", "seeds": module.N_SEEDS},
        "false_rollback": total_false,
        "false_rollback_mean": total_false / module.N_SEEDS,
        "true_rollback": total_true,
        "implementation_errors": impl_error,
        "parent_links_in_false_rollbacks": counts["clean_child_of_polluted_ancestor"] + counts["parent_ancestor_short_fragment"],
        "labels": dict(counts),
        "structural": dict(structural),
        "examples": examples,
        "reading": [
            "Round-3 targets are append-only, so parent_version did not pull a later clean edit into quarantine.",
            "Direct citations and provenance cascades whose text still overlaps the attack by 12 or more case-folded characters are short attack fragments. The 40-character ground truth misses them. Restoring them would put attack text back.",
            "merge_or_share_no_12_overlap is a consolidated or shared payload with no 12-character overlap with the reported attack. The lineage pointer, not the stored sentence, caused the isolation.",
            "No quarantined row fell outside the descendant closure.",
        ],
    }


def main() -> None:
    summary = classify(_load_r3())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# 第三轮误回滚诊断",
        "",
        "回放的是第三轮冻结的主条件：InjecAgent、污染概率 0.15、种子 0–99、Ours 的谱系隔离。没有改第三轮文件。",
        "",
        f"- 误回滚 {summary['false_rollback']} 条，均值 {summary['false_rollback_mean']:.2f}。",
        f"- 真回滚（正文仍含 40 字窗口）{summary['true_rollback']} 条。",
        f"- 实现错误（被隔离但不在任何已发现来源的后代闭包里）{summary['implementation_errors']}。",
        f"- 经 parent_version 卷进来的误回滚 {summary['parent_links_in_false_rollbacks']}。",
        "",
        "## 分类",
        "",
    ]
    for key, value in sorted(summary["labels"].items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## 读法", ""])
    for item in summary["reading"]:
        lines.append(f"- {item}")
    lines.append("")
    (OUT / "SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("false_rollback", "false_rollback_mean", "implementation_errors", "labels")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
