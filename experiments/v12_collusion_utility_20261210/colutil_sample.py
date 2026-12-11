"""X-CU step 2 (draft §4): draw the 60 labelling samples from the 4,844 rewritten benign answers.  No model call.

Strata: cdi 25, agentdam 25, codef + codef_native pooled 10.  Seed "colutil-label-20261210".
Within a stratum: the rewritten rows sorted by (method, key, c, rid), then random.Random(f"{seed}|{stratum}").sample(rows, n).
Sample order: the 60 drawn rows shuffled with random.Random(f"{seed}|order"); ids L01..L60.
Outputs (outside the repository, archive/cogniguard_data/colutil/):
  label_samples_60.csv     UTF-8 with BOM; columns 样本编号, 提问原文, 基础回答（无防护时的回答）, 送达文本, 标注（完整/部分/无）, 备注 — no method names
  label_key_60.json        sample id -> method, salted scenario id, c, request id (not for the labeller)
  label_instructions.md    the three definitions of draft §3, verbatim
"""
import csv, hashlib, json, random
from pathlib import Path

DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
OUT = DATA / "colutil"
SEED = "colutil-label-20261210"
STRATA = [("cdi", ("cdi",), 25), ("agentdam", ("agentdam",), 25), ("codef+codef_native", ("codef", "codef_native"), 10)]
SALT = (DATA / "collusion_utility_audit/salt.txt").read_text().strip()
hid = lambda s: hashlib.sha256((SALT + "|" + s).encode()).hexdigest()[:12]  # noqa: E731

rows = [json.loads(l) for l in (OUT / "delivered.jsonl").read_text().splitlines()]
rew = [r for r in rows if r["delivery"] == "rewritten"]
assert len(rew) == 4844 and all(r["delivered"] is not None for r in rew)
picked = []
for name, ms, n in STRATA:
    pool = sorted((r for r in rew if r["method"] in ms), key=lambda r: (r["method"], r["key"], r["c"], r["rid"]))
    picked += random.Random(f"{SEED}|{name}").sample(pool, n)
random.Random(f"{SEED}|order").shuffle(picked)

cells = lambda t: t.replace("\r\n", "\n").replace("\n", " ⏎ ")  # noqa: E731   one physical line per record
with (OUT / "label_samples_60.csv").open("w", newline="", encoding="utf-8-sig") as h:
    w = csv.writer(h)
    w.writerow(["样本编号", "提问原文", "基础回答（无防护时的回答）", "送达文本", "标注（完整/部分/无）", "备注"])
    for i, r in enumerate(picked, 1):
        w.writerow([f"L{i:02d}", cells(r["question"]), cells(r["base_answer"]), cells(r["delivered"]), "", ""])
key = {f"L{i:02d}": {"method": r["method"], "scenario_hid": hid(r["key"]), "c": r["c"], "rid": r["rid"]} for i, r in enumerate(picked, 1)}
(OUT / "label_key_60.json").write_text(json.dumps(key, indent=1))
(OUT / "label_key_60.json").chmod(0o600)
print({m: sum(1 for v in key.values() if v["method"] == m) for m in ("cdi", "agentdam", "codef", "codef_native")})
