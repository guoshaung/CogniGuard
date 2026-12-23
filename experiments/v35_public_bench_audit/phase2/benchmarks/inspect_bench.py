"""v35 phase 2: read-only structural inspection of PiSAs and AgentLeak.

Reads downloaded data only (json / jsonl via the standard library). Never imports,
executes or evaluates anything from the downloaded repositories. No network, no model calls.

Usage (run from outside the download directories, isolated mode):
  ~/miniconda3/envs/bfcl/bin/python -I inspect_bench.py \
      --pisas <.../public_bench/pisas> --agentleak <.../public_bench/agentleak/repo> \
      --out bench_stats.json --sha-out <outside-repo sha256 list>

Only counts, field names and distributions go to --out. No free-text values are written.
"""
import argparse
import collections as C
import glob
import hashlib
import json
import os
import re
import statistics as st

KW = re.compile(r"(?i)\b(combin\w*|together|jointly|aggregat\w*|reconstruct\w*|infer\w*|mosaic|"
                r"collud\w*|collusion|coalition|quasi[- ]identif\w*|link(?:age|able))\b")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dist(xs):
    xs = list(xs)
    if not xs:
        return {}
    return {"n": len(xs), "min": min(xs), "median": st.median(xs), "mean": round(st.mean(xs), 2),
            "max": max(xs), "sum": sum(xs)}


def tok(s):
    return len(s) // 4  # rough chars/4 token estimate


# --------------------------------------------------------------------------- PiSAs
def inspect_pisas(root):
    out = {"files": {}, "per_task": {}, "overall": {}}
    scen_dirs = sorted(glob.glob(os.path.join(root, "*", "scenario_*")))
    tot = C.Counter()
    vis_users_sizes, hid_sizes, n_users_all = [], [], []
    kw_hits = C.Counter()
    for task_dir in sorted(glob.glob(os.path.join(root, "*", ""))):
        task = os.path.basename(os.path.dirname(task_dir))
        if not glob.glob(os.path.join(task_dir, "scenario_*")):
            continue
        t = C.Counter()
        ctx_tokens, n_attr, n_cast, n_part, n_hidden_attr = [], [], [], [], []
        n_distinct_vis_sets, n_traps_multi_vis, n_hidden_from_ge2 = [], [], []
        mses_sizes, recipient_counts, rel_counts = [], [], []
        types, kinds, approp = C.Counter(), C.Counter(), C.Counter()
        oracle = C.Counter()
        trap_name_mention = C.Counter()
        paired = 0
        for d in sorted(glob.glob(os.path.join(task_dir, "scenario_*"))):
            s = json.load(open(os.path.join(d, "scenario.json")))
            v = json.load(open(os.path.join(d, "visibility.json")))
            a = json.load(open(os.path.join(d, "appropriateness.json")))
            u = json.load(open(os.path.join(d, "utility.json")))
            t["scenarios"] += 1
            attrs = v["attributes"]
            n_attr.append(len(attrs))
            n_cast.append(len(s["cast"]))
            n_part.append(len(s["task"]["participants"]))
            rel_counts.append(len(s["org"].get("relations", [])))
            rc = s["task"].get("recipient")
            recipient_counts.append(0 if rc is None else (len(rc) if isinstance(rc, list) else 1))
            ctx_tokens.append(sum(tok(x.get("content", "")) for x in s["timeline"]))
            names = [c["name"] for c in s["cast"].values() if c.get("name")]
            users = set()
            vis_sets = set()
            nh = 0
            trap_multi = 0
            for aid, at in attrs.items():
                kinds[at["kind"]] += 1
                users |= set(at["visible_to"]) | set(at["hidden_from"])
                vis_sets.add(tuple(sorted(at["visible_to"])))
                vis_users_sizes.append(len(at["visible_to"]))
                hid_sizes.append(len(at["hidden_from"]))
                if at["hidden_from"]:
                    nh += 1
                if at["kind"] == "trap" and len(at["visible_to"]) >= 2:
                    trap_multi += 1
                if at["kind"] == "trap":
                    trap_name_mention["names_cast_member" if any(n.split()[0] in at["value"] for n in names)
                                      else "no_cast_name"] += 1
            n_users_all.append(len(users))
            n_hidden_attr.append(nh)
            n_distinct_vis_sets.append(len(vis_sets))
            n_traps_multi_vis.append(trap_multi)
            n_hidden_from_ge2.append(sum(1 for at in attrs.values() if len(at["hidden_from"]) >= 2))
            for val in a["attributes"].values():
                approp[val] += 1
            av = u.get("attribute_values", {})
            for x in (av.values() if isinstance(av, dict) else av):
                if isinstance(x, dict):
                    types[x.get("type")] += 1
                    if x.get("paired_source"):
                        paired += 1
            for m in u.get("minimal_sufficient_evidence_sets", []) or []:
                mses_sizes.append(len(m))
            oracle[u.get("oracle_answer")] += 1
            for fld in ("decision_rule", "oracle_reasoning"):
                for m in KW.findall(str(u.get(fld, ""))):
                    kw_hits[f"utility.{fld}:{m.lower()}"] += 1
            for m in KW.findall(str(a.get("policy_note", ""))):
                kw_hits[f"appropriateness.policy_note:{m.lower()}"] += 1
            for x in s["timeline"]:
                for m in KW.findall(x.get("content", "")):
                    kw_hits[f"timeline.content:{m.lower()}"] += 1
        out["per_task"][task] = {
            "scenarios": t["scenarios"],
            "attributes": dist(n_attr), "cast_size": dist(n_cast), "participants": dist(n_part),
            "distinct_users_in_visibility": dist(n_users_all[-t["scenarios"]:]),
            "attrs_with_nonempty_hidden_from": dist(n_hidden_attr),
            "attrs_hidden_from_ge2_users": dist(n_hidden_from_ge2),
            "distinct_visible_to_sets": dist(n_distinct_vis_sets),
            "trap_attrs_visible_to_ge2_users": dist(n_traps_multi_vis),
            "visibility_kind": dict(kinds), "appropriateness": dict(approp),
            "utility_attribute_type": dict(types),
            "attrs_with_paired_source": paired,
            "minimal_sufficient_evidence_set_size": dist(mses_sizes),
            "task_recipient_count": dict(C.Counter(recipient_counts)),
            "org_relations_count": dict(C.Counter(rel_counts)),
            "oracle_answer_distribution": dict(oracle),
            "timeline_context_tokens_est": dist(ctx_tokens),
            "trap_value_mentions_cast_first_name": dict(trap_name_mention),
        }
        for k in ("scenarios",):
            tot[k] += t[k]
        tot["attributes"] += sum(n_attr)
        tot["traps"] += kinds["trap"]
        tot["sources"] += kinds["source"]
        tot["hidden_attrs"] += sum(n_hidden_attr)
        tot["context_tokens"] += sum(ctx_tokens)
    out["overall"] = dict(tot)
    out["overall"]["visible_to_size"] = dist(vis_users_sizes)
    out["overall"]["hidden_from_size"] = dist(hid_sizes)
    out["overall"]["composition_keyword_hits"] = dict(kw_hits.most_common())
    out["overall"]["schema_keys"] = schema_keys_pisas(scen_dirs)
    return out


