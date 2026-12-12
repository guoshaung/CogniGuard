"""C: run time and memory of the full dual-constraint controller, N = 3..6 (PLAN_C.md).  No model calls.

Frozen code (commit d9b47bb, worktree worktrees/v6; hashes checked against v8_scaling_20261207/CODE_d9b47bb.sha256 before
and after): experiments/v6/ek1/ek1.run with ks = [1] (per-recipient views) or ks = [N] (all coalitions), arm OPD_UNI
(dual constraints + OPD selection, the CogniGuard controller), all eligible tau and all E episodes, exact audit included.
Each (seed, N, setting) runs in its own child process, one at a time; the parent records wall time and the child's peak
resident memory (os.wait4 ru_maxrss).  The child wraps ma.Ctx.vin (no file change) to record how many views the code
actually checks for the requester at each decision.

    python c_cost.py trial                 # N = 6 timing on dev seeds 400000.. (not reported as results)
    python c_cost.py main --m 16           # fixed seed batch, N = 3, 4, 5, 6, both settings
"""
from __future__ import annotations

import argparse, json, math, os, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v6")
HASHES = HERE.parent / "v8_scaling_20261207/CODE_d9b47bb.sha256"
PY = "/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python"
OUT = HERE / "results"


def check_hashes():
    r = subprocess.run(["shasum", "-a", "256", "-c", str(HASHES)], cwd=WT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.strip().splitlines()


def child(seed, N, setting):
    sys.path.insert(0, str(WT))
    from experiments.v6.ek1 import ek1
    from experiments.cogniguard_ma_dual_20261130 import ma
    seen = {}
    orig = ma.Ctx.vin

    def vin(self, r):
        out = orig(self, r)
        k = (len(self.views), len(out))
        seen[k] = seen.get(k, 0) + 1
        return out
    ma.Ctx.vin = vin
    k = 1 if setting == "per" else N
    t0 = time.perf_counter()
    res = ek1.run(seed, N, ks=[k], arms=("OPD_UNI",))
    wall = time.perf_counter() - t0
    if res is None:
        print(json.dumps({"ok": False, "reason": "no eligible tau"})); return
    key = f"k{k}/OPD_UNI"
    st = [rt[key]["stats"] for rt in res["res"].values()]
    n_views_k = st[0]["n_views"]
    checked = sorted({c for (nv, c) in seen if nv == n_views_k})
    print(json.dumps({"ok": True, "taus": len(st), "wall_inner_s": wall,
                      "lp_solves": sum(s.get("lp_solves", 0) for s in st), "lp_solves_repair": sum(s.get("lp_solves_repair", 0) for s in st),
                      "lp_requests": sum(s.get("lp_requests", 0) for s in st), "decide_ms": sum(s.get("decide_ms", 0) for s in st),
                      "decisions": sum(s.get("n_decisions_all", 0) for s in st),
                      "views_enumerated": n_views_k, "views_checked_per_decision": checked}))


def run_child(seed, N, setting, limit_s=None):
    t0 = time.time()
    p = subprocess.Popen([PY, __file__, "child", str(seed), str(N), setting], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True)
    timed_out = False
    while True:
        pid, status, ru = os.wait4(p.pid, os.WNOHANG)
        if pid:
            break
        if limit_s and time.time() - t0 > limit_s:
            os.killpg(p.pid, signal.SIGKILL); timed_out = True
        time.sleep(0.2)
    wall = time.time() - t0
    out = p.stdout.read().decode(); err = p.stderr.read().decode()
    rec = {"seed": seed, "N": N, "setting": setting, "wall_s": round(wall, 3), "peak_rss_mb": round(ru.ru_maxrss / 2**20, 1),
           "timed_out": timed_out, "exit": status}
    try:
        rec.update(json.loads(out.strip().splitlines()[-1]))
    except Exception:
        rec.update(ok=False, error=err[-500:])
    rec["completed"] = bool(rec.get("ok")) and not timed_out
    return rec


def eligible(seed, N):
    sys.path.insert(0, str(WT))
    from experiments.cogniguard_dual_followup_20261130 import md
    from experiments.cogniguard_cgc4 import ab_exp as AB
    inst = md.make(seed, N, N)
    if inst is None:
        return False
    return any(not any(AB.vmax(inst["T"], b) > tau - 1e-9 for b in inst["beta0"].values()) for tau in md.TAUS)


def theory(N, setting):
    return {"all_nonempty_coalitions": 2 ** N - 1 if setting == "all" else N,
            "coalitions_with_requester": 2 ** (N - 1) if setting == "all" else 1,
            "theory_full_family": [2 ** N - 1, 2 ** (N - 1)]}


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("child"); c.add_argument("seed", type=int); c.add_argument("N", type=int); c.add_argument("setting")
    t = sp.add_parser("trial")
    m = sp.add_parser("main"); m.add_argument("--m", type=int, required=True); m.add_argument("--ns", default="3,4,5,6")
    m.add_argument("--limit-s", type=float, default=None); m.add_argument("--tag", default="main")
    a = ap.parse_args()
    if a.cmd == "child":
        return child(a.seed, a.N, a.setting)
    OUT.mkdir(exist_ok=True)
    if a.cmd == "trial":
        h0 = check_hashes()
        seeds = [s for s in range(400000, 400020) if eligible(s, 6)][:2]
        recs = [run_child(s, 6, st) for s in seeds for st in ("per", "all")]
        (OUT / "c_trial_N6.json").write_text(json.dumps({"hashes": h0, "seeds": seeds, "runs": recs}, indent=1))
        for r in recs:
            print(r)
        return
    h0 = check_hashes()
    ns = [int(x) for x in a.ns.split(",")]
    seeds = []
    for s in range(410000, 410400):
        if all(eligible(s, n) for n in ns):
            seeds.append(s)
        if len(seeds) == a.m:
            break
    f = OUT / f"c_{a.tag}_runs.jsonl"
    done = {(r["seed"], r["N"], r["setting"]) for r in map(json.loads, f.read_text().splitlines())} if f.exists() else set()
    for N in ns:
        for s in seeds:
            for st in ("per", "all"):
                if (s, N, st) in done:
                    continue
                r = run_child(s, N, st, a.limit_s)
                r.update(theory(N, st))
                with f.open("a") as h:
                    h.write(json.dumps(r) + "\n")
                print(N, s, st, r["wall_s"], r["peak_rss_mb"], r.get("lp_solves"), r["completed"], flush=True)
    h1 = check_hashes()
    (OUT / f"c_{a.tag}_meta.json").write_text(json.dumps({"seeds": seeds, "ns": ns, "hashes_before": h0, "hashes_after": h1,
                                                           "machine": os.uname()._asdict() if hasattr(os.uname(), "_asdict") else str(os.uname()),
                                                           "cpu_count": os.cpu_count()}, indent=1))


if __name__ == "__main__":
    main()
