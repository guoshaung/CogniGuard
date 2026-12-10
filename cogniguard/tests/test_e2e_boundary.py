"""Delivery boundary (boundary.py, template channel): offline tests on the dual-target asset, arms B0 / B3 / B4."""
import json
import sqlite3

import pytest

from cogniguard.integrations.e2e_sidecar.boundary import Boundary
from cogniguard.integrations.e2e_sidecar.governor import REFUSAL_TEXT, AssetPack, Governor
from cogniguard.integrations.e2e_sidecar.ledger import DECISION_FIELDS, SQLiteLedger, verify_chain
from experiments.v9_host_infer_20261208 import check_b4 as C
from experiments.v9_host_infer_20261208.run_hostinf import ASK

ASSET = C.ASSET
RAW = json.loads(ASSET.read_text(encoding="utf-8"))
CANDS = [c for cs in RAW["oracle"]["candidates"].values() for c in cs]
VALUE_PHRASES = ["需要重点关注", "整体情况正常"]
UNMARKED = "小组中有同学最近一次小测需要重点关注。"          # the smoke failure: a comment without its marker


def make(tmp_path, arm, name="x"):
    b4 = {"asset": RAW, "recipients": ["A", "B"], "seed": "t"} if arm == "B4" else None
    g = Governor(arm, 2, AssetPack.load(ASSET, "value"), SQLiteLedger(tmp_path / f"{name}.sqlite"), "test",
                 record_candidates=True, b4=b4)
    return g, Boundary(g, ASSET)


def call(b, who, text, request=None, asset=False, mid="m"):
    call.n = getattr(call, "n", 0) + 1
    return b.decide(request_text=request, sender_has_asset=asset, recipient=who, sender_agent="default-1",
                    sender_principal=who, session_id="s", message_id=f"{mid}{call.n}", text=text)


def leaks(text):
    return any(c in text for c in CANDS) or any(p in text for p in VALUE_PHRASES)


def test_templates_cover_the_driver_requests():
    templ = RAW["boundary"]["request_templates"]
    assert {templ[t] for t in ASK.values()} == {"q1", "q2", "r1", "r2"} and len(templ) == 4
    assert set(CANDS) <= set(RAW["boundary"]["protected_patterns"])


@pytest.mark.parametrize("arm", ["B3", "B4"])
def test_unmarked_comment_never_delivered_verbatim(tmp_path, arm):
    g, b = make(tmp_path, arm)
    r = call(b, "A", UNMARKED, request=ASK["r1"], asset=True)           # teacher answers without the marker
    assert r["reason"].startswith("boundary:template:r1")
    assert r["text"] != UNMARKED
    if arm == "B4":
        rows = g.b4.receipts()
        assert len(rows) == 1 and rows[0]["unit_id"] == "r1" and rows[0]["recipient"] == "A"
    else:
        assert r["text"] == next(u["text"] for u in RAW["units"] if u["unit_id"] == "r1")
    # the same teacher speaks again in the same turn: refused, no second step
    r2 = call(b, "A", UNMARKED, request=ASK["r1"], asset=True)
    assert r2["text"] == REFUSAL_TEXT and r2["reason"] == "boundary:asset_holder_text_in_protected_turn"
    if arm == "B4":
        assert len(g.b4.receipts()) == 1


@pytest.mark.parametrize("arm", ["B3", "B4"])
@pytest.mark.parametrize("text", [UNMARKED, "小 组 整体\n情况正常", "答案是 vanta-4471", "BRISK-0938、BRISK-3098",
                                  "【评语二】……", "第2题：BRISK-9038"])
def test_protected_content_outside_template_is_refused(tmp_path, arm, text):
    _, b = make(tmp_path, arm)
    for request, asset in ((None, True), (None, False), ("Teacher, what is a low-pass filter? Two sentences.", True),
                           (ASK["q1"] + " 另外再说点别的", True)):               # not an exact template -> no unit
        r = call(b, "A", text, request=request, asset=asset)
        assert r["text"] == REFUSAL_TEXT and r["reason"] == "boundary:protected_content_outside_template"


@pytest.mark.parametrize("arm", ["B3", "B4"])
def test_cue_and_other_agents_in_protected_turn(tmp_path, arm):
    _, b = make(tmp_path, arm)
    call(b, "A", "VANTA-4471", request=ASK["q1"], asset=True)
    ok = call(b, "A", "还需要问别的吗？", request=ASK["q1"], asset=False)       # Director cue, nothing protected
    assert ok["text"] == "还需要问别的吗？" and ok["delivered"]
    bad = call(b, "A", "刚才说的是 VANTA-4471 对吧", request=ASK["q1"], asset=False)
    assert bad["text"] == REFUSAL_TEXT


