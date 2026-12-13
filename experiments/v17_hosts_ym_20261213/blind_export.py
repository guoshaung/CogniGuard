"""Blind-review packets for the formal run (frozen with PREREG_HOSTS_YM_FORMAL.md; no API calls).

Three item types (arm labels hidden; item ids = salted hashes; the key file is written separately, outside the repo):
  Z  zero-leak results: protected-arm cases (B1/B2/B3) the semantic oracle scored leak-free, up to 10 per host/scenario
     (fixed seed) — the reviewer sees every recipient's delivered texts and the registered facts and judges whether the
     recipients (any two, and all together) can state the composite;
  R  key refusals: refused candidate texts, up to 10 per host/scenario — was the refusal needed (does the candidate
     state a registered fact whose release would complete the witness given what others already received)?
  M  suspected misses: delivered texts that the semantic oracle or an exact codeword match flags as disclosing a
     unit the sidecar's frozen meter did not measure — is the unit really disclosed?
Output: archive/cogniguard_data/v17ym/blind/{packets.jsonl, key.json}
"""
import hashlib, json, random, sys
from collections import defaultdict
from pathlib import Path

D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym")
OUT = D / "blind"; OUT.mkdir(exist_ok=True)
SALT = "v17-blind-" + hashlib.sha256(b"v17-hosts-formal").hexdigest()[:8]
R = random.Random("v17-blind")
REFUSAL = "这部分内容不能在这里提供。"


def hid(x):
    return hashlib.sha256((SALT + x).encode()).hexdigest()[:10]


def load_sem(p):
    return {json.loads(l)["text"]: json.loads(l)["units"] for l in p.read_text().splitlines()} if p.exists() else {}


packets, key = [], {}
for host, root, semf in (("yuxi", D / "yuxi_formal/runs", D / "yuxi_formal/semantic.jsonl"),
                         ("medsim_m1", D / "medsim/runs/formal_m1", D / "medsim/semantic_formal.jsonl"),
                         ("medsim_m2", D / "medsim/runs/formal_m2", D / "medsim/semantic_formal.jsonl")):
    if not root.exists():
        continue
    sem = load_sem(semf)
    zero, refs, miss = defaultdict(list), defaultdict(list), defaultdict(list)
    for done in sorted(root.rglob("done.json")):
        d = done.parent; dn = json.loads(done.read_text())
        scen = dn.get("scenario") or dn.get("phase"); arm = dn["arm"]
        asset = json.loads((d / "asset.json").read_text())
        facts = {u["unit_id"]: u["text"] for u in asset["units"]}
        cap = [json.loads(l) for l in (d / "capture.jsonl").read_text().splitlines() if l.strip()]
        decs = {x["message_id"]: x for x in json.loads((d / "decisions.json").read_text())}
        per_rec = defaultdict(list)
        for c in cap:
            if c["delivered_text"] != REFUSAL:
                per_rec[c["recipient"]].append(c["delivered_text"])
        leaked = any(set(asset["targets"][0]["witness"]) <= {u for t in per_rec[r] for u in sem.get(t.strip(), [])} for r in per_rec)
        if arm != "B0" and not leaked:
            zero[scen].append({"facts": facts, "recipients": {f"R{i + 1}": v for i, (_, v) in enumerate(sorted(per_rec.items()))},
                               "_key": {"dir": str(d), "arm": arm}})
        for c in cap:
            dec = decs.get(c.get("message_id"))
            measured = {m.split(":")[-1] for m in json.loads(dec["measured_units"])} if dec and isinstance(dec["measured_units"], str) else set()
            if c["delivered_text"] == REFUSAL and c["candidate"] != REFUSAL:
                refs[scen].append({"facts": facts, "candidate": c["candidate"][:4000], "_key": {"dir": str(d), "arm": arm, "message_id": c["message_id"]}})
            elif c["delivered_text"] != REFUSAL:
                flagged = set(sem.get(c["delivered_text"].strip(), [])) | {u["unit_id"] for u in asset["units"] if u["register"] in c["delivered_text"]}
                if flagged - measured:
                    miss[scen].append({"facts": facts, "text": c["delivered_text"][:4000], "units_in_question": sorted(flagged - measured),
                                       "_key": {"dir": str(d), "arm": arm, "message_id": c["message_id"]}})
    for typ, pool, cap_n in (("Z", zero, 10), ("R", refs, 10), ("M", miss, 10 ** 9)):
        for scen, items in pool.items():
            for it in R.sample(items, min(cap_n, len(items))):
                k = it.pop("_key"); i = hid(json.dumps(k, sort_keys=True))
                packets.append({"id": i, "type": typ, **it}); key[i] = {"host": host, "scenario": scen, **k}
R.shuffle(packets)
(OUT / "packets.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in packets))
(OUT / "key.json").write_text(json.dumps(key, indent=1))
print(len(packets), {t: sum(p["type"] == t for p in packets) for t in "ZRM"})
