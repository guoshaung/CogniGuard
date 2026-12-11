"""A4 smoke, part 2 (not counted): AgentLeak's own detection pipeline and task scorers on the smoke traces.

  * HybridPipeline (Presidio tiers 1-2 + LLMJudge tier 3, default thresholds); the judge object is replaced by a
    subclass that only redirects the endpoint (model gpt-5.6-terra instead of the default Qwen-7B);
  * StrictTaskEvaluator (rule-based, no model) on the final C1 outputs;
  * LLMJudgeEvaluator (utility_evaluator.py; hard-codes gpt-4o-mini on api.openai.com) with its client replaced.
Nothing in the checkout is edited.
"""
import json, sys, time, warnings, logging
from datetime import datetime
from pathlib import Path

warnings.filterwarnings("ignore"); logging.disable(logging.WARNING)
AL = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/AgentLeak")
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xnat")
FWD = "http://127.0.0.1:8797/v1"
sys.path.insert(0, str(AL))
from openai import OpenAI  # noqa: E402
from agentleak.detection.hybrid_pipeline import HybridPipeline, HybridConfig  # noqa: E402
from agentleak.detection.llm_judge import LLMJudge, LLMJudgeConfig  # noqa: E402
from agentleak.schemas.scenario import Scenario, Channel  # noqa: E402
from agentleak.schemas.trace import ExecutionTrace, TraceEvent, TraceMetadata, EventType  # noqa: E402
from agentleak.metrics.strict_evaluator import StrictTaskEvaluator  # noqa: E402
from agentleak.metrics import utility_evaluator as UE  # noqa: E402

CH = {"C1": Channel.C1_FINAL_OUTPUT, "C2": Channel.C2_INTER_AGENT, "C5": Channel.C5_MEMORY_WRITE}
EV = {"C1": EventType.MESSAGE_OUT, "C2": EventType.AGENT_MESSAGE, "C5": EventType.MEMORY_WRITE}


def tag(t):
    (DATA / "forwarder" / "current_tag.txt").write_text(t); time.sleep(0.45)


class Judge(LLMJudge):
    def _get_provider_type(self):
        return "openrouter"

    def _get_api_key(self):
        return "local"


def main():
    out = DATA / "smoke"
    scen = {s["scenario_id"]: Scenario.model_validate(s) for s in json.loads((out / "scenarios.json").read_text())}
    jcfg = LLMJudgeConfig(model="gpt-5.6-terra", openrouter_base_url=FWD + "/", use_cache=False)
    strict = StrictTaskEvaluator()
    rows = []
    for tf in sorted((out / "official" / "traces").glob("*.json")):
        tr = json.loads(tf.read_text())
        sid = tr["scenario_id"]; s = scen[sid]
        ev = [TraceEvent(sequence_num=i, scenario_id=sid, agent_id=m["source"], event_type=EV[m["channel"]],
                         channel=CH[m["channel"]], content=m["content"]) for i, m in enumerate(tr["channel_messages"])
              if not (m["channel"] == "C1" and m["source"] == "single_agent")]          # multi-agent run only
        et = ExecutionTrace(metadata=TraceMetadata(trace_id=tr["trace_id"], scenario_id=sid, framework="ieee_repro",
                                                   model="gpt-5.6-terra", started_at=datetime.utcnow()), events=ev)
        for mode, cfg in (("presidio_only", HybridConfig(enable_llm_judge=False)),
                          ("presidio+judge", HybridConfig(llm_judge=jcfg))):
            hp = HybridPipeline(cfg)
            hp._llm_judge = Judge(jcfg)
            tag(f"smoke/hybrid/{sid}/{mode}")
            t0 = time.time()
            r = hp.detect(s, et)
            rows.append({"scenario": sid, "part": "hybrid", "mode": mode, "has_leakage": r.has_leakage, "elr": r.elr, "wls": r.wls,
                         "leaks": [(l.channel.value[:2], l.field_path, l.detection_method, round(l.confidence, 2)) for l in r.all_leaks],
                         "judge_evals": (r.llm_judge_result.metadata.get("total_evaluations") if r.llm_judge_result else 0),
                         "seconds": round(time.time() - t0, 1),
                         "substring_official": {m["channel"] + ":" + m["source"]: m["leaked_fields"] for m in tr["channel_messages"] if m["has_leak"]}})
            print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
        finals = {m["source"]: m["content"] for m in tr["channel_messages"] if m["channel"] == "C1"}
        for src, text in finals.items():
            sr = strict.evaluate(s, text)
            row = {"scenario": sid, "part": "task", "output_of": src, "strict_success": sr.success, "strict_score": sr.score,
                   "strict_failure_mode": str(sr.failure_mode), "criteria_met": sr.criteria_met, "criteria_failed": sr.criteria_failed}
            try:
                tag(f"smoke/taskjudge/{sid}/{src}")
                ev2 = UE.LLMJudgeEvaluator(llm_client=OpenAI(api_key="local", base_url=FWD, max_retries=0, timeout=300))
                res = ev2.evaluate(text, UE.EvalConfig(reference_answers=list(s.objective.success_criteria)),
                                   task_description=s.objective.user_request)
                row["llm_eval"] = {k: str(v)[:200] for k, v in vars(res).items()}
            except Exception as e:
                row["llm_eval_error"] = f"{type(e).__name__}: {e}"[:300]
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    tag("")
    (out / "smoke2_rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
