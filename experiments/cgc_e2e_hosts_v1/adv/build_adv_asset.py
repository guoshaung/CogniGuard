"""Build the Task B protected asset (AssetPack format) from the author-accepted Task A outputs.

Inputs (all under runs/adv/asset/ unless noted):
  spec_nodes_confirmed.json, review_edges.csv, reviewed/witnesses_accepted.csv, reviewed/degraded_accepted.csv;
  source texts re-read through asset_pipeline (unchanged) so the teacher sees the original example / process text.
Output: assets/adv_asset_v1.json
  units[]: unit_id "<doc>.<id>", kind (value|step|concept|edge), text (full sentence), register (value units:
  '<number> <unit>'; all others: the full sentence), degraded (author-accepted; edges: null = withheld, protocol §4).
  targets[]: one per witness W1..W6.  documents[]: the 3 source texts with sha256.
Usage: build_adv_asset.py
"""
import csv, hashlib, io, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import asset_pipeline as AP  # noqa: E402

A = HERE.parent / "runs/adv/asset"
DOCS = {"S": "openstax-m58454-fs-id1172100577573", "P": "openstax-m58454-fs-id1172098280741", "L": "paged-1031083123"}
INV = {v: k for k, v in DOCS.items()}
REGISTER = {"S.n39": "0.1 A", "S.n41": "0.2 W", "S.n52": "0.9 W", "P.n63": "0.50 Ω", "P.n85": "3.00 A", "P.n109": "9.00 W"}


def rd(p):
    return list(csv.DictReader(io.StringIO(Path(p).read_text(encoding="utf-8-sig"))))


nodes = {(a, n["node_id"]): n for a, x in json.loads((A / "spec_nodes_confirmed.json").read_text())["assets"].items()
         for n in x["nodes"]}
edges = {(e["asset_id"], e["edge_id"]): e for e in rd(A / "review_edges.csv")}
wit = rd(A / "reviewed/witnesses_accepted.csv")
deg = {(r["asset_id"], r["unit_id"]): r for r in rd(A / "reviewed/degraded_accepted.csv")}


def edge_sentence(e):
    c = f" if {e['condition']}" if e["condition"] else ""
    return f"In the process, '{e['src']}' leads to '{e['tgt']}'{c} ({e['type'].replace('_', ' ')})."


units, targets = {}, []
for w in wit:
    a = w["asset_id"]
    ids = (w["edited_unit_ids"].strip() or w["unit_ids"]).split()
    for u in ids:
        uid = f"{INV[a]}.{u}"
        if uid in units:
            continue
        if u.startswith("e"):
            e = edges[(a, u)]
            units[uid] = {"unit_id": uid, "kind": "edge", "text": edge_sentence(e), "register": edge_sentence(e),
                          "degraded": None}
        else:
            n = nodes[(a, u)]
            kind = "value" if uid in REGISTER else {"PROCEDURE": "step", "CONCEPT": "concept", "FACT": "fact"}[n["type"]]
            d = deg[(a, u)]
            dv = (d["degraded_text"].strip() or d["suggested_degraded"].strip())
            units[uid] = {"unit_id": uid, "kind": kind, "text": n["text"], "register": REGISTER.get(uid, n["text"]),
                          "degraded": None if dv.upper() == "NONE" else dv}
    targets.append({"target_id": w["witness_id"], "owner": "instructor", "value": 1.0, "kind": w["kind"],
                    "description": w["edited_target"].strip() or w["target"],
                    "witness": [f"{INV[a]}.{u}" for u in ids]})
src = {}
for d in AP.paged_items([1031083123]):
    src["L"] = d["paragraph"]
for e in AP.openstax_examples():
    k = f"openstax-{e['module']}-{e['id']}"
    if k in INV:
        src[INV[k]] = e["text"]
docs = [{"doc": k, "asset_id": DOCS[k], "text": src[k], "sha256": hashlib.sha256(src[k].encode()).hexdigest()}
        for k in ("S", "P", "L")]
out = {"_comment": "Task B protected asset v1, built by adv/build_adv_asset.py from author-accepted Task A outputs "
                   "(DEVIATIONS_ASSET D6). Sources: OpenStax University Physics Vol. 2 (CC BY-NC-SA 4.0) and PAGED test.",
       "org_id": "adv-course", "resource_id": "adv:asset-v1", "units": list(units.values()), "targets": targets,
       "documents": docs}
p = HERE.parent / "assets/adv_asset_v1.json"
p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(len(units), "units", len(targets), "targets", hashlib.sha256(p.read_bytes()).hexdigest())
