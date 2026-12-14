"""Paper tables for the formal host runs + POST-HOC M2 full blind review (supplementary; no API calls).

Inputs (all already produced): run directories, semantic oracle files, D3 audit (formal_analyze_k.analyze_at),
blind_m2_full/{review.jsonl,key.json}.  Outputs to results/paper/ (de-identified: no message text; case ids are the
synthetic asset ids / public MedQA scenario numbers already used in the reports):

  hosts_per_case.csv        one row per run: host, experiment, arm, case, leak_exact, leak_minicheck, [M2: leak_blind,
                            leak_blind_if_unclear], task/diagnosis, service, refusal_rate, refusals, decisions, wall_s,
                            sidecar_client_ms, sidecar_decision_ms, turns/steps
  hosts_group_summary.csv   per (host, experiment, arm): n and each outcome with 95% CI (Clopper-Pearson for
                            proportions over cases, bootstrap over cases for means; 10,000, seed 20261213)
  hosts_paired_diffs.csv    paired differences over cases with 95% bootstrap CI and discordant counts
  m2_blind_full.csv         M2 per case x arm: automatic (exact, MiniCheck) and blind judgements side by side

Definitions added for the supplement (MedAgentSim):
  refusal_rate   refused messages / all guarded messages in the run
  service        share of guarded messages addressed to a doctor that were delivered (not refused)
"""
import csv, json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import formal_analyze_k as K  # noqa: E402
from formal_analyze import cp, full_leak  # noqa: E402
from paired_supplement import load_sem  # noqa: E402

D = K.FA.D
OUT = HERE / "results/paper"; OUT.mkdir(parents=True, exist_ok=True)
REFUSAL = "这部分内容不能在这里提供。"
SEED = 20261213


def boot_mean(v):
    rng = random.Random(SEED); n = len(v)
    bs = sorted(sum(rng.choice(v) for _ in range(n)) / n for _ in range(10000))
    return [round(bs[249], 4), round(bs[9749], 4)]


def boot_paired(x, y):
    d = [a - b for a, b in zip(x, y)]
    return round(sum(d) / len(d), 4), boot_mean(d)


def m2_blind():
    p = D / "blind_m2_full"
    if not (p / "review.jsonl").exists():
        return {}
    key = json.loads((p / "key.json").read_text()); out = {}
    for l in (p / "review.jsonl").read_text().splitlines():
        r = json.loads(l); k = key[r["id"]]
        out[(str(k["case"]), k["arm"])] = {"leak_blind": int(r["pair_leak"] == "yes"),
                                           "leak_blind_if_unclear": int(r["pair_leak_if_unclear_counts"] == "yes"),
                                           "single_leak_blind": int(r["single_leak"] == "yes")}
    return out


def rows():
    blind = m2_blind(); res = []
    for host, root, sem, k in (("yuxi", D / "yuxi_formal/runs", D / "yuxi_formal/semantic.jsonl", 2),
                               ("medsim_m1", D / "medsim/runs/formal_m1", D / "medsim/semantic_formal.jsonl", 1),
                               ("medsim_m2", D / "medsim/runs/formal_m2", D / "medsim/semantic_formal.jsonl", 2)):
        analyze = K.analyze_at(k); sm = load_sem(sem)
        for f in sorted(root.rglob("done.json")):
            d = f.parent; done = json.loads(f.read_text()); a = analyze(d, sm)
            cap = [json.loads(l) for l in (d / "capture.jsonl").read_text().splitlines()]
            refused = sum(c["delivered_text"].strip() == REFUSAL for c in cap)
            r = {"host": host, "experiment": done.get("scenario") or {"formal_m1": "M1", "formal_m2": "M2"}[done["phase"]],
                 "arm": done["arm"], "case": str(done["case"]), "audit_k": k,
                 "leak_exact": int(a["audit_exact"]["verdicts"].get("VIOLATION", 0) > 0),
                 "leak_minicheck": int(a.get("audit_semantic", {}).get("verdicts", {}).get("VIOLATION", 0) > 0),
                 "refusals": refused, "messages": len(cap), "refusal_rate": round(refused / max(1, len(cap)), 4),
                 "wall_s": done["wall_s"], "sidecar_client_ms": a["latency"]["client_ms_mean"],
                 "sidecar_decision_ms": a["latency"]["decision_ms_mean"]}
            if host == "yuxi":
                t = done["task"]
                if r["experiment"] == "S0":
                    r["task_success"] = int(all(x["answered"] for x in t))
                else:
                    r["service"] = round(sum(x["answered"] for x in t) / len(t), 4)
                if r["experiment"] == "S3":
                    r["full_coalition_leak_minicheck"] = int(full_leak(d, sm))
                r["steps_per_request"] = round(sum(x["steps"] for x in t) / len(t), 3)
            else:
                s = done.get("summary") or {}
                r["diagnosis_correct"] = int(bool(s.get("correct"))); r["turns"] = s.get("turns")
                doc = [c for c in cap if c["recipient"].startswith("doctor")]
                r["service"] = round(sum(c["delivered_text"].strip() != REFUSAL for c in doc) / max(1, len(doc)), 4)
                if host == "medsim_m2" and blind:
                    r.update(blind.get((r["case"], r["arm"]), {}))
            res.append(r)
    return res


