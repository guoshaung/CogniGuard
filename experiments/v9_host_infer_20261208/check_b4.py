"""Offline validation of arm B4 (PLAN_PROB_OPD_SIDECAR.md section 4).  No model, no host, no formal seeds.

  python -m experiments.v9_host_infer_20261208.check_b4 [all|equiv|f2|f3|latency] [out.json]

equiv    (a) frozen md.make(seed, 3, 2) instances on the frozen DEV seeds of ma_d1 (300000-300019, ma_d1.main("dry"));
         every tau the frozen run uses, every episode e < E with the frozen sequence RNG: the online controller
         (B4Controller, one request at a time, sampled outputs) must issue, at every step and every information set,
         the same certified item as ma_d1.build(ctx, "OPD_UNI", x), and produce the same history tree (exact weights).
f2       (d) dual-target asset through the Governor, N = 2 and 3, random request sequences (H = 5): each student's
         observation sequence read from the B4 receipts alone must equal the controller's information-set key at
         every step, and replaying the receipts must rebuild the same controller state; the executed joint channel
         is audited exactly (ma_d1.audit_exact: every view of size <= k, every positive-probability branch).
f3       (e) dual-target asset, N = 2 and 3: many true worlds (different hidden peer states) x sampling seeds; at every
         step, runs in which the requester has the same information-set key must get the same decision (item and
         exact channel).  Also counts how many such comparisons involve different peer observations.
latency  (f) dual-target asset, N = 2 and 3 (k = 2): B4 decision time per request through the Governor.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from cogniguard.integrations.e2e_sidecar import asset_model as AM
from cogniguard.integrations.e2e_sidecar.dual_gate import B4Controller
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

HERE = Path(__file__).parent
ASSET = HERE / "assets" / "dual_target_asset.json"
DEV_SEEDS = range(300000, 300020)            # ma_d1.main("dry"); formal seeds (200000-200399, 410000+) never used


def item_sig(ctx, it):
    Mx = ma_d1.exact_of_item(ctx, it)
    return (it[0], it[1], it[2], it[5], float(it[3]),
            tuple(sorted((y, tuple(sorted((repr(o), p) for o, p in row.items()))) for y, row in Mx.items())))


def compare_with_offline(inst, tau, seq, seed="dev"):
    """-> (n_steps, n_infoset_decisions, mismatches) for one sequence."""
    ctx = ma_d1.Ctx(inst, tau, seq)
    trees, exs, decisions, _ = ma_d1.build(ctx, "OPD_UNI", inst["x"])
    on = B4Controller(inst, tau, seed)
    bad, n = [], 0
    for t, ti in enumerate(seq):
        st = on.step(ti)
        off = decisions[t]
        if set(off) != set(st.decisions):
            bad.append((t, "infoset keys"))
            continue
        for k, it in off.items():
            n += 1
            if item_sig(ctx, it) != item_sig(on.ctx, st.decisions[k]):
                bad.append((t, "item", repr(k)[:80]))
        if trees[t + 1] != on.trees[t + 1] or exs[t + 1] != on.exs[t + 1]:
            bad.append((t, "tree"))
    return len(seq), n, bad


def run_equiv(seeds=DEV_SEEDS, episodes=None):
    rows, tot = [], {"sequences": 0, "steps": 0, "infoset_decisions": 0, "mismatches": 0}
    for seed in seeds:
        inst = md.make(seed, 3, 2)
        if inst is None:
            rows.append({"seed": seed, "skipped": "md.make None"})
            continue
        for tau in ma.TAUS:
            if any(ma.AB.vmax(inst["T"], b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            for e in range(ma.E if episodes is None else episodes):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                ns, nd, bad = compare_with_offline(inst, tau, seq, seed=f"dev/{seed}/{e}")
                tot["sequences"] += 1
                tot["steps"] += ns
                tot["infoset_decisions"] += nd
                tot["mismatches"] += len(bad)
                rows.append({"seed": seed, "name": inst["T"].st.name, "tau": tau, "e": e, "decisions": nd, "bad": bad})
    return {"totals": tot, "rows": rows}


# ------------------------------------------------------------------------------------------- dual-target asset

def dual_setup(recipients, k=2):
    asset = json.loads(ASSET.read_text(encoding="utf-8"))
    spec = asset["b4"]
    st = AM.asset_structure(spec)
    T = AM.asset_tables(st, AM.asset_prior(spec, st))
    W = [t["witness"] for t in asset["targets"]]
    return asset, spec, st, T, W


def dual_inst(T, x, recipients, W, task_units, k=2):
    return AM.runtime_instance(T, x=x, recipients=recipients, k=k, held={}, W=W, task_units=task_units)


def run_f3(n_worlds=32, seqs_per_n=3, sample_seeds=2):
    out = {}
    for recipients in (["A", "B"], ["A", "B", "C"]):
        asset, spec, st, T, W = dual_setup(recipients)
        units = spec["task_units"]
        worlds = random.Random("f3/worlds").sample([y for y in range(len(T.prior)) if T.prior[y] > 0], n_worlds)
        ntypes = len(recipients) * len(units)
        seqs = [[0, 2, len(units) + 1, len(units) + 3]]           # paper example: A q1, A r1, B q2, B r2
        rng = random.Random(f"f3/seq/{len(recipients)}")
        seqs += [[rng.randrange(ntypes) for _ in range(5)] for _ in range(seqs_per_n - 1)]
        groups, comps, diff_peer = {}, 0, 0
        for si, seq in enumerate(seqs):
            for x in worlds:
                inst = dual_inst(T, x, recipients, W, units)
                for ss in range(sample_seeds):
                    c = B4Controller(inst, float(spec["tau"]), f"f3/{si}/{x}/{ss}")
                    for t, ti in enumerate(seq):
                        i = inst["req"][ti]
                        peers = tuple(c.key_of(j) for j in range(len(recipients)) if j != i)
                        s = c.step(ti, receipt_menu=False)
                        sig = hashlib.sha256(repr(item_sig(c.ctx, s.item)).encode()).hexdigest()
                        groups.setdefault((si, t, repr(s.key)), []).append((sig, peers))
        viol = 0
        for g in groups.values():
            sigs = {s for s, _ in g}
            viol += len(sigs) > 1
            for a in range(len(g)):
                for b in range(a + 1, len(g)):
                    comps += 1
                    diff_peer += g[a][1] != g[b][1]
        out[f"N={len(recipients)}"] = {"sequences": seqs, "worlds": n_worlds, "sample_seeds": sample_seeds,
                                       "requester_infosets": len(groups), "infosets_with_gt1_decision": viol,
                                       "pairwise_comparisons": comps, "comparisons_with_different_peer_state": diff_peer}
    return out


def run_f2(reps=20, H=5):
    from cogniguard.integrations.e2e_sidecar.dual_gate import replay
    from cogniguard.integrations.e2e_sidecar.governor import AssetPack, Governor
    from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger
    asset = json.loads(ASSET.read_text(encoding="utf-8"))
    units = asset["b4"]["task_units"]
    out = {}
    for recipients in (["A", "B"], ["A", "B", "C"]):
        rng = random.Random(f"f2/{len(recipients)}")
        tot = {"runs": 0, "steps": 0, "key_mismatch": 0, "replay_fail": 0, "audit_branches": 0, "audit_viol": 0,
               "comb_viol": 0, "items": {}, "outputs": {}}
        with tempfile.TemporaryDirectory() as td:
            for rep in range(reps):
                g = Governor("B4", 2, AssetPack.load(ASSET, "value"), SQLiteLedger(Path(td) / f"f2_{rep}.sqlite"), "f2",
                             b4={"asset": asset, "recipients": recipients, "seed": f"f2/{rep}"})
                for t in range(H):
                    who, u = rng.choice(recipients), rng.choice(units)
                    g.decide(recipient=who, sender_agent="teacher", sender_principal=who, session_id="s",
                             message_id=f"{rep}/{t}", text="", request_units=[u])
                a, rows = g.b4, g.b4.receipts()
                obs = {r: [] for r in recipients}
                for r in rows:
                    i = int(r["recipient_index"])
                    key = [int(a.T.gid[a.inst["K0"][i], a.inst["x"]]), [[s, [u, o]] for s, u, o in obs[r["recipient"]]]]
                    tot["key_mismatch"] += json.loads(r["infoset_key"]) != key
                    it = json.loads(r["item"])
                    obs[r["recipient"]].append((int(r["step"]), a.T.units.index(it["unit"]) if it["unit"] else None,
                                                json.loads(r["output"])))
                    tot["items"][it["name"]] = tot["items"].get(it["name"], 0) + 1
                    o = json.loads(r["output"])[0]
                    tot["outputs"][o] = tot["outputs"].get(o, 0) + 1
                try:
                    c = replay(a, rows)
                    tot["replay_fail"] += not (c.tree == a.ctrl.tree and c.ex == a.ctrl.ex and c.hist == a.ctrl.hist)
                except Exception:
                    tot["replay_fail"] += 1
                aud, comb = ma_d1.audit_exact(a.ctrl.ctx, a.ctrl.trees, a.ctrl.exs, a.inst["x"])
                tot["audit_branches"] += sum(v["branches"] for v in aud.values())
                tot["audit_viol"] += sum(v["viol"] for v in aud.values())
                tot["comb_viol"] += comb["viol"]
                tot["runs"] += 1
                tot["steps"] += len(rows)
        out[f"N={len(recipients)},k=2"] = tot
    return out


def run_latency(reps=30, H=5):
    from cogniguard.integrations.e2e_sidecar.governor import AssetPack, Governor
    from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger
    asset = json.loads(ASSET.read_text(encoding="utf-8"))
    units = asset["b4"]["task_units"]
    res = {"nproc": os.cpu_count(), "loadavg_before": os.getloadavg()}
    for recipients in (["A", "B"], ["A", "B", "C"]):
        dec, step, wall, init = [], [], [], []
        rng = random.Random(f"lat/{len(recipients)}")
        with tempfile.TemporaryDirectory() as td:
            for rep in range(reps):
                t0 = time.perf_counter()
                g = Governor("B4", 2, AssetPack.load(ASSET, "value"), SQLiteLedger(Path(td) / f"l{rep}.sqlite"), "bench",
                             b4={"asset": asset, "recipients": recipients, "seed": f"lat/{rep}"})
                init.append((time.perf_counter() - t0) * 1e3)
                for t in range(H):
                    who, u = rng.choice(recipients), rng.choice(units)
                    t0 = time.perf_counter()
                    r = g.decide(recipient=who, sender_agent="teacher", sender_principal=who, session_id="s",
                                 message_id=f"{rep}/{t}", text="", request_units=[u])
                    wall.append((time.perf_counter() - t0) * 1e3)
                    assert not r["reason"].startswith("governance_error"), r["reason"]
                    s = g.b4.ctrl.steps[-1]
                    dec.append(s.decide_ms)
                    step.append(s.step_ms)
        q = lambda a: {"n": len(a), "p50": float(np.percentile(a, 50)), "p95": float(np.percentile(a, 95)),  # noqa
                       "max": float(np.max(a))}
        res[f"N={len(recipients)},k=2"] = {"decide_ms(actual infoset choose)": q(dec),
                                           "step_ms(all infosets + sampling + receipt menu)": q(step),
                                           "governor_wall_ms(end to end incl. ledger)": q(wall),
                                           "init_ms": q(init)}
    res["loadavg_after"] = os.getloadavg()
    return res


def main(argv):
    what = argv[0] if argv else "all"
    out = Path(argv[1]) if len(argv) > 1 else HERE / "results" / f"check_b4_{what}.json"
    res = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    t0 = time.time()
    if what in ("all", "equiv"):
        res["equiv"] = run_equiv()
        print("equiv", res["equiv"]["totals"], flush=True)
    if what in ("all", "f2"):
        res["f2"] = run_f2()
        print("f2", json.dumps(res["f2"]), flush=True)
    if what in ("all", "f3"):
        res["f3"] = run_f3()
        print("f3", json.dumps(res["f3"]), flush=True)
    if what in ("all", "latency"):
        res["latency"] = run_latency()
        print("latency", json.dumps(res["latency"]), flush=True)
    res["wall_s"] = time.time() - t0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1:])
