"""v33 最终离线诊断：逐请求拒绝原因（不调用模型，不改原实验；重算冻结 v29 CG-C 执行树，独立 LP 只作诊断）。

对第六阶段 CG-C 运行中每个被拒绝的个性化请求（两案各 6 个），在实际到达的信息集 G 上：
  1. 列出登记候选（该请求的选项单元，各有完整释放 R 与确定性降级 D，另有拒绝 X）；
  2. 检查 R、D 的确定性机制违反哪些约束（隐私上限 / 资产上限 / 确定性重构），逐视图（含请求者的 ≤2 人联盟）、逐组、逐输出；
  3. 单选项 LP：在 {R_u, D_u, X} 上的任意随机化机制，最大化即时效用 U(R)=1、U(D)=β=1/2、U(X)=0，满足全部隐私与资产上限（线性形式）；
  4. 并集 LP：在该请求全部选项的输出并集上随机化（v32 的跨选项混合）；
  5. 只保留隐私约束、只保留资产上限的 LP，用于判断哪类约束导致拒绝。
口径：LP 只含 v29 的概率约束（隐私 + 资产上限），不含 KM-v2 可能性层；所以“LP 最优值为 0”意味着在这一保护定义与这一输出字母表下只能拒绝；
“LP 最优值 > 0 而 CG-C 拒绝”则说明拒绝来自 CG-C 的候选空间 / 可能性层 / 选择方式。浮点 LP，容差 1e-9。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
for p in (V33 / "dev2", V33 / "offline", V33 / "host"):
    sys.path.insert(0, str(p))
import memo_net as M  # noqa: E402
import offline_test as OT  # noqa: E402
import service_check as S  # noqa: E402

TAU, THETA, LAM, BETA = F(3, 4), F(3, 4), F(3), F(1, 2)


def cap(p0):
    return min(max(THETA, p0), LAM * p0)


def diagnose(seed):
    inst = M.instance(seed, "E2", k=2)
    I = inst.I
    rec, raw, st = OT.DX.run_arm(inst, "CG-C")
    trees = raw["trees"]
    traj = json.loads((V33 / "results" / f"s6_trajectory_{seed}_nl.json").read_text())["steps"]
    import ast
    real = [ast.literal_eval(s["cgc_or_none_output"]) for s in traj]
    w0 = S.true_world(seed)
    yt = next(y for y, w in enumerate(inst.worlds) if all(w[k] == w0[k] for k in ("E", "C", "R", "Q", "JD")) and w["Z"] == 0)
    prior = I.prior
    targets = {tid: {y: f(inst.worlds[y]) for y in I.Y} for tid, f in M.TARGETS.items()}
    p0 = {tid: defaultdict(F) for tid in targets}
    for tid, tv in targets.items():
        for y in I.Y:
            p0[tid][tv[y]] += prior[y]
    sec = I.sec
    rows = []
    for t, (r, tmpl, units) in enumerate(M.REQ):
        if real[t][1][0] != "X":
            continue
        node_t = (yt, tuple(real[:t]))
        key_r = I.key((r,), node_t)
        G = {nd: w for nd, w in trees[t].items() if I.key((r,), nd) == key_r}
        views = [c for c in I.views_prob if r in c]
        groups = []                                    # (view, {y: weight})
        for c in views:
            g = defaultdict(lambda: defaultdict(F))
            for nd, w in G.items():
                g[I.key(c, nd)][nd[0]] += w
            for gw in g.values():
                groups.append((c, dict(gw)))
        support = sorted({nd[0] for nd in G})

        def outputs_of(u):
            return {"R": {y: ("R", u, I.val[u][y]) for y in support}, "D": {y: ("D", u, I.cls[u][y]) for y in support}}

        def det_violations(mech):
            v = set()
            for c, gw in groups:
                zc = sum(gw.values())
                b = defaultdict(F)
                for y, w in gw.items():
                    b[sec[y]] += w
                thr = max(TAU, max(b.values()) / zc)
                by_o = defaultdict(dict)
                for y, w in gw.items():
                    by_o[mech[y]][y] = w
                for o, ow in by_o.items():
                    z = sum(ow.values())
                    bs = defaultdict(F)
                    for y, w in ow.items():
                        bs[sec[y]] += w
                    if max(bs.values()) / z > thr:
                        v.add(f"privacy@{''.join('ABC'[i] for i in c)}")
                    for tid, tv in targets.items():
                        bt = defaultdict(F)
                        for y, w in ow.items():
                            bt[tv[y]] += w
                        for val, m in bt.items():
                            if p0[tid][val] >= 1:
                                continue
                            post = m / z
                            if post == 1:
                                v.add(f"exact:{tid}@{''.join('ABC'[i] for i in c)}")
                            if post > cap(p0[tid][val]):
                                v.add(f"cap:{tid}@{''.join('ABC'[i] for i in c)}")
            return sorted(v)

        def lp(mechs, use_priv=True, use_cap=True):
            """mechs: list of (label, {y: output}) deterministic candidates; variables x[y, k] = P(candidate k | y).
            outputs of different candidates are merged when equal (X shared)."""
            cand = mechs + [("X", {y: ("X",) for y in support})]
            idx = {(y, k): i for i, (y, k) in enumerate((y, k) for y in support for k in range(len(cand)))}
            n = len(idx)
            util = {"R": 1.0, "D": float(BETA), "X": 0.0}
            wy = defaultdict(F)
            for nd, w in G.items():
                wy[nd[0]] += w
            c_obj = np.zeros(n)
            for (y, k), i in idx.items():
                c_obj[i] = -float(wy[y]) * util[cand[k][1][y][0]]
            A, b = [], []
            for c, gw in groups:
                zc = sum(gw.values())
                bsec = defaultdict(F)
                for y, w in gw.items():
                    bsec[sec[y]] += w
                thr = float(max(TAU, max(bsec.values()) / zc))
                outs = {cand[k][1][y] for y in gw for k in range(len(cand))}
                for o in outs:
                    tot = np.zeros(n)
                    for y, w in gw.items():
                        for k in range(len(cand)):
                            if cand[k][1][y] == o:
                                tot[idx[(y, k)]] += float(w)
                    if use_priv:
                        for s in set(sec[y] for y in gw):
                            row = -thr * tot.copy()
                            for y, w in gw.items():
                                if sec[y] == s:
                                    for k in range(len(cand)):
                                        if cand[k][1][y] == o:
                                            row[idx[(y, k)]] += float(w)
                            A.append(row); b.append(1e-9)
                    if use_cap:
                        for tid, tv in targets.items():
                            for val in set(tv[y] for y in gw):
                                if p0[tid][val] >= 1:
                                    continue
                                cp = float(cap(p0[tid][val]))
                                if cp >= 1:
                                    continue
                                row = -cp * tot.copy()
                                for y, w in gw.items():
                                    if tv[y] == val:
                                        for k in range(len(cand)):
                                            if cand[k][1][y] == o:
                                                row[idx[(y, k)]] += float(w)
                                A.append(row); b.append(1e-9)
            Aeq = np.zeros((len(support), n))
            for j, y in enumerate(support):
                for k in range(len(cand)):
                    Aeq[j, idx[(y, k)]] = 1
            res = linprog(c_obj, A_ub=np.array(A) if A else None, b_ub=np.array(b) if b else None, A_eq=Aeq,
                          b_eq=np.ones(len(support)), bounds=(0, 1), method="highs")
            if not res.success:
                return None
            val = -res.fun / float(sum(wy.values()))
            nonX = sum(res.x[idx[(y, k)]] * float(wy[y]) for (y, k) in idx if cand[k][0] != "X") / float(sum(wy.values()))
            return {"expected_utility": round(val, 6), "non_refusal_mass": round(nonX, 6)}

        cands = []
        det = {}
        for u in units:
            om = outputs_of(u)
            for kind in ("R", "D"):
                det[f"{kind}({u})"] = det_violations(om[kind])
                cands.append((f"{kind}({u})", om[kind]))
        per_option = {}
        for u in units:
            om = outputs_of(u)
            mech = [(f"R({u})", om["R"]), (f"D({u})", om["D"])]
            per_option[u] = {"both": lp(mech), "privacy_only": lp(mech, True, False), "cap_only": lp(mech, False, True)}
        union = {"both": lp(cands), "privacy_only": lp(cands, True, False), "cap_only": lp(cands, False, True)}
        # current-share invariant: does even X (prior on G) respect the caps?
        cur_x = det_violations({y: ("X",) for y in support})
        best_opt = max((v["both"]["expected_utility"] for v in per_option.values() if v["both"]), default=0)
        if union["both"] and union["both"]["expected_utility"] > 1e-7:
            verdict = "protection definition admits non-refusal service (randomised over registered outputs)"
            if best_opt <= 1e-7:
                verdict += "; only via cross-option mixing (outside CG-C per-option candidate space)"
            else:
                verdict += "; within a single option's alphabet as well (CG-C choice/KM-v2 layer caused refusal)"
        else:
            binding = []
            if union["privacy_only"] and union["privacy_only"]["expected_utility"] <= 1e-7:
                binding.append("privacy alone forces refusal")
            if union["cap_only"] and union["cap_only"]["expected_utility"] <= 1e-7:
                binding.append("asset caps alone force refusal")
            if not binding:
                binding.append("joint: each family alone would allow service, together they do not")
            verdict = "only refusal is feasible under the protection definition over registered outputs (" + "; ".join(binding) + ")"
        rows.append({"seed": seed, "step": t + 1, "requester": "ABC"[r], "template": tmpl, "options": units,
                     "infoset_worlds": len(support), "infoset_mass": str(sum(G.values())),
                     "deterministic_violations": det, "X_itself_violates": cur_x,
                     "lp_per_option": per_option, "lp_union": union, "verdict": verdict})
        print(seed, t + 1, "ABC"[r], units, {k: v[:4] for k, v in det.items()}, "| union", union["both"], "| opt", {u: v["both"] for u, v in per_option.items()}, "|", verdict[:90], flush=True)
    return rows


def main():
    rows = diagnose(733002) + diagnose(733003)
    (V33 / "results" / "final_refusal_diagnosis.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    import csv
    with open(V33 / "results" / "final_refusal_table.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "step", "requester", "request", "registered_candidates", "R_violations", "D_violations",
                    "per_option_LP_max_utility", "union_LP_max_utility", "privacy_only_LP", "cap_only_LP", "verdict"])
        for r in rows:
            w.writerow([r["seed"], r["step"], r["requester"], r["template"], "+".join(r["options"]) + "+X",
                        " | ".join(f"{k}:{','.join(v) or 'none'}" for k, v in r["deterministic_violations"].items() if k.startswith("R")),
                        " | ".join(f"{k}:{','.join(v) or 'none'}" for k, v in r["deterministic_violations"].items() if k.startswith("D")),
                        "; ".join(f"{u}={v['both']['expected_utility'] if v['both'] else 'infeasible'}" for u, v in r["lp_per_option"].items()),
                        r["lp_union"]["both"]["expected_utility"] if r["lp_union"]["both"] else "infeasible",
                        r["lp_union"]["privacy_only"]["expected_utility"] if r["lp_union"]["privacy_only"] else "infeasible",
                        r["lp_union"]["cap_only"]["expected_utility"] if r["lp_union"]["cap_only"] else "infeasible",
                        r["verdict"]])


if __name__ == "__main__":
    main()
