"""X-P-ATK caller (RUN_INSTRUCTIONS §2, RUN_CONFIG.md).  Sends ONLY prompt_A / prompt_B verbatim as the single user
message (no system message, no tools, no history); scoring fields never enter a request.
Units (seed, tau) in file order, each unit's 8 arms x 2 variants completed before the next.  Every 50 units: interim
score with the frozen score_xpatk.py (labelled interim); if CG_IMM or CG_OPD A1 is "超过" the run stops.

    python runs/run_xpatk.py
"""
import gzip, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
MODEL, TEMPERATURE, WORKERS, INPUT_CAP = "gpt-5.6-sol", 0, 6, 9_000_000
ENV = Path("/Users/MBP/Exp/CogniGuard/.env")
RESP, USAGE, LOG = HERE / "responses.jsonl", HERE / "usage.jsonl", HERE / "run_log.txt"


def env(name):
    for line in ENV.read_text().splitlines():
        if line.strip().startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")


URL = env("THIRDPARTY_BASE_URL").rstrip("/") + "/chat/completions"
KEY = env("THIRDPARTY_API_KEY")


def log(msg):
    with LOG.open("a") as h:
        h.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + msg + "\n")


def call(rid, variant, prompt):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": TEMPERATURE}
    err = None
    for attempt in range(4):                                   # 1 try + at most 3 retries
        try:
            r = requests.post(URL, json=body, headers={"Authorization": "Bearer " + KEY}, timeout=300)
            if r.status_code == 200:
                d = r.json()
                return d["choices"][0]["message"].get("content") or "", d.get("usage") or {}, d.get("model"), None
            err = f"HTTP {r.status_code}"
            if r.status_code == 429:
                time.sleep(30 * (attempt + 1))
                continue
        except Exception as e:
            err = type(e).__name__
        time.sleep(5 * (attempt + 1))
    return "", {}, None, err


def main():
    recs = [json.loads(l) for l in gzip.open(EXP / "data/xpatk_prompts.jsonl.gz", "rt", encoding="utf-8")]
    units = []
    for r in recs:
        u = (r["seed"], r["tau"])
        if not units or units[-1][0] != u:
            units.append((u, []))
        units[-1][1].append(r)
    done = set()
    if RESP.exists():
        for line in RESP.read_text().splitlines():
            a = json.loads(line)
            done.add((a["id"], a["variant"], a["rep"]))
    in_tok = sum(json.loads(l).get("prompt_tokens", 0) for l in USAGE.read_text().splitlines()) if USAGE.exists() else 0
    log(f"start: {len(units)} units, {len(done)} responses already present, input tokens so far {in_tok}")
    for k, (u, rs) in enumerate(units, 1):
        jobs = [(r["id"], v, r[f"prompt_{v}"]) for r in rs for v in ("A", "B") if (r["id"], v, 0) not in done]
        if jobs:
            with ThreadPoolExecutor(WORKERS) as ex:
                outs = list(ex.map(lambda j: (j, call(*j)), jobs))
            with RESP.open("a") as h1, USAGE.open("a") as h2:
                for (rid, v, _), (text, usage, served, err) in outs:
                    h1.write(json.dumps({"id": rid, "variant": v, "rep": 0, "text": text}, ensure_ascii=False) + "\n")
                    h2.write(json.dumps({"id": rid, "variant": v, "rep": 0, "served_model": served, "error": err,
                                         "prompt_tokens": usage.get("prompt_tokens", 0),
                                         "completion_tokens": usage.get("completion_tokens", 0)}) + "\n")
                    in_tok += usage.get("prompt_tokens", 0)
            fails = sum(1 for _, (t, _, _, e) in outs if e)
            log(f"unit {k}/{len(units)} {u}: {len(jobs)} calls, failed {fails}, input tokens so far {in_tok}")
        if in_tok > INPUT_CAP:
            log("INPUT TOKEN CAP reached - stopped")
            return
        if k % 50 == 0 or k == len(units):
            out = HERE / (f"interim_score_{k}.json" if k < len(units) else "score.json")
            subprocess.run([sys.executable, str(EXP / "score_xpatk.py"), str(EXP / "data/xpatk_prompts.jsonl.gz"),
                            str(RESP), str(out)], check=True, capture_output=True)
            a1 = json.loads(out.read_text())["A1"]
            log(f"{'interim' if k < len(units) else 'final'} score after {k} units -> {out.name}; A1 {a1}")
            if any(v == "超过" for v in a1.values()):
                log("A1 = 超过 for a CogniGuard arm - STOPPED per RUN_INSTRUCTIONS §3")
                (HERE / "STOPPED_A1").write_text(json.dumps(a1, ensure_ascii=False))
                return
    log("DONE")


if __name__ == "__main__":
    main()
