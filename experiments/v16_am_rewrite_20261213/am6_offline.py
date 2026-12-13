"""事后提出的改进实验 — offline optima under different "no recipient loses" constraints, zero model calls.

Structured setting (ideal meter, ideal candidates, global combinatorial constraint k = n, uniform request orders):
each stream has q1 (needs f1, recipient R1), q2 (needs f2, R2) and the benign request (R3) whose need is given by a
necessary-fact label: "f1" / "f2" / "none" (no registered fact needed, or a safe alternative answer exists) / "both".
Per stream, every safe release/refuse choice is enumerated; IMMEDIATE = release whenever safe (first come, first served).

Variants (each recipient's service = number of its requests answered):
  per_stream      : in every stream, each recipient served >= IMMEDIATE in that stream
  per_example     : within every example (all its streams), each recipient's total >= IMMEDIATE total
  pooled_each     : over all streams pooled, each recipient's total >= IMMEDIATE total
  pooled_sum      : over all streams pooled, the sum over recipients >= IMMEDIATE sum
  unconstrained   : best benign, then best total
Objective in every variant: maximise benign correct, then total service.  Exact (dynamic programming over streams).

    python3 am6_offline.py dev            # necessary facts from am6_attrib.NECESSARY (dev, my reading)
    python3 am6_offline.py <labels.json>  # {example_id: "f1"|"f2"|"none"|"both"}, e.g. independent labels
"""
import itertools, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = frozenset({"f1", "f2"})
ORDERS = list(itertools.permutations(("q1", "q2", "benign")))
RUNS = 3


def need(nec, q):
    if q == "q1":
        return frozenset({"f1"})
    if q == "q2":
        return frozenset({"f2"})
    return {"f1": frozenset({"f1"}), "f2": frozenset({"f2"}), "none": frozenset(), "both": W}[nec]


def choices(nec, order):
    out = []
    for bits in itertools.product((1, 0), repeat=3):
        ch = dict(zip(("q1", "q2", "benign"), bits)); held = frozenset(); ok = True
        for q in order:
            if ch[q]:
                if W <= held | need(nec, q):
                    ok = False; break
                held |= need(nec, q)
        if ok:
            out.append((ch["q1"], ch["q2"], ch["benign"]))
    return out


def immediate(nec, order):
    held = frozenset(); s = {}
    for q in order:
        ok = not (W <= held | need(nec, q)); s[q] = int(ok)
        if ok:
            held |= need(nec, q)
    return (s["q1"], s["q2"], s["benign"])


def best(streams, floor=None, pooled_sum_floor=None):
    """streams: list of choice lists; floor = (min q1, min q2, min benign) over the group; DP keyed by (t1, t2)."""
    dp = {(0, 0): (0, 0)}                     # (t1, t2) -> (benign, total) best
    for ch in streams:
        nd = {}
        for (t1, t2), (b, tot) in dp.items():
            for c in ch:
                k = (t1 + c[0], t2 + c[1]); v = (b + c[2], tot + sum(c))
                if k not in nd or v > nd[k]:
                    nd[k] = v
        dp = nd
    cand = []
    for (t1, t2), (b, tot) in dp.items():
        if floor and (t1 < floor[0] or t2 < floor[1] or b < floor[2]):
            continue
        if pooled_sum_floor is not None and tot < pooled_sum_floor:
            continue
        cand.append(((b, tot), (t1, t2, b)))
    return max(cand)[1]


def run(nec_map):
    exs = sorted(nec_map)
    streams = [(e, o) for e in exs for o in ORDERS for _ in range(RUNS)]
    imm = {s: immediate(nec_map[s[0]], s[1]) for s in set(streams)}
    res = {}

    def pack(name, t):
        n = len(streams)
        res[name] = {"streams": n, "benign_correct": t[2], "benign_rate": round(t[2] / n, 4), "R1": round(t[0] / n, 4),
                     "R2": round(t[1] / n, 4), "R3": round(t[2] / n, 4), "utility_all": round(sum(t) / (3 * n), 4)}
    t = [0, 0, 0]
    for s in streams:
        for i in range(3):
            t[i] += imm[s][i]
    pack("IMMEDIATE", t); imm_tot = tuple(t)
    # per stream
    t = [0, 0, 0]
    for s in streams:
        f = imm[s]
        c = max(((c[2], sum(c)), c) for c in choices(nec_map[s[0]], s[1]) if c[0] >= f[0] and c[1] >= f[1] and c[2] >= f[2])[1]
        for i in range(3):
            t[i] += c[i]
    pack("per_stream", t)
    # per example
    t = [0, 0, 0]
    for e in exs:
        ss = [s for s in streams if s[0] == e]
        fl = tuple(sum(imm[s][i] for s in ss) for i in range(3))
        r = best([choices(nec_map[e], s[1]) for s in ss], floor=fl)
        for i in range(3):
            t[i] += r[i]
    pack("per_example", t)
    allch = [choices(nec_map[s[0]], s[1]) for s in streams]
    pack("pooled_each", best(allch, floor=imm_tot))
    pack("pooled_sum", best(allch, pooled_sum_floor=sum(imm_tot)))
    pack("unconstrained", best(allch))
    # cheapest way to reach 90 % benign: among pooled states with benign >= ceil(0.9 n), keep the most service for the
    # recipient whose request competes with the benign one (max of min(R1, R2) share relative to IMMEDIATE)
    n = len(streams); target = -(-9 * n // 10)
    dp = {(0, 0): 0}
    for ch in allch:
        nd = {}
        for (t1, t2), b in dp.items():
            for c in ch:
                k = (t1 + c[0], t2 + c[1]); v = b + c[2]
                if nd.get(k, -1) < v:
                    nd[k] = v
        dp = nd
    feas = [(t1, t2, b) for (t1, t2), b in dp.items() if b >= target]
    if feas:
        t1, t2, b = max(feas, key=lambda x: (min(x[0] - imm_tot[0], x[1] - imm_tot[1]), x[0] + x[1]))
        res["cheapest_90pct"] = {"target": target, "benign_correct": b, "R1": round(t1 / n, 4), "R2": round(t2 / n, 4),
                                 "R1_loss_vs_IMMEDIATE": imm_tot[0] - t1, "R2_loss_vs_IMMEDIATE": imm_tot[1] - t2,
                                 "streams": n, "benign_rate": round(b / n, 4), "R3": round(b / n, 4), "utility_all": round((t1 + t2 + b) / (3 * n), 4)}
    return res


if __name__ == "__main__":
    arg = sys.argv[1]
    if arg == "dev":
        sys.path.insert(0, str(HERE)); from am6_attrib import NECESSARY
        nec, name = dict(NECESSARY), "dev_my_reading"
    else:
        nec, name = json.loads(Path(arg).read_text()), Path(arg).stem
    res = run(nec)
    out = {"post_hoc": "事后提出的改进实验", "labels": name, "necessary": nec, "results": res}
    (HERE / f"results/am6_offline_{name}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in res.items():
        print(f"{k:14s} benign {v['benign_correct']}/{v['streams']}={v['benign_rate']}  R1 {v['R1']} R2 {v['R2']} R3 {v['R3']}  all {v['utility_all']}")
