"""Task A pipeline (PROTOCOL_ASSET.md).  Raw sources stay in cogniguard_raw/; this writes derived files only.

  asset_pipeline.py select                      fixed-seed selection: PAGED comparison sample + PAGED asset docs +
                                                OpenStax examples -> runs/adv/asset/selection.json
  asset_pipeline.py compare [--limit N]         V0 / V1 / V2 extraction on the comparison sample + PAGED scores
  asset_pipeline.py unitize --variant V         nodes (FActScore decomposition + knowledge-dimension label) and edges
                                                (PAGED extraction, variant V) for every asset -> spec_draft.json +
                                                review_*.csv for the author
  asset_pipeline.py feedback-dryrun <file>      show which Fig. 10 feedback a saved graph output would trigger (no calls)

Variants: V0 = PAGED System1 only (repo prompt, verbatim);  V1 = V0 + one refinement round with the parallel verifier
(Fig. 10 c, d);  V2 = V0 + one round with condition (Fig. 10 a, b) and parallel verifiers.
"""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import random
import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import llm  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/cogniguard_raw")
PAGED_DATA = RAW / "paged/dataset/procedural_graph_extraction"
OUT = Path(__import__("os").environ.get("ADV_ASSET_OUT", HERE.parent / "runs/adv/asset"))  # smoke: runs/adv/smoke
PROMPTS = HERE / "prompts"
SEED = 20261205
CFG = json.loads((HERE / "asset_config.json").read_text())
STOP_AT = CFG["stop_at_calls"]
NLI_CONTRADICTION = CFG["nli_contradiction_threshold"]

# ---------------------------------------------------------------- selection


def _gw(d):
    t = {n["type"] for n in d["step_nodes"]}
    return {"XOR": "XOR" in t, "OR": "OR" in t, "AND": "AND" in t}


def select():
    test = json.loads((PAGED_DATA / "test.json").read_text())
    rng = random.Random(SEED)
    words = lambda d: len(d["paragraph"].split())  # noqa: E731
    # asset docs: branch (XOR or OR) + parallel (AND) + a constraint (data object or text annotation), 150-400 words
    pool_asset = [d for d in test if (_gw(d)["XOR"] or _gw(d)["OR"]) and _gw(d)["AND"]
                  and (d["data_nodes"] or d["text_nodes"]) and 150 <= words(d) <= 400]
    assets = rng.sample(sorted(pool_asset, key=lambda d: d["file_index"]), CFG["paged_asset_docs"])
    taken = {d["file_index"] for d in assets}
    strata = {"OR": lambda g: g["OR"], "AND_noOR": lambda g: g["AND"] and not g["OR"],
              "XOR_only": lambda g: g["XOR"] and not g["OR"] and not g["AND"]}
    comp = {}
    for name, f in strata.items():
        pool = sorted((d for d in test if f(_gw(d)) and d["file_index"] not in taken), key=lambda d: d["file_index"])
        comp[name] = [d["file_index"] for d in rng.sample(pool, CFG["compare_per_stratum"])]
    ex = openstax_examples()
    sel = {"seed": SEED, "paged_split": "test",
           "paged_asset_docs": [d["file_index"] for d in assets],
           "paged_compare": comp,
           "openstax_examples": [{"module": e["module"], "id": e["id"], "title": e["title"],
                                  "sha256": hashlib.sha256(e["text"].encode()).hexdigest()} for e in ex]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "selection.json").write_text(json.dumps(sel, indent=1))
    print(json.dumps({k: (len(v) if isinstance(v, list) else {s: len(x) for s, x in v.items()} if isinstance(v, dict)
                          else v) for k, v in sel.items()}))


def paged_items(ids):
    test = {d["file_index"]: d for d in json.loads((PAGED_DATA / "test.json").read_text())}
    return [test[i] for i in ids]

# ---------------------------------------------------------------- OpenStax text


def _mathml_to_text(m: str) -> str:
    import xml.etree.ElementTree as ET
    if "xmlns:m" not in m:
        m = m.replace("<m:math", '<m:math xmlns:m="http://www.w3.org/1998/Math/MathML"', 1)
    try:
        root = ET.fromstring(m)
    except ET.ParseError:
        return " ".join(re.sub(r"<[^>]+>", "", m).split())

    def r(e):
        tag = e.tag.split("}")[-1]
        kids = list(e)
        if tag in ("mi", "mn", "mo", "mtext"):
            return (e.text or "").strip()
        if tag == "mfrac" and len(kids) == 2:
            return f"({r(kids[0])})/({r(kids[1])})"
        if tag == "msup" and len(kids) == 2:
            return f"{r(kids[0])}^{r(kids[1])}"
        if tag == "msub" and len(kids) == 2:
            return f"{r(kids[0])}_{r(kids[1])}"
        if tag == "msubsup" and len(kids) == 3:
            return f"{r(kids[0])}_{r(kids[1])}^{r(kids[2])}"
        if tag == "msqrt":
            return "sqrt(" + "".join(r(k) for k in kids) + ")"
        return "".join(r(k) for k in kids)
    return r(root)


