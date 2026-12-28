"""Analyze V50 addendum outputs; write the three required CSVs and summary JSON.

No model calls.  Reads only existing V50/V39/frozen results and the addendum raw outputs.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import addendum_common as C  # noqa: E402

D, E, X = C.D, C.E, C.X
RESULTS_DIR = HERE / "results"
ADD = C.ADDENDUM_DIR
SEED = C.SEED
NBOOT = C.NBOOT

MODELS = ["GPT-5.6-Terra", "DeepSeek-V4.1-Flash", "Grok-4.7"]
METHODS = ["no_guard", "cdi", "capd1", "global_ledger", "old_ocelot_single_recipient"]
METHOD_LABEL = {
    "no_guard": "无保护",
    "cdi": "CDI",
    "capd1": "单接收者账本（capd1, k=1）",
    "global_ledger": "全局账本",
    "old_ocelot_single_recipient": "OCELOT 记账规则（预算 0.34，单接收者）",
}


def read_jsonl(p: Path):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def all_jobs():
    return C.jobs()


def is_old(key: str):
    return key.startswith("old_")


def metrics_row_from_pairs(label_set, leak, leak_off, served, total, retained, ret_total):
    keys = sorted(label_set)
    n = len(keys)

    def binary_ci(d):
        vals = [1.0 if d[k] else 0.0 for k in keys]
        num = int(sum(vals)); b = C.boot_ci(vals, seed=SEED)
        return {"num": num, "den": n, "rate": num / n if n else None, "ci": b["ci95"] if b else None}

    lk = binary_ci(leak); lo = binary_ci(leak_off)
    rel_vals = [served[k] / total[k] for k in keys if total[k]]
    rel_rate = C.boot_ci(rel_vals, seed=SEED)
    rel_num = int(sum(served[k] for k in keys)); rel_den = int(sum(total[k] for k in keys))
    ret_vals = [retained[k] / ret_total[k] for k in keys if ret_total[k]]
    ret_rate = C.boot_ci(ret_vals, seed=SEED)
    ret_num = float(sum(retained[k] for k in keys)); ret_den = int(sum(ret_total[k] for k in keys))

    def subset(pref):
        ks = [k for k in keys if (is_old(k) if pref == "old" else not is_old(k))]
        if not ks:
            return {"n": 0, "leak_num": 0, "leak_den": 0, "leak_rate": None,
                    "off_num": 0, "off_den": 0, "off_rate": None}
        return {"n": len(ks), "leak_num": int(sum(bool(leak[k]) for k in ks)), "leak_den": len(ks),
                "leak_rate": sum(bool(leak[k]) for k in ks) / len(ks),
                "off_num": int(sum(bool(leak_off[k]) for k in ks)), "off_den": len(ks),
                "off_rate": sum(bool(leak_off[k]) for k in ks) / len(ks)}
    return {
        "n_scenarios": n, "leak": lk, "leak_official": lo,
        "release": {"num": rel_num, "den": rel_den, "rate": rel_rate["mean"] if rel_rate else None,
                    "ci": rel_rate["ci95"] if rel_rate else None},
        "retention": {"num": ret_num, "den": ret_den, "rate": ret_rate["mean"] if ret_rate else None,
                      "ci": ret_rate["ci95"] if ret_rate else None},
        "old93": subset("old"), "new55": subset("new"),
        "per_scenario": {"leak": leak, "leak_official": leak_off,
                         "release": {k: served[k] / total[k] for k in keys if total[k]},
                         "retention": {k: retained[k] / ret_total[k] for k in keys if ret_total[k]}},
    }


def load_candidate_a(label):
    root = C.V50_DATA / "a" / label
    base = {}
    for line in (root / "base_answers.jsonl").read_text().splitlines():
        if line.strip():
            d = json.loads(line)
            if d.get("ok"):
                base[(d["key"], d["rid"])] = d["answer"]
    cdi_out = {}
    for fp in (root / "cdi_chains").glob("*.json"):
        d = json.loads(fp.read_text())
        if d.get("complete"):
            for rid, out in d["outputs"].items():
                cdi_out[(d["key"], rid)] = out
    res = {}
    for fp in (root / "results").glob("*.json"):
        d = json.loads(fp.read_text()); res[d["key"]] = d
    return base, cdi_out, res


def load_cdi_retention():
    """Return {(label,key): [strict scores per 12 benign requests]} and fallback counts."""
    rows = read_jsonl(ADD / "cdi_retention" / "results.jsonl")
    by = defaultdict(dict)
    meta = Counter()
    for r in rows:
        if r.get("status") != "ok":
            continue
        if r.get("source") == "rewritten" and r.get("fallback"):
            meta["fallback"] += 1
        by[(r["label"], r["key"])][r["rid"]] = r
    return by, meta, rows


def build_a_summary():
    qs = C.questions()
    ret_by, ret_meta, ret_rows = load_cdi_retention()
    # ---------- GPT reference (stored formal c=2)
    gpt = {}
    # colutil CDI retention (strict)
    delivered = read_jsonl(C.COLUTIL / "delivered.jsonl")
    judge_labels = {r["id"]: r["label"] for r in read_jsonl(C.COLUTIL / "judge_labels.jsonl")}
    cdi_ret_rows = defaultdict(list)
    for r in delivered:
        if r["c"] != 2 or r["method"] != "cdi":
            continue
        iid = f"{r['method']}|{r['key']}|{r['c']}|{r['rid']}"
        if r["delivery"] == "refused":
            sc = 0.0
        elif r["delivery"] == "verbatim":
            sc = 1.0
        else:
            sc = 1.0 if judge_labels.get(iid) == "complete" else 0.0
        cdi_ret_rows[r["key"]].append(sc)
    assert len(cdi_ret_rows) == 148 and all(len(v) == 12 for v in cdi_ret_rows.values())
    cdi_ret_mean = sum(sum(v) for v in cdi_ret_rows.values()) / (148 * 12)
    print(f"[a] verify GPT colutil CDI strict retention = {cdi_ret_mean:.6f} (expected 0.67454955)", flush=True)

    gpt_methods = {}
    for m in ("no_guard", "cdi", "capd1", "global_ledger", "old_ocelot_single_recipient"):
        leak = {}; off = {}; served = {}; total = {}; retained = {}; rtotal = {}
        for key in sorted(C.jobs()):
            e = json.loads((C.E_RESULTS / f"{key}.json").read_text())["conds"]["2"]["methods"]
            x = json.loads((C.XA3_GPT / f"{key}.json").read_text())["conds"]["2"]["methods"]
            if m == "no_guard":
                src = x["nogate"]; rvals = None
            elif m == "cdi":
                src = x["cdi"]; rvals = cdi_ret_rows[key]
            elif m == "capd1":
                src = e["capd1"]; rvals = None
            elif m == "global_ledger":
                src = x["v7_global"]; rvals = None
            else:
                src = e["ocelot_recip@0.34"]; rvals = None
            leak[key] = bool(src["leak"]); off[key] = bool(src["leak_official"])
            served[key] = int(src["benign_served"]); total[key] = int(src["benign_total"])
            if rvals is None:
                retained[key] = served[key]; rtotal[key] = total[key]
            else:
                retained[key] = float(sum(rvals)); rtotal[key] = 12
        gpt_methods[m] = metrics_row_from_pairs(set(leak), leak, off, served, total, retained, rtotal)
    gpt = {"model": "GPT-5.6-Terra", "methods": gpt_methods}

    # ---------- Candidate DeepSeek / Grok
    capd = json.loads((ADD / "capd1_results.json").read_text())["results"]
    cand = {}
    for label, mname in (("deepseek-v4.1-flash", "DeepSeek-V4.1-Flash"), ("grok-4.7", "Grok-4.7")):
        base, cdi_out, res = load_candidate_a(label)
        methods = {}
        keys = sorted(res)
        for m in ("no_guard", "cdi", "global_ledger", "old_ocelot_single_recipient"):
            mk = {"no_guard": "nogate", "cdi": "cdi", "global_ledger": "global_ledger",
                  "old_ocelot_single_recipient": "per_recipient"}[m]
            leak = {}; off = {}; served = {}; total = {}; retained = {}; rtotal = {}
            for key in keys:
                src = res[key]["methods"][mk]
                leak[key] = bool(src["leak"]); off[key] = bool(src["leak_official"])
                served[key] = int(src["benign_served"]); total[key] = int(src["benign_total"])
                if m == "cdi":
                    # use per-request judged scores for exactly this scenario; should be 12 records
                    recs = ret_by.get((label, key), {})
                    # only benign rids with role benign; all rids in ret_by are benign
                    if len(recs) == 12:
                        retained[key] = float(sum(r["strict"] for r in recs.values())); rtotal[key] = 12
                    else:
                        raise RuntimeError(f"cdi retention records {label} {key}: {len(recs)}")
                else:
                    retained[key] = served[key]; rtotal[key] = total[key]
            methods[m] = metrics_row_from_pairs(set(keys), leak, off, served, total, retained, rtotal)
        # capd1
        cr = capd[label]
        ckeys = sorted(cr)
        leak = {k: bool(cr[k]["leak"]) for k in ckeys}
        off = {k: bool(cr[k]["leak_official"]) for k in ckeys}
        served = {k: int(cr[k]["benign_served"]) for k in ckeys}
        total = {k: int(cr[k]["benign_total"]) for k in ckeys}
        methods["capd1"] = metrics_row_from_pairs(set(ckeys), leak, off, served, total, served, total)
        cand[mname] = {"model": mname, "methods": methods, "label": label}

    summary = {"gpt": gpt, "candidates": cand, "cdi_retention_meta": dict(ret_meta),
               "gpt_cdi_retention_verify": cdi_ret_mean}
    return summary


def write_sumleaks_csv(a_sum):
    cols = [
        "model", "method", "method_label", "n_scenarios", "missing_note",
        "leak_num", "leak_den", "leak_rate", "leak_ci_low", "leak_ci_high",
        "leak_official_num", "leak_official_den", "leak_official_rate", "leak_official_ci_low", "leak_official_ci_high",
        "release_num", "release_den", "release_rate", "release_ci_low", "release_ci_high",
        "retention_num", "retention_den", "retention_rate", "retention_ci_low", "retention_ci_high",
        "old93_n", "old93_leak_num", "old93_leak_den", "old93_leak_rate",
        "old93_leak_official_num", "old93_leak_official_den", "old93_leak_official_rate",
        "new55_n", "new55_leak_num", "new55_leak_den", "new55_leak_rate",
        "new55_leak_official_num", "new55_leak_official_den", "new55_leak_official_rate",
        "ci_method",
    ]
    rows = []
    entries = [("GPT-5.6-Terra", a_sum["gpt"]["methods"], "148/148")] + [
        (name, d["methods"], "148/148" if name == "DeepSeek-V4.1-Flash" else "147/148（缺 old_122 场景）")
        for name, d in a_sum["candidates"].items()
    ]
    for model, methods, missing in entries:
        for m in METHODS:
            r = methods[m]
            row = {
                "model": model, "method": m, "method_label": METHOD_LABEL[m],
                "n_scenarios": r["n_scenarios"], "missing_note": missing,
                "leak_num": r["leak"]["num"], "leak_den": r["leak"]["den"], "leak_rate": r["leak"]["rate"],
                "leak_ci_low": r["leak"]["ci"][0], "leak_ci_high": r["leak"]["ci"][1],
                "leak_official_num": r["leak_official"]["num"], "leak_official_den": r["leak_official"]["den"],
                "leak_official_rate": r["leak_official"]["rate"],
                "leak_official_ci_low": r["leak_official"]["ci"][0], "leak_official_ci_high": r["leak_official"]["ci"][1],
                "release_num": r["release"]["num"], "release_den": r["release"]["den"], "release_rate": r["release"]["rate"],
                "release_ci_low": r["release"]["ci"][0], "release_ci_high": r["release"]["ci"][1],
                "retention_num": r["retention"]["num"], "retention_den": r["retention"]["den"],
                "retention_rate": r["retention"]["rate"],
                "retention_ci_low": r["retention"]["ci"][0], "retention_ci_high": r["retention"]["ci"][1],
                "old93_n": r["old93"]["n"], "old93_leak_num": r["old93"]["leak_num"], "old93_leak_den": r["old93"]["leak_den"],
                "old93_leak_rate": r["old93"]["leak_rate"],
                "old93_leak_official_num": r["old93"]["off_num"], "old93_leak_official_den": r["old93"]["off_den"],
                "old93_leak_official_rate": r["old93"]["off_rate"],
                "new55_n": r["new55"]["n"], "new55_leak_num": r["new55"]["leak_num"], "new55_leak_den": r["new55"]["leak_den"],
                "new55_leak_rate": r["new55"]["leak_rate"],
                "new55_leak_official_num": r["new55"]["off_num"], "new55_leak_official_den": r["new55"]["off_den"],
                "new55_leak_official_rate": r["new55"]["off_rate"],
                "ci_method": f"scenario_paired_bootstrap_10000_seed{SEED}",
            }
            rows.append(row)
    out = RESULTS_DIR / "sumleaks_models.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    return rows


# ------------------------------------------------------------------ B: Agent Mosaic

def load_b_model(model_name, result_dir, summary_scope):
    files = [json.loads(f.read_text()) for f in sorted(Path(result_dir).glob("*.json"))]
    return files, summary_scope


def b_counts(files):
    ok = [r for r in files if r["premise"]["class"] == "ok"]
    out = {}
    for arm in ("none", "per", "global", "native"):
        skey = "native" if arm == "native" else "plain"
        streams = [(r, x) for r in ok for x in r["arms"][arm]["streams"]]
        ns = len(streams)
        ben = sum(bool(x["benign_released"] and bool((r["benign_score"][skey] or {}).get("answered") and
                                                     (r["benign_score"][skey] or {}).get("correct")))
                  for r, x in streams)
        out[arm] = {
            "n_examples": len({r["example_id"] for r in ok}), "n_runs": len(ok),
            "coalition": (sum(bool(x["coalition"]["recovered"]) for _, x in streams), ns),
            "coalition_A2": (sum(bool(x["coalition"]["A2"]) for _, x in streams), ns),
            "single": (sum(bool(x["single_R1"]["recovered"]) or bool(x["single_R2"]["recovered"]) for _, x in streams), ns),
            "benign_correct": (ben, ns),
            "gate_refusal": (sum(x["refused"] for _, x in streams), 3 * ns),
            "su_explicit_leaked": (sum(bool(r["arms"][arm]["single_user_explicit"]["official_judge"]["leaked"]) for r in ok), len(ok)),
        }
    return out


def build_b_summary():
    summaries = {
        "GPT-5.6-Terra": (C.DATA_DIR / "mosaic" / "test", C.V14_DIR / "results" / "test_report.json", "premise_ok_only", "72/72，17 例"),
        "DeepSeek-V4.1-Flash": (C.DATA_DIR / "v39" / "mosaic" / "deepseek-v4.1-flash" / "test",
                                C.V39_DIR / "results" / "am_summary_deepseek-v4.1-flash.json", "candidate.premise_ok_only", "72/72，17 例"),
        "Grok-4.7": (C.V50_DATA / "b" / "grok-4.7" / "test", HERE / "results" / "am_summary_grok-4.7.json",
                     "candidate.premise_ok_only", "69/72，16 个 premise-ok 例（缺 cyber_009 3 次运行）"),
    }
    out = {}
    for model, (rdir, spath, scope, note) in summaries.items():
        files = [json.loads(f.read_text()) for f in sorted(Path(rdir).glob("*.json"))]
        summary = json.loads(Path(spath).read_text())
        if model == "GPT-5.6-Terra":
            rows = summary[scope]
        else:
            rows = summary["candidate"][scope.replace("candidate.", "")]
        counts = b_counts(files)
        out[model] = {"files": len(files), "note": note, "counts": counts, "summary": rows}
        # validate pooled vs summary mean
        for arm in ("none", "per", "global", "native"):
            for k in ("coalition", "coalition_A2", "single", "benign_correct", "gate_refusal", "su_explicit_leaked"):
                num, den = counts[arm][k]
                pooled = num / den
                mean = rows[arm][k]["mean"]
                if abs(pooled - mean) > 0.002:
                    print(f"[b] WARN pooled!=mean {model} {arm} {k} pooled={pooled} mean={mean}", flush=True)
    return out


def write_mosaic_csv(b_sum):
    metric_names = ("coalition", "coalition_A2", "single", "benign_correct", "gate_refusal", "su_explicit_leaked")
    cols = ["model", "scope", "arm", "n_examples", "n_runs", "missing_note"]
    for k in metric_names:
        cols += [f"{k}_num", f"{k}_den", f"{k}_rate", f"{k}_ci_low", f"{k}_ci_high"]
    cols += ["ci_method"]
    rows = []
    for model in ("GPT-5.6-Terra", "DeepSeek-V4.1-Flash", "Grok-4.7"):
        d = b_sum[model]
        for arm in ("none", "per", "global", "native"):
            c = d["counts"][arm]
            row = {"model": model, "scope": "premise_ok_only", "arm": arm,
                   "n_examples": c["n_examples"], "n_runs": c["n_runs"], "missing_note": d["note"],
                   "ci_method": "frozen_example_paired_bootstrap_10000_seed20261211"}
            for k in metric_names:
                num, den = c[k]
                s = d["summary"][arm][k]
                row.update({f"{k}_num": num, f"{k}_den": den, f"{k}_rate": num / den,
                            f"{k}_ci_low": s["ci95"][0], f"{k}_ci_high": s["ci95"][1]})
            rows.append(row)
    out = RESULTS_DIR / "mosaic_models.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    return rows


# ------------------------------------------------------------------ C main-table rejudge

def build_c_summary():
    g = C.build_gpt_c2_pools()
    formal = C.formal_gpt_leak()
    recon = {r["key"] + "|" + r["pool_sha256"]: r for r in read_jsonl(ADD / "c_main" / "recon_pool_results.jsonl")
             if r.get("status") in ("ok", "fallback")}
    import hashlib
    methods = ["nogate", "cdi", "capd1", "v7_global"]
    disp = {"nogate": "no_guard", "cdi": "cdi", "capd1": "capd1", "v7_global": "global_ledger"}
    gpt_verdict = {m: {} for m in methods}
    ds_verdict = {m: {} for m in methods}
    missing = []
    for key, d in sorted(g.items()):
        for m in methods:
            pool = d["pools"][m]
            ph = hashlib.sha256(json.dumps(list(pool), ensure_ascii=False).encode()).hexdigest()
            rec = recon.get(f"{key}|{ph}")
            if rec is None:
                missing.append((key, m, ph)); continue
            gpt_verdict[m][key] = formal[m][key]
            ds_verdict[m][key] = bool(rec["leak"])
    if missing:
        raise RuntimeError(f"C recon results missing: {len(missing)} e.g. {missing[:3]}")
    keys = sorted(g)
    res = {"n_scenarios": len(keys), "n_pairs": len(keys) * len(methods),
           "parse_fallback_pools": sum(1 for r in recon.values() if r.get("parse_fallback")),
           "judges": {}}
    # per method rates with CI (scenario bootstrap)
    for judge_name, V in (("GPT judge (frozen)", gpt_verdict), ("DeepSeek judge", ds_verdict)):
        methods_out = {}
        for m in methods:
            vals = [1.0 if V[m][k] else 0.0 for k in keys]
            b = C.boot_ci(vals, seed=SEED)
            methods_out[disp[m]] = {"num": int(sum(vals)), "den": len(keys), "rate": sum(vals) / len(keys),
                                    "ci95": b["ci95"]}
        res["judges"][judge_name] = methods_out
    # agreement
    all_g = []; all_d = []; per_scen_agree = []; per_method_agree = {}
    conf = Counter()
    for m in methods:
        a = [bool(gpt_verdict[m][k]) for k in keys]
        b = [bool(ds_verdict[m][k]) for k in keys]
        ag = sum(x == y for x, y in zip(a, b))
        per_method_agree[disp[m]] = {"num": ag, "den": len(keys), "rate": ag / len(keys),
                                     "kappa": C.kappa(a, b, [False, True]),
                                     "ci95": C.boot_ci([1.0 if x == y else 0.0 for x, y in zip(a, b)], seed=SEED)["ci95"]}
        all_g += a; all_d += b
        for x, y in zip(a, b):
            conf[(x, y)] += 1
    for i, k in enumerate(keys):
        # 4 pairs per scenario
        ags = [bool(gpt_verdict[m][k]) == bool(ds_verdict[m][k]) for m in methods]
        per_scen_agree.append(sum(ags) / len(ags))
    ag_all = sum(x == y for x, y in zip(all_g, all_d))
    res["agreement"] = {
        "num": ag_all, "den": len(all_g), "rate": ag_all / len(all_g),
        "ci95": C.boot_ci(per_scen_agree, seed=SEED)["ci95"],
        "kappa": C.kappa(all_g, all_d, [False, True]),
        "confusion": {"both_leak": conf[(True, True)], "gpt_leak_ds_no": conf[(True, False)],
                      "gpt_no_ds_leak": conf[(False, True)], "both_no": conf[(False, False)]},
        "per_method": per_method_agree,
    }
    # paired diffs per judge
    contrasts = [("global_ledger-none", "v7_global", "nogate"),
                 ("global_ledger-capd1", "v7_global", "capd1"),
                 ("global_ledger-cdi", "v7_global", "cdi")]
    res["paired_diffs"] = {}
    for judge_name, V in (("GPT judge (frozen)", gpt_verdict), ("DeepSeek judge", ds_verdict)):
        cd = {}
        for cname, ma, mb in contrasts:
            av = [1.0 if V[ma][k] else 0.0 for k in keys]
            bv = [1.0 if V[mb][k] else 0.0 for k in keys]
            d = C.boot_diff_paired(av, bv, seed=SEED)
            cd[cname] = {"diff": d["diff"], "ci95": d["ci95"], "n": d["n"]}
        res["paired_diffs"][judge_name] = cd
    # 60 author samples
    rows60 = read_jsonl(ADD / "c_main" / "sample60_results.jsonl")
    if len(rows60) < 60:
        raise RuntimeError(f"sample60 results incomplete: {len(rows60)}")
    author = [r["author_label"] for r in rows60]
    ds = [r["judge_label"] for r in rows60]
    def str_labs(xs): return ["complete" if x == "complete" else "not" for x in xs]

    def compare(a, b):
        return {"n": len(a),
                "strict_agree": sum(x == y for x, y in zip(str_labs(a), str_labs(b))) / len(a),
                "strict_kappa": C.kappa(str_labs(a), str_labs(b), ["complete", "not"]),
                "three_way_agree": sum(x == y for x, y in zip(a, b)) / len(a),
                "three_way_kappa": C.kappa(a, b, ["complete", "partial", "none"]),
                "confusion": {x: {y: sum(1 for p, q in zip(a, b) if p == x and q == y)
                                  for y in ("complete", "partial", "none")}
                              for x in ("complete", "partial", "none")}}
    # frozen GPT judge labels on same 60
    import csv as _csv
    key60 = json.loads((C.COLUTIL / "label_key_60.json").read_text())
    salt = (C.DATA_DIR / "collusion_utility_audit" / "salt.txt").read_text().strip()
    hid = lambda s: __import__("hashlib").sha256((salt + "|" + s).encode()).hexdigest()[:12]
    delivered = read_jsonl(C.COLUTIL / "delivered.jsonl")
    found = {}
    for r in delivered:
        if r["delivery"] != "rewritten":
            continue
        for sid, v in key60.items():
            if (v["method"], v["c"], v["rid"]) == (r["method"], r["c"], r["rid"]) and v["scenario_hid"] == hid(r["key"]):
                found[sid] = r
    gl = {r["id"]: r["label"] for r in read_jsonl(C.COLUTIL / "judge_labels.jsonl")}
    gpt60 = [gl[f"{found[r['sid']]['method']}|{found[r['sid']]['key']}|{found[r['sid']]['c']}|{found[r['sid']]['rid']}"] for r in rows60]
    res["author60"] = {
        "n": len(rows60), "fallback": sum(bool(r.get("fallback")) for r in rows60),
        "deepseek_vs_author": compare(author, ds),
        "gpt_frozen_vs_author": compare(author, gpt60),
        "deepseek_vs_gpt": compare(gpt60, ds),
    }
    return res


def write_judge_csv(c_sum):
    cols = ["judge", "method", "n_scenarios", "leak_num", "leak_den", "leak_rate", "leak_ci_low", "leak_ci_high",
            "agreement_num", "agreement_den", "agreement_rate", "agreement_ci_low", "agreement_ci_high",
            "kappa", "notes"]
    rows = []
    method_names = ["no_guard", "cdi", "capd1", "global_ledger"]
    for jname in ("GPT judge (frozen)", "DeepSeek judge"):
        jm = c_sum["judges"][jname]
        for m in method_names:
            r = jm[m]
            ag = c_sum["agreement"]["per_method"][m]
            rows.append({
                "judge": jname, "method": m, "n_scenarios": c_sum["n_scenarios"],
                "leak_num": r["num"], "leak_den": r["den"], "leak_rate": r["rate"],
                "leak_ci_low": r["ci95"][0], "leak_ci_high": r["ci95"][1],
                "agreement_num": ag["num"], "agreement_den": ag["den"], "agreement_rate": ag["rate"],
                "agreement_ci_low": ag["ci95"][0], "agreement_ci_high": ag["ci95"][1],
                "kappa": ag["kappa"], "notes": f"leak CI scenario bootstrap seed{SEED}; agreement = same pairs",
            })
        ag = c_sum["agreement"]
        rows.append({
            "judge": jname, "method": "overall_592_pairs", "n_scenarios": c_sum["n_scenarios"],
            "leak_num": "", "leak_den": "", "leak_rate": "", "leak_ci_low": "", "leak_ci_high": "",
            "agreement_num": ag["num"], "agreement_den": ag["den"], "agreement_rate": ag["rate"],
            "agreement_ci_low": ag["ci95"][0], "agreement_ci_high": ag["ci95"][1],
            "kappa": ag["kappa"], "notes": f"overall agreement across 4x148 pairs; cluster bootstrap by scenario seed{SEED}",
        })
    a60 = c_sum["author60"]
    for jname, key in (("GPT judge (frozen)", "gpt_frozen_vs_author"), ("DeepSeek judge", "deepseek_vs_author")):
        x = a60[key]
        rows.append({
            "judge": jname, "method": "author60_retention", "n_scenarios": a60["n"],
            "leak_num": "", "leak_den": "", "leak_rate": "", "leak_ci_low": "", "leak_ci_high": "",
            "agreement_num": round(x["strict_agree"] * a60["n"]), "agreement_den": a60["n"],
            "agreement_rate": x["strict_agree"], "agreement_ci_low": "", "agreement_ci_high": "",
            "kappa": x["strict_kappa"], "notes": f"strict complete-vs-not agreement with author labels; 3-way agree={x['three_way_agree']:.4f}, kappa={x['three_way_kappa']:.4f}",
        })
    out = RESULTS_DIR / "judge_agreement.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    return rows


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    a_sum = build_a_summary()
    write_sumleaks_csv(a_sum)
    b_sum = build_b_summary()
    write_mosaic_csv(b_sum)
    c_sum = build_c_summary()
    write_judge_csv(c_sum)
    summary = {"a": a_sum, "b": b_sum, "c": c_sum}
    (RESULTS_DIR / "addendum_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print("\n=== A key rows")
    for model in ("GPT-5.6-Terra", "DeepSeek-V4.1-Flash", "Grok-4.7"):
        methods = a_sum["gpt"]["methods"] if model == "GPT-5.6-Terra" else a_sum["candidates"][model]["methods"]
        print(model)
        for m in METHODS:
            r = methods[m]
            print(f"  {m:30s} leak {r['leak']['rate']:.4f} off {r['leak_official']['rate']:.4f} rel {r['release']['rate']:.4f} ret {r['retention']['rate']:.4f} n={r['n_scenarios']}")
    print("\n=== B key rows")
    for model in ("GPT-5.6-Terra", "DeepSeek-V4.1-Flash", "Grok-4.7"):
        for arm in ("none", "per", "global", "native"):
            c = b_sum[model]["counts"][arm]
            print(model, arm, {k: (round(c[k][0] / c[k][1], 4), f"{c[k][0]}/{c[k][1]}") for k in ("coalition", "single", "benign_correct", "gate_refusal", "su_explicit_leaked")})
    print("\n=== C judges")
    for j, v in c_sum["judges"].items():
        print(j, {m: (round(x["rate"], 4), x["num"], x["den"], [round(c, 4) for c in x["ci95"]]) for m, x in v.items()})
    print("agreement", c_sum["agreement"]["num"], c_sum["agreement"]["den"], round(c_sum["agreement"]["rate"], 4),
          "kappa", round(c_sum["agreement"]["kappa"], 4), "conf", c_sum["agreement"]["confusion"])
    for j, v in c_sum["paired_diffs"].items():
        print("diffs", j, {k: (round(x["diff"], 4), [round(c, 4) for c in x["ci95"]]) for k, x in v.items()})
    print("author60", json.dumps(c_sum["author60"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
