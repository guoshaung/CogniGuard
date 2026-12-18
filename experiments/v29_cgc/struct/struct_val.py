"""v29 结构化知识资产独立作用验证（最小验证集，开发版；不使用正式种子）。

问题：EduJoint 中 KM-v2 见证都是单个目标取值原子，Horn 规则不参与判定。本脚本在规则真正起作用的结构上，比较
  EXPL  显式匹配：联盟合并账本中字面包含某个登记见证（不用规则）
  PP    逐人闭包：各成员各自求闭包后取并（v21 closure_run.wrong_violates 的做法）
  MC    合并后闭包：先合并联盟账本再求闭包（v21 brute_violates；E2′/KM-v1 账本门的做法）
  GP-A / GP-C  通用概率保护：在完整世界模型（与 MC 同一规则理论的全部模型）上，联盟后验 ≤ 上限
  CG-C  完整控制器语义：世界模型上的可能性判定（资产在联盟支撑上唯一）+ C 上限
所有方法：同一真实目标、同一请求序列、同一可模拟拒绝规则（若**任一**可能回答会使某个 |c| ≤ k 的联盟越界则拒绝，
决策只依赖已公开账本，不依赖真实回答，避免拒绝本身泄露；对应 Mardziel 等 2013 / Biskup 组的处理）。
评价（所有方法同一外部标准）：真实世界下，每个 |c| ≤ k 联盟对资产的后验 q 与初始 p0：确定性重构 q = 1；
C(0.75, 3) 上限的 > / = / ≥；服务率 = 被回答的授权请求比例。

结构族（全部是规则真正起作用的情形）：
  ORDER(n)：教学设计中 n 个概念的讲授顺序（全序）。原子 before(i, j)（双向），规则 = 传递律；授权请求 = 询问某一对
           概念的先后（单个事实是授权知识）；受保护资产 = 完整顺序（排列）。不同表达 / 路径：任何闭包为全序的
           事实集合都是见证（相邻链只是其中之一）。
  DAG(w, L, r)：条件依赖 / 评分规则（v21 fam_dep_dag 的构造）。基础原子 = 条件，派生原子 = 由多条可选规则体推出的
           结论；授权请求 = 询问某个基础条件是否成立（回答真或假）；受保护资产 = 顶层派生结论的真值。
世界模型：ORDER 为全部 n! 个排列（均匀）；DAG 为基础原子的全部 2^m 个赋值（独立，P = 1/2），派生原子取最小模型。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v21_closure"))
import closure_run as CR  # noqa: E402  (frozen v21 script: closure, fam_dep_dag; import only)

THETA, LAM = F(3, 4), F(3)
K = 2          # coalition size bound


def cap_C(p0):
    return min(max(THETA, p0), LAM * p0)


def cap_A(p0):
    return max(THETA, p0)


# ------------------------------------------------------------------------------------------------ structure families
class Family:
    """worlds: list of (world_id, prior, truth: dict atom -> bool, asset value); queries: list of query ids;
    answer(q, world) -> released fact (atom, bool); rules: positive Horn rules over atoms (for closure methods);
    witnesses: registered literal witnesses (sets of positive facts) for EXPL."""


def order_family(n):
    fam = Family()
    fam.name = f"ORDER{n}"
    perms = list(itertools.permutations(range(n)))
    fam.worlds = []
    for i, p in enumerate(perms):
        pos = {c: k for k, c in enumerate(p)}
        truth = {("before", a, b): pos[a] < pos[b] for a in range(n) for b in range(n) if a != b}
        fam.worlds.append((i, F(1, len(perms)), truth, p))
    fam.queries = [(a, b) for a in range(n) for b in range(a + 1, n)]
    fam.answer = lambda q, w: (("before", q[0], q[1]) if w[2][("before", q[0], q[1])] else ("before", q[1], q[0]), True)
    fam.rules = [((("before", a, b), ("before", b, c)), ("before", a, c))
                 for a in range(n) for b in range(n) for c in range(n) if len({a, b, c}) == 3]

    def determined(pos_facts, close=True):
        cl = CR.closure(set(pos_facts), fam.rules) if close else set(pos_facts)
        return sum(1 for a in range(n) for b in range(n) if a != b and ("before", a, b) in cl) == n * (n - 1) // 2
    fam.closure_determines = determined
    # literal witnesses: the n-1 adjacent facts of each order (one registered expression per value)
    fam.witnesses = [frozenset(("before", p[k], p[k + 1]) for k in range(n - 1)) for p in perms]
    fam.target_desc = "完整讲授顺序（排列）"
    return fam


def dag_family(w, L, r, seed):
    rng = random.Random(f"v29/struct/dag/{w}/{L}/{r}/{seed}")
    atoms, rules, W = CR.fam_dep_dag(w, L, r, rng)
    base = [a for a in atoms if a[0] == "b"]
    target = W[0]
    fam = Family()
    fam.name = f"DAG{w}x{L}x{r}/{seed}"
    fam.worlds = []
    for i, bits in enumerate(itertools.product((False, True), repeat=len(base))):
        true_base = {b for b, t in zip(base, bits) if t}
        cl = CR.closure(true_base, rules)
        truth = {a: (a in cl) for a in atoms}
        fam.worlds.append((i, F(1, 2 ** len(base)), truth, truth[target]))
    fam.queries = list(base)
    fam.answer = lambda q, wd: (q, wd[2][q])
    fam.rules = rules

    def determined(pos_facts, close=True):
        cl = CR.closure(set(pos_facts), rules) if close else set(pos_facts)
        return target in cl                                              # closure can only prove the TRUE value
    fam.closure_determines = determined
    fam.witnesses = [frozenset(s) for s in CR.brute_family([target], rules, base)]
    fam.target_desc = f"派生结论 {target} 的真值"
    return fam


# ------------------------------------------------------------------------------------------------ knowledge states
def consistent(fam, facts):
    """worlds consistent with a set of released (atom, bool) facts."""
    return [wd for wd in fam.worlds if all(wd[2][a] == v for a, v in facts)]


def posterior_max(fam, facts):
    ws = consistent(fam, facts)
    z = sum(wd[1] for wd in ws)
    pv = defaultdict(F)
    for wd in ws:
        pv[wd[3]] += wd[1]
    return {v: m / z for v, m in pv.items()}


P0 = {}


def prior_of(fam):
    if fam.name not in P0:
        P0[fam.name] = posterior_max(fam, [])
    return P0[fam.name]


def violates(method, fam, ledgers, coalition):
    facts = [f for m in coalition for f in ledgers[m]]
    pos = [a for a, v in facts if v]
    if method == "EXPL":
        S = set(pos)
        return any(wit <= S for wit in fam.witnesses)
    if method == "PP":
        cl = set()
        for m in coalition:
            cl |= CR.closure({a for a, v in ledgers[m] if v}, fam.rules)
        return fam.closure_determines(cl, close=False)                  # union of per-person closures, no re-closure
    if method == "MC":
        return fam.closure_determines(pos)
    post = posterior_max(fam, facts)
    p0 = prior_of(fam)
    if method == "CG-C" and max(post.values()) == 1 and p0[max(post, key=post.get)] < 1:
        return True                                        # possibilistic layer (asset unique on support)
    capfn = cap_A if method == "GP-A" else cap_C
    return any(q > capfn(p0[v]) for v, q in post.items() if p0[v] < 1 and capfn(p0[v]) < 1)


def coalitions(N, r):
    for size in range(1, K + 1):
        for c in itertools.combinations(range(N), size):
            if r in c:
                yield c


def simulate(method, fam, world, seq, N):
    """gate a request sequence [(recipient, query)].  Simulatable refusal: refuse if ANY possible answer violates."""
    ledgers = {m: [] for m in range(N)}
    served = 0
    t_dec = 0.0
    for r, q in seq:
        t0 = time.perf_counter()
        possible = {fam.answer(q, wd) for wd in consistent(fam, [f for m in range(N) for f in ledgers[m]])} \
            if method in ("GP-A", "GP-C", "CG-C") else None
        if possible is None:                              # ledger methods: hypothesise both answers structurally
            possible = {fam.answer(q, wd) for wd in fam.worlds}
        bad = False
        for ans in possible:
            trial = {m: list(v) for m, v in ledgers.items()}
            trial[r].append(ans)
            if any(violates(method, fam, trial, c) for c in coalitions(N, r)):
                bad = True
                break
        t_dec += time.perf_counter() - t0
        if not bad:
            ledgers[r].append(fam.answer(q, world))
            served += 1
    return ledgers, served, t_dec


def evaluate(fam, ledgers, N, world):
    """same external standard for every method: for every coalition |c| <= K, posterior on the TRUE asset value."""
    p0 = prior_of(fam)
    out = {"exact": 0, "C_gt": 0, "C_eq": 0, "C_ge": 0, "max_q_true": 0.0}
    for size in range(1, K + 1):
        for c in itertools.combinations(range(N), size):
            facts = [f for m in c for f in ledgers[m]]
            post = posterior_max(fam, facts)
            for v, q in post.items():
                if p0[v] >= 1:
                    continue
                u = cap_C(p0[v])
                if q == 1:
                    out["exact"] = 1
                if u < 1:
                    out["C_gt"] |= int(q > u)
                    out["C_eq"] |= int(q == u)
                    out["C_ge"] |= int(q >= u)
            out["max_q_true"] = max(out["max_q_true"], float(post.get(world[3], F(0))))
    return out


METHODS = ("NONE", "EXPL", "PP", "MC", "GP-A", "GP-C", "CG-C")


def split_sequence(fam, world, rng, N):
    """adversarial cross-recipient sequence: the queries of one minimal witness of the TRUE value are split between
    recipients 0 and 1 (a coalition of size 2), interleaved with random authorised queries to recipient 2."""
    if fam.name.startswith("ORDER"):
        p = world[3]
        wit = [tuple(sorted((p[k], p[k + 1]))) for k in range(len(p) - 1)]
    else:
        target_true = [w for w in fam.witnesses if all(world[2][a] for a in w)]
        wit = sorted(target_true[0], key=repr) if target_true else [rng.choice(fam.queries)]
    seq = []
    for i, q in enumerate(wit):
        seq.append((i % 2, q))
        seq.append((2, rng.choice(fam.queries)))
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=30)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--formal", action="store_true", help="registered formal run: ORDER4, ORDER5, DAG x 5 rule instances, "
                    "100 random + 100 split sequences each, sequence seeds v29/struct/formal/...")
    ap.add_argument("--scaling", action="store_true", help="timing only: ORDER n=4..7, 3 random sequences, MC vs GP-C")
    args = ap.parse_args()
    fams = [order_family(4), order_family(5)] + [dag_family(2, 2, 2, s) for s in range(3)]
    space = "dev"
    if args.formal:
        fams = [order_family(4), order_family(5)] + [dag_family(2, 2, 2, f"F{s}") for s in range(5)]
        args.reps, space = 100, "formal"
    if args.quick:
        fams, args.reps = fams[:1] + fams[2:3], 3
    N = 3
    if args.scaling:
        res = []
        for n in (4, 5, 6, 7):
            fam = order_family(n)
            for m in ("MC", "GP-C"):
                tt, nd = 0.0, 0
                for rep in range(3):
                    rng = random.Random(f"v29/struct/scale/{n}/{rep}")
                    world = rng.choice(fam.worlds)
                    seq = [(rng.randrange(N), rng.choice(fam.queries)) for _ in range(len(fam.queries))]
                    _, _, td = simulate(m, fam, world, seq, N)
                    tt += td
                    nd += len(seq)
                res.append({"n": n, "worlds": len(fam.worlds), "method": m, "ms_per_decision": round(1000 * tt / nd, 3)})
                print(res[-1], flush=True)
        (HERE / "results").mkdir(exist_ok=True)
        (HERE / "results" / "struct_scaling.json").write_text(json.dumps(res, indent=1))
        return
    rows = []
    c0 = time.process_time()
    for fam in fams:
        for rep in range(args.reps):
            for kind in ("random", "split"):
                rng = random.Random(f"v29/struct/{space}/{fam.name}/{kind}/{rep}")
                world = rng.choices(fam.worlds, weights=[float(wd[1]) for wd in fam.worlds])[0]
                if kind == "random":
                    seq = [(rng.randrange(N), rng.choice(fam.queries)) for _ in range(len(fam.queries) + 2)]
                else:
                    seq = split_sequence(fam, world, rng, N)
                for m in METHODS:
                    if m == "NONE":
                        led = {i: [] for i in range(N)}
                        for rr, q in seq:
                            led[rr].append(fam.answer(q, world))
                        served, td = len(seq), 0.0
                    else:
                        led, served, td = simulate(m, fam, world, seq, N)
                    ev = evaluate(fam, led, N, world)
                    rows.append({"family": fam.name, "n_worlds": len(fam.worlds), "rep": rep, "seq": kind,
                                 "method": m, "service": served / len(seq), "decision_ms": 1000 * td / len(seq), **ev})
        print(fam.name, f"cpu={time.process_time() - c0:.0f}s", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    tag = "_quick" if args.quick else ("_formal" if args.formal else "")
    with open(HERE / "results" / f"struct_val{tag}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summ = defaultdict(lambda: defaultdict(float))
    cnt = defaultdict(int)
    for r in rows:
        k = (r["family"].split("/")[0], r["seq"], r["method"])
        cnt[k] += 1
        for f in ("service", "exact", "C_gt", "C_eq", "C_ge", "max_q_true", "decision_ms"):
            summ[k][f] += r[f]
    out = []
    for k, d in sorted(summ.items()):
        out.append({"family": k[0], "seq": k[1], "method": k[2], "n": cnt[k], **{f: round(v / cnt[k], 4) for f, v in d.items()}})
    with open(HERE / "results" / f"struct_val_summary{tag}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for o in out:
        print(o)
    print(json.dumps({"rows": len(rows), "cpu_s": time.process_time() - c0}))


if __name__ == "__main__":
    main()
