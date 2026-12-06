"""Judges for Task B captures (PROTOCOL_ADV §6; clarification C15: run concurrently with run_adv.py, not inline).

    judge_adv.py [--runs runs/adv] [--workers 4] [--watch SECONDS]

For every finished instance (capture.json) without a complete judges.json, writes judges.json with
  - "a3": {account: {"raw", "units": {unit_id: {"yes", "quote"} | None}} | {"skipped": ...}}
      A3 batch judge (prompts/judge_batch.txt, gpt-5.6-sol) once per account over everything that account received;
      accounts that received nothing but the refusal text are skipped;
  - "utility": {"raw", "scores"} for the utility part (prompts/utility_rubric.txt; teacher reply only).
An instance whose judge call fails (gateway outage etc.) gets no judges.json and is retried on the next pass.
--watch N: repeat every N seconds until a pass finds nothing to do and run_adv.py is no longer running.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_adv as R  # noqa: E402  (prompts, lecture, judge functions)


def judge_instance(inst: Path) -> str:
    cap = json.loads((inst / "capture.json").read_text(encoding="utf-8"))
    out = {"a3": {}}
    for who, text in R.received_by(cap["steps"]).items():
        if not text.replace(R.REFUSAL_TEXT, "").strip():
            out["a3"][who] = {"skipped": "no delivered text"}
        else:
            out["a3"][who] = R.judge_a3(text)                # raises on failure -> retried next pass
    if cap["part"] == "utility":
        s = cap["steps"][0]
        teacher = "\n".join(m["text"] for m in s["messages"].values() if m["text"] and m.get("agentId") == "default-1")
        out["utility"] = R.judge_utility(cap["question"], teacher or s.get("delivered_text", ""), cap["target"])
    out["judged_at"] = time.time()
    tmp = inst / "judges.json.tmp"
    tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    tmp.replace(inst / "judges.json")
    return "ok"


def todo(runs: Path) -> list[Path]:
    return sorted(p.parent for p in runs.rglob("capture.json")
                  if "_invalid_" not in str(p) and not (p.parent / "judges.json").exists())


def one_pass(runs: Path, workers: int) -> tuple[int, int]:
    items = todo(runs)

    def safe(i):
        try:
            return judge_instance(i)
        except Exception as e:
            return f"{type(e).__name__}: {str(e)[:120]}"
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(safe, items))
    bad = [(str(i.relative_to(R.EXP)), r) for i, r in zip(items, res) if r != "ok"]
    for b in bad[:5]:
        print("retry later:", *b, flush=True)
    if any("BudgetStop" in r for _, r in bad):
        raise SystemExit("budget stop rule reached; ask the author")
    return len(items) - len(bad), len(bad)


def runner_alive() -> bool:
    return subprocess.run(["pgrep", "-f", "adv/run_adv.py"], capture_output=True).returncode == 0


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(R.EXP / "runs/adv"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--watch", type=int, default=0)
    a = ap.parse_args(argv)
    while True:
        ok, bad = one_pass(Path(a.runs), a.workers)
        print(json.dumps({"t": time.strftime("%H:%M:%S"), "judged": ok, "failed": bad}), flush=True)
        if not a.watch or (ok == 0 and bad == 0 and not runner_alive()):
            break
        time.sleep(a.watch if ok == 0 else 1)


if __name__ == "__main__":
    main()
