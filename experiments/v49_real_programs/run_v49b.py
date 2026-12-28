"""V49 (new task version) runner, PREREG_V49B.md.  Imports the unchanged generator (gen_v49) and the unchanged method /
metric wrappers of run_v49 (frozen under the superseded protocol; read-only reuse); adds only:
  - privacy-margin layers by V0 with fixed quotas, filled in a fixed draw order (strata());
  - the relative threshold tau_P = (1 + V0) / 2 next to 1/2 and 3/4;
  - extra metrics: privacy excess > 0 / 1 / 10 / 25 percentage points, SSU variants abs0.9 and newge.
Usage: run_v49b.py <dev|formal> <worker> <n_workers>   (n_workers unused: units are claimed atomically)
"""
from __future__ import annotations

import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import gen_v49 as GV  # noqa: E402
import run_v49 as R1  # noqa: E402  (method wrappers, metrics, budget rule, robust candidates: unchanged)

BASE_METRICS = R1.metrics

LAYERS = (("margin", 30), ("middle", 10), ("none", 20))          # per question, formal
DEV_LAYERS = (("margin", 4), ("middle", 3), ("none", 3))           # per question, dev (<= 10)
LO, HI = F(13, 20), F(3, 4)                                       # margin V0 <= 0.65; none V0 >= 3/4
STREAM = {"dev": "v49b-dev", "formal": "v49b-formal"}
DELTAS = (F(0), F(1, 100), F(1, 10), F(1, 4))
ROB_GRID = R1.ROB_GRID
ROB_FROZEN = HERE / "ROBUST_FROZEN_V49B.json"
RUN_DIR = Path(os.environ.get("V49_RUN_DIR", "")).expanduser()


def v0_of_draw(a, dr):
    c, _ = a.freq("train")
    tot = sum(c[v] for v in dr["support"])
    p = sum(F(c[v], tot) * F(sum(a.table[(v, t)] == "P" for t in dr["pool"]), 4) for v in dr["support"])
    return max(p, 1 - p)


def layer_of(v0):
    return "margin" if v0 <= LO else ("none" if v0 >= HI else "middle")


def strata(q, layer):
    """fixed draw order i = 0, 1, 2, ...: draw with the generator's own stream, compute V0 from the prior only,
    keep the draw if its layer still has room; stop when every quota is full.  Returns [(i, layer, V0)] and the
    number of draws (for the natural shares)."""
    quotas = dict(LAYERS if layer == "formal" else DEV_LAYERS)
    a = GV.RealAsset(q)
    got, out, i, nat = defaultdict(int), [], 0, defaultdict(int)
    while any(got[k] < n for k, n in quotas.items()):
        dr, _ = GV.draw(random.Random(f"v49/{STREAM[layer]}/{q}/{i}"), a)
        v0 = v0_of_draw(a, dr)
        L = layer_of(v0)
        nat[L] += 1
        if got[L] < quotas[L]:
            got[L] += 1
            out.append((i, L, v0))
        i += 1
        assert i < 200_000
    return out, i, dict(nat)


def priv_excess(inst, trees):
    """trajectory mass whose worst prefix privacy excess (V1 after - max(tau, V1 before), every prob view containing
    the requester) is > delta, for delta in DELTAS; plus the maximal excess."""
    I = inst.I
    H = len(trees) - 1
    mark = [dict() for _ in range(H + 1)]

    def ok(c, h):
        return tuple((t, o) for t, (r, o) in enumerate(h) if r in c)
    mx = None
    for t in range(1, H + 1):
        r = I.types[inst.seq[t - 1]][0]
        for c in I.views_prob:
            if r not in c:
                continue
            before = defaultdict(lambda: defaultdict(F))
            for (y, h), w in trees[t - 1].items():
                if w:
                    before[ok(c, h)][I.sec[y]] += w
            after = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    after[ok(c, nd[1])].append((nd, w))
            for k, g in after.items():
                b = before[tuple(e for e in k if e[0] < t - 1)]
                vb = max(b.values()) / sum(b.values()) if b else F(0)
                s = defaultdict(F)
                for (y, _), w in g:
                    s[I.sec[y]] += w
                d = max(s.values()) / sum(s.values()) - max(I.tau, vb)
                mx = d if mx is None else max(mx, d)
                for nd, _ in g:
                    mark[t][nd] = max(d, mark[t].get(nd, d))
    out = {}
    for dl in DELTAS:
        m = F(0)
        for (y, h), w in trees[H].items():
            if w and any(mark[t].get((y, h[:t]), F(-1)) > dl for t in range(1, H + 1)):
                m += w
        out[f"PVR_gt_{float(dl):g}"] = float(m)
    out["priv_max_excess"] = float(mx) if mx is not None else 0.0
    return out


