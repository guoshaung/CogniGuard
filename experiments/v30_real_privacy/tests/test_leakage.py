"""v30 永久测试：未来标签/隐藏真值不进入控制器；身份隔离；时间可用性；攻击者可见性。
运行： <python> -B -m pytest -q experiments/v30_real_privacy/tests/test_leakage.py
"""
import inspect
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rp"))
import data as D  # noqa: E402
import evalx as E  # noqa: E402
import mech as M  # noqa: E402


def _world(seed=0, n=600):
    rng = np.random.default_rng(seed)
    xs = [tuple(int(v) for v in rng.integers(0, 3, 3)) for _ in range(n)]
    ss = [int(rng.random() < 0.15 + 0.3 * x[0]) for x in xs]
    return M.fit_world(xs, ss)


ALL_METHODS = [("NONE", None), ("STATIC", ("X", 1)), ("STATIC", ("D", 2)), ("P1", 0.6), ("P2", 0.6), ("E1", 0.2),
               ("E2", (0.005, "greedy")), ("E2", (0.005, "uniform")), ("E3", 0.75)]


@pytest.fixture(scope="module")
def policies():
    w = _world()
    order, _ = M.unit_mi_order(w)
    return w, {(m, str(p)): E.make_policy(w, m, p, order) for m, p in ALL_METHODS}


# ---------------- 1. 隐藏标签不影响决策
def test_policy_signature_has_no_secret():
    assert list(inspect.signature(M.Policy.dist).parameters) == ["self", "x"]


def test_policy_keys_indexed_by_visible_only(policies):
    _, pols = policies
    for pol in pols.values():
        for step in pol.steps:
            for key in step:
                h, xi = key
                assert isinstance(xi, int) and 0 <= xi < len(M.XS)
                assert all(isinstance(o, tuple) and o[0] in ("R", "D", "X") for o in h)


def test_flip_hidden_labels_same_output(policies):
    """可见特征不变、只改变隐藏真值（S1、S2、y、withdrawn）时，记录 → 可见 x → 输出分布完全相同。"""
    _, pols = policies
    params = {"UCI-por": {"A": (10, 13)}}
    base = {"dataset": "uci", "inst": "UCI-por", "sid": "t", "raw": {"A": 12, "B": 1, "C": 0},
            "S1": 0, "S2": 0, "y": 0, "withdrawn": 0, "bg": {}}
    for flip in ({"S1": 1}, {"S2": 1}, {"y": 1}, {"withdrawn": 1}, {"S1": 1, "S2": 1, "y": 1}):
        r2 = dict(base, **flip)
        x1, x2 = D.discretize(base, params), D.discretize(r2, params)
        assert x1 == x2
        for pol in pols.values():
            assert pol.dist(x1) == pol.dist(x2)


def test_visible_excludes_labels():
    r = {"inst": "i", "raw": {"A": 1}, "S1": 1, "S2": 1, "y": 1, "withdrawn": 1, "bg": {"x": 1}}
    assert set(D.visible(r)) == {"inst", "raw"}


def test_uci_future_fields_do_not_enter_visible():
    row = {k: "1" for k in D.BG_UCI}
    row.update({"G1": "12", "G2": "9", "G3": "8", "failures": "0", "studytime": "2", "absences": "4", "Walc": "2"})
    a = D.uci_record(0, row)
    for k, v in (("G2", "15"), ("G3", "18"), ("absences", "60")):
        b = D.uci_record(0, dict(row, **{k: v}))
        assert a["raw"] == b["raw"] and a["bg"] == b["bg"]
    assert "absences" not in a["bg"] and "G2" not in a["bg"] and "G3" not in a["bg"]


# ---------------- 2. 身份隔离
def test_roles_disjoint_and_stable():
    ids = [str(i) for i in range(5000)]
    roles = {i: D.role("oulad", i) for i in ids}
    assert set(roles.values()) == {"ctrl", "atk", "test"}
    for i in ids[:200]:                                   # 同一学生在不同课程学期角色相同（只依赖 sid）
        assert D.role("oulad", i) == roles[i]
    for i in ids:
        if roles[i] == "test":
            assert D.dev_role("oulad", i) == "excluded_test"
        else:
            assert D.dev_role("oulad", i) in ("ctrl", "atk", "test")


def test_formal_sealed_without_approval():
    if D.APPROVAL.exists():
        pytest.skip("formal approved")
    with pytest.raises(PermissionError):
        D.assign([{"sid": "1"}], "oulad", "formal")


def test_dev_universe_never_contains_formal_test():
    recs = [{"sid": str(i), "inst": "i"} for i in range(3000)]
    parts = D.assign(recs, "oulad", "dev")
    for L in parts.values():
        for r in L:
            assert D.role("oulad", r["sid"]) != "test"
    sids = [set(r["sid"] for r in L) for L in parts.values()]
    assert not (sids[0] & sids[1]) and not (sids[0] & sids[2]) and not (sids[1] & sids[2])


