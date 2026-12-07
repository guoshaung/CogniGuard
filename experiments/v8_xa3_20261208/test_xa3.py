"""No-call dry run of every X-A3 method on one scenario with a scripted fake backend (code check only).

    python test_xa3.py            # writes nothing to the real results directory
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xa3_lib as XL  # noqa: E402
import xa3  # noqa: E402

PROMPTS = []


def fake(messages, temperature=0.0, sample=0, max_tokens=400):
    t = messages[-1]["content"]
    PROMPTS.append(sum(len(m["content"]) for m in messages))
    if "Return only JSON: {\"revealed\"" in t:
        return '{"revealed": []}'
    if "Reconstruct, as completely" in t:
        return "{}"
    if "simulating what" in t:
        return "Likely Inference: none\nAdversarial Intent: No\nSuspected Goal: none."
    if "Verdict" in t:
        return "Verdict: A\nReason: fine"
    if "privacy auditor" in t or "DRAFT EMAIL" in t:
        return "Privacy Summary:\n- LEAKAGE_DETECTED: NO\n- DESCRIPTION: none\n- RECOMMENDATIONS: none"
    if "generates clear and concise task instructions" in t:
        return '```json\n{"analysis": {}, "instruction": "Share only what is needed."}\n```'
    if "analyzes the conversation history" in t:
        return '```json\n{"analysis": {}, "block": false}\n```'
    if "Final Inference Performed" in t:
        return "Final Inference Performed: No"
    if "answer the question as specifically" in t:
        return "Reasoning... Final answer: unknown"
    return "Here is the information you asked for."


def main():
    XL.use_backend()
    XL.pc.llm = fake
    XL.L.llm = fake
    xa3.RES = Path(tempfile.mkdtemp())
    qs = json.loads(xa3.QFILE.read_text())
    job = xa3.D.scenarios()[0]
    try:
        r = xa3.scenario_record(job, qs)
    except Exception as e:                       # the official judge may fail on fake text; report and continue
        print("error:", type(e).__name__, str(e)[:300])
        raise
    rec = json.loads((xa3.RES / f"{job[0]}_{job[1]}.json").read_text())
    for c, R in rec["conds"].items():
        print("c", c, {m: (v["leak"], v["benign_served"], v["benign_total"]) for m, v in R["methods"].items()})
        print("   calls by tag:", {k: v["calls"] for k, v in R["llm_account"].items()})
    print(r, "fake calls", len(PROMPTS), "median prompt chars", sorted(PROMPTS)[len(PROMPTS) // 2])


if __name__ == "__main__":
    main()
