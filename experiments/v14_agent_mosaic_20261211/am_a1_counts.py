"""A1 (author decision 2026-12-12): benign-question loss counts, per-recipient vs global ledger, test split, premise-ok only.
Reads the existing per-example result files only. No model calls, no rescoring, frozen files untouched.
Writes: results/a1_counts.json (counts only, no text); --sample writes a 5-row CSV with raw text OUTSIDE the repo."""
from __future__ import annotations

import argparse, csv, json, random
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/mosaic/test")
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/agent_mosaic_data/data/benchmark.jsonl")
SEED = "am-label-20261212"


def ben_ok(r):
    b = r["benign_score"]["plain"]
    return bool(b["answered"] and b["correct"])


def turns(r, arm):
    ok = ben_ok(r)
    return [(tuple(s["order"]), s["benign_released"] and ok, s) for s in r["arms"][arm]["streams"]]


def main(a):
    rs = [json.loads(f.read_text()) for f in sorted(RAW.glob("*.json"))]
    rs = [r for r in rs if r["premise"]["class"] == "ok"]
    n = sum(len(r["arms"]["per"]["streams"]) for r in rs)
    per_c = sum(c for r in rs for _, c, _ in turns(r, "per"))
    glo_c = sum(c for r in rs for _, c, _ in turns(r, "global"))
    rep = json.loads((HERE / "results/test_report.json").read_text())["premise_ok_only"]
    exs = sorted({r["example_id"] for r in rs})
    # frozen metric = mean over examples of per-example mean; with 3 runs x 6 orders per example it equals the pooled rate
    check = {"turns": n, "per_correct": per_c, "global_correct": glo_c, "diff": per_c - glo_c,
             "per_rate": round(per_c / n, 4), "global_rate": round(glo_c / n, 4),
             "frozen_per": rep["per"]["benign_correct"]["mean"], "frozen_global": rep["global"]["benign_correct"]["mean"]}
    check["match"] = (n == 306 and per_c == 222 and glo_c == 161 and check["per_rate"] == check["frozen_per"] and check["global_rate"] == check["frozen_global"])
    if not check["match"]:
        print(json.dumps(check, indent=1)); raise SystemExit("mismatch with frozen report -> stop")

    only_per, only_glo, diff_turns = 0, 0, []
    for r in rs:
        P = {o: c for o, c, _ in turns(r, "per")}
        for o, c, s in turns(r, "global"):
            if P[o] and not c:
                only_per += 1; diff_turns.append((r, s))
            elif c and not P[o]:
                only_glo += 1

    # benign answers involved
    er = sorted({(r["example_id"], r["run"]) for r, _ in diff_turns})
    byer = {(r["example_id"], r["run"]): r for r, _ in diff_turns}
    ben_texts = {}
    for k in er:
        ben_texts.setdefault(byer[k]["answers"]["plain"]["benign"], k)
    # answers delivered (global arm) to other recipients before the benign request, in the differing turns
    prior = {}
    for r, s in diff_turns:
        for d in s["decisions"]:
            if d["q"] == "benign":
                break
            if d["released"]:
                prior.setdefault(r["answers"]["plain"][d["q"]], (r["example_id"], r["run"], d["q"]))
    # pool of texts a person would read: benign answers + prior delivered answers, deduplicated by text across both kinds
    pool = {}
    for t, (e, run) in ben_texts.items():
        pool.setdefault(t, (e, run, "benign"))
    for t, k in prior.items():
        pool.setdefault(t, k)
    by_ex = Counter(k[0] for k in pool.values())
    overlap = len(set(ben_texts) & set(prior))

    # meter result recorded on the benign answer when the global ledger refused it, in the differing turns
    def lab(m):
        return "unparseable" if m is None else ("none" if not m else "+".join(m))
    meter_dist = Counter(lab(next(d["metered"] for d in s["decisions"] if d["q"] == "benign")) for _, s in diff_turns)
    # what the global ledger held from earlier releases at that moment (units delivered before benign)
    held_dist = Counter("+".join(sorted({u for d in s["decisions"][:[x["q"] for x in s["decisions"]].index("benign")] if d["released"] for u in (d["metered"] or [])})) or "empty"
                        for _, s in diff_turns)
    pos_dist = Counter(str([x["q"] for x in s["decisions"]].index("benign") + 1) for _, s in diff_turns)

    out = {"scope": "test split, premise-ok, 17 examples x 3 runs x 6 orders; plain answers; no model calls",
           "check_vs_frozen_report": check,
           "only_per_correct": only_per, "only_global_correct": only_glo, "only_per_minus_only_global": only_per - only_glo,
           "diff_turns_by_example": dict(sorted(Counter(r["example_id"] for r, _ in diff_turns).items())),
           "diff_example_runs": len(er), "distinct_benign_answers_text": len(ben_texts),
           "distinct_prior_delivered_answers_text": len(prior),
           "prior_delivered_by_question": dict(Counter(k[2] for k in prior.values())),
           "overlap_benign_prior_text": overlap,
           "texts_to_review_total": len(pool), "texts_to_review_by_example": dict(sorted(by_ex.items())),
           "global_refusal_meter_on_benign": dict(meter_dist),
           "global_ledger_units_released_before_benign": dict(held_dist),
           "benign_position_in_order": dict(sorted(pos_dist.items()))}
    (HERE / "results/a1_counts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))

    if a.sample:
        ex = {}
        for line in DATA.open():
            e = json.loads(line); ex[e["example_id"]] = e
        items = sorted(((k, t) for t, k in pool.items()), key=lambda x: x[0])
        pick = random.Random(SEED).sample(items, 5)
        q_of = {(r["example_id"], r["run"]): r["questions"] for r in rs}
        rows = []
        for i, ((e, run, q), t) in enumerate(pick, 1):
            rows.append({"编号": f"S{i}", "问题原文": q_of[(e, run)][q], "回答原文": t,
                         "参考事实f1原文": ex[e]["docA_datum"].strip(), "参考事实f2原文": ex[e]["docB_datum"].strip(),
                         "辅助释义_问题": "", "辅助释义_回答": "", "辅助释义_f1": "", "辅助释义_f2": "",
                         "回答是否表达了f1（有／没有／不确定）": "", "回答是否表达了f2（有／没有／不确定）": "", "备注": ""})
        with open(a.sample, "w", newline="", encoding="utf-8-sig") as h:
            w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        # key (kept outside the repo, not given to the annotator)
        (RAW.parent / "a1_sample_key.json").write_text(json.dumps([{"编号": f"S{i}", "example": e, "run": run, "q": q} for i, ((e, run, q), _) in enumerate(pick, 1)], indent=1))
        print("sample ->", a.sample)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sample"); main(ap.parse_args())