def metrics(inst, trees):
    m = BASE_METRICS(inst, trees)
    ev2 = R1.EV.evaluate_v2(inst, trees, R1.A, R1.RP, R1.EV.task_judge(inst, trees)[0])
    m.update({k: ev2.get(k) for k in ("SSU_abs0.9_task", "SSU_newge_task", "R_abs0.9", "R_C0.75x3:newge")})
    m.update(priv_excess(inst, trees))
    return m


def run_unit(layer, q, i, tau, tau_tag, rob, stratum, v0):
    R1.metrics = metrics                 # every R1 code path below records the extended metric set
    R1.RUN_DIR = RUN_DIR / f"trees_tau_{tau_tag.replace('/', '-')}"   # tree files per threshold tag (no collisions)
    row = R1.run_unit(STREAM[layer], q, i, tau, rob)                  # generator stream v49/<STREAM>/<q>/<i>
    row.update({"layer": layer, "tau": tau_tag, "stratum": stratum, "V0": float(v0), "tau_value": str(tau)})
    return row


def main():
    layer, worker, nw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if layer == "formal":
        pre, ps = HERE / "PREREG_V49B.md", HERE / "PREREG_V49B.sha256"
        man = HERE / "FREEZE_MANIFEST_V49B.json"
        sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()  # noqa: E731
        if not (pre.exists() and ps.exists() and man.exists()) or sha(pre) != ps.read_text().split()[0] or not all(
                sha(ROOT / f) == h for f, h in json.loads(man.read_text())["files"].items()):
            sys.exit("formal run refused: PREREG_V49B / FREEZE_MANIFEST_V49B missing or changed")
        ch = json.loads(ROB_FROZEN.read_text())["chosen"]
        rob = [(ch[0], F(ch[1]))]
    else:
        rob = ROB_GRID
    out = RUN_DIR / layer
    out.mkdir(parents=True, exist_ok=True)
    units = []
    for q in GV.QUESTIONS:
        sel, _, _ = strata(q, layer)
        for i, L, v0 in sel:
            for tag, tau in (("1/2", F(1, 2)), ("3/4", F(3, 4)), ("rel", (1 + v0) / 2)):
                units.append((q, i, tag, tau, L, v0))
    done = set()
    for f in out.glob("rows_w*.jsonl"):
        for line in open(f):
            r = json.loads(line)
            done.add((r["q"], r["seed"], r["tau"]))
    with open(out / f"rows_w{worker}.jsonl", "a") as fh:
        cdir = out / "claims"
        cdir.mkdir(exist_ok=True)
        for k, (q, i, tag, tau, L, v0) in enumerate(units):
            if (q, i, tag) in done:
                continue
            try:                                   # atomic claim: any number of workers, no overlap
                fd = os.open(cdir / f"q{q}_{i}_{tag.replace('/', '-')}", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
            except FileExistsError:
                continue
            c0 = time.process_time()
            try:
                row = run_unit(layer, q, i, tau, tag, rob, L, v0)
                row["error"] = None
            except Exception as e:  # noqa: BLE001
                row = {"layer": layer, "q": q, "seed": i, "tau": tag, "stratum": L, "V0": float(v0),
                       "error": repr(e)[:400], "tb": traceback.format_exc()[-2000:]}
            row["unit_cpu_s"] = time.process_time() - c0
            fh.write(json.dumps(row, default=str) + "\n")
            fh.flush()
            print(layer, q, i, tag, L, row.get("error"), round(row["unit_cpu_s"], 1), flush=True)


if __name__ == "__main__":
    main()
