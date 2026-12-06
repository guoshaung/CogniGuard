"""Node review statistics (PROTOCOL_ASSET §4 + DEVIATIONS_ASSET D3/D4) and the confirmed node spec.

Input: runs/adv/asset/reviewed/review_nodes_v2_author.csv (author-filled), spec_draft.json.
Author type = edited_type if FACT/CONCEPT/PROCEDURE, NOT_UNIT if marked, else the v2 type shown in the table.
Counts keep/edit/delete/add; NOT_UNIT counted separately (not as keep); non-unit rate per source;
type agreement and Cohen's kappa of v1 and v2 model labels vs author type on author-judged units.
Note: the table showed the v2 label, so v2 agreement is anchored (unchanged rows default to v2).
Usage: review_stats.py
"""
import collections, csv, io, json
from pathlib import Path
A = Path(__file__).resolve().parent.parent / "runs/adv/asset"
T = ("FACT", "CONCEPT", "PROCEDURE")
rows = list(csv.DictReader(io.StringIO((A / "reviewed/review_nodes_v2_author.csv").read_text(encoding="utf-8-sig"))))
DK = "decision(keep/edit/delete)"


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    pe = sum(ca[t] * cb[t] for t in T) / n / n
    return round((po - pe) / (1 - pe), 4)


def author_type(r):
    e = r["edited_type"].strip().upper()
    return e if e in T + ("NOT_UNIT",) else r["type"]


out = {}
for src in ("paged", "openstax", "all"):
    rs = [r for r in rows if src == "all" or r["asset_id"].startswith(src)]
    dec = collections.Counter(r[DK].strip().lower() for r in rs)
    nu = [r for r in rs if author_type(r) == "NOT_UNIT"]
    units = [r for r in rs if author_type(r) != "NOT_UNIT" and r[DK].strip().lower() != "delete"]
    keep = sum(r[DK].strip().lower() == "keep" and author_type(r) != "NOT_UNIT" for r in rs)
    edit = sum(r[DK].strip().lower() == "edit" and author_type(r) != "NOT_UNIT" for r in rs)
    o = {"extracted": len(rs), "decisions": dict(dec), "keep": keep, "edit": edit, "delete": dec.get("delete", 0),
         "add": dec.get("add", 0), "not_unit": len(nu),
         "keep_rate": round(keep / len(rs), 4),
         "agreement": round(keep / (keep + edit + dec.get("delete", 0) + dec.get("add", 0)), 4),
         "not_unit_rate": round(len(nu) / len(rs), 4),
         "not_unit_by_model_v2": dict(collections.Counter(r["type"] for r in nu)),
         "author_units": len(units), "author_types": dict(collections.Counter(author_type(r) for r in units))}
    for v, col in (("v1", "type_v1"), ("v2", "type")):
        pairs = [(r[col], author_type(r)) for r in units]
        o[f"type_agreement_{v}"] = [sum(a == b for a, b in pairs), len(pairs)]
        o[f"kappa_{v}"] = kappa(pairs)
    out[src] = o
(A / "review_stats_nodes.json").write_text(json.dumps(out, indent=1))
spec = json.loads((A / "spec_draft.json").read_text())
by = {(r["asset_id"], r["node_id"]): r for r in rows}
conf = {"source": "spec_draft.json + reviewed/review_nodes_v2_author.csv", "assets": {}}
for a, x in spec["assets"].items():
    ns = []
    for i, nd in enumerate(x["nodes"]):
        r = by[(a, f"n{i + 1}")]
        t = author_type(r)
        if t == "NOT_UNIT" or r[DK].strip().lower() == "delete":
            continue
        ns.append({"node_id": f"n{i + 1}", "type": t, "text": (r["edited_text"].strip() or nd["text"]).replace("**", "")})
    conf["assets"][a] = {"source": x["source"], "sha256": x["sha256"], "nodes": ns}
(A / "spec_nodes_confirmed.json").write_text(json.dumps(conf, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1))