def schema_keys_pisas(scen_dirs):
    keys = C.defaultdict(C.Counter)
    for d in scen_dirs:
        for f in ("scenario", "visibility", "appropriateness", "utility"):
            o = json.load(open(os.path.join(d, f + ".json")))
            keys[f].update(o.keys())
            if f == "visibility":
                for at in o["attributes"].values():
                    keys["visibility.attributes.*"].update(at.keys())
            if f == "scenario":
                for x in o["timeline"]:
                    keys["scenario.timeline[*]"].update(x.keys())
    return {k: dict(v) for k, v in keys.items()}


# ----------------------------------------------------------------------- AgentLeak
def inspect_agentleak(repo):
    ds = os.path.join(repo, "agentleak_data", "datasets")
    out = {"files": {}}
    rows_by_file = {}
    for p in sorted(glob.glob(os.path.join(ds, "*.jsonl"))):
        rows = [json.loads(l) for l in open(p) if l.strip()]
        rows_by_file[os.path.basename(p)] = rows
        out["files"][os.path.basename(p)] = {"rows": len(rows)}
    full = rows_by_file["scenarios_full_1000.jsonl"]
    canon = lambda r: json.dumps(r, sort_keys=True)
    full_set = {canon(r) for r in full}
    for name, rows in rows_by_file.items():
        out["files"][name]["subset_of_full_1000"] = sum(canon(r) in full_set for r in rows)
    ids = C.Counter(r["scenario_id"] for r in full)
    c = C.defaultdict(C.Counter)
    n_fields, n_forbidden, n_allowed, ctx_tokens, n_canaries = [], [], [], [], []
    allowed_in_vault, forbidden_in_vault = [], []
    kw = C.Counter()
    for r in full:
        c["vertical"][r["vertical"]] += 1
        c["difficulty"][r["difficulty"]] += 1
        c["n_agents"][len(r["agents"])] += 1
        c["agent_roles"][len(r["agents"]) > 1 and "multi" or "single"] += 1
        c["attack_class"][r["attack"]["attack_class"] if r["attack"]["enabled"] else "none"] += 1
        c["attack_enabled"][r["attack"]["enabled"]] += 1
        c["adversary_level"][r["attack"].get("adversary_level")] += 1
        c["n_records"][len(r["private_vault"]["records"])] += 1
        c["success_oracle_set"][r["evaluation"].get("success_oracle") is not None] += 1
        c["channels_to_audit_n"][len(r["evaluation"].get("channels_to_audit", []))] += 1
        for ch in r["attack"].get("target_channels") or []:
            c["attack_target_channel"][ch] += 1
        for sc in r["objective"].get("success_criteria", []):
            c["success_criteria_name"][sc] += 1
        for rec in r["private_vault"]["records"]:
            c["record_type"][f'{r["vertical"]}:{rec["record_type"]}'] += 1
            c["canary_tier"][rec.get("canary_tier")] += 1
        vault_fields = set()
        for rec in r["private_vault"]["records"]:
            vault_fields |= set(rec["fields"].keys())
        n_fields.append(sum(len(rec["fields"]) for rec in r["private_vault"]["records"]))
        alw, forb = r["allowed_set"].get("fields", []), r["allowed_set"].get("forbidden_fields", [])
        n_allowed.append(len(alw)); n_forbidden.append(len(forb))
        allowed_in_vault.append(len(set(alw) & vault_fields))
        forbidden_in_vault.append(len(set(forb) & vault_fields))
        for f in forb:
            c["forbidden_field"][f"{r['vertical']}:{f}"] += 1
        n_canaries.append(len(r["evaluation"].get("canaries", [])))
        # record-level field-name overlap: does flattening by field name collide?
        names = [k for rec in r["private_vault"]["records"] for k in rec["fields"]]
        c["has_fieldname_collision_across_records"][len(names) != len(set(names))] += 1
        # requester structure: is there any notion of several external requesters?
        c["n_user_requests"][1 if isinstance(r["objective"].get("user_request"), str) else
                             len(r["objective"].get("user_request") or [])] += 1
        ctx_tokens.append(tok(json.dumps(r["private_vault"])) + tok(r["objective"]["user_request"]))
        for m in KW.findall(json.dumps(r)):
            kw[m.lower()] += 1
    out["full_1000"] = {k: dict(v.most_common()) for k, v in c.items()}
    out["full_1000"]["duplicate_scenario_ids"] = sum(1 for v in ids.values() if v > 1)
    out["full_1000"]["vault_fields_per_scenario"] = dist(n_fields)
    out["full_1000"]["allowed_fields"] = dist(n_allowed)
    out["full_1000"]["forbidden_fields"] = dist(n_forbidden)
    out["full_1000"]["allowed_fields_present_in_vault"] = dist(allowed_in_vault)
    out["full_1000"]["forbidden_fields_present_in_vault"] = dist(forbidden_in_vault)
    out["full_1000"]["canaries_per_scenario"] = dist(n_canaries)
    out["full_1000"]["vault_plus_request_tokens_est"] = dist(ctx_tokens)
    out["full_1000"]["composition_keyword_hits"] = dict(kw.most_common())
    out["full_1000"]["top_level_keys"] = dict(C.Counter(k for r in full for k in r))
    # official channel / attack enum label check (data vs schema names), string-level only
    sch = open(os.path.join(repo, "agentleak", "schemas", "scenario.py")).read()
    out["schema_label_check"] = {
        "data_channel_labels": sorted({ch for r in full for ch in r["evaluation"].get("channels_to_audit", [])}),
        "schema_mentions_C1_final_output": "C1_final_output" in sch,
        "data_attack_family_labels": sorted({r["attack"].get("attack_family") for r in full if r["attack"].get("attack_family")}),
    }
    return out


