"""Round-4 audit: exact dual certificates for every A1-J (or A1-K) stage-2 decision on the registered round-2
instances (i = 0 of every stratum).  Verification only: the run, the choices and the trees are those of
r2_methods.run_stage2 (unchanged).

Hard limits: each instance runs in its own child process (killed after INST_TIMEOUT s); inside, every certificate
check has a SIGALRM timeout (CERT_TIMEOUT s).  Each decision is appended to results/dual_audit/<KIND>_<stratum>.jsonl
immediately.  Usage: python dual_audit.py KIND [strata,...]"""
import json
import multiprocessing as mp
import signal
import sys
import time
from collections import defaultdict
from fractions import Fraction as F

from common import HERE
import gen32
import r2_methods as M
import dual_cert as D

CERT_TIMEOUT = 60
INST_TIMEOUT = 1500
ORDER = ["O3", "P3", "K1", "L1", "L1s", "NU", "REV", "W", "LATE", "CTRL", "P5", "P5L"]
OUT = HERE / "results" / "dual_audit"


class Timeout(Exception):
    pass


def _alarm(sig, frm):
    raise Timeout()


def child(kind, name):
    signal.signal(signal.SIGALRM, _alarm)
    j = [s[0] for s in gen32.STRATA].index(name)
    inst = gen32.make(j, 0)
    H = len(inst.seq)
    path = OUT / f"{kind}_{name}.jsonl"
    path.write_text("")
    orig = M.stage2
    k = {"i": 0}

    def wrapped(ctx, G, ti, cfg, best, kind_, st, mode="fast"):
        before = dict(st)
        c0 = time.process_time()
        alt = orig(ctx, G, ti, cfg, best, kind_, st, mode)
        t_stage2 = time.process_time() - c0
        delta = {a: st.get(a, 0) - before.get(a, 0) for a in st if st.get(a, 0) != before.get(a, 0)}
        path_taken = sorted(a for a in delta if a.startswith("s2_") and a not in ("s2_gain",))
        rec = {"i": k["i"], "t": len(next(iter(G))[1]), "mass": float(sum(G.values())), "H": H,
               "replaced": alt is not None, "path": path_taken, "stage2_cpu_ms": 1000 * t_stage2}
        k["i"] += 1
        if best[0] == "X" or best[3] == 0 or "s2_skip_not_option" in delta:
            rec["category"] = "NA"
        elif "s2_skip_noblocks" in delta:
            rec.update(category="A", proof="trivial_no_risk_units")
        else:
            c1 = time.process_time()
            lbproof = False
            signal.alarm(CERT_TIMEOUT)
            try:
                L = M.option_lp(ctx, G, ti, cfg, best[1])
                L["_base"] = ctx.I.agg(G)
                ax = M.x_of(L, best[4])
                Ustar = sum((L["c"][jj] * ax[jj] for jj in range(L["n"])), F(0))
                blocks, guards, lb, info = M.build_problem(ctx, L, kind_, ax)
                zmax = info.get("zmax")
                lp = D.stage2_lp(L, blocks, guards, Ustar, zmax)
                chosen = M.x_of(L, alt[4]) if alt is not None else ax
                v = D.complete_point(L, blocks, zmax, chosen)
                # exact lower-bound proof (checked before the dual certificate so a dual timeout cannot hide it)
                lbproof = (lb is not None and "s2_skip_lb" in delta and D.primal_feasible(lp, v)[0]
                           and lp.obj(v) <= lb)
                rec["lb_proof"] = lbproof
                ok, det = D.certify(lp, v)
                rec["dual_valid"] = ok
                rec["dual_detail"] = det
                rec["lb_proof"] = lbproof
                rec["lp_rows"] = len(lp.ub)
                rec["lp_cols"] = lp.n
                if ok or lbproof:
                    rec.update(category="A", proof="dual" if ok else "lower_bound")
                else:
                    rec["category"] = "B" if alt is not None else "C"
            except Timeout:
                rec["timeout_s"] = CERT_TIMEOUT
                rec["dual_valid"] = None
                if lbproof:
                    rec.update(category="A", proof="lower_bound (dual timed out)")
                else:
                    rec["category"] = "D"
            finally:
                signal.alarm(0)
            rec["cert_cpu_ms"] = 1000 * (time.process_time() - c1)
        with path.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        return alt
    M.stage2 = wrapped
    c0 = time.process_time()
    M.run_stage2(inst, kind, "fast")
    with path.open("a") as f:
        f.write(json.dumps({"done": True, "cpu_s": time.process_time() - c0}) + "\n")


def main():
    kind = sys.argv[1]
    names = sys.argv[2].split(",") if len(sys.argv) > 2 else ORDER
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = mp.get_context("fork")
    summary = {}
    for name in names:
        p = ctx.Process(target=child, args=(kind, name))
        t0 = time.time()
        p.start()
        p.join(INST_TIMEOUT)
        status = "ok"
        if p.is_alive():
            p.kill()
            p.join()
            status = "instance_timeout"
        elif p.exitcode != 0:
            status = f"exit_{p.exitcode}"
        summary[name] = {"status": status, "wall_s": round(time.time() - t0, 1)}
        print(name, summary[name], flush=True)
    (OUT / f"{kind}_runs.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