def _cnxml_text(x: str) -> str:
    x = re.sub(r"<m:math.*?</m:math>", lambda m: " " + _mathml_to_text(m.group(0)) + " ", x, flags=re.S)
    x = re.sub(r"<(para|item|title)[^>]*>", "\n", x)
    x = re.sub(r"<[^>]+>", "", x)
    x = (x.replace("&#x2019;", "'").replace("&#x201C;", '"').replace("&#x201D;", '"').replace("&#x2212;", "-")
         .replace("&#x00D7;", "x").replace("&#x03A9;", "ohm").replace("&#x2126;", "ohm").replace("&#x03BC;", "u")
         .replace("&#x03C9;", "omega").replace("&#x03C0;", "pi").replace("&#x0394;", "Delta ").replace("&#x03B5;", "emf")
         .replace("&#x03C4;", "tau").replace("&#x03C6;", "phi").replace("&#x00B0;", " deg"))
    lines = [" ".join(l.split()) for l in x.splitlines()]
    return "\n".join(l for l in lines if l)


@lru_cache(None)
def openstax_examples():
    out = []
    for f in sorted((RAW / "openstax_up/modules").glob("*/index.cnxml")):
        x = f.read_text()
        for m in re.finditer(r'<example[^>]*id="([^"]+)"[^>]*>(.*?)</example>', x, re.S):
            t = re.search(r"<title>(.*?)</title>", m.group(2))
            out.append({"module": f.parent.name, "id": m.group(1),
                        "title": re.sub(r"<[^>]+>", "", t.group(1)) if t else "", "text": _cnxml_text(m.group(2))})
    return tuple(out)

# ---------------------------------------------------------------- PAGED extraction + Fig. 10 verifiers

LINE = re.compile(r"^\s*(.+?)\s*->\s*(?:\((.*?)\)\s*)?(.+?)\s*$")
GATE = re.compile(r"^(XOR|OR|AND)\d+$")


def parse_graph(text: str):
    body = text.split("Procedural Graph of this Procedural Document is as follows:")[-1]
    edges = []
    for ln in body.splitlines():
        m = LINE.match(ln)
        if m:
            edges.append((m.group(1).strip(), (m.group(2) or "").strip(), m.group(3).strip()))
    return edges


def _is_action(n):
    return not (GATE.match(n) or n in ("Start", "End") or n.startswith(("DataConstraint(", "ActionConstraint(")))


@lru_cache(None)
def _nlp():
    import spacy
    return spacy.load("en_core_web_sm")


@lru_cache(None)
def _nli():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    m = CFG["nli_model"]
    tok = AutoTokenizer.from_pretrained(m, revision=CFG["nli_revision"])
    mod = AutoModelForSequenceClassification.from_pretrained(m, revision=CFG["nli_revision"]).eval()
    ci = [i for i, l in mod.config.id2label.items() if l.lower() == "contradiction"][0]
    return torch, tok, mod, ci


def contradiction(a: str, b: str) -> float:
    torch, tok, mod, ci = _nli()
    with torch.no_grad():
        p1 = mod(**tok(a, b, return_tensors="pt")).logits.softmax(-1)[0][ci]
        p2 = mod(**tok(b, a, return_tensors="pt")).logits.softmax(-1)[0][ci]
    return float(max(p1, p2))


@lru_cache(None)
def pred_obj(action: str):
    d = _nlp()(action)
    root = next((t for t in d if t.dep_ == "ROOT"), None)
    obj = next((t for t in d if t.dep_ in ("dobj", "obj")), None) or next((t for t in d if t.dep_ == "pobj"), None)
    return (root.lemma_.lower() if root else None), (obj.lemma_.lower() if obj else None)


def _snippet(edges, nodes):
    return "\n".join(f"{s} -> ({c}) {t}" if c else f"{s} -> {t}" for s, c, t in edges if s in nodes or t in nodes)


