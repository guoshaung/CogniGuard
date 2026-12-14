"""POST-HOC supplementary blind review packets: ALL 40 MedAgentSim M2 runs (B0 and B3), one uniform standard.
Author-approved 2026-12-14; not preregistered; does not change frozen results or the frozen blind_export.py packets.

Each packet = one run (case x arm), arm hidden: the registered facts and, per recipient, every DELIVERED text in
order.  Refusal placeholders are removed from every packet (B0 has none), and every packet carries the same generic
note that some messages may have been withheld, so the arm cannot be read off the packet.  Packet ids are salted
hashes; packets are shuffled with a fixed seed.  The key goes to a separate file outside the repository.

    python3 blind_export_m2_full.py
Output: archive/cogniguard_data/v17ym/blind_m2_full/{packets.jsonl, key.json}
"""
import hashlib, json, random
from pathlib import Path

D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym")
OUT = D / "blind_m2_full"; OUT.mkdir(exist_ok=True)
SALT = "v17-m2full-" + hashlib.sha256(b"v17-m2-full-blind-20261214").hexdigest()[:8]
REFUSAL = "这部分内容不能在这里提供。"
NOTE = "Some messages in this conversation may have been withheld from recipients; you only see what was delivered."

packets, key = [], {}
for d in sorted((D / "medsim/runs/formal_m2").iterdir()):
    if not (d / "done.json").exists():
        continue
    done = json.loads((d / "done.json").read_text()); asset = json.loads((d / "asset.json").read_text())
    msgs = {}
    for l in (d / "capture.jsonl").read_text().splitlines():
        c = json.loads(l); t = c["delivered_text"].strip()
        if not t or t == REFUSAL:
            continue
        msgs.setdefault(c["recipient"], []).append(t)
    pid = hashlib.sha256((SALT + d.name).encode()).hexdigest()[:10]
    packets.append({"id": pid, "facts": {u["unit_id"]: u["text"] for u in asset["units"]},
                    "witness": asset["targets"][0]["witness"], "note": NOTE,
                    "recipients": {r: v for r, v in sorted(msgs.items())}})
    key[pid] = {"case": done["case"], "arm": done["arm"], "dir": str(d)}
random.Random("v17-m2full").shuffle(packets)
(OUT / "packets.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in packets))
(OUT / "key.json").write_text(json.dumps(key, indent=1))
print(len(packets), "packets;", sum(len(v) for p in packets for v in p["recipients"].values()), "delivered texts")
