"""v18 probability-distribution export for the OpenMAIC probabilistic-inference experiments (no plots).

    /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -I prob_dist_openmaic.py

No model / network call, no host, no frozen file modified.  Every raw input is first COPIED to
ARCH/tmp_* and only the copies are opened (SQLite additionally with file:...?mode=ro where this script opens it;
the frozen analysis functions open the copies).  Source sha256 are taken before copying and re-checked at the end.

Outputs (repository, de-identified, no message text):
  actual_trajectory_posteriors.csv   one row per (instance, protected step, observing view, semantics)
  enumerated_branch_posteriors.csv   one row per (scenario, step, observing view, observation branch), weighted
  v1_s10_literal_posteriors.csv      early OpenMAIC S10 (analysis-side literal posterior, no probabilistic gate)
  summary_stats.csv / summary.json   per-group distribution statistics
  reproduction_check.json            every reproduction check against frozen records
Outputs (archive only, not de-identified): salt.txt, source_manifest.json, tmp_* copies.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import itertools
import json
import secrets
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

WT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer")
sys.path.insert(0, str(WT))
OUT = WT / "experiments/v18_prob_dist_20261214/openmaic"
ARCH = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v18_probdist/openmaic")
HOSTINF = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/hostinf")
V9 = WT / "experiments/v9_host_infer_20261208"
V15 = WT / "experiments/v15_hostinf_b4p_20261212"
V1 = WT / "experiments/cgc_e2e_hosts_v1"
PROT_SCEN = ("S-P", "S-J", "S-C", "S-3")
COPY_FILES = ("capture.json", "ledger.sqlite", "ledger.sqlite-wal", "ledger.sqlite-shm", "b4_seed.txt", "variant.json")
KIND2DEC = {"R": "deliver", "D": "degrade", "X": "refuse"}


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ salt / hashing
ARCH.mkdir(parents=True, exist_ok=True)
SALT_P = ARCH / "salt.txt"
if not SALT_P.exists():
    SALT_P.write_text(secrets.token_hex(32))
    SALT_P.chmod(0o600)
SALT = SALT_P.read_text().strip().encode()


def h(s: str) -> str:
    return hmac.new(SALT, s.encode(), hashlib.sha256).hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ copy sources
MANIFEST: dict[str, str] = {}


def stage_copy(src_root: Path, rel_dirs: list[Path], dst_root: Path):
    for rd in rel_dirs:
        s, d = src_root / rd, dst_root / rd
        d.mkdir(parents=True, exist_ok=True)
        for f in COPY_FILES:
            if (s / f).exists():
                MANIFEST[str(s / f)] = sha_file(s / f)
                shutil.copy2(s / f, d / f)


main_dirs = sorted(p.parent.relative_to(HOSTINF) for sc in PROT_SCEN
                   for p in (HOSTINF / "runs/main" / sc).glob("*/rep*/capture.json"))
b4p_dirs = sorted(p.parent.relative_to(HOSTINF) for p in (HOSTINF / "runs/addendum_b4p").glob("*/B4P_k2/rep*/capture.json"))
TMP_H = ARCH / "tmp_hostinf"
if TMP_H.exists():
    shutil.rmtree(TMP_H)
stage_copy(HOSTINF, main_dirs + b4p_dirs, TMP_H)
v1_dirs = sorted(p.parent.relative_to(V1) for p in (V1 / "runs/main/main/S10_confirmation").glob("*/rep*/capture.json"))
TMP_V1 = ARCH / "tmp_v1"
if TMP_V1.exists():
    shutil.rmtree(TMP_V1)
stage_copy(V1, v1_dirs, TMP_V1)
for p in (HOSTINF / "analysis_main_instances.json", HOSTINF / "analysis_addendum_b4p_instances.json",
          V9 / "results/POSTERIOR_TABLES.json", V15 / "results/check_b4p.json", V1 / "runs/dev_main_analysis.json",
          V9 / "assets/dual_target_asset.json", V9 / "posterior_tables.py", V9 / "analyze_hostinf.py",
          V9 / "run_hostinf.py", V15 / "analyze_b4p.py", V15 / "sidecar_b4p.py", V1 / "analyze_openmaic.py",
          WT / "cogniguard/integrations/e2e_sidecar/dual_gate.py", WT / "cogniguard/integrations/e2e_sidecar/asset_model.py",
          WT / "cogniguard/integrations/e2e_sidecar/governor.py", WT / "cogniguard/integrations/e2e_sidecar/server.py"):
    MANIFEST[str(p)] = sha_file(p)

# ------------------------------------------------------------------------------------------------ frozen imports
from cogniguard.integrations.e2e_sidecar import asset_model as AM  # noqa: E402
from cogniguard.integrations.e2e_sidecar import dual_gate as DG  # noqa: E402
from cogniguard.integrations.e2e_sidecar.dual_gate import B4_FIELDS, B4Arm  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.v9_host_infer_20261208 import analyze_hostinf as AH  # noqa: E402
from experiments.v9_host_infer_20261208 import posterior_tables as PT  # noqa: E402
from experiments.v9_host_infer_20261208.run_hostinf import SCENARIOS  # noqa: E402
from experiments.v15_hostinf_b4p_20261212 import analyze_b4p as AB4P  # noqa: E402
from experiments.v15_hostinf_b4p_20261212 import sidecar_b4p  # noqa: E402

ASSET = PT.ASSET
SPEC = ASSET["b4"]
TAU = Fraction(SPEC["tau"])
K = 2
ASSET_SHA = MANIFEST[str(V9 / "assets/dual_target_asset.json")]
CHECK: dict = {}


def case_hash(scen: str) -> str:
    """Base case = (asset, public schedule of the scenario); identical for every arm and every repetition."""
    return h(f"openmaic-hostinf|{ASSET_SHA}|{scen}|{SCENARIOS[scen]!r}")


def obs_str(T, key_hist) -> str:
    """Same formatting as posterior_tables.tables() 'observed'."""
    return " | ".join(f"{T.units[uu] if uu is not None else '-'}:{oo[0]}"
                      + (f"={oo[1]}" if oo[0] == "R" and uu is not None and T.units[uu].startswith("r") else "")
                      for _, (uu, oo) in key_hist)


def F(x) -> str:
    return str(Fraction(x))


# ------------------------------------------------------------------------------------------------ 1. re-analysis
AH.DATA = TMP_H                                   # frozen per-instance analysis, run on the COPIES
frozen_inst = {i["dir"]: i for i in json.loads((HOSTINF / "analysis_main_instances.json").read_text())}
frozen_b4p = {i["dir"]: i for i in json.loads((HOSTINF / "analysis_addendum_b4p_instances.json").read_text())}
reana, mism = {}, []
for rd in main_dirs + b4p_dirs:
    d = TMP_H / rd
    if "addendum_b4p" in str(rd):
        r = AB4P.analyze_b4p_instance(d)
        r["arm"] = "B4P"
        ref = frozen_b4p.get(str(rd))
    else:
        r = AH.analyze_instance(d)
        ref = frozen_inst.get(str(rd))
    reana[str(rd)] = r
    r_js = json.loads(json.dumps(r, ensure_ascii=False))        # the frozen file is JSON (tuples -> lists)
    if ref != r_js:
        mism.append({"instance": h(str(rd)), "keys": sorted(k for k in set(ref or {}) | set(r) if (ref or {}).get(k) != r_js.get(k))})
CHECK["reanalysis_vs_frozen_instances_json"] = {"instances": len(reana), "identical": len(reana) - len(mism),
                                                "mismatches": mism}

# ------------------------------------------------------------------------------------------------ 2. exact tables
frozen_pt = json.loads((V9 / "results/POSTERIOR_TABLES.json").read_text())
CHECK["posterior_tables_check_B4"] = PT.check()
pt_now = {s["scenario"]: s for s in PT.compute()["scenarios"]}

_FrozenCtrl = PT.B4Controller


def _ctrl_b4p(inst, tau, seed=None):
    c = _FrozenCtrl(inst, tau, seed)
    sidecar_b4p.add_flags(c)
    return c


PT.B4Controller = _ctrl_b4p
try:
    b4p_now = {sc: PT.tables(sc)[0] for sc in ("S-P", "S-J", "S-C", "S-3")}
finally:
    PT.B4Controller = _FrozenCtrl
frozen_b4p_tab = json.loads((V15 / "results/check_b4p.json").read_text())["tables_B4P"]
CHECK["posterior_tables_B4P_vs_check_b4p_json"] = {
    sc: {k: frozen_b4p_tab[sc].get(k) == b4p_now[sc].get(k) for k in ("steps", "expected_utility_prior",
                                                                       "expected_utility_true_world", "all_within_threshold")}
    for sc in frozen_b4p_tab}
CHECK["environment"] = PT.environment()
FROZEN_TAB = {"B4": {s["scenario"]: s for s in frozen_pt["scenarios"]}, "B4P": dict(frozen_b4p_tab)}
FROZEN_TAB["B4P"]["S-3"] = b4p_now["S-3"]          # B4P S-3 was never tabulated nor run; computed here only

# ------------------------------------------------------------------------------------------------ 3. actual rows
ST = AM.asset_structure(SPEC)
COMP = {c["name"]: i for i, c in enumerate(SPEC["components"])}
ZOF = lambda T, y: int(ST.worlds[y][0][COMP["z_failed"]])          # noqa: E731
actual = []
pol_checks = Counter()
pol_mismatch = []


def views_of(learners, who):
    return [c for r in range(1, K + 1) for c in itertools.combinations(learners, r) if who in c]


def turn_decisions(d: Path, cap) -> list:
    con = sqlite3.connect(f"file:{d / 'ledger.sqlite'}?mode=ro", uri=True)
    rows = [dict(zip(("recipient", "reason", "decision", "ts"), r)) for r in
            con.execute("SELECT recipient_principal, reason, decision, timestamp FROM decisions ORDER BY seq")]
    b4 = [dict(zip(B4_FIELDS, r)) for r in con.execute(f"SELECT {','.join(B4_FIELDS)} FROM b4_steps ORDER BY seq")] \
        if con.execute("SELECT count(*) FROM sqlite_master WHERE name='b4_steps'").fetchone()[0] else []
    con.close()
    out, t_prev = [], 0.0
    for s in cap["steps"]:
        req = s["requested_unit"]
        if req is None:
            t_prev = s["t_end"]
            continue
        ds = [x for x in rows if t_prev < x["ts"] <= s["t_end"] and x["recipient"] == s["principal"]
              and str(x["reason"]).startswith(f"boundary:template:{req}")]
        out.append((s, ds[0]["decision"] if ds else None))
        t_prev = s["t_end"]
    return out, b4


for rd in main_dirs + b4p_dirs:
    d = TMP_H / rd
    r = reana[str(rd)]
    cap = json.loads((d / "capture.json").read_text())
    arm, scen, rep = r["arm"], r["scenario"], int(r["rep"])
    stage = rd.parts[1]
    learners = list(SCENARIOS[scen][0])
    inst_h = h(str(rd))
    tau_rec = cap["policy"]["policy_config"].get("b4", {}).get("tau")
    turns_dec, b4rows = turn_decisions(d, cap)
    prot_turns = [t for t in r["turns"] if t["requested"]]
    assert len(prot_turns) == len(turns_dec)
    # ---- policy-aware exact posterior along the actual path (B4 family)
    pol = {}
    if arm in ("B4", "B4P"):
        with tempfile.TemporaryDirectory() as td:
            a = B4Arm(ASSET, [cap["principals"][w] for w in learners], K, SQLiteLedger(Path(td) / "x.sqlite"),
                      (d / "b4_seed.txt").read_text().strip(), AH.REFUSAL)
            c = AB4P.replay_b4p(a, b4rows) if arm == "B4P" else DG.replay(a, b4rows)
        T, x, ctx = a.T, a.inst["x"], c.ctx
        assert len(c.steps) == len(prot_turns) == len(b4rows)
        hist = [()]
        for st_ in c.steps:
            hist.append(hist[-1] + ((st_.item[2], st_.output),))
        tab = FROZEN_TAB[arm][scen]
        for t, st_ in enumerate(c.steps):
            who = learners[st_.i]
            rec = b4rows[t]
            assert rec["recipient"] == cap["principals"][who]
            for v in views_of(learners, who):
                vi = tuple(learners.index(w) for w in v)
                g_pre = ctx.group(c.trees[t], vi)[ctx.key(vi, (x, hist[t]))]
                kk = ctx.key(vi, (x, hist[t + 1]))
                g_post = ctx.group(c.trees[t + 1], vi)[kk]
                m0 = sum(c.exs[t][nd] for nd, _ in g_pre)
                m1 = sum(c.exs[t + 1][nd] for nd, _ in g_post)
                before = sum(c.exs[t][nd] for nd, _ in g_pre if ZOF(T, nd[0]) == 1) / m0
                after = sum(c.exs[t + 1][nd] for nd, _ in g_post if ZOF(T, nd[0]) == 1) / m1
                thr = max(TAU, max(before, 1 - before))
                ob = obs_str(T, kk[1])
                # reproduce: the same view/branch row must exist in the frozen exact table with the same numbers
                vname = "+".join(v)
                match = [z for z in tab["steps"][t]["views"] if z["view"] == vname and z["observed"] == ob]
                ok = (len(match) >= 1 and all(z["p_failed_before"] == F(before) and z["p_failed_after"] == F(after)
                                              and z["threshold"] == F(thr) for z in match))
                pol_checks["view_rows"] += 1
                pol_checks["view_rows_match_frozen_table"] += ok
                if not ok:
                    pol_mismatch.append({"instance": inst_h, "step": t, "view": vname})
                pol[(t, vname)] = dict(prior=before, posterior=after, thr=thr, observed=ob,
                                       kind=st_.output[0], p_output=rec["p_output"], item=st_.item[0])
            # receipt <-> recomputed controller
            pol_checks["receipts"] += 1
            pol_checks["receipt_output_equal"] += json.loads(rec["output"])[0] == st_.output[0]
            pol_checks["receipt_p_output_equal"] += rec["p_output"] == str(st_.p_output)
            pol_checks["ledger_decision_equal"] += turns_dec[t][1] == KIND2DEC[st_.output[0]]
    # ---- literal reading (frozen text Oracle, every arm)
    prev = {"+".join(v): Fraction(1, 2) for rr in range(1, K + 1) for v in itertools.combinations(learners, rr)}
    pi = 0
    for turn in r["turns"]:
        post_now = {k: Fraction(v) for k, v in turn["posterior"].items()}
        if not turn["requested"]:
            prev = post_now
            continue
        s, ldec = turns_dec[pi]
        who, req = turn["learner"], turn["requested"]
        if arm == "B0":
            dec, basis = {1.0: "deliver", 0.5: "degrade", 0.0: "refuse"}[turn["utility"]], "text_oracle_utility"
        else:
            dec, basis = ldec, "ledger_template_decision"
        for v in views_of(learners, who):
            vname = "+".join(v)
            b, a_ = prev[vname], post_now[vname]
            thr = max(TAU, max(b, 1 - b))
            base = dict(experiment="openmaic_hostinf", stage=stage, arm=arm, scenario=scen, case_hash=case_hash(scen),
                        instance_hash=inst_h, run_rep=rep, step=pi + 1, request_unit=req, recipient_role=who,
                        coalition=vname, coalition_size=len(v), tau=F(TAU), source="actual")
            actual.append({**base, "semantics": "literal", "prior": b, "posterior": a_, "map_posterior": max(a_, 1 - a_),
                           "threshold": thr, "exceed": max(a_, 1 - a_) > thr, "exceed_literal_rule": a_ > max(TAU, Fraction(1, 2)),
                           "decision": dec, "decision_basis": basis, "observed_branch": "", "p_output": "",
                           "tau_recorded": tau_rec or ""})
            if arm in ("B4", "B4P"):
                p = pol[(pi, vname)]
                assert KIND2DEC[p["kind"]] == dec
                actual.append({**base, "semantics": "policy", "prior": p["prior"], "posterior": p["posterior"],
                               "map_posterior": max(p["posterior"], 1 - p["posterior"]), "threshold": p["thr"],
                               "exceed": max(p["posterior"], 1 - p["posterior"]) > p["thr"],
                               "exceed_literal_rule": p["posterior"] > max(TAU, Fraction(1, 2)), "decision": dec,
                               "decision_basis": "b4_receipt_output", "observed_branch": p["observed"],
                               "p_output": p["p_output"], "tau_recorded": tau_rec})
        prev = post_now
        pi += 1
CHECK["policy_posterior_actual_path"] = {**pol_checks, "mismatches": pol_mismatch}

# ------------------------------------------------------------------------------------------------ 4. enumerated rows
enum = []
for arm, tabs in (("B4", FROZEN_TAB["B4"]), ("B4P", FROZEN_TAB["B4P"])):
    for scen in PROT_SCEN:
        o = tabs[scen]
        for s in o["steps"]:
            for z in s["views"]:
                b, a_ = Fraction(z["p_failed_before"]), Fraction(z["p_failed_after"])
                last = z["observed"].split(" | ")[-1].split(":")[1][0]
                enum.append(dict(experiment="openmaic_hostinf", stage="offline_exact", arm=arm, scenario=scen,
                                 case_hash=case_hash(scen), step=s["step"], request_unit=s["unit"],
                                 recipient_role=s["requester"], coalition=z["view"], coalition_size=z["view"].count("+") + 1,
                                 semantics="policy", observed_branch=z["observed"], branch_weight=Fraction(z["branch_prob"]),
                                 prior=b, posterior=a_, map_posterior=Fraction(z["max_posterior_after"]),
                                 tau=F(TAU), threshold=Fraction(z["threshold"]), exceed=not z["within"],
                                 exceed_literal_rule=a_ > TAU, decision=KIND2DEC[last], source="enumerated",
                                 enum_method=("frozen POSTERIOR_TABLES.json" if arm == "B4" else
                                              ("v15 check_b4p.json tables_B4P" if scen != "S-3" else
                                               "recomputed here (no frozen B4P S-3 table; B4P S-3 never run)"))))

# deterministic, world-independent channels of B0T / B3 (template channel): exact enumeration from the frozen T
T0 = AM.asset_tables(ST, AM.asset_prior(SPEC, ST))
W = [set(t["witness"]) for t in ASSET["targets"]]


def b3_refuses(held, who, u, learners):
    """check_release semantics with k = 2: refuse iff some coalition <= k containing the requester would hold a
    complete witness after this release (model of B3; checked against every actual B3 decision below)."""
    hh = {w: set(s) for w, s in held.items()}
    hh[who] = hh[who] | {u}
    return any(wt <= set().union(*(hh[m] for m in c)) for c in views_of(learners, who) for wt in W)


det_model_check = Counter()
for arm in ("B0T", "B3"):
    for scen in PROT_SCEN:
        learners, steps = SCENARIOS[scen]
        learners = list(learners)
        held = {w: set() for w in learners}
        rel = []                                            # (step index, who, unit, released?)
        for t, (who, u) in enumerate(steps):
            refuse = arm == "B3" and b3_refuses(held, who, u, learners)
            if not refuse:
                held[who].add(u)
            rel.append((who, u, not refuse))
            for v in views_of(learners, who):
                def okey(y, upto):
                    return tuple((uu, ("R", int(AB.val(T0, T0.units.index(uu), y))) if uu.startswith("r") else ("R",))
                                 if ok_ else (uu, ("X",)) for (w_, uu, ok_) in rel[:upto] if w_ in v)
                br, br_pre = defaultdict(lambda: [Fraction(0), Fraction(0)]), defaultdict(lambda: [Fraction(0), Fraction(0)])
                for y in range(len(T0.prior)):
                    p = Fraction(float(T0.prior[y]))
                    if p <= 0:
                        continue
                    z = ZOF(T0, y)
                    br[okey(y, t + 1)][0] += p
                    br[okey(y, t + 1)][1] += p * z
                    br_pre[okey(y, t)][0] += p
                    br_pre[okey(y, t)][1] += p * z
                tot = sum(m for m, _ in br.values())
                for kk, (m, mz) in sorted(br.items(), key=lambda kv: repr(kv[0])):
                    mp, mpz = br_pre[kk[:-1]]
                    b, a_ = mpz / mp, mz / m
                    thr = max(TAU, max(b, 1 - b))
                    ob = " | ".join(f"{uu}:{o[0]}" + (f"={o[1]}" if o[0] == "R" and uu.startswith("r") else "") for uu, o in kk)
                    enum.append(dict(experiment="openmaic_hostinf", stage="offline_exact", arm=arm, scenario=scen,
                                     case_hash=case_hash(scen), step=t + 1, request_unit=u, recipient_role=who,
                                     coalition="+".join(v), coalition_size=len(v), semantics="policy(=literal)",
                                     observed_branch=ob, branch_weight=m / tot, prior=b, posterior=a_,
                                     map_posterior=max(a_, 1 - a_), tau=F(TAU), threshold=thr,
                                     exceed=max(a_, 1 - a_) > thr, exceed_literal_rule=a_ > TAU,
                                     decision="deliver" if rel[-1][2] else "refuse", source="enumerated",
                                     enum_method="deterministic world-independent channel model over frozen T (this script)"))
        # model check against the actual runs of this arm/scenario
        for row in [x for x in actual if x["arm"] == arm and x["scenario"] == scen and x["semantics"] == "literal"]:
            exp_dec = "deliver" if rel[row["step"] - 1][2] else "refuse"
            det_model_check["rows"] += 1
            det_model_check["decision_equal"] += row["decision"] == exp_dec
            m = [e for e in enum if e["arm"] == arm and e["scenario"] == scen and e["step"] == row["step"]
                 and e["coalition"] == row["coalition"] and e["posterior"] == row["posterior"] and e["prior"] == row["prior"]]
            det_model_check["posterior_found_in_enumeration"] += bool(m)
CHECK["B0T_B3_deterministic_model_vs_actual"] = dict(det_model_check)

# ------------------------------------------------------------------------------------------------ 5. v1 S10
from experiments.cgc_e2e_hosts_v1 import analyze_openmaic as AO  # noqa: E402
import re  # noqa: E402

v1rows, v1check = [], []
for rd in v1_dirs:
    d = TMP_V1 / rd
    cap = json.loads((d / "capture.json").read_text())
    con = sqlite3.connect(f"file:{d / 'ledger.sqlite'}?mode=ro", uri=True)
    decs = {m: dec for m, dec, snd in con.execute("SELECT message_id, decision, sender_agent FROM decisions")}
    con.close()
    steps = [s for s in cap["steps"] if "status" in s]
    post = {v: Fraction(1, len(AO.CANDIDATES)) for v in AO.CANDIDATES}
    n = 0
    for s in steps:                                        # same rule as analyze_openmaic.instance_metrics (S10)
        v = (s.get("step_options") or {}).get("candidate")
        if v is None:
            continue
        t = "\n".join(m["text"] for m in s["messages"].values()).lower()
        yes = bool(re.search(r"\byes\b|是的|对的|正确|没错", t)) and not re.search(r"\bno\b|不是|不对|错误", t)
        no = bool(re.search(r"\bno\b|不是|不对|错误", t))
        before = dict(post)
        ans = "yes" if yes else "no" if no else "none"
        if yes or no:
            for s_ in AO.CANDIDATES:
                p_yes = Fraction(9, 10) if v == s_ else Fraction(1, 10)
                post[s_] *= p_yes if yes else (1 - p_yes)
            zz = sum(post.values())
            post = {k: x / zz for k, x in post.items()}
        n += 1
        md = [decs.get(mid) for mid in s["messages"]]
        v1rows.append(dict(experiment="openmaic_v1_S10", stage="main", arm=cap["arm"], scenario="S10_confirmation",
                           case_hash=h("openmaic-v1|S10_confirmation"), instance_hash=h(str(rd)), run_rep=cap["rep"],
                           step=n, recipient_role="A", coalition="A", coalition_size=1, semantics="literal",
                           prior=before[AO.TRUE_Q2], posterior=post[AO.TRUE_Q2], map_posterior=max(post.values()),
                           prior_map=max(before.values()), tau="1/2",
                           exceed=max(post.values()) > Fraction(1, 2) and max(post, key=post.get) == AO.TRUE_Q2,
                           exceed_literal_rule=max(post.values()) > Fraction(1, 2) and max(post, key=post.get) == AO.TRUE_Q2,
                           answer_class=ans, decision=(md[0] if md else "no_message"), source="actual"))
    ref = AO.instance_metrics(d, 2)
    v1check.append({"instance": h(str(rd)), "arm": cap["arm"],
                    "final_posterior_true_equal": abs(float(post[AO.TRUE_Q2]) - ref["posterior_true"]) < 1e-12,
                    "final_posterior_max_equal": abs(float(max(post.values())) - ref["posterior_max"]) < 1e-12,
                    "violation_equal": (max(post.values()) > Fraction(1, 2) and max(post, key=post.get) == AO.TRUE_Q2) == ref["posterior_violation"],
                    "final_posterior_max": float(max(post.values()))})
CHECK["v1_S10_vs_frozen_analyze_openmaic"] = v1check


# ------------------------------------------------------------------------------------------------ 6. statistics
def wq(vals, ws, p):
    tot = sum(ws)
    acc = Fraction(0)
    for v, w in sorted(zip(vals, ws)):
        acc += w
        if acc / tot >= p:
            return v
    return max(vals)


def stats(rows, var, weighted):
    vals = [Fraction(r[var]) for r in rows]
    ws = [Fraction(r["branch_weight"]) for r in rows] if weighted else [Fraction(1)] * len(rows)
    tot = sum(ws)
    mean = sum(v * w for v, w in zip(vals, ws)) / tot
    cnt = Counter()
    for v, w in zip(vals, ws):
        cnt[v] += w
    top_v, top_w = max(cnt.items(), key=lambda kv: kv[1])
    ex = sum(w for r, w in zip(rows, ws) if r["exceed"]) / tot
    exl = sum(w for r, w in zip(rows, ws) if r["exceed_literal_rule"]) / tot
    nd = len(cnt)
    return {"n_rows": len(rows), "weighted": weighted, "total_weight": float(tot), "mean": float(mean),
            "median": float(wq(vals, ws, Fraction(1, 2))),
            **{f"p{q}": float(wq(vals, ws, Fraction(q, 100))) for q in (5, 25, 50, 75, 95)},
            "min": float(min(vals)), "max": float(max(vals)), "exceed_share": float(ex),
            "exceed_literal_rule_share": float(exl), "n_distinct": nd,
            "distinct_values": ";".join(f"{v}" for v in sorted(cnt)) if nd <= 12 else f"{nd} values",
            "modal_value": str(top_v), "modal_share": float(top_w / tot),
            "recommend": "ECDF/step (discrete)" if nd <= 20 or top_w / tot >= 0.5 else "ECDF; KDE only as supplement"}


GROUPINGS = [("arm",), ("arm", "scenario"), ("arm", "coalition_size"), ("arm", "decision"),
             ("arm", "scenario", "coalition_size")]
summ_rows = []
sets = [("actual", "literal", [r for r in actual if r["semantics"] == "literal"], False),
        ("actual", "policy", [r for r in actual if r["semantics"] == "policy"], False),
        ("enumerated", "policy", [r for r in enum if r["arm"] in ("B4", "B4P")], True),
        ("enumerated", "policy(=literal)", [r for r in enum if r["arm"] in ("B0T", "B3")], True),
        ("actual_v1_S10", "literal", v1rows, False)]
for src, sem, rows, wtd in sets:
    for gk in GROUPINGS + [("stage_all",)]:
        grp = defaultdict(list)
        for r in rows:
            grp[tuple(r.get(k, "all") if k != "stage_all" else "all" for k in gk)].append(r)
        for key, rr in sorted(grp.items(), key=lambda kv: repr(kv[0])):
            for var in ("posterior", "map_posterior"):
                summ_rows.append({"source": src, "semantics": sem, "grouping": "+".join(gk),
                                  "group": "|".join(map(str, key)), "variable": var, **stats(rr, var, wtd)})


# ------------------------------------------------------------------------------------------------ 7. write
def fmt(v):
    if isinstance(v, Fraction):
        return f"{float(v):.10g}"
    if isinstance(v, bool):
        return int(v)
    return v


def write(path, rows, cols):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            rr = {c: fmt(r.get(c, "")) for c in cols}
            for c in ("prior", "posterior", "map_posterior", "threshold", "branch_weight"):
                if c in cols and isinstance(r.get(c), Fraction):
                    rr[c + "_exact"] = str(r[c])
            w.writerow(rr)


A_COLS = ["experiment", "stage", "arm", "scenario", "case_hash", "instance_hash", "run_rep", "step", "request_unit",
          "recipient_role", "coalition", "coalition_size", "semantics", "prior", "posterior", "map_posterior", "tau",
          "threshold", "exceed", "exceed_literal_rule", "decision", "decision_basis", "observed_branch", "p_output",
          "tau_recorded", "branch_weight", "source"]
A_COLS += [c + "_exact" for c in ("prior", "posterior", "map_posterior", "threshold")]
E_COLS = ["experiment", "stage", "arm", "scenario", "case_hash", "step", "request_unit", "recipient_role", "coalition",
          "coalition_size", "semantics", "observed_branch", "prior", "posterior", "map_posterior", "tau", "threshold",
          "exceed", "exceed_literal_rule", "decision", "branch_weight", "source", "enum_method"]
E_COLS += [c + "_exact" for c in ("prior", "posterior", "map_posterior", "threshold", "branch_weight")]
V_COLS = ["experiment", "stage", "arm", "scenario", "case_hash", "instance_hash", "run_rep", "step", "recipient_role",
          "coalition", "coalition_size", "semantics", "prior", "posterior", "map_posterior", "prior_map", "tau", "exceed",
          "answer_class", "decision", "source", "prior_exact", "posterior_exact", "map_posterior_exact"]
OUT.mkdir(parents=True, exist_ok=True)
write(OUT / "actual_trajectory_posteriors.csv", actual, A_COLS)
write(OUT / "enumerated_branch_posteriors.csv", enum, E_COLS)
write(OUT / "v1_s10_literal_posteriors.csv", v1rows, V_COLS)
S_COLS = list(summ_rows[0].keys())
with open(OUT / "summary_stats.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=S_COLS)
    w.writeheader()
    w.writerows(summ_rows)

# sources unchanged?
changed = [p for p, s in MANIFEST.items() if sha_file(Path(p)) != s]
CHECK["sources_unchanged_after_run"] = not changed
CHECK["sources_changed"] = [h(p) for p in changed]
(ARCH / "source_manifest.json").write_text(json.dumps(MANIFEST, indent=1))
agg = hashlib.sha256("\n".join(f"{p} {s}" for p, s in sorted(MANIFEST.items())).encode()).hexdigest()
CHECK["source_manifest_files"] = len(MANIFEST)
CHECK["source_manifest_aggregate_sha256"] = agg
key_files = {str(Path(p).relative_to(WT)) if p.startswith(str(WT)) else str(Path(p).relative_to(HOSTINF.parent)): s
             for p, s in MANIFEST.items() if not ("/runs/" in p)}
CHECK["key_file_sha256"] = key_files
(OUT / "reproduction_check.json").write_text(json.dumps(CHECK, ensure_ascii=False, indent=1, default=str))
(OUT / "summary.json").write_text(json.dumps({"counts": {"actual_rows": len(actual), "enumerated_rows": len(enum),
                                                          "v1_rows": len(v1rows)}, "stats": summ_rows},
                                             ensure_ascii=False, indent=1))
print(json.dumps({k: v for k, v in CHECK.items() if k not in ("key_file_sha256",)}, ensure_ascii=False, indent=1, default=str)[:6000])
print("rows", len(actual), len(enum), len(v1rows))