def feedback(edges, use_condition: bool, use_parallel: bool):
    """Return [(template_key, filled template)] for one refinement round (rules in PROTOCOL_ASSET.md §3)."""
    T = {k: (PROMPTS / "paged_fig10" / f).read_text() for k, f in
         [("a", "a_inclusive_gateway.txt"), ("b", "b_exclusive_gateway.txt"), ("c", "c_parallel_gateway.txt"),
          ("d", "d_sequential_actions.txt")]}
    out_by_src = {}
    for s, c, t in edges:
        out_by_src.setdefault(s, []).append((c, t))
    fb = []
    for g, outs in out_by_src.items():
        kind = (GATE.match(g) or [None, None])[1] if GATE.match(g) else None
        if use_condition and kind in ("XOR", "OR"):
            conds = [c for c, _ in outs if c]
            if len(conds) >= 2:
                conflict = any(contradiction(a, b) > NLI_CONTRADICTION for a, b in itertools.combinations(conds, 2))
                if kind == "OR" and conflict:
                    fb.append(("a", T["a"].replace("{extracted graph snippet containing the gateway}",
                                                   _snippet(edges, {g}))))
                if kind == "XOR" and not conflict:
                    fb.append(("b", T["b"].replace("{extracted graph snippet containing the gateway}",
                                                   _snippet(edges, {g}))))
        if use_parallel and kind == "AND":
            acts = [t for _, t in outs if _is_action(t)]
            objs = [pred_obj(a)[1] for a in acts]
            if any(o and objs.count(o) > 1 for o in objs):
                fb.append(("c", T["c"].replace("{extracted graph snippet containing the gateway}",
                                               _snippet(edges, {g}))))
    if use_parallel:
        indeg = {}
        for s, _, t in edges:
            indeg[t] = indeg.get(t, 0) + 1
        for s, c, t in edges:
            if _is_action(s) and _is_action(t) and not c and len(out_by_src.get(s, [])) == 1 and indeg.get(t) == 1:
                (ps, os_), (pt, ot) = pred_obj(s), pred_obj(t)
                if ps and ps == pt and os_ and ot and os_ != ot:
                    fb.append(("d", T["d"].replace("{extracted graph snippet containing these sequential actions}",
                                                   _snippet(edges, {s, t}))))
    return fb


REFINE_SUFFIX = CFG["refine_suffix"]


def extract(paragraph: str, variant: str, tag: str):
    prompt = (PROMPTS / "extract_edges.txt").read_text().format(paragraph)
    rec = {"variant": variant, "system1": llm.chat([{"role": "user", "content": prompt}], f"{tag}:system1", STOP_AT)}
    rec["final"] = rec["system1"]
    if variant != "V0":
        fb = feedback(parse_graph(rec["system1"]), use_condition=(variant == "V2"), use_parallel=True)
        rec["feedback_keys"] = [k for k, _ in fb]
        if fb:
            msg = "\n\n".join(f for _, f in fb) + "\n\n" + REFINE_SUFFIX
            rec["final"] = llm.chat([{"role": "user", "content": prompt},
                                     {"role": "assistant", "content": rec["system1"]},
                                     {"role": "user", "content": msg}], f"{tag}:refine", STOP_AT)
    return rec


def compare(limit=None):
    sel = json.loads((OUT / "selection.json").read_text())
    ids = [i for v in sel["paged_compare"].values() for i in v][:limit]
    cache = OUT / "compare"
    cache.mkdir(parents=True, exist_ok=True)
    items = paged_items(ids)
    for d in items:
        f = cache / f"{d['file_index']}.json"
        rec = json.loads(f.read_text()) if f.exists() else {}
        if "V0" not in rec:  # System1 output is shared by all variants (one call per document)
            rec["V0"] = extract(d["paragraph"], "V0", "compare")
        for v in ("V1", "V2"):
            if v not in rec:
                fb = feedback(parse_graph(rec["V0"]["system1"]), use_condition=(v == "V2"), use_parallel=True)
                r = {"variant": v, "system1": rec["V0"]["system1"], "feedback_keys": [k for k, _ in fb],
                     "final": rec["V0"]["system1"]}
                if fb:
                    prompt = (PROMPTS / "extract_edges.txt").read_text().format(d["paragraph"])
                    r["final"] = llm.chat([{"role": "user", "content": prompt},
                                           {"role": "assistant", "content": r["system1"]},
                                           {"role": "user", "content": "\n\n".join(x for _, x in fb) + "\n\n"
                                            + REFINE_SUFFIX}], "compare:refine", STOP_AT)
                rec[v] = r
        f.write_text(json.dumps(rec, indent=1))
    import paged_eval
    scores = {}
    for v in ("V0", "V1", "V2"):
        outs = []
        for d in paged_items(ids):
            x = dict(d)
            x["model_output"] = json.loads((cache / f"{d['file_index']}.json").read_text())[v]["final"]
            outs.append(x)
        p = OUT / f"compare_outputs_{v}.json"
        p.write_text(json.dumps({"model_outputs": outs}))
        scores[v] = paged_eval.score(str(p))
    gold = []
    for d in paged_items(ids):
        x = dict(d)
        x["model_output"] = paged_eval.gold_to_text(d)
        gold.append(x)
    (OUT / "compare_outputs_gold.json").write_text(json.dumps({"model_outputs": gold}))
    scores["gold_serialization_ceiling"] = paged_eval.score(str(OUT / "compare_outputs_gold.json"))
    (OUT / "compare_scores.json").write_text(json.dumps(scores, indent=1, default=str))
    print(json.dumps({k: {"node": v["node_total"], "edge": v["edge_total"]} for k, v in scores.items()},
                     default=str))

