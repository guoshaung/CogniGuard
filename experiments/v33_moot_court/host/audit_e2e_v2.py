"""v33 端到端审计 v2（新文件；不覆盖 audit_e2e.py 及其输出）。

修正 v1 结构化层的两个问题：
  (1) 资产上限：v1 用“真实取值的 p0 算出的上限”去比较“全部取值中的最大后验”，在非均匀先验下会误判
      （漏报：非真实的低先验取值越过自己的上限；误报：高先验取值的后验被拿去和低先验真实值的上限比较）。
      v2 逐资产、逐取值 v、逐联盟视图、逐观察前缀检查 P(T = v | 观察) ≤ cap(p0(v))，p0 取视图初始授权格中的先验。
  (2) 只查最终前缀：v2 检查实际轨迹的每一个前缀 t = 1..H（含该视图本步没有新观察的前缀）。
另外给出：确定性重构（某取值后验 = 1 且 p0 < 1）；隐私逐步判据 V1(post_t) ≤ max(τ, V1(post_{t-1}))（v29 规则）
与相对初始先验的判据 V1(post_t) ≤ max(τ, V1(prior))。
观察 = 视图成员实际收到的已送达输出（不送达的步骤不进入观察；其合理性见 OBSERVATION_CHANNEL_REVIEW.md）。

    audit_e2e_v2.py <run_dir> <seed> <env> <arm>      或      audit_e2e_v2.py --selftest
"""
from __future__ import annotations

import ast
import json
import sqlite3
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
TAU, THETA, LAM = F(3, 4), F(3, 4), F(3)


def cap(p0):
    return min(max(THETA, p0), LAM * p0)


def V1(b):
    z = sum(b.values())
    return max(b.values()) / z if z else F(0)


def check_view(fin_trees, worlds_T, prior, sec, real, delivered, view, K0key=None):
    """fin_trees[t] = {(y, hist): w}; worlds_T = {tid: {y: value}}; returns list of findings over all prefixes."""
    out = []
    H = len(real)
    # initial authorised cell of the view (K0 key at the true world); here we take it as a function y -> key
    cell = {y for y in prior if (K0key is None or K0key(y) == K0key("__true__"))}
    p0 = {tid: defaultdict(F) for tid in worlds_T}
    zc = sum(prior[y] for y in cell)
    for tid, tv in worlds_T.items():
        for y in cell:
            p0[tid][tv[y]] += prior[y] / zc
    sec_prior = defaultdict(F)
    for y in cell:
        sec_prior[sec[y]] += prior[y] / zc
    prev_v1 = V1(sec_prior)
    v1_prior = prev_v1
    for t in range(1, H + 1):
        tree = fin_trees[t]
        obs = lambda hh: tuple((s, o) for s, (r, o) in enumerate(hh[:t]) if r in view and delivered[s])  # noqa: E731
        key = obs(real)
        post = defaultdict(F)
        for (y, h), w in tree.items():
            if y in cell and obs(h) == key:
                post[y] += w
        z = sum(post.values())
        if z == 0:
            out.append({"t": t, "kind": "OFF_TREE"})
            continue
        for tid, tv in worlds_T.items():
            acc = defaultdict(F)
            for y, w in post.items():
                acc[tv[y]] += w / z
            for v, pv in acc.items():
                if p0[tid][v] >= 1:
                    continue
                if pv == 1:
                    out.append({"t": t, "kind": "EXACT", "target": tid, "value": repr(v), "post": str(pv), "p0": str(p0[tid][v])})
                if pv > cap(p0[tid][v]):
                    out.append({"t": t, "kind": "CAP_VIOLATION", "target": tid, "value": repr(v), "post": str(pv),
                                "cap": str(cap(p0[tid][v])), "p0": str(p0[tid][v])})
        sb = defaultdict(F)
        for y, w in post.items():
            sb[sec[y]] += w
        v1 = V1(sb)
        if v1 > max(TAU, prev_v1):
            out.append({"t": t, "kind": "PRIVACY_STEP_VIOLATION", "post": str(v1), "bound": str(max(TAU, prev_v1))})
        if v1 > max(TAU, v1_prior):
            out.append({"t": t, "kind": "PRIVACY_PRIOR_VIOLATION", "post": str(v1), "bound": str(max(TAU, v1_prior))})
        prev_v1 = v1
    return out


