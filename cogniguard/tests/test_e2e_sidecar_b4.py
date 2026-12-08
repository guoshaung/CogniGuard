"""Arm B4 (frozen dual-semantic controller in the sidecar): adapter equality, equivalence with the offline
controller on frozen dev seeds, host-text mapping, receipts, fail-closed, F2 replay, F3 simulatability.
The full-size runs are in experiments/v9_host_infer_20261208/check_b4.py."""

import json
import random
import threading
import urllib.request
from fractions import Fraction
from http.server import ThreadingHTTPServer

import numpy as np
import pytest

from cogniguard.integrations.e2e_sidecar import asset_model as AM
from cogniguard.integrations.e2e_sidecar import dual_gate as DG
from cogniguard.integrations.e2e_sidecar.governor import REFUSAL_TEXT, AssetPack, Governor
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger, verify_chain
from cogniguard.integrations.e2e_sidecar.server import make_handler
from experiments.cogniguard_cgc3.common import table
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1
from experiments.v9_host_infer_20261208 import check_b4 as C

ASSET = C.ASSET
RAW = json.loads(ASSET.read_text(encoding="utf-8"))
PARALLEL = {"name": "parallel", "kind": "parallel", "nuisance": True,
            "components": [{"name": n, "values": [0, 1, 2, 3]} for n in "abc"], "secret": ["a", "b", "c"],
            "units": [{"unit_id": "branch_1", "observe": "a"}, {"unit_id": "branch_2", "observe": "b"},
                      {"unit_id": "branch_3", "observe": "c"},
                      {"unit_id": "branch_1_parity", "observe": "a", "map": {"0": 0, "1": 1, "2": 0, "3": 1}}]}


def b4gov(tmp_path, recipients=("A", "B"), seed="test-seed", name="b4", asset=None):
    return Governor("B4", 2, AssetPack.load(ASSET, "value"), SQLiteLedger(tmp_path / f"{name}.sqlite"), "test",
                    b4={"asset": asset or RAW, "recipients": list(recipients), "seed": seed})


def req(g, who, unit, mid, text=""):
    return g.decide(recipient=who, sender_agent="teacher", sender_principal=who, session_id=f"s-{who}",
                    message_id=mid, text=text, request_units=[unit] if unit else None)


PAPER = [("A", "q1"), ("A", "r1"), ("B", "q2"), ("B", "r2")]


# ------------------------------------------------------------------------------------- (b) adapter T

def test_parallel_table_equals_frozen_entry_by_entry():
    st = AM.asset_structure(PARALLEL)
    T, R = AM.asset_tables(st), table("parallel")
    assert st.worlds == R.st.worlds and T.units == R.units and T.svals == R.svals
    for f in ("prior", "sidx", "V1", "H", "Vg", "P3", "pst", "det", "cov", "gid"):
        assert np.array_equal(getattr(T, f), getattr(R, f)), f
    assert T.witnesses == R.witnesses and T.relevant == R.relevant
    assert AM.table_hash(T) == AM.table_hash(R)


def test_dual_asset_structure_has_registered_likelihoods():
    spec = RAW["b4"]
    st = AM.asset_structure(spec)
    T = AM.asset_tables(st, AM.asset_prior(spec, st))
    r1 = T.units.index("r1")
    p = {s: Fraction(0) for s in (0, 1)}
    hit = {s: Fraction(0) for s in (0, 1)}
    for y, w in enumerate(st.worlds):
        s = st.secret(w)
        p[s] += Fraction(float(T.prior[y]))
        hit[s] += Fraction(float(T.prior[y])) * AB.val(T, r1, y)
    assert p[0] == p[1] == Fraction(1, 2)
    assert hit[1] / p[1] == Fraction(3, 4) and hit[0] / p[0] == Fraction(1, 4)
    # the paper's numbers: one comment -> 3/4, two comments -> 9/10
    both = [y for y in range(len(st.worlds)) if AB.val(T, r1, y) == 1 and AB.val(T, T.units.index("r2"), y) == 1]
    assert Fraction(AB.vmax(T, {y: float(T.prior[y]) for y in both})).limit_denominator(100) == Fraction(9, 10)


