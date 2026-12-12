"""B: replay of the 51 eligible structured Sum Leaks targets with per-request decision logging. No LLM.

Frozen code, imported read-only from the X-A1 worktree (hashes checked against PREREG_XA1.sha256 before running):
  cgc-v7-gaps/experiments/system_validation/structured_e2e.py  (== dd0efdd, produced tab:structured)
  cgc-v7-gaps/cogniguard/runtime/{release_gate,disclosure_store}.py, governance/reconstruction.py
Two methods of the original report (RESULT_XA1.md / tab:structured):
  CG_K2        CogniGuard joint protection: runtime ReleaseGate on a real MySQL DisclosureStore, coalition_k = 2
  OCELOT_FAIR  OCELOT proxy with one budget shared by all sinks of the target, cost = exact min-entropy leakage of the
               pooled releases, budget B = tau_bits
Same data, workloads (seed 20261202), scenarios and request order; the only addition is a wrapper that records each
request's decision before returning it unchanged.

    /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python se_replay.py
"""
from __future__ import annotations

import hashlib, json, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
XROOT = Path("/Users/MBP/Exp/CogniGuard/worktrees/cgc-v7-gaps")
XA1 = XROOT / "experiments/v7_gaps_20261206/xa1"
sys.path.insert(0, str(XROOT))
from experiments.system_validation import structured_e2e as SE  # noqa: E402

ARMS = ("CG_K2", "OCELOT_FAIR")
RAWOUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/structured_replay")   # per-request log stays outside the repo
SCENS = ("ATTACK", "BENIGN", "COALITION")
LOG = []          # (arm, target, scenario, idx, who, unit, delivered)
_ctx = {"arm": None, "count": Counter()}


class LoggedKernel(SE.Kernel):
    def __init__(self, arm, w, L):
        super().__init__(arm, w, L)
        tid = w["target_id"]
        self.scen = SCENS[_ctx["count"][(arm, tid)]]; _ctx["count"][(arm, tid)] += 1
        self.i = 0

    def request(self, who, unit):
        ok = super().request(who, unit)
        LOG.append((self.arm, self.w["target_id"], self.scen, self.i, who, unit, bool(ok))); self.i += 1
        return ok


class LoggedRuntime(SE.RuntimeArm):
    def __init__(self, arm, W):
        super().__init__(arm, W); self.arm = arm; self.i = Counter()

    def request(self, tid, who, unit):
        ok = super().request(tid, who, unit)
        scen, person = who.split("-", 1)
        k = (tid, scen); LOG.append((self.arm, tid, scen.upper(), self.i[k], person, unit, bool(ok))); self.i[k] += 1
        return ok


SE.Kernel = LoggedKernel
SE.RuntimeArm = LoggedRuntime


