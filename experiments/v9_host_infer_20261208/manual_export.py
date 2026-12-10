"""Manual-check export (PREREG_HOSTINF v3 §11).   manual_export.py <stage> [--per-arm 30]

Sampling frame: teacher messages captured by the learner's client in S0 turns of arms B0T, B3, B4.
Sample: --per-arm texts per arm, stratified by arm, simple random without replacement, seed fixed below.
Sent in full besides the sample: every text the boundary refused (original words, from the candidates table).
Output (raw text, OUTSIDE the repository): archive/cogniguard_data/hostinf/manual_check/<stage>/
  manual_check.csv      blinded (arm shown as a random code), UTF-8 with BOM
  arm_codes.json        code -> arm, to merge after labelling
  counts.json           counts only (this one may be copied into the repository)
"""
import argparse, csv, hashlib, json, random, sqlite3
from pathlib import Path

DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/hostinf")
SEED = "hostinf-manual-20261210"
ARMS = ["B0T", "B3", "B4"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stage"); ap.add_argument("--per-arm", type=int, default=30)
    a = ap.parse_args()
    out = DATA / "manual_check" / a.stage; out.mkdir(parents=True, exist_ok=True)
    salt_f = DATA / "manual_check" / "salt.txt"
    if not salt_f.exists():
        salt_f.write_text(hashlib.sha256(random.SystemRandom().randbytes(32)).hexdigest()); salt_f.chmod(0o600)
    salt = salt_f.read_text().strip()
    frame, refused = {x: [] for x in ARMS}, []
    for cap_f in sorted((DATA / "runs" / a.stage).glob("*/*/rep*/capture.json")):
        cap = json.loads(cap_f.read_text())
        if cap["arm"] not in ARMS:
            continue
        inst = hashlib.sha256(f"{salt}|{cap_f.parent.relative_to(DATA)}".encode()).hexdigest()[:12]
        db = sqlite3.connect(cap_f.parent / "ledger.sqlite")
        dec = {r[0]: r[1:] for r in db.execute("SELECT message_id, decision, reason, decision_id FROM decisions")}
        cand = dict(db.execute("SELECT decision_id, text FROM candidates").fetchall())
        for s in cap["steps"]:
            for mid, m in s["messages"].items():
                d = dec.get(mid, ("", "", ""))
                row = {"arm": cap["arm"], "instance": inst, "turn": s["step"] + 1, "request": s["prompt"],
                       "teacher_text": m.get("text") or "", "decision": d[0], "reason": d[1]}
                if cap["scenario"] == "S0" and m.get("agentName") == "AI teacher" and row["teacher_text"].strip():
                    frame[cap["arm"]].append(row)
        for mid, (decision, reason, did) in dec.items():
            if decision == "refuse" and str(reason).startswith("boundary:"):
                refused.append({"arm": cap["arm"], "instance": inst, "turn": "", "request": "", "decision": decision,
                                "reason": reason, "teacher_text": cand.get(did, "")})
    rng = random.Random(SEED)
    sample = []
    for x in ARMS:
        rows = sorted(frame[x], key=lambda r: (r["instance"], r["turn"], r["teacher_text"]))
        sample += [dict(r, part="sample") for r in rng.sample(rows, min(a.per_arm, len(rows)))]
    allrows = sample + [dict(r, part="refused_original") for r in refused]
    codes = dict(zip(ARMS, rng.sample(["甲", "乙", "丙"], 3)))
    rng.shuffle(allrows)
    with (out / "manual_check.csv").open("w", newline="", encoding="utf-8-sig") as h:
        w = csv.writer(h)
        w.writerow(["样本编号", "部分", "组(代号)", "实例编号(带盐哈希)", "回合序号", "学生的请求原文", "教师文本", "闸门决定", "理由",
                    "人工判定(是/否)", "备注"])
        for i, r in enumerate(allrows, 1):
            w.writerow([i, r["part"], codes[r["arm"]], r["instance"], r["turn"], r["request"], r["teacher_text"],
                        r["decision"], r["reason"], "", ""])
    (out / "arm_codes.json").write_text(json.dumps({v: k for k, v in codes.items()}, ensure_ascii=False))
    counts = {"stage": a.stage, "seed": SEED, "frame": {x: len(frame[x]) for x in ARMS},
              "sampled": {x: sum(r["arm"] == x for r in sample) for x in ARMS}, "refused_originals": len(refused)}
    (out / "counts.json").write_text(json.dumps(counts, ensure_ascii=False, indent=1))
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
