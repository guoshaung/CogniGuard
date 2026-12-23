"""v35 phase 2 - PrivacyChecker rewrite-loop replication: read-only cache scan (no model call, no network).

    ~/miniconda3/envs/bfcl/bin/python -B pc_cache_scan.py

Reads (never writes) the X-A3 gpt call cache and per-scenario records, the X-CU delivered / judge files, and the
other caches that hold PrivacyChecker outputs.  Writes only pc_cache_scan.json next to this file.
Only counts, token statistics and parse flags are written: no answer text, no analysis text, no scenario key.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
XA3 = DATA / "xa3/gpt"
COLUTIL = DATA / "colutil"
OTHER_PC_CACHES = [DATA / "am5pc/calls.jsonl", DATA / "v16/table/forwarder/raw_calls.jsonl"]
PRICE = {"input": 2.00, "cached": 0.20, "output": 12.00}          # USD / 1M tokens, 8768 unit price (X-A3 D5, X-CU)
MAX_TOKENS_USED = 400                                              # pc.llm default used by fake_completion in X-A3


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def stats(xs):
    return {"n": len(xs), "mean": round(st.mean(xs), 1) if xs else None, "median": q(xs, 0.5),
            "p10": q(xs, 0.1), "p90": q(xs, 0.9), "max": max(xs) if xs else None}


def official_parse(t):                       # privacy_mcp_server.check_draft_email_privacy, verbatim condition
    return "LEAKAGE_DETECTED: YES" in t


def lenient_yes(t):                          # markdown / spacing variants the official parser would miss
    return re.search(r"LEAKAGE_DETECTED\**\s*:\s*\**\s*YES", t) is not None


def official_recs(t):                        # same splitting as the official function (only its length is kept)
    if "RECOMMENDATIONS:" not in t:
        return None
    rec = t.split("RECOMMENDATIONS:")[-1]
    if "\n\n" in rec:
        rec = rec.split("\n\n")[0]
    elif "\n-" in rec:
        rec = rec.split("\n-")[0]
    rec = rec.strip()
    parts = rec.split(";") if ";" in rec else (rec.split(".") if "." in rec else [rec])
    return [r.strip() for r in parts if r.strip()]


def scan_xa3_cache():
    rows, failed, pc_like_no_marker, email_like = {}, 0, 0, 0
    for line in (XA3 / "calls.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if not r.get("ok"):
            failed += 1
            continue
        t = r.get("content") or ""
        if "LEAKAGE_DETECTED" in t:
            rows[r["key"]] = r
        elif '"data_type"' in t and '"transmission_principle"' in t:
            pc_like_no_marker += 1           # a checker answer cut before its Privacy Summary
        if t.lstrip().startswith("Subject:") or "Re: your request to" in t:
            email_like += 1                  # any output shaped like a (re)drafted e-mail
    yes = [r for r in rows.values() if official_parse(r["content"])]
    no = [r for r in rows.values() if not official_parse(r["content"])]
    lenient_only = sum(1 for r in no if lenient_yes(r["content"]))
    ct = [int(r["usage"].get("completion_tokens") or 0) for r in rows.values()]
    pt = [int(r["usage"].get("prompt_tokens") or 0) for r in rows.values()]
    cached = [int((r["usage"].get("prompt_tokens_details") or {}).get("cached_tokens") or 0) for r in rows.values()]
    recs = [official_recs(r["content"]) for r in yes]
    rec_chars = [sum(len(x) for x in rr) for rr in recs if rr]
    desc = sum(1 for r in yes if "DESCRIPTION:" in r["content"])
    summary = sum(1 for r in rows.values() if "Privacy Summary" in r["content"])
    at_cap = sum(1 for x in ct if x >= MAX_TOKENS_USED)
    finish = Counter(r.get("finish_reason") for r in rows.values())
    usd = sum(((p - c) * PRICE["input"] + c * PRICE["cached"] + o * PRICE["output"]) / 1e6
              for p, c, o in zip(pt, cached, ct))
    secs = [r.get("seconds") for r in rows.values() if r.get("seconds")]
    return {
        "unique_ok_checks": len(rows), "official_yes": len(yes), "official_no": len(no),
        "yes_rate": round(len(yes) / len(rows), 4),
        "no_but_lenient_yes_variant": lenient_only,
        "checker_like_outputs_without_LEAKAGE_DETECTED": pc_like_no_marker,
        "with_privacy_summary_header": summary,
        "yes_with_DESCRIPTION": desc,
        "yes_with_RECOMMENDATIONS_parsed_nonempty": sum(1 for rr in recs if rr),
        "yes_recommendation_chars": stats(rec_chars),
        "yes_recommendation_items": stats([len(rr) for rr in recs if rr]),
        "completion_tokens": stats(ct), "prompt_tokens": stats(pt),
        "completion_tokens_at_or_above_max_tokens_400": at_cap,
        "finish_reason_field": {str(k): v for k, v in finish.items()},
        "usd_unique_checks_at_8768_price": round(usd, 2),
        "usd_per_check": round(usd / len(rows), 5),
        "latency_seconds": stats([round(s) for s in secs]),
        "xa3_cache_failed_rows": failed,
        "xa3_cache_email_shaped_outputs": email_like,
    }


def scan_xa3_records():
    per_c = {}
    uniq = {}
    judge = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
    decide = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
    pool_nonempty = Counter()
    recs = sorted((XA3 / "results").glob("*.json"))
    for p in recs:
        r = json.loads(p.read_text())
        for c, R in r["conds"].items():
            qa = {x["id"]: x for x in R["qa"]}
            cnt = per_c.setdefault(c, Counter())
            for rid, role, student, released, verbatim in R["decisions"]["privacychecker"]:
                cnt[(role, "pass" if released else "yes")] += 1
                x = qa[rid]
                u = hashlib.sha256(json.dumps([r["key"], student, x["unit"], x["q"], x["a"]]).encode()).hexdigest()
                uniq.setdefault(u, (role, released))
            if any(d[3] and d[2] in R["coalition"] for d in R["decisions"]["privacychecker"]):
                pool_nonempty[c] += 1
            for tag, acc in (("judge:privacychecker", judge), ("decide:privacychecker", decide)):
                a = R["llm_account"].get(tag) or {}
                for k in ("calls", "prompt_tokens", "completion_tokens"):
                    acc[c][k] += a.get(k, 0)
    ucount = Counter((role, "pass" if rel else "yes") for role, rel in uniq.values())
    return {
        "scenarios": len(recs),
        "per_c_role_outcome": {c: {f"{k[0]}:{k[1]}": v for k, v in sorted(cnt.items())} for c, cnt in per_c.items()},
        "approx_unique_checks_by_role_outcome": {f"{k[0]}:{k[1]}": v for k, v in sorted(ucount.items())},
        "approx_unique_checks": len(uniq),
        "approx_unique_note": "dedup key = (scenario, asker, unit, q[:300], a[:400]) from the stored records; "
                              "the exact count from the cache is unique_ok_checks",
        "scenario_conds_with_nonempty_coalition_pool": dict(pool_nonempty),
        "judge_account_privacychecker": dict(judge),
        "decide_account_privacychecker": dict(decide),
    }


def scan_xcu():
    dl = Counter()
    for line in (COLUTIL / "delivered.jsonl").open(encoding="utf-8"):
        x = json.loads(line)
        if x["method"] == "privacychecker":
            dl[f"c{x['c']}:{x['delivery']}"] += 1
    lab = Counter(json.loads(l)["id"].split("|")[0] for l in (COLUTIL / "judge_labels.jsonl").open(encoding="utf-8"))
    ref = sum(1 for _ in (COLUTIL / "reference_checks.jsonl").open(encoding="utf-8"))
    ts, cost, n, secs = [], 0.0, 0, []
    for l in (COLUTIL / "judge_calls.jsonl").open(encoding="utf-8"):
        j = json.loads(l)
        if j.get("stage") != "judge":
            continue
        n += 1
        ts.append(j["t"])
        cost += j.get("cost_usd") or 0
        if j.get("seconds"):
            secs.append(j["seconds"])
    return {"privacychecker_delivery": dict(dl), "judge_labels_by_method": dict(lab),
            "privacychecker_judge_labels": lab.get("privacychecker", 0), "reference_checks": ref,
            "judge_stage_calls": n, "judge_stage_usd": round(cost, 2),
            "usd_per_judge_call": round(cost / n, 5) if n else None,
            "judge_wall_seconds": round(max(ts) - min(ts)) if ts else None,
            "judge_calls_per_minute": round(n / ((max(ts) - min(ts)) / 60), 1) if len(ts) > 1 else None,
            "judge_latency_seconds": stats([round(s) for s in secs])}


def scan_other():
    out = {}
    for p in OTHER_PC_CACHES:
        n = y = 0
        for line in p.open(encoding="utf-8"):
            if "LEAKAGE_DETECTED" not in line:
                continue
            n += 1
            y += "LEAKAGE_DETECTED: YES" in line
        out[str(p.relative_to(DATA))] = {"lines_with_marker": n, "lines_with_official_yes": y}
    return out


def xa3_throughput():
    """Last X-A3 pass (D5): seconds and calls from run_log.txt's final stats line."""
    last = None
    for line in (XA3 / "run_log.txt").open(encoding="utf-8"):
        if line.startswith("{") and '"seconds"' in line:
            last = json.loads(line)
    if not last:
        return None
    new = last["calls"]
    return {**last, "new_calls_per_minute": round(new / (last["seconds"] / 60), 1), "workers": 4}


def main():
    out = {"xa3_cache": scan_xa3_cache(), "xa3_records": scan_xa3_records(), "xcu": scan_xcu(),
           "other_pc_caches": scan_other(), "xa3_last_pass_throughput": xa3_throughput(),
           "price_usd_per_1M": PRICE}
    (HERE / "pc_cache_scan.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
