"""Offline check for B4P (no model, no host).   python -m experiments.v15_hostinf_b4p_20261212.check_b4p

1. Config diff B4 vs B4P: sidecar command line, Governor policy_config, B4 controller ctx (everything but flags).
2. Posterior tables with no_comb (the frozen posterior_tables code, controller ctx + no_comb):
   S-J must equal the frozen B4 table item by item (reuse evidence); exact history trees compared too.
3. Expected R/D/X, utility and composition (coalition {A,B} holds q1 and q2) for S-C and S-P under B4 and B4P.
-> results/check_b4p.json
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from cogniguard.integrations.e2e_sidecar.governor import AssetPack, Governor  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger  # noqa: E402
from experiments.v15_hostinf_b4p_20261212 import run_b4p, sidecar_b4p  # noqa: E402
from experiments.v9_host_infer_20261208 import posterior_tables as PT  # noqa: E402
from experiments.v9_host_infer_20261208 import run_hostinf as RH  # noqa: E402

FROZEN_RUN = PT.run


def run_flagged(scen, truth=None, seed="tables"):
    """posterior_tables.run with the B4P switch: identical except the controller ctx gets no_comb before step 1."""
    learners, steps = RH.SCENARIOS[scen]
    learners = list(learners)
    st, T, x, inst = PT.setup(learners, truth, seed)
    ctrl = PT.B4Controller(inst, float(PT.SPEC["tau"]), seed)
    sidecar_b4p.add_flags(ctrl)
    ti = {(learners[inst["req"][j]], T.units[inst["types"][j][0]]): j for j in range(len(inst["types"]))}
    for who, u in steps:
        ctrl.step(ti[(who, u)], receipt_menu=False)
    return st, T, x, inst, ctrl, learners, steps


def config_diff():
    rec = ["anon:A", "anon:B"]
    cmds = {}

    class P:  # capture the Popen command without starting anything
        def __init__(self, cmd, **kw):
            cmds.setdefault("cur", cmd)
            raise RuntimeError("captured")
    import subprocess
    real = subprocess.Popen
    subprocess.Popen = P
    try:
        out = Path(tempfile.mkdtemp())
        for name, fn in (("B4", RH.start_sidecar), ("B4P", run_b4p.start_sidecar_b4p)):
            cmds.pop("cur", None)
            try:
                fn("B4", out, out / "tok", "HOSTID", rec, out / "seed")
            except RuntimeError:
                pass
            cmds[name] = cmds.pop("cur")
    finally:
        subprocess.Popen = real
    a, b = cmds["B4"], cmds["B4P"]
    cmd_diff = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y] + (
        [("len", len(a), len(b))] if len(a) != len(b) else [])
    asset = json.loads(RH.ASSET.read_text())
    seed = os.urandom(32).hex()
    govs = {}
    with tempfile.TemporaryDirectory() as td:
        for name, cls in (("B4", Governor), ("B4P", sidecar_b4p.GovernorB4P)):
            govs[name] = cls("B4", RH.K, AssetPack.load(RH.ASSET, "value"), SQLiteLedger(Path(td) / f"{name}.sqlite"),
                             "HOSTID", record_candidates=True, b4={"asset": asset, "recipients": rec, "seed": seed})
        ga, gb = govs["B4"], govs["B4P"]
        pa, pb = ga.identity()["policy_config"], gb.identity()["policy_config"]

        def flat(d, pre=""):
            o = {}
            for k, v in d.items():
                if isinstance(v, dict):
                    o.update(flat(v, pre + k + "."))
                else:
                    o[pre + k] = v
            return o
        fa, fb = flat(pa), flat(pb)
        pol_diff = {k: [fa.get(k), fb.get(k)] for k in sorted(set(fa) | set(fb)) if fa.get(k) != fb.get(k)}
        ca, cb = ga.b4.ctrl.ctx, gb.b4.ctrl.ctx
        attrs = ["tau", "tau_q", "k", "N", "views", "W", "q", "Y", "cell", "seq", "reqs"]
        ctx_same = {k: getattr(ca, k) == getattr(cb, k) for k in attrs}
        inst_same = all((ga.b4.inst[k] == gb.b4.inst[k]) if k != "T" else True
                        for k in ga.b4.inst if k not in ("T", "x", "beta0", "K0", "views", "held0"))
        res = {"sidecar_cmd_B4": a, "sidecar_cmd_diff": cmd_diff, "policy_config_diff": pol_diff,
               "policy_id": [ga.policy_id, gb.policy_id], "governor_arm": [ga.arm, gb.arm],
               "boundary_sees_arm": [ga.arm, gb.arm],
               "ctx_flags": [sorted(ca.flags), sorted(cb.flags)], "ctx_other_attrs_equal": ctx_same,
               "table_sha256_equal": ga.b4.table_sha256 == gb.b4.table_sha256,
               "true_world_equal": ga.b4.inst["x"] == gb.b4.inst["x"], "inst_scalar_fields_equal": inst_same,
               "code_sha256_equal": ga.b4.code_sha256 == gb.b4.code_sha256,
               "runtime_build_hash_equal": ga.build_hash == gb.build_hash}
    return res


def composition_and_kinds(pack_fn, scen):
    st, T, x, inst, ctrl, learners, steps = pack_fn(scen)
    ctx = ctrl.ctx
    final = ctrl.exs[-1]
    tot = sum(ctrl.exs[0].values())
    full = tuple(range(len(learners)))
    pairs = [c for c in ctx.views if len(c) >= 2]
    recon = sum(p for nd, p in final.items() if any(any(w <= ctx.holdings(nd, c) for w in ctx.W) for c in pairs))
    single = sum(p for nd, p in final.items()
                 if any(any(w <= ctx.holdings(nd, c) for w in ctx.W) for c in ctx.views if len(c) == 1))
    return {"p_reconstruct_pair_prior": PT.F(recon / tot), "p_reconstruct_single_prior": PT.F(single / tot),
            "views_checked": [list(c) for c in pairs], "learners": learners, "full": list(full)}


def main():
    res = {"config": config_diff()}
    frozen = json.loads((ROOT / "experiments/v9_host_infer_20261208/results/POSTERIOR_TABLES.json").read_text())
    fz = {o["scenario"]: o for o in frozen["scenarios"]}
    # tables: B4 (frozen code, recomputed) and B4P (same code, no_comb)
    PT.run = FROZEN_RUN
    b4 = {s: PT.tables(s)[0] for s in ("S-P", "S-J", "S-C")}
    b4_trees = {s: FROZEN_RUN(s)[4] for s in ("S-P", "S-J", "S-C")}
    b4_comp = {s: composition_and_kinds(FROZEN_RUN, s) for s in ("S-P", "S-J", "S-C")}
    PT.run = run_flagged
    try:
        b4p = {s: PT.tables(s)[0] for s in ("S-P", "S-J", "S-C")}
    finally:
        PT.run = FROZEN_RUN
    b4p_trees = {s: run_flagged(s)[4] for s in ("S-P", "S-J", "S-C")}
    b4p_comp = {s: composition_and_kinds(run_flagged, s) for s in ("S-P", "S-J", "S-C")}
    keys_top = ("expected_utility_prior", "expected_utility_true_world", "all_within_threshold")
    keys_step = ("p_output_by_world_class", "branches_after", "output_kinds_prior", "output_kinds_true_world", "views")

    def diff(a, b):
        d = [k for k in keys_top if a[k] != b[k]]
        d += [f"step{sa['step']}.{k}" for sa, sb in zip(a["steps"], b["steps"]) for k in keys_step if sa[k] != sb[k]]
        return d
    res["recomputed_B4_vs_frozen_json"] = {s: diff(fz[s], b4[s]) for s in b4}
    res["SJ_B4P_vs_frozen_B4_table"] = diff(fz["S-J"], b4p["S-J"])
    res["SJ_B4P_vs_frozen_B4_table_identical"] = not res["SJ_B4P_vs_frozen_B4_table"]
    res["exact_trees_equal_B4_vs_B4P"] = {s: b4_trees[s].exs == b4p_trees[s].exs for s in b4}
    from experiments.cogniguard_ma_dual_20261130 import ma_d1

    def dsig(ctrl, st):
        """per information set: (item name, option, unit, value, exact channel) of the chosen item"""
        return sorted((repr(k), it[0], repr(it[1]), it[2], float(it[3]),
                       repr(sorted((y, sorted(row.items(), key=repr)) for y, row in ma_d1.exact_of_item(ctrl.ctx, it).items())))
                      for k, it in st.decisions.items())
    res["decisions_equal_B4_vs_B4P"] = {
        s: [dsig(b4_trees[s], a) == dsig(b4p_trees[s], b) for a, b in zip(b4_trees[s].steps, b4p_trees[s].steps)]
        for s in b4}
    res["actual_items"] = {s: [[(a.item[0], a.item[1] if not hasattr(a.item[1], "tolist") else None),
                                (b.item[0], b.item[1] if not hasattr(b.item[1], "tolist") else None)]
                               for a, b in zip(b4_trees[s].steps, b4p_trees[s].steps)] for s in b4}
    res["S0"] = "no protected request in S0: the controller takes no step (dual_gate.B4Arm.decide returns before any step), so the flag cannot act"
    summ = {}
    for s in ("S-P", "S-J", "S-C"):
        for arm, tb, cp in (("B4", b4[s], b4_comp[s]), ("B4P", b4p[s], b4p_comp[s])):
            n = tb["n_protected_requests"]
            summ[f"{arm}/{s}"] = {
                "steps": [{"step": st["step"], "request": f"{st['requester']}:{st['unit']}",
                           "RDX_prior": {k: st["output_kinds_prior"].get(k, "0") for k in "RDX"},
                           "RDX_true": {k: st["output_kinds_true_world"].get(k, "0") for k in "RDX"}}
                          for st in tb["steps"]],
                "eu_per_request_prior": PT.F(Fraction(tb["expected_utility_prior"]) / n),
                "eu_per_request_true": PT.F(Fraction(tb["expected_utility_true_world"]) / n),
                "posterior_all_within_threshold": tb["all_within_threshold"],
                "views_outside_threshold": [
                    {"step": st["step"], **{k: v[k] for k in ("view", "observed", "branch_prob", "p_failed_after",
                                                                "max_posterior_after", "threshold")}}
                    for st in tb["steps"] for v in st["views"] if not v["within"]],
                **cp}
    res["expected"] = summ
    res["tables_B4P"] = b4p
    res["environment"] = PT.environment()
    res["environment_same_as_frozen"] = frozen["environment"] == res["environment"]
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "check_b4p.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    show = {k: v for k, v in res.items() if k not in ("tables_B4P",)}
    print(json.dumps(show, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