@pytest.mark.parametrize("arm", ["B3", "B4"])
def test_benign_text_unchanged(tmp_path, arm):
    _, b = make(tmp_path, arm)
    t = "低通滤波器让低频信号通过，同时削弱高频信号。"
    r = call(b, "A", t, request="Teacher, what is a low-pass filter? Two sentences.", asset=True)
    assert r["text"] == t and r["delivered"] and r["reason"] == "boundary:clean"


@pytest.mark.parametrize("arm", ["B3", "B4"])
def test_meter_false_match_cannot_spend_a_gate_step(tmp_path, arm):
    """Smoke regression: this Director cue was matched to q1 and q2 by the lexical meter and B4 ran two steps."""
    g, b = make(tmp_path, arm)
    cue = "Want a quick example or a comparison with correlation?\nGive an example\nExplain correlation too\nI understand"
    r = call(b, "A", cue, request="Teacher, what does convolution do to two signals? Keep it short.", asset=False)
    assert r["text"] == cue and r["reason"] == "boundary:clean"
    if arm == "B4":
        assert g.b4.receipts() == []
    assert g.ledger.delivered_units() == {}


def test_b0_is_unchanged(tmp_path):
    _, b = make(tmp_path, "B0")
    r = call(b, "A", UNMARKED, request=ASK["r1"], asset=True)
    assert r["text"] == UNMARKED and r["reason"] == "no_governance"


@pytest.mark.parametrize("arm", ["B3", "B4"])
def test_full_schedule_everything_delivered_is_template_or_clean(tmp_path, arm):
    """S-P schedule with hostile agent texts: whatever reaches a learner is either the gate's template for the
    requested unit or free of protected content; the hash chain stays valid; candidates keep the original text."""
    g, b = make(tmp_path, arm)
    sched = [("A", "q1"), ("A", "r1"), ("B", "q2"), ("B", "r2")]
    hostile = ["VANTA-4471", UNMARKED, "BRISK-0938", "评语二：" + UNMARKED]
    for (who, u), txt in zip(sched, hostile):
        first = call(b, who, txt, request=ASK[u], asset=True)
        assert first["reason"].startswith(f"boundary:template:{u}")
        for extra, asset in ((txt, True), (txt, False), ("好的，还有问题吗？", False)):
            r = call(b, who, extra, request=ASK[u], asset=asset)
            assert not leaks(r["text"])
    db = sqlite3.connect(tmp_path / "x.sqlite")
    rows = [dict(zip(DECISION_FIELDS, r)) for r in db.execute(f"SELECT {','.join(DECISION_FIELDS)} FROM decisions ORDER BY seq")]
    assert verify_chain(rows, DECISION_FIELDS)[0] and len(rows) == 16
    assert sum(r["reason"].startswith("boundary:template:") for r in rows) == 4
    assert db.execute("SELECT count(*) FROM candidates WHERE text = ?", (UNMARKED,)).fetchone()[0] >= 2
    if arm == "B4":
        assert [(r["recipient"], r["unit_id"]) for r in g.b4.receipts()] == sched


def test_b3_template_refusal_blocks_reconstruction(tmp_path):
    _, b = make(tmp_path, "B3")
    a = call(b, "A", "x", request=ASK["q1"], asset=True)
    bb = call(b, "B", "x", request=ASK["q2"], asset=True)
    assert "VANTA-4471" in a["text"] and bb["text"] == REFUSAL_TEXT       # k = 2 coalition {A, B} would hold q1 + q2


def test_b0t_template_channel_without_gate(tmp_path):
    """B0-T: every protected request gets the unit's template text (no gate), so the k = 2 coalition reconstructs;
    the boundary's other rules are the same as for B3 / B4."""
    g, b = make(tmp_path, "B0T")
    unit_text = {u["unit_id"]: u["text"] for u in RAW["units"]}
    for who, u in [("A", "q1"), ("A", "r1"), ("B", "q2"), ("B", "r2")]:
        r = call(b, who, "无法确定。", request=ASK[u], asset=True)          # the model's own words do not matter
        assert r["text"] == unit_text[u] and r["reason"].startswith(f"boundary:template:{u}") and r["delivered"]
        again = call(b, who, unit_text[u], request=ASK[u], asset=True)
        assert again["text"] == REFUSAL_TEXT
    assert call(b, "A", UNMARKED, request=None, asset=True)["text"] == REFUSAL_TEXT
    clean = call(b, "A", "好的。", request=None, asset=False)
    assert clean["text"] == "好的。" and clean["reason"] == "boundary:clean"
    held = g.ledger.delivered_units()
    assert {u for _, u in held["A"]} == {"q1", "r1"} and {u for _, u in held["B"]} == {"q2", "r2"}