# ---------------------------------------------------------------- unitization of the assets


def sentences(text: str):
    return [s.text.strip() for s in _nlp()(text).sents if len(s.text.split()) >= 3]


def nodes_for(text: str, tag: str):
    instr = (PROMPTS / "unitize_nodes.txt").read_text()
    facts = []
    for s in sentences(text):
        r = llm.chat([{"role": "user", "content": instr.format(s)}], f"{tag}:nodes", STOP_AT)
        facts += [ln.lstrip("-• ").strip() for ln in r.splitlines() if ln.strip().startswith(("-", "•"))]
    labels = {}
    if facts:
        cls = (PROMPTS / "classify_nodes.txt").read_text().replace(
            "{statements}", "\n".join(f"{i + 1}. {f}" for i, f in enumerate(facts)))
        for ln in llm.chat([{"role": "user", "content": cls}], f"{tag}:classify", STOP_AT).splitlines():
            m = re.match(r"\s*(\d+)\s+(FACT|CONCEPT|PROCEDURE)", ln)
            if m:
                labels[int(m.group(1)) - 1] = m.group(2)
    return [{"text": f, "type": labels.get(i, "UNLABELED")} for i, f in enumerate(facts)]


def unitize(variant: str):
    sel = json.loads((OUT / "selection.json").read_text())
    docs = [{"asset_id": f"paged-{d['file_index']}", "source": "PAGED test", "text": d["paragraph"]}
            for d in paged_items(sel["paged_asset_docs"])]
    docs += [{"asset_id": f"openstax-{e['module']}-{e['id']}", "source": f"OpenStax UP2 {e['title']}", "text": e["text"]}
             for e in openstax_examples()]
    spec_path = OUT / "spec_draft.json"
    spec = json.loads(spec_path.read_text()) if spec_path.exists() else {"variant": variant, "assets": {}}
    for d in docs:
        if d["asset_id"] in spec["assets"]:
            continue
        n = nodes_for(d["text"], "unitize")
        g = extract(d["text"], variant, "unitize")
        e = [{"src": s, "type": _edge_type(s, c, t, parse_graph(g["final"])), "condition": c, "tgt": t}
             for s, c, t in parse_graph(g["final"])]
        spec["assets"][d["asset_id"]] = {"source": d["source"], "sha256": hashlib.sha256(d["text"].encode()).hexdigest(),
                                         "nodes": n, "edges": e, "extraction": g}
        spec_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False))
    with open(OUT / "review_nodes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["asset_id", "node_id", "type", "text", "decision(keep/edit/delete)", "edited_text", "edited_type"])
        for a, x in spec["assets"].items():
            for i, nd in enumerate(x["nodes"]):
                w.writerow([a, f"n{i + 1}", nd["type"], nd["text"], "", "", ""])
    with open(OUT / "review_edges.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["asset_id", "edge_id", "type", "src", "condition", "tgt", "decision(keep/edit/delete)",
                    "edited_src", "edited_condition", "edited_tgt", "edited_type"])
        for a, x in spec["assets"].items():
            for i, ed in enumerate(x["edges"]):
                w.writerow([a, f"e{i + 1}", ed["type"], ed["src"], ed["condition"], ed["tgt"], "", "", "", "", ""])
    print(json.dumps({a: {"nodes": len(x["nodes"]), "edges": len(x["edges"])} for a, x in spec["assets"].items()}))


def _edge_type(s, c, t, edges):
    if s.startswith(("DataConstraint(", "ActionConstraint(")) or t.startswith(("DataConstraint(", "ActionConstraint(")):
        return "constraint"
    g = GATE.match(s) or GATE.match(t)
    if g:
        return {"XOR": "exclusive_gateway", "OR": "inclusive_gateway", "AND": "parallel_gateway"}[g.group(1)]
    return "sequence"


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "select":
        select()
    elif cmd == "compare":
        compare(int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None)
    elif cmd == "unitize":
        unitize(sys.argv[sys.argv.index("--variant") + 1])
    elif cmd == "feedback-dryrun":
        print(json.dumps(feedback(parse_graph(Path(sys.argv[2]).read_text()), True, True), indent=1))