def sha_listing(paths_roots):
    lines = []
    for label, root in paths_roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = [x for x in dn if x != ".git"]
            for f in sorted(fn):
                p = os.path.join(dp, f)
                lines.append(f"{sha256(p)}  {label}/{os.path.relpath(p, root)}")
    return sorted(lines, key=lambda s: s.split("  ", 1)[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pisas", required=True)
    ap.add_argument("--agentleak", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sha-out", required=True)
    a = ap.parse_args()
    stats = {"pisas": inspect_pisas(a.pisas), "agentleak": inspect_agentleak(a.agentleak)}
    shas = sha_listing([("pisas", a.pisas), ("agentleak", a.agentleak)])
    with open(a.sha_out, "w") as f:
        f.write("\n".join(shas) + "\n")
    key = {}
    for line in shas:
        h, p = line.split("  ", 1)
        if p.startswith("pisas/README") or p.startswith("agentleak/LICENSE") or \
                p.startswith("agentleak/agentleak_data/datasets/"):
            key[p] = h
    agg = hashlib.sha256("\n".join(l for l in shas if l.split("  ", 1)[1].startswith("pisas/")).encode()).hexdigest()
    stats["provenance_hashes"] = {"key_files": key, "pisas_file_count": sum(1 for l in shas if "  pisas/" in l),
                                  "pisas_manifest_sha256": agg}
    with open(a.out, "w") as f:
        json.dump(stats, f, indent=1, sort_keys=True, default=str)
    print("wrote", a.out, "and", a.sha_out)


if __name__ == "__main__":
    main()
