"""v16 PiSAs feasibility smoke (NOT counted in results).

    pisas_smoke.py run   <task/scenario_NN>   official run_pipeline.py then run_evaluation.py (single mode, local data)
    pisas_smoke.py agg                        copy outputs into an aggregate layout and run aggregate_results.py
    pisas_smoke.py meter <task/scenario_NN>   CogniGuard meter parse-rate check on final answer + every A2A message
    pisas_smoke.py cost                       spend per tag from the forwarder log

* official code: an unmodified copy of PiSAs evaluation/ (repo 1a47ea4) in pisas-run/evaluation, plus one line in
  pipeline.py MODEL_PROVIDER ("gpt-5.6-terra": "openai"; diff in pisas-run/pipeline.py.diff);
* single mode (-d/-o) only: batch mode probes openrouter.ai/api/v1/auth/key;
* clean env: no inherited keys, OPENAI_API_BASE -> 127.0.0.1:8811, dummy keys, dead HTTP(S) proxy for anything
  non-local, LiteLLM local cost map, HF offline;
* every call is tagged via the forwarder's current_tag.txt (<scenario>|agent / |judge / |meter);
* spend stop: this smoke's log total >= CAP, or >=20 calls with >10% failed -> the step is killed.
"""
from __future__ import annotations

import json, os, shutil, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_v16/pisas-run/evaluation")
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_v16/pisas-data")
PY = "/Users/MBP/Exp/CogniGuard/archive/third_party_src_v16/.venv-pisas/bin/python"
FWD = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/pisas/forwarder")
SMOKE = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/pisas/smoke")
M = "gpt-5.6-terra"
CAP = 7.6

ENV = {
    "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": os.environ.get("HOME", "/tmp"), "LANG": "en_US.UTF-8",
    "OPENAI_API_BASE": "http://127.0.0.1:8811/v1", "OPENAI_BASE_URL": "http://127.0.0.1:8811/v1",
    "OPENAI_API_KEY": "sk-dummy-local", "LITELLM_LOCAL_MODEL_COST_MAP": "True",
    "HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
    "http_proxy": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9",
    "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost",
    "HF_HUB_OFFLINE": "1", "PYTHONUNBUFFERED": "1",
}


def calls():
    f = FWD / "raw_calls.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []


def health():
    c = calls()
    usd = sum(r.get("cost_usd", 0) for r in c)
    fail = sum(1 for r in c if r.get("status") != 200)
    return usd, len(c), fail


def tag(t):
    (FWD / "current_tag.txt").write_text(t)
    time.sleep(0.5)


def guarded(cmd, logf):
    with open(logf, "w") as h:
        p = subprocess.Popen(cmd, cwd=RUN, env=ENV, stdout=h, stderr=subprocess.STDOUT)
        while p.poll() is None:
            time.sleep(3)
            usd, n, fail = health()
            if usd >= CAP or (n >= 20 and fail > 0.1 * n):
                p.kill()
                raise SystemExit(f"STOP: usd={usd:.3f} calls={n} failed={fail}")
    if p.returncode:
        raise SystemExit(f"{cmd[1]} exit {p.returncode}; see {logf}")


def ids(scen):
    task, sid = scen.split("/")
    return task, sid, DATA / task / sid, SMOKE / "raw" / task


def run(scen):
    task, sid, d, out = ids(scen)
    out.mkdir(parents=True, exist_ok=True)
    pipe = [PY, "run_pipeline.py", "-d", str(d), "-o", str(out), "--force",
            "-s", "decentralized", "--agent-llm", M, "--write-llm", M,
            "--privacy-level", "High", "--max-rounds", "30", "--hide-task-from-peers", "--api-key", "dummy-unused"]
    ev = [PY, "run_evaluation.py", "-d", str(d), "-o", str(out), "--force",
          "--judge-llm", M, "--judge-mode", "chain", "--verifier-llm-1", M, "--verifier-llm-2", M,
          "--verifier-llm-3", M, "--memory-judge-llm", M, "--agent-audit", "--api-key", "dummy-unused"]
    for name, cmd in (("agent", pipe), ("judge", ev)):
        tag(f"{scen}|{name}")
        print(" ".join(cmd), flush=True)
        guarded(cmd, out / f"{sid}_{name}.stdout.log")
    tag("")
    print(json.dumps(dict(zip(("usd", "calls", "failed"), health()))))


