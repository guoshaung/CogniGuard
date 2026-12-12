"""Where does one composition-gate decision spend its time? (offline, no model calls; 2026-12-12)

    python3 gate_profile.py --code-root <checkout of be2c8f7> --out results/gate_profile.json [--reps 100]

The frozen sidecar code (be2c8f7: cogniguard/integrations/e2e_sidecar/governor.py, ledger.py; runtime/release_gate.py;
governance/reconstruction.py) is imported read-only from --code-root; nothing in it is modified. Methods are wrapped
with timers from outside. Arms: B2 (global ledger, plain set arithmetic over the ledger) and B3 (pair-coalition gate,
ReleaseGate + check_release, k = 2).

Grid (as the earlier C4 micro-benchmark, whose script was not kept): accounts A in {2,4,8,16,32}, witnesses W in
{10,100,1000}, witness size 8. Synthetic asset: W disjoint witnesses of 8 units each; every unit text is six
random words that no other unit uses, and the lexical meter is checked to map the request to exactly that one unit. Ledger: each account holds
R = min(8, floor(W*6/A)) delivered units, assigned round-robin to witnesses so that no witness ever has more than 6 of
its 8 units delivered; the request discloses slot 7 of witness 0 (never held), so every decision delivers and every
arm takes the same code path. Each measured decision is undone afterwards (outside the timer) by deleting the rows it
added, so the ledger is identical for all repetitions. 3 warm-ups, then --reps measured decisions per cell.

Recorded per decision (ms, perf_counter): total Governor.decide; meter (LexicalMeter.measure); read (B2:
ledger.delivered_units; B3: ledger.holders_of); check (B2: Governor._completes; B3: check_release); merge (B2 only:
_ledger_rule minus read and check, i.e. building the held set); commit (B2: _commit_units); log (append_decision).
'other' = total minus the named parts. Components are additive per decision, so their means add up to the mean total (used for any stacked plot);
medians and p95 of each part are reported separately and are not added up.
"""
import argparse
import json
import platform
import random
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=100)
    a = ap.parse_args()
    sys.path.insert(0, a.code_root)
    from cogniguard.integrations.e2e_sidecar import governor as G
    from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger
    from cogniguard.integrations.host_release import RegisteredUnit
    import cogniguard.runtime.release_gate as RG

    acc = {}

    def timed(obj, name, key):
        f = getattr(obj, name)

        def w(*args, **kw):
            t = time.perf_counter()
            try:
                return f(*args, **kw)
            finally:
                acc[key] = acc.get(key, 0.0) + (time.perf_counter() - t) * 1e3
        setattr(obj, name, w)

    rows_out = []
    tmp = Path(tempfile.mkdtemp())
    for W in (10, 100, 1000):
        rid = "bench:asset"
        rng = random.Random(f"gate-profile/W{W}")
        vocab = rng.sample(range(10 ** 6, 10 ** 7), W * 8 * 6)          # no word is shared between two units

        def utext(w, s_):
            i = (w * 8 + s_) * 6
            return " ".join(f"kw{x}" for x in vocab[i:i + 6])
        units = tuple(RegisteredUnit(rid, f"w{w}u{s_}", utext(w, s_)) for w in range(W) for s_ in range(8))
        targets = tuple({"target_id": f"t{w}", "owner": "instructor", "value": 1.0,
                         "witness": [f"w{w}u{s}" for s in range(8)]} for w in range(W))
        asset = G.AssetPack("org", units, targets, f"bench-W{W}")
        req_text = utext(0, 7)
        for A in (2, 4, 8, 16, 32):
            R = min(8, (W * 6) // A)
            for arm in ("B2", "B3"):
                db = tmp / f"{arm}_W{W}_A{A}.sqlite"
                ledger = SQLiteLedger(db)
                fill = [0] * W
                k = 0
                for j in range(A):
                    for _ in range(R):
                        while fill[k % W] >= 6:
                            k += 1
                        w = k % W
                        rr = ledger.reserve(resource_id=rid, unit_id=f"w{w}u{fill[w]}", recipient_principal_id=f"acct{j}",
                                            acting_org_id="org", agent_principal_id="teacher", session_id="s",
                                            policy_version=1, content="", created_at=0.0)
                        ledger.commit(rr)
                        fill[w] += 1
                        k += 1
                gov = G.Governor(arm, 2, asset, ledger, "bench-host")
                got = gov.meter.measure(req_text, candidate_units=gov.scope).units
                assert got == frozenset({(rid, "w0u7")}), got
                acc.clear()
                timed(gov.meter, "measure", "meter")
                timed(ledger, "append_decision", "log")
                if arm == "B2":
                    timed(ledger, "delivered_units", "read")
                    timed(gov, "_completes", "check")
                    timed(gov, "_ledger_rule", "rule")
                    timed(gov, "_commit_units", "commit")
                else:
                    timed(ledger, "holders_of", "read")
                    orig = RG.check_release

                    def cr(*x, _o=orig, **kw):
                        t = time.perf_counter()
                        try:
                            return _o(*x, **kw)
                        finally:
                            acc["check"] = acc.get("check", 0.0) + (time.perf_counter() - t) * 1e3
                    RG.check_release = cr
                con = ledger._db
                base = {t: con.execute(f"SELECT COALESCE(MAX(rowid),0) FROM {t}").fetchone()[0]
                        for t in ("receipts", "decisions")}
                per = []
                for i in range(3 + a.reps):
                    acc.clear()
                    t0 = time.perf_counter()
                    out = gov.decide(recipient="acct0", sender_agent="teacher", sender_principal="teacher",
                                     session_id="s", message_id=f"m{i}", text=req_text)
                    tot = (time.perf_counter() - t0) * 1e3
                    assert out["delivered"], (arm, W, A, out["reason"])
                    with ledger._lock:
                        for t, m in base.items():
                            con.execute(f"DELETE FROM {t} WHERE rowid > ?", (m,))
                        con.commit()
                    if i >= 3:
                        d = dict(acc)
                        if arm == "B2":
                            d["merge"] = d.pop("rule") - d.get("read", 0.0) - d.get("check", 0.0)
                        d["total"] = tot
                        d["other"] = tot - sum(v for kk, v in d.items() if kk != "total")
                        per.append(d)
                if arm == "B3":
                    RG.check_release = orig
                keys = sorted({kk for d in per for kk in d})
                rows_out.append({"arm": arm, "witnesses": W, "accounts": A, "units_per_account": R,
                                 "ledger_rows": A * R, "reps": a.reps,
                                 "mean_ms": {kk: round(statistics.fmean(d.get(kk, 0.0) for d in per), 4) for kk in keys},
                                 "median_ms": {kk: round(statistics.median(d.get(kk, 0.0) for d in per), 4) for kk in keys},
                                 "p95_ms": {kk: round(pct([d.get(kk, 0.0) for d in per], 0.95), 4) for kk in keys}})
                print(arm, W, A, rows_out[-1]["median_ms"], flush=True)
    shutil.rmtree(tmp, ignore_errors=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"code": "be2c8f7", "machine": {"python": platform.python_version(),
                                       "platform": platform.platform(), "cpu": platform.processor() or platform.machine()},
                                       "reps": a.reps, "warmups": 3, "cells": rows_out}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
