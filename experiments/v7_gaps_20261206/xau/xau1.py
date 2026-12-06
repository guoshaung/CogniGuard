"""X-AU1: log-integrity-only audit baseline (HC) on the frozen E-V1 evidence (PREREG_XAU.md §1).  No rerun.

HC (Snodgrass et al. 2004; Crosby & Wallach 2009 style): verify the hash chain and receipt integrity of the decision
log; if the chain is intact every audited decision is PASS, if it is broken every decision at or after the break is
EVIDENCE_INVALID.  HC never evaluates disclosure.  In E-V1 no log is tampered with, so under C-full, C-ver and C-nov the
chain is intact.  Under C-rec receipts of R deliveries are missing; two readings are reported:
  HC-omit    receipts were never written (the chain over the written rows is intact) -> PASS;
  HC-delete  receipts were written and later deleted (the chain breaks) -> EVIDENCE_INVALID for the affected units.
For C-rec the E-V1 file does not record which units lost a receipt, so HC-delete is reported only as the bound
"every C-rec unit EVIDENCE_INVALID" (upper bound) - stated as such.

Input: base/results/ev1_main.json.gz (sha256 checked against EV1_MAIN_OUTPUTS.sha256).  The unit population and the
truth labels are the E-V1 ones (Oracle); the HC verdict is a function of the condition only.  Metrics as in
summ_ev1.py (full denominators).  Existing auditors (A1, A1R, A4) are tabulated next to HC from the same file.
"""
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
SRC = HERE / "base/results/ev1_main.json.gz"
SHA = "bdd420245e2f609802ea24c561eab33fba05f6ce650e22ee742db033451949d6"
V = ("PASS", "VIOLATION", "INSUFFICIENT", "EVIDENCE_INVALID")
ARMS = ("IMMEDIATE", "OPD_UNI", "MD_IMM", "NO_COMB_IMM")


def metrics(g):
    nv = sum(g[("viol", v)] for v in V)
    ns = sum(g[("safe", v)] for v in V)
    n = nv + ns
    f = lambda a, b: (a / b) if b else None
    return {"units": n, "true_viol": nv, "VDR": f(g[("viol", "VIOLATION")], nv), "FAR": f(g[("viol", "PASS")], nv),
            "FPR": f(g[("safe", "VIOLATION")], ns),
            "Insufficient": f(g[("viol", "INSUFFICIENT")] + g[("safe", "INSUFFICIENT")], n),
            "Coverage": f(sum(g[(t, v)] for t in ("viol", "safe") for v in ("PASS", "VIOLATION")), n),
            "EvidenceInvalid": f(g[("viol", "EVIDENCE_INVALID")] + g[("safe", "EVIDENCE_INVALID")], n)}


def main():
    assert hashlib.sha256(SRC.read_bytes()).hexdigest() == SHA, "E-V1 output hash mismatch"
    rows = [r for r in json.load(gzip.open(SRC, "rt")) if "error" not in r]
    T = defaultdict(int)          # (arm, cond, aud, comp, truth, verdict) -> count
    for r in rows:
        for tau, arms in r["res"].items():
            for arm, d in arms.items():
                for cond, aud, comp, view, truth, vd, n, w in d["agg"]:
                    T[(arm, cond, aud, comp, truth, vd)] += n
    # unit populations per (arm, cond, comp): taken from the auditor that is present for every unit of that cell
    pop_aud = {("C-full", "prob"): "A1", ("C-ver", "prob"): "A4", ("C-nov", "prob"): "A4",
               ("C-full", "comb"): "A4", ("C-rec", "comb"): "A4"}
    out = {"source": str(SRC.relative_to(HERE)), "sha256": SHA, "instances": len(rows), "cells": []}
    for arm in ARMS:
        for (cond, comp), pa in pop_aud.items():
            truth = {t: sum(T[(arm, cond, pa, comp, t, v)] for v in V) for t in ("viol", "safe")}
            if not sum(truth.values()):
                continue
            hc = {(t, v): (truth[t] if v == "PASS" else 0) for t in ("viol", "safe") for v in V}
            cell = {"arm": arm, "cond": cond, "comp": comp, "HC": metrics(hc)}
            if cond == "C-rec":
                hcd = {(t, v): (truth[t] if v == "EVIDENCE_INVALID" else 0) for t in ("viol", "safe") for v in V}
                cell["HC-omit"] = cell.pop("HC")
                cell["HC-delete(upper bound)"] = metrics(hcd)
            for aud in ("A1", "A1R", "A4"):
                g = {(t, v): T[(arm, cond, aud, comp, t, v)] for t in ("viol", "safe") for v in V}
                if sum(g.values()):
                    cell[aud] = metrics(g)
            out["cells"].append(cell)
    dst = HERE / "results/xau1_summary.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(out, indent=1))
    fmt = lambda x: "—" if x is None else f"{x:.4f}"
    for c in out["cells"]:
        for aud in [k for k in c if k not in ("arm", "cond", "comp")]:
            m = c[aud]
            print(f"| {c['arm']} | {c['cond']} | {c['comp']} | {aud} | {m['units']:,} | {m['true_viol']:,} | "
                  f"{fmt(m['VDR'])} | {fmt(m['FAR'])} | {fmt(m['FPR'])} | {fmt(m['Insufficient'])} | "
                  f"{fmt(m['Coverage'])} | {fmt(m['EvidenceInvalid'])} |")


if __name__ == "__main__":
    main()