def test_folds_by_student():
    f = {D.u01("fold", "oulad", "42") for _ in range(3)}
    assert len(f) == 1


# ---------------- 3. 时间可用性（OULAD）
def test_vle_only_before_cutoff():
    rows = [{"code_module": "M", "code_presentation": "P", "id_student": "1", "date": d, "sum_click": "5"}
            for d in ("-10", "0", "60", "61", "200")]
    acc = D.vle_clicks(rows, 60)
    assert acc[("M", "P", "1")] == 15


def test_pre_assessment_respects_lag_and_next_tma():
    rows = [{"code_module": "M", "code_presentation": "P", "id_assessment": a, "assessment_type": t, "date": d}
            for a, t, d in (("a1", "TMA", "47"), ("a2", "CMA", "30"), ("a3", "TMA", "61"), ("a4", "Exam", ""))]
    pre, nxt = D.pre_assessment(rows, 60, 14)
    assert pre[("M", "P")][2] == "a2" and nxt[("M", "P")][2] == "a3"


def test_late_submissions_invisible():
    rows = [{"id_assessment": "a2", "id_student": "1", "date_submitted": "50", "is_banked": "0", "score": "90"},
            {"id_assessment": "a2", "id_student": "2", "date_submitted": "40", "is_banked": "0", "score": "70"}]
    sc = D.score_lookup(rows, {"a2"}, t_sub_max=46)
    assert ("a2", "1") not in sc and sc[("a2", "2")] == 70


def test_real_oulad_pre_assessments_before_lag():
    pre, nxt = D.pre_assessment(D._rows("assessments.csv"))
    assert pre and all(v[0] <= D.T0 - D.LAG for v in pre.values())
    assert all(v[0] > D.T0 and v[1] == "TMA" for v in nxt.values())


def test_unregistration_not_a_feature():
    src = inspect.getsource(D.load_oulad)
    assert "date_unregistration" in src           # 只用于排除截点前已注销者
    r = {"dataset": "oulad", "inst": "i", "raw": {"A": 50, "B": 10, "C": -20}}
    assert "date_unregistration" not in str(D.visible(r))


# ---------------- 4. 攻击者只看实际可见输出
def test_attacker_features_only_member_outputs(policies):
    w, pols = policies
    insts = ["i"]
    pol = pols[("P2", "0.6")]
    dists = {("i", x): pol.dist(x) for x in M.XS}
    rec = [{"inst": "i", "x": (2, 1, 0), "s": 1, "fold": 0, "sid": "a", "bg": {}}]
    for c in M.ALL_COAL:
        X1, *_ = E.expand(rec, dists, c, insts)
        X2, *_ = E.expand([dict(rec[0], s=0)], dists, c, insts)
        assert np.array_equal(X1, X2)               # 标签不进入特征
        for row in X1:
            f = row[: len(E.SYMS) * M.N_UNITS].reshape(M.N_UNITS, len(E.SYMS))
            for j in range(M.N_UNITS):
                assert f[j].sum() == (1 if j in c else 0)   # 非成员的输出不可见


def test_refusal_and_degrade_observable():
    assert ("X",) in E.SYM_IX and ("D", 0) in E.SYM_IX and ("D", 1) in E.SYM_IX


# ---------------- 5. 模型内保证（按构造）
def test_inmodel_caps_hold(policies):
    w, pols = policies
    for (m, p), pol in pols.items():
        aud, _ = M.in_model_audit(w, pol)
        for c in E.protected(m):
            a = aud["".join(map(str, c))]
            if m in ("P1", "P2", "E3"):
                assert a["max_post"] <= max(float(p), float(w.ps.max())) + M.CHECK_TOL
            if m == "E1":
                assert a["max_ratio"] <= np.exp(float(p)) + 1e-6
            if m == "E2":
                assert a["mi"] <= eval(p)[0] + 1e-9


# ---------------- 6. 交叉拟合与时间外推的隔离
def test_swap_and_temporal_isolation():
    S = E.prepare("oulad", "S1", "dev", "main_swap")
    S0 = E.prepare("oulad", "S1", "dev", "main")
    assert {r["sid"] for r in S["parts"]["ctrl"]} == {r["sid"] for r in S0["parts"]["test"]}
    T = E.prepare("oulad", "S1", "dev", "temporal")
    assert all(r["year"] == "2013" for r in T["parts"]["ctrl"] + T["parts"]["atk"])
    assert all(r["year"] == "2014" for r in T["parts"]["test"])
    for P in (S, T):
        sids = [set(r["sid"] for r in P["parts"][k]) for k in ("ctrl", "atk", "test")]
        assert not (sids[0] & sids[2]) and not (sids[1] & sids[2]) and not (sids[0] & sids[1])