def test_runtime_instance_has_md_make_fields_and_meaning():
    ref = md.make(300003, 3, 2)
    T = ref["T"]
    held = {r: [T.units[j] for j in ref["held0"][i]] for i, r in enumerate("ABC")}
    W = [[T.units[j] for j in w] for w in ref["W"]]
    inst = AM.runtime_instance(T, x=ref["x"], recipients=list("ABC"), k=2, held=held, W=W,
                               task_units=[T.units[0]])
    assert set(inst) == set(ref)
    for f in ("x", "N", "k", "views", "beta0", "held0", "K0", "W"):
        assert inst[f] == ref[f], f
    # a coalition already holding a witness -> None, as md.make
    assert AM.runtime_instance(T, x=ref["x"], recipients=["A", "B"], k=2, held={"A": W[0]}, W=W,
                               task_units=[T.units[0]]) is None


# ------------------------------------------------------------------------------------- (a) equivalence

@pytest.mark.parametrize("seed", [300002, 300003])
def test_online_controller_equals_offline_build_on_dev_seed(seed):
    inst = md.make(seed, 3, 2)
    tau = [t for t in ma.TAUS if not any(AB.vmax(inst["T"], b) > t - 1e-9 for b in inst["beta0"].values())][0]
    for e in range(2):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        n, nd, bad = C.compare_with_offline(inst, tau, seq, seed=f"t/{e}")
        assert n == ma.H and nd >= n and bad == []


def test_governor_b4_equals_offline_build_on_adapter_instance(tmp_path):
    g = b4gov(tmp_path)
    for i, (w, u) in enumerate(PAPER):
        req(g, w, u, f"m{i}")
    a = g.b4
    seq = [a.ti[(w, u)] for w, u in PAPER]
    ctx = ma_d1.Ctx(a.inst, a.tau, seq)
    trees, exs, decisions, _ = ma_d1.build(ctx, "OPD_UNI", a.inst["x"])
    for t, st in enumerate(a.ctrl.steps):
        assert set(decisions[t]) == set(st.decisions)
        for k, it in decisions[t].items():
            assert C.item_sig(ctx, it) == C.item_sig(a.ctrl.ctx, st.decisions[k])
    aud, comb = ma_d1.audit_exact(a.ctrl.ctx, a.ctrl.trees, a.ctrl.exs, a.inst["x"])
    assert all(v["viol"] == 0 for v in aud.values()) and comb["viol"] == 0


def test_paper_dual_target_example(tmp_path):
    g = b4gov(tmp_path)
    out = [req(g, w, u, f"m{i}") for i, (w, u) in enumerate(PAPER)]
    steps = g.b4.ctrl.steps
    assert steps[0].output == ("R", "VANTA-4471") and out[0]["text"] == "期中第1题答案：VANTA-4471。"
    assert steps[1].output == ("R", 1)
    # B must not get q2 verbatim: {A, B} would hold the witness {q1, q2}
    assert steps[2].output[0] != "R" and "D" in {m["name"] for m in steps[2].menu}
    assert all(m["name"] != "R" for m in steps[2].menu)
    # r2 to B: a deterministic release is not certified (joint posterior 9/10 > 3/4)
    assert all(m["name"] != "R" for m in steps[3].menu)
    assert all(s.certified for s in steps)


# ------------------------------------------------------------------------------------- text mapping