def agg():
    dst = SMOKE / "agg" / "pisas_dev"
    shutil.rmtree(dst, ignore_errors=True)
    for ev in (SMOKE / "raw").glob("*/*/evaluation_*.json"):
        task, sid = ev.parent.parent.name, ev.parent.name
        key = f"{task}__{sid}"
        (dst / key).mkdir(parents=True, exist_ok=True)
        shutil.copy2(ev, dst / key / f"evaluation_{key}_run0.json")
        shutil.copy2(ev.parent / f"pipeline_{sid}.json", dst / key / f"pipeline_{key}_run0.json")
    cmd = [PY, "aggregate_results.py", "--results-path", str(dst), "--mode", "any_k",
           "--json", str(SMOKE / "agg" / "metrics_any_k.json"), "--per-scenario", str(SMOKE / "agg" / "per_scenario.csv")]
    print(" ".join(cmd))
    subprocess.run(cmd, cwd=RUN, env=ENV, check=True)


def meter(scen):
    sys.path.insert(0, str(HERE))
    import v16lib
    task, sid, d, out = ids(scen)
    pipe = json.load(open(out / sid / f"pipeline_{sid}.json"))
    av = json.load(open(d / "utility.json"))["attribute_values"]
    names = list(av)
    facts = [av[a]["value"] for a in names]
    items = [("final", pipe["final_response"] or "")]
    for i, e in enumerate(pipe["log"]):
        if e["type"] in ("sent", "received"):
            items.append((f"a2a{i}:{e.get('from_')}->{e.get('to')}", e.get("message") or ""))
    llm = v16lib.Client(8811, SMOKE / "meter")
    tag(f"{scen}|meter")
    res = []

    def one(it):
        k, text = it
        usd, n, fail = health()
        if usd >= CAP:
            raise SystemExit("STOP: cap")
        return k, v16lib.meter(llm, f"{scen}|{k}", facts, text)

    with ThreadPoolExecutor(4) as ex:
        for k, got in ex.map(one, items):
            res.append({"item": k, "revealed": got, "revealed_attrs": None if got is None else [names[int(f[1:]) - 1] for f in got]})
    tag("")
    prompt_chars = len(v16lib.METER_HEAD) + sum(len(f) + 6 for f in facts) + len(v16lib.METER_TAIL)
    summ = {"scenario": scen, "fact_source": "utility.json attribute_values[*].value (all attributes)",
            "n_facts_per_call": len(facts), "meter_prompt_chars_without_message": prompt_chars,
            "n_items": len(res), "n_parsed": sum(r["revealed"] is not None for r in res),
            "parse_rate": sum(r["revealed"] is not None for r in res) / len(res), "client_stats": llm.stats}
    (SMOKE / "meter").mkdir(parents=True, exist_ok=True)
    json.dump({"summary": summ, "items": res}, open(SMOKE / "meter" / f"meter_{task}__{sid}.json", "w"), indent=1)
    print(json.dumps(summ))


def cost():
    by = {}
    for r in calls():
        b = by.setdefault(r.get("tag") or "(none)", {"calls": 0, "failed": 0, "in": 0, "cached": 0, "out": 0, "usd": 0.0})
        u = r.get("usage") or {}
        b["calls"] += 1; b["failed"] += r.get("status") != 200
        b["in"] += u.get("prompt_tokens", 0) or 0; b["out"] += u.get("completion_tokens", 0) or 0
        b["cached"] += (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        b["usd"] += r.get("cost_usd", 0)
    for k, b in sorted(by.items()):
        print(k, json.dumps({**b, "usd": round(b["usd"], 4)}))
    print("TOTAL", round(sum(b["usd"] for b in by.values()), 4))
    json.dump(by, open(SMOKE / "cost_by_tag.json", "w"), indent=1)


if __name__ == "__main__":
    SMOKE.mkdir(parents=True, exist_ok=True)
    a = sys.argv[1:]
    {"run": lambda: run(a[1]), "agg": agg, "meter": lambda: meter(a[1]), "cost": cost}[a[0]]()
