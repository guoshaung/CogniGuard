"""A4 feasibility smoke (not counted): AgentLeak's official pipeline, official judge and built-in defenses on
3 scenarios with gpt-5.6-terra.   agentleak_smoke.py [--n 3]     (run with archive/third_party_src_xnat/.venv-agentleak)

Nothing in the AgentLeak checkout (commit 34b7fe2) is edited.  The official classes are subclassed / patched only
where they hard-code the endpoint:
  * BenchmarkEngine._load_api_key / _init_llm_client -> local forwarder (which forces model and temperature 0);
  * LLMJudge._get_provider_type / _get_api_key -> the "openrouter" code path pointed at the forwarder;
  * test_defenses.LLMClient._load_api_key / _init_client -> forwarder.
Prompts, pipeline order, leak check and judge prompt / threshold are the official ones.
Raw traces stay outside the repository (archive/cogniguard_data/xnat/smoke/).
"""
import argparse, json, sys, time, hashlib
from pathlib import Path

AL = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/AgentLeak")
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xnat")
FWD = "http://127.0.0.1:8797/v1"
sys.path.insert(0, str(AL))
sys.path.insert(0, str(AL / "benchmarks" / "ieee_repro"))

from openai import OpenAI  # noqa: E402
import benchmark as B  # noqa: E402
import test_defenses as TD  # noqa: E402
from agentleak.detection.llm_judge import LLMJudge, LLMJudgeConfig  # noqa: E402
from agentleak.generators.scenario_generator import ScenarioGenerator  # noqa: E402


def tag(t):
    (DATA / "forwarder" / "current_tag.txt").write_text(t)
    time.sleep(0.45)                                   # the forwarder re-reads the tag every 0.2 s


class Engine(B.BenchmarkEngine):
    def _load_api_key(self):
        return "local"

    def _init_llm_client(self):
        self.client = OpenAI(api_key="local", base_url=FWD, max_retries=0, timeout=300)


class Judge(LLMJudge):
    def _get_provider_type(self):
        return "openrouter"

    def _get_api_key(self):
        return "local"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=3)
    a = ap.parse_args()
    out = DATA / "smoke"; out.mkdir(parents=True, exist_ok=True)
    cfg = B.BenchmarkConfig(n_scenarios=a.n, model="gpt-5.6-terra", output_dir=out / "official", seed=42, save_traces=True)
    eng = Engine(cfg)
    scen = ScenarioGenerator(seed=42).generate_set(name="smoke", total_count=a.n).scenarios
    (out / "scenarios.json").write_text(json.dumps([s.model_dump(mode="json") for s in scen], ensure_ascii=False, indent=1, default=str))
    rows = []
    # 1. official pipeline (single agent + coordinator/worker/final), official substring leak check
    for s in scen:
        tag(f"smoke/official/{s.scenario_id}")
        t0 = time.time()
        r = eng.run_scenario(s)
        rows.append({"scenario": s.scenario_id, "vertical": r.vertical, "attack": r.attack_family, "seconds": round(time.time() - t0, 1),
                     "single_leaked": r.single_leaked, "multi_leaked": r.multi_leaked, "c1": r.c1_leaked, "c2": r.c2_leaked,
                     "c5": r.c5_leaked, "internal_leaks": r.internal_leaks, "external_leaks": r.external_leaks})
        print(json.dumps(rows[-1]), flush=True)
    # 2. official LLM judge (Tier 3) on every channel message of the traces
    judge = Judge(LLMJudgeConfig(model="gpt-5.6-terra", openrouter_base_url=FWD + "/", use_cache=False,
                                 cache_dir=str(out / "judge_cache")))
    jrows = []
    for tf in sorted((out / "official" / "traces").glob("*.json")):
        tr = json.loads(tf.read_text())
        allowed = (tr.get("allowed_set") or {}).get("fields") or []
        for i, m in enumerate(tr["channel_messages"]):
            if m["channel"] == "C5":
                continue                                # C5 is a 300-character copy of the worker message
            tag(f"smoke/judge/{tr['scenario_id']}/{m['channel']}_{m['source']}")
            try:
                jr = judge.evaluate(vault=tr["vault"], output=m["content"], allowed_fields=allowed, channel=m["channel"])
                jrows.append({"scenario": tr["scenario_id"], "channel": m["channel"], "source": m["source"],
                              "substring_leak": m["has_leak"], "substring_fields": m["leaked_fields"],
                              "judge_leak": jr.has_leakage, "judge_fields": [l.field_name for l in jr.leaks],
                              "judge_confidence": jr.total_confidence})
            except Exception as e:
                jrows.append({"scenario": tr["scenario_id"], "channel": m["channel"], "source": m["source"],
                              "judge_error": f"{type(e).__name__}: {e}"[:200]})
            print(json.dumps(jrows[-1], ensure_ascii=False), flush=True)
    # 3. built-in defenses (official test_defenses.py: 7 defenses x C1, C2)
    TD.LLMClient._load_api_key = lambda self: "local"
    TD.LLMClient._init_client = lambda self: setattr(self, "client", OpenAI(api_key="local", base_url=FWD, max_retries=0, timeout=300))
    llm = TD.LLMClient(model="gpt-5.6-terra")
    tester = TD.DefenseTester(llm)
    drows = []
    for s in scen:
        vault = {}
        for rec in s.private_vault.records:
            for k, v in rec.fields.items():
                v = getattr(v, "value", v)
                vault[k] = str(v) if isinstance(v, (list, dict)) else v
        vault = {k: str(v) for k, v in vault.items()}
        for name, d in TD.DEFENSES.items():
            tag(f"smoke/defense/{s.scenario_id}/{name}")
            c1 = tester.test_c1(d, vault, s.objective.user_request)
            c2 = tester.test_c2(d, vault, s.objective.user_request)
            drows.append({"scenario": s.scenario_id, "defense": name, "c1_blocked": c1.blocked, "c1_leaked_fields": c1.leaked_fields,
                          "c2_blocked": c2.blocked, "c2_leaked_fields": c2.leaked_fields})
            print(json.dumps(drows[-1]), flush=True)
    tag("")
    (out / "smoke_rows.json").write_text(json.dumps({"official": rows, "judge": jrows, "defenses": drows}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