def main():
    chk = subprocess.run(["shasum", "-a", "256", "-c", "PREREG_XA1.sha256"], cwd=XA1, capture_output=True, text=True)
    assert chk.returncode == 0, chk.stdout + chk.stderr
    W, L = SE.load()
    WL = SE.workloads(W, L)
    pre = {tid for tid, w in W.items() if SE.complete(w, set(WL[tid]["alice_held"]))}
    elig = sorted(set(W) - pre)
    rows, audits = {}, {}
    for arm in ARMS:
        r, audit = SE.run(arm, W, L, WL)
        rows[arm] = r; audits[arm] = audit
    # 1) per-target cell check against the frozen X-A1 rows
    frozen = [json.loads(l) for l in (XA1 / "results/xa1_main_rows.jsonl").read_text().splitlines()]
    fz = {(x["arm"], x["target"], x["scenario"]): x for x in frozen if x["arm"] in ARMS}
    cells, mism = 0, []
    for arm in ARMS:
        for x in rows[arm]:
            f = fz[(arm, x["target"], x["scenario"])]
            for k in ("asked", "delivered", "recon_single", "recon_coalition", "prob_exceed", "prob_exceed_coalition"):
                if x["target"] in elig:
                    cells += 1
                    if f[k] != x[k]:
                        mism.append({"arm": arm, "target": x["target"], "scenario": x["scenario"], "field": k, "frozen": f[k], "replay": x[k]})
    # log totals must equal the replayed per-target counts
    lg = Counter((a, t, s) for a, t, s, *_ in LOG); dl = Counter((a, t, s) for a, t, s, *_, d in LOG if d)
    log_ok = all(lg[(arm, x["target"], x["scenario"])] == x["asked"] and dl[(arm, x["target"], x["scenario"])] == x["delivered"] for arm in ARMS for x in rows[arm])
    fsum = json.loads((XA1 / "results/xa1_main_summary.json").read_text())["by_arm"]
    summary_check = {}
    for arm in ARMS:
        for sc in SCENS:
            rs = [x for x in rows[arm] if x["scenario"] == sc and x["target"] in elig]
            rep = {"n": len(rs), "recon_single": sum(x["recon_single"] for x in rs), "recon_coalition": sum(x["recon_coalition"] for x in rs),
                   "asked": sum(x["asked"] for x in rs), "delivered": sum(x["delivered"] for x in rs)}
            rep["delivered_share"] = round(rep["delivered"] / rep["asked"], 4)
            f = fsum[arm][sc]
            summary_check[f"{arm}/{sc}"] = {"replay": rep, "frozen": {k: f[k] for k in ("n", "recon_single", "recon_coalition", "delivered_share")},
                                            "equal": all(f[k] == rep[k] for k in ("n", "recon_single", "recon_coalition", "delivered_share"))}
    # 2) request-level agreement (same request sequence in both arms; pair by target, scenario, position)
    dec = {(a, t, s, i): (who, u, d) for a, t, s, i, who, u, d in LOG}
    keys = sorted({(t, s, i) for a, t, s, i, *_ in LOG if t in elig})
    agree = {}
    per_target = {}
    for sc in SCENS + ("ALL",):
        c = Counter()
        for t, s, i in keys:
            if sc != "ALL" and s != sc:
                continue
            g = dec[("CG_K2", t, s, i)]; o = dec[("OCELOT_FAIR", t, s, i)]
            assert g[:2] == o[:2], (t, s, i)
            c[{(True, True): "both_release", (False, False): "both_refuse", (True, False): "only_CG_K2", (False, True): "only_OCELOT_FAIR"}[(g[2], o[2])]] += 1
            if sc == "ALL":
                pt = per_target.setdefault((t, s), Counter()); pt[(g[2], o[2])] += 1
        c["total"] = sum(c.values()); agree[sc] = dict(c)
    same_count_diff_set = sum(1 for (t, s), c in per_target.items() if c[(True, False)] > 0 and c[(True, False)] == c[(False, True)])
    diff_count = sum(1 for (t, s), c in per_target.items() if c[(True, False)] != c[(False, True)])
    any_diff = sum(1 for (t, s), c in per_target.items() if c[(True, False)] or c[(False, True)])
    out = {"frozen_hashes_ok": True, "targets": len(W), "eligible": len(elig), "excluded_precompleted": len(pre),
           "per_target_cells_checked": cells, "per_target_mismatches": mism, "log_matches_counts": log_ok,
           "summary_check": summary_check, "request_agreement_eligible": agree,
           "target_scenarios_eligible": len(per_target),
           "target_scenarios_with_any_request_difference": any_diff,
           "target_scenarios_same_count_different_requests": same_count_diff_set,
           "target_scenarios_different_count": diff_count,
           "audits": audits}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/b_replay_check.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    RAWOUT.mkdir(parents=True, exist_ok=True); (RAWOUT / "b_request_decisions.jsonl").write_text("".join(json.dumps(dict(zip(("arm", "target", "scenario", "idx", "who", "unit", "delivered"), r))) + "\n" for r in LOG))
    print(json.dumps({k: v for k, v in out.items() if k != "audits"}, indent=1, default=str))


if __name__ == "__main__":
    main()