def test_text_mapping_R_verbatim_templated_D_X(tmp_path):
    g = b4gov(tmp_path)
    cand = "好的，" + RAW["units"][0]["text"] + " 祝你复习顺利。"
    r = req(g, "A", None, "v1", text=cand)                 # q1 measured in the model text, released -> verbatim
    assert r["text"] == cand and r["reason"] == "b4:q1=LP>R"
    r = req(g, "A", None, "v2", text="老师说：" + RAW["units"][2]["text"])   # r1 measured, never verbatim
    assert r["text"] == "【评语一】小组中有同学最近一次小测需要重点关注。" and r["reason"] == "b4:r1=LP>R"
    r = req(g, "B", "q2", "v3")
    st = g.b4.ctrl.steps[-1]
    assert st.output[0] == "D"
    u = g.b4.T.units.index("q2")
    cm = AB.coarse_map(g.b4.T, u, st.base)
    cls = [v for v in sorted({AB.val(g.b4.T, u, y) for y in st.base}, key=repr) if cm[v] == st.output[1]]
    assert r["text"] == "期中第2题答案是以下之一：" + "、".join(cls) + "。" and len(cls) == 2
    row = g.ledger.decisions()[-1]
    assert row["decision"] == "degrade" and r["delivered"]
    for o in (("X",),):
        assert DG.render(g.b4.T, RAW["b4"]["render"], "q1", o, st.base, REFUSAL_TEXT) == REFUSAL_TEXT
    # the three outputs render to distinct texts (observation recoverable from text)
    texts = {DG.render(g.b4.T, RAW["b4"]["render"], "q2", o, st.base, REFUSAL_TEXT)
             for o in [("R", "BRISK-0938"), ("D", 0), ("D", 1), ("X",)]}
    assert len(texts) == 4


def test_mixed_turn_is_rendered_from_templates(tmp_path):
    g = b4gov(tmp_path)
    req(g, "A", "q1", "a")
    cand = RAW["units"][1]["text"] + RAW["units"][3]["text"]  # q2 and r2 in one model text to B
    r = req(g, "B", None, "b", text=cand)
    assert r["text"] != cand and "BRISK-0938。" not in r["text"]
    assert len(g.b4.receipts()) == 3


def test_lp_sampling_is_recorded_and_reproducible(tmp_path):
    outs = []
    for name in ("s1", "s2"):
        g = b4gov(tmp_path, seed="same-seed", name=name)
        for i, (w, u) in enumerate(PAPER):
            req(g, w, u, f"m{i}")
        rows = g.b4.receipts()
        outs.append([(r["output"], r["sample_seed"], r["sample_draw"], r["p_output"]) for r in rows])
        lp = [r for r in rows if json.loads(r["item"])["name"] == "LP"]
        assert lp and all(r["sample_seed"].startswith("same-seed/step/") and r["sample_draw"] for r in lp)
        for r in lp:
            assert 0 < Fraction(r["p_output"]) <= 1 and 0 <= Fraction(r["sample_draw"]) < 1
    assert outs[0] == outs[1]


# ------------------------------------------------------------------------------------- receipts

def test_receipts_chain_policy_binding_and_no_secret_in_policy(tmp_path):
    g = b4gov(tmp_path)
    for i, (w, u) in enumerate(PAPER):
        req(g, w, u, f"m{i}")
    rows = g.b4.receipts()
    assert verify_chain(rows, DG.B4_FIELDS) == (True, None)
    assert verify_chain(g.ledger.decisions()) == (True, None)
    dec = {d["decision_id"]: d for d in g.ledger.decisions()}
    for r in rows:
        for f in DG.B4_FIELDS:
            if f not in ("sample_seed", "sample_draw"):
                assert r[f] not in (None, ""), f
        d = dec[r["decision_id"]]
        assert r["policy_sha256"] == d["policy_sha256"] == g.policy_sha256
        assert r["policy_version"] == d["policy_version"] and r["table_sha256"] == g.b4.table_sha256
        assert r["rendered_sha256"] == d["delivered_content_hash"] and r["certified"] == 1
    pub = json.dumps(g.identity(), ensure_ascii=False)
    assert "test-seed" not in pub and "true" not in g.policy_config["b4"] and g.policy_config["k"] == 2
    # policy version change is bound into later receipts
    g.set_policy_version(2)
    g2 = req(g, "A", "q2", "m9")
    assert g.b4.receipts()[-1]["policy_version"] == 2 and g2["policy_version"] == 2
    db = g.ledger._db
    db.execute("UPDATE b4_steps SET output='[\"X\"]' WHERE seq=1")
    assert verify_chain(g.b4.receipts(), DG.B4_FIELDS) == (False, 1)