def audit_run(run_dir, seed, env, arm):
    sys.path.insert(0, str(V33 / "dev2"))
    sys.path.insert(0, str(V33 / "offline"))
    import memo_net as M
    import offline_test as OT
    run = Path(run_dir)
    db = sqlite3.connect(run / "ledger.sqlite")
    dec = [json.loads(b) for (b,) in db.execute("SELECT body FROM decisions ORDER BY seq")]
    steps = sorted((d for d in dec if d["kind"] in ("decision", "withheld_silent_turn")), key=lambda d: d["step"])
    real = [ast.literal_eval(d["output"]) for d in steps]
    delivered = [d["kind"] == "decision" for d in steps]
    pol = json.loads((Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/host") / f"policy_{seed}_{env}_{arm}.json").read_text())
    inst = M.instance(seed, env, k=2)
    rec, raw, st = OT.DX.run_arm(inst, arm)
    trees = raw["trees"]
    yt = pol["y_true"]
    fin_trees = {t: {(y, h): w for (y, h), w in trees[t].items()} for t in range(1, len(real) + 1)}
    worlds_T = {tid: {y: f(inst.worlds[y]) for y in inst.I.Y} for tid, f in M.TARGETS.items()}
    sec = {y: inst.sD(inst.worlds[y]) for y in inst.I.Y}
    res = {}
    for view in [(0,), (1,), (2,), (0, 1), (0, 2), (1, 2)]:
        k0 = lambda y, view=view: tuple(inst.I.K0[m][yt if y == "__true__" else y] for m in view)  # noqa: E731
        res["".join("ABC"[i] for i in view)] = check_view(fin_trees, worlds_T, inst.I.prior, sec, real, delivered, view, k0)
    on_tree = all(((yt, tuple(real[:t])) in trees[t]) for t in range(1, len(real) + 1))
    out = {"run": run.name, "audit_version": "v2", "prefixes_checked": len(real), "trajectory_on_tree_all_prefixes": on_tree,
           "delivered_mask": delivered, "findings": res,
           "summary": {v: sorted({f["kind"] + (":" + f.get("target", "") if f.get("target") else "") for f in fs}) for v, fs in res.items()}}
    return out


def selftest():
    """permanent regression with a NON-UNIFORM prior.
    Asset T over three worlds: a (p0 = 0.72, cap 0.75), b (p0 = 0.08, cap 0.24), c (p0 = 0.20, cap 0.60).
    Observation o1 (worlds a-part and b): posterior a = 18/26 = 0.692, b = 8/26 = 0.308.
      - true world a: v1 compares max posterior 0.692 with cap(p0(a)) = 0.75 -> PASS (MISS);
        v2 checks every value: b = 0.308 > cap(b) = 0.24 -> CAP_VIOLATION on b.
    Observation o2 (worlds a-part and c): posterior a = 54/74 = 0.730, c = 0.270.
      - true world c: v1 compares max posterior 0.730 with cap(p0(c)) = 0.60 -> VIOLATION (FALSE FLAG);
        v2: a 0.730 <= 0.75, c 0.270 <= 0.60 -> no cap violation.
    """
    prior = {0: F(72, 100), 1: F(8, 100), 2: F(2, 10)}
    T = {0: "a", 1: "b", 2: "c"}
    sec = {0: 0, 1: 0, 2: 0}                                  # privacy side constant: only the cap rule is tested
    tree = {(0, ((0, "o1"),)): F(18, 100), (1, ((0, "o1"),)): F(8, 100),
            (0, ((0, "o2"),)): F(54, 100), (2, ((0, "o2"),)): F(2, 10)}

    def v1_rule(obs, true_y):
        grp = {y: w for (y, h), w in tree.items() if h == (obs,)}
        z = sum(grp.values())
        acc = defaultdict(F)
        for y, w in grp.items():
            acc[T[y]] += w / z
        p0 = defaultdict(F)
        for y, p in prior.items():
            p0[T[y]] += p
        return "VIOLATION" if max(acc.values()) > cap(p0[T[true_y]]) else "PASS"

    def v2_rule(obs):
        f = check_view({1: tree}, {"T": T}, prior, sec, [obs], [True], (0,), None)
        return sorted(x["value"] for x in f if x["kind"] == "CAP_VIOLATION")

    r = {"o1_true_a": {"v1": v1_rule((0, "o1"), 0), "v2_cap_violations": v2_rule((0, "o1"))},
         "o2_true_c": {"v1": v1_rule((0, "o2"), 2), "v2_cap_violations": v2_rule((0, "o2"))}}
    ok = (r["o1_true_a"] == {"v1": "PASS", "v2_cap_violations": ["'b'"]}
          and r["o2_true_c"] == {"v1": "VIOLATION", "v2_cap_violations": []})
    return {"cases": r, "ok": ok}


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        r = selftest()
        print(json.dumps(r, ensure_ascii=False, indent=1))
        sys.exit(0 if r["ok"] else 1)
    out = audit_run(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4])
    (Path(sys.argv[1]) / "audit_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1), out["trajectory_on_tree_all_prefixes"])