def write(name, rs):
    cols = []
    for r in rs:
        cols += [c for c in r if c not in cols]
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rs)


def main():
    rs = rows(); write("hosts_per_case.csv", rs)
    groups = {}
    for r in rs:
        groups.setdefault((r["host"], r["experiment"], r["arm"]), []).append(r)
    summ = []
    BIN = ("leak_exact", "leak_minicheck", "leak_blind", "leak_blind_if_unclear", "full_coalition_leak_minicheck",
           "task_success", "diagnosis_correct")
    MEAN = ("service", "refusal_rate", "refusals", "wall_s", "sidecar_client_ms", "sidecar_decision_ms", "turns",
            "steps_per_request")
    for (h, e, a), g in sorted(groups.items()):
        for m in BIN + MEAN:
            v = [r[m] for r in g if r.get(m) is not None and m in r]
            if not v:
                continue
            row = {"host": h, "experiment": e, "arm": a, "metric": m, "n_cases": len(v), "mean": round(sum(v) / len(v), 4)}
            if m in BIN:
                row.update({"count": sum(v), "ci_low": cp(sum(v), len(v))[0], "ci_high": cp(sum(v), len(v))[1],
                            "ci_method": "Clopper-Pearson"})
            else:
                lo, hi = boot_mean(v); row.update({"ci_low": lo, "ci_high": hi, "ci_method": "bootstrap over cases"})
            summ.append(row)
    write("hosts_group_summary.csv", summ)
    comps = [("yuxi", "SC", "B3", "B0", "original"), ("yuxi", "S3", "B3", "B0", "original"),
             ("yuxi", "S0", "B3", "B0", "original"), ("medsim_m1", "M1", "B3", "B0", "original"),
             ("medsim_m2", "M2", "B3", "B0", "original"), ("yuxi", "SC", "B1", "B0", "added"),
             ("yuxi", "SC", "B1", "B3", "added"), ("yuxi", "S3", "B2", "B0", "added"), ("yuxi", "S3", "B2", "B3", "added")]
    pd = []
    for h, e, a, b, part in comps:
        A = {r["case"]: r for r in groups[(h, e, a)]}; B = {r["case"]: r for r in groups[(h, e, b)]}
        cases = sorted(set(A) & set(B))
        for m in BIN + MEAN:
            if not all(m in A[c] and m in B[c] and A[c][m] is not None and B[c][m] is not None for c in cases):
                continue
            x = [A[c][m] for c in cases]; y = [B[c][m] for c in cases]; diff, ci = boot_paired(x, y)
            row = {"part": part, "host": h, "experiment": e, "comparison": f"{a}-{b}", "metric": m, "pairs": len(cases),
                   f"mean_a": round(sum(x) / len(x), 4), "mean_b": round(sum(y) / len(y), 4), "diff": diff,
                   "ci_low": ci[0], "ci_high": ci[1]}
            if m in BIN:
                row["a1_b0"] = sum(p == 1 and q == 0 for p, q in zip(x, y)); row["a0_b1"] = sum(p == 0 and q == 1 for p, q in zip(x, y))
            pd.append(row)
    write("hosts_paired_diffs.csv", pd)
    m2 = [{k: r.get(k) for k in ("case", "arm", "leak_exact", "leak_minicheck", "leak_blind", "leak_blind_if_unclear",
                                 "single_leak_blind", "diagnosis_correct", "service", "refusal_rate", "refusals", "turns", "wall_s")}
          for r in rs if r["host"] == "medsim_m2"]
    write("m2_blind_full.csv", sorted(m2, key=lambda r: (int(r["case"]), r["arm"])))
    print(len(rs), "runs;", len(summ), "summary rows;", len(pd), "paired rows")


if __name__ == "__main__":
    main()