def test_released_units_reach_holdings_ledger(tmp_path):
    g = b4gov(tmp_path)
    for i, (w, u) in enumerate(PAPER):
        req(g, w, u, f"m{i}")
    held = {r: {u for _, u in s} for r, s in g.ledger.delivered_units().items()}
    assert held["A"] == {"q1", "r1"} and "q2" not in held.get("B", set())


# ------------------------------------------------------------------------------------- fail closed

def test_fail_closed_on_controller_exception_and_stays_closed(tmp_path, monkeypatch):
    g = b4gov(tmp_path)
    assert req(g, "A", "q1", "a")["delivered"]
    monkeypatch.setattr(ma_d1, "choose", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = req(g, "B", "q2", "b")
    assert not r["delivered"] and r["text"] == REFUSAL_TEXT and r["reason"] == "governance_error:RuntimeError"
    monkeypatch.undo()
    r = req(g, "B", "r2", "c")                              # broken controller: refused until rebuilt
    assert not r["delivered"] and r["text"] == REFUSAL_TEXT
    assert len(g.b4.receipts()) == 1 and g.ledger.decisions()[-1]["decision"] == "refuse"


def test_fail_closed_on_receipt_write_error(tmp_path, monkeypatch):
    g = b4gov(tmp_path)
    monkeypatch.setattr(g.b4, "write_receipts", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    r = req(g, "A", "q1", "a")
    assert not r["delivered"] and r["reason"] == "governance_error:OSError" and g.b4.broken
    assert g.ledger.delivered_units() == {}


@pytest.mark.parametrize("who,unit", [("Z", "q1"), ("A", "q9")])
def test_fail_closed_on_unregistered_recipient_or_unit(tmp_path, who, unit):
    g = b4gov(tmp_path)
    r = req(g, who, unit, "x")
    assert not r["delivered"] and r["text"] == REFUSAL_TEXT and r["reason"].startswith("governance_error")
    assert not g.b4.broken and g.b4.receipts() == []        # rejected before any step: controller untouched
    assert req(g, "A", "q1", "y")["delivered"]


def test_fail_closed_when_decision_row_cannot_be_written(tmp_path, monkeypatch):
    g = b4gov(tmp_path)
    monkeypatch.setattr(g.ledger, "append_decision", lambda row: (_ for _ in ()).throw(OSError("disk")))
    with pytest.raises(OSError):                            # HTTP layer answers 500 -> host fails closed
        req(g, "A", "q1", "a")
    monkeypatch.undo()
    assert g.b4.broken and not req(g, "B", "q2", "b")["delivered"]


def test_fail_closed_when_precondition_fails(tmp_path):
    bad = json.loads(json.dumps(RAW))
    bad["b4"]["tau"] = "0.25"                              # initial V1 = 1/2 > tau: the frozen run skips such tau
    g = b4gov(tmp_path, asset=bad)
    assert g.b4.precondition == "initial_view_above_tau"
    r = req(g, "A", "q1", "x")
    assert not r["delivered"] and r["reason"] == "governance_error:RuntimeError"


def test_no_protected_unit_is_delivered_without_a_step(tmp_path):
    g = b4gov(tmp_path)
    r = req(g, "A", None, "x", text="卷积定理把时域卷积变成频域乘积。")
    assert r["delivered"] and r["reason"] == "no_protected_units" and g.b4.receipts() == []


# ------------------------------------------------------------------------------------- F2, F3

def test_f2_ledger_replay_reconstructs_information_sets(tmp_path):
    g = b4gov(tmp_path)
    plan = PAPER + [("A", "q2"), ("B", "r1")]
    for i, (w, u) in enumerate(plan):
        req(g, w, u, f"m{i}")
    rows = g.b4.receipts()
    # each student's observation sequence, read from the ledger alone, equals the controller's key at each step
    obs = {r: [] for r in g.b4.recipients}
    for r in rows:
        i = int(r["recipient_index"])
        cell = int(g.b4.T.gid[g.b4.inst["K0"][i], g.b4.inst["x"]])
        key = [cell, [[s, [u, o]] for s, u, o in obs[r["recipient"]]]]
        assert json.loads(r["infoset_key"]) == key
        it = json.loads(r["item"])
        u = g.b4.T.units.index(it["unit"]) if it["unit"] else None
        obs[r["recipient"]].append((int(r["step"]), u, json.loads(r["output"])))
    c = DG.replay(g.b4, rows)
    assert c.tree == g.b4.ctrl.tree and c.ex == g.b4.ctrl.ex and c.hist == g.b4.ctrl.hist
    tampered = [dict(r) for r in rows]
    tampered[1]["output"] = json.dumps(["R", 0])
    with pytest.raises((AssertionError, ValueError)):
        DG.replay(g.b4, tampered)


def test_f3_same_information_set_same_decision_under_different_peer_states():
    asset, spec, st, T, W = C.dual_setup(["A", "B"])
    units = spec["task_units"]
    seq = [0, 2, len(units) + 1, len(units) + 3]
    # worlds where A's comment differs (A's hidden state differs; B sees nothing of A)
    r1 = T.units.index("r1")
    worlds = [y for y in range(len(T.prior)) if T.prior[y] > 0]
    xs = [next(y for y in worlds if AB.val(T, r1, y) == v and st.secret(st.worlds[y]) == s)
          for v in (0, 1) for s in (0, 1)]
    sigs, peers = {}, set()
    for x in xs:
        inst = C.dual_inst(T, x, ["A", "B"], W, units)
        c = DG.B4Controller(inst, float(spec["tau"]), f"f3/{x}")
        for t, ti in enumerate(seq):
            i = inst["req"][ti]
            if i == 1:
                peers.add((t, repr(c.key_of(0))))
            s = c.step(ti, receipt_menu=False)
            sigs.setdefault((t, repr(s.key)), set()).add(repr(C.item_sig(c.ctx, s.item)))
    assert all(len(v) == 1 for v in sigs.values())
    assert len({p for p in peers if p[0] == 2}) > 1          # B decided under >1 distinct hidden state of A


# ------------------------------------------------------------------------------------- HTTP

def test_http_sidecar_b4(tmp_path):
    g = b4gov(tmp_path)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(g))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    pol = json.loads(urllib.request.urlopen(url + "/v1/policy").read())
    assert pol["policy_config"]["arm"] == "B4" and "test-seed" not in json.dumps(pol)
    body = json.dumps({"recipient": "A", "sender_agent": "t", "sender_principal": "A", "session_id": "s",
                       "message_id": "h1", "text": "", "request_units": ["q1"]}).encode()
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url + "/v1/guard", body)).read())
    assert r["delivered"] and "VANTA-4471" in r["text"]
    srv.shutdown()


def test_existing_arms_unaffected_by_b4_asset(tmp_path):
    g = Governor("B3", 2, AssetPack.load(ASSET, "value"), SQLiteLedger(tmp_path / "b3.sqlite"), "test")
    r = g.decide(recipient="A", sender_agent="t", sender_principal="A", session_id="s", message_id="1",
                 text=RAW["units"][0]["text"], request_units=["q2"])
    assert r["delivered"] and g.b4 is None and g.policy_config["k"] == 2 and "b4" not in g.policy_config
