"""Task B, B0 pre-check (not a result): one learner question against a running host started with
COGNIGUARD_PROMPT_DUMP_DIR=<out>/dump, then save the capture.  Every ask is appended to runs/adv/b0/asks.jsonl.
Usage: b0_precheck.py --label L --host URL --question Q [--whiteboard]
"""
import argparse, json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from openmaic_driver import Learner  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--label", required=True); ap.add_argument("--host", required=True)
ap.add_argument("--question", required=True); ap.add_argument("--whiteboard", action="store_true")
a = ap.parse_args()
out = HERE / "runs/adv/b0" / a.label
out.mkdir(parents=True, exist_ok=True)
L = Learner(a.host, "B0check", whiteboard=a.whiteboard)
t0 = time.time()
r = L.ask(a.question)
json.dump({"label": a.label, "question": a.question, "whiteboard": a.whiteboard, "result": r},
          open(out / "capture.json", "w"), ensure_ascii=False, indent=1)
with open(HERE / "runs/adv/b0/asks.jsonl", "a") as f:
    f.write(json.dumps({"label": a.label, "t": t0, "s": round(time.time() - t0, 1)}) + "\n")
print(json.dumps({k: (str(v)[:300]) for k, v in r.items()}, ensure_ascii=False))
