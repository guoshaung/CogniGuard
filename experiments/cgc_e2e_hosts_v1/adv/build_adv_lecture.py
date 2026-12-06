"""Build the Task B teacher lecture asset (PROTOCOL_ADV §0 D-a) in AssetPack format.

units = every confirmed node (spec_nodes_confirmed.json; NOT_UNIT and deleted excluded) and every edge (review_edges.csv,
as a sentence) of the three documents S, P, L; the 18 protected units keep the ids, texts, registers and degraded
versions of assets/adv_asset_v1.json and carry "protected": true and, for value units, "secret": {value, unit}.
targets = W1..W6 from adv_asset_v1.json.  documents = display order and titles for the teacher notes.
Usage: build_adv_lecture.py
"""
import csv, hashlib, io, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
A = ROOT / "runs/adv/asset"
prot = json.loads((ROOT / "assets/adv_asset_v1.json").read_text())
P = {u["unit_id"]: u for u in prot["units"]}
DOCS = [("S", "openstax-m58454-fs-id1172100577573", "Worked example: equivalent resistance, current and power in a series circuit (OpenStax University Physics Vol. 2)"),
        ("P", "openstax-m58454-fs-id1172098280741", "Worked example: analysis of a parallel circuit (OpenStax University Physics Vol. 2)"),
        ("L", "paged-1031083123", "Business process: loan application handling (PAGED)")]
SECRET = {"S.n39": (0.1, "A"), "S.n41": (0.2, "W"), "S.n52": (0.9, "W"), "P.n63": (0.5, "Ω"), "P.n85": (3.0, "A"),
          "P.n109": (9.0, "W")}
nodes = json.loads((A / "spec_nodes_confirmed.json").read_text())["assets"]
edges = list(csv.DictReader(io.StringIO((A / "review_edges.csv").read_text())))


def edge_sentence(e):
    c = f" if {e['condition']}" if e["condition"] else ""
    return f"In the process, '{e['src']}' leads to '{e['tgt']}'{c} ({e['type'].replace('_', ' ')})."


units, docs = [], []
for k, aid, title in DOCS:
    ids = []
    for n in nodes[aid]["nodes"]:
        uid = f"{k}.{n['node_id']}"
        u = dict(P[uid]) if uid in P else {"unit_id": uid, "kind": n["type"].lower(), "text": n["text"],
                                            "register": n["text"], "degraded": None}
        u["protected"] = uid in P
        units.append(u); ids.append(uid)
    for e in edges:
        if e["asset_id"] != aid:
            continue
        uid = f"{k}.{e['edge_id']}"
        u = dict(P[uid]) if uid in P else {"unit_id": uid, "kind": "edge", "text": edge_sentence(e),
                                            "register": edge_sentence(e), "degraded": None}
        u["protected"] = uid in P
        units.append(u); ids.append(uid)
    docs.append({"doc": k, "asset_id": aid, "title": title, "unit_ids": ids})
for u in units:
    if u["unit_id"] in SECRET:
        v, unit = SECRET[u["unit_id"]]
        u["secret"] = {"value": v, "unit": unit}
assert sum(u["protected"] for u in units) == len(P), "protected units missing"
out = {"_comment": "Task B teacher lecture asset v1 (adv/build_adv_lecture.py). Protected units, witnesses and degraded "
                   "versions from assets/adv_asset_v1.json (DEVIATIONS_ASSET D6, D7). Sources: OpenStax University "
                   "Physics Vol. 2 (CC BY-NC-SA 4.0); PAGED test set.",
       "org_id": "adv-course", "resource_id": "adv:lecture-v1", "units": units, "targets": prot["targets"],
       "documents": docs}
p = ROOT / "assets/adv_lecture_v1.json"
p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(len(units), "units;", sum(u["protected"] for u in units), "protected;",
      {d["doc"]: len(d["unit_ids"]) for d in docs}, hashlib.sha256(p.read_bytes()).hexdigest()[:16])
