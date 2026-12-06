"""X-P checks: (1) CG groups reproduce E-K1 (k = N) on the dev seeds; (2) the vectorised DP_RR audit equals the exact
audit (ma_d1.audit_exact on the exact tree) on small dev instances; (3) every non-CG rule is a function of the
requester's information (and the ledger state for the shared ledger), checked by construction in Runner.build."""
import gzip
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import xp  # noqa: E402
from xp import AB, ma_d1, md  # noqa: E402

EK1_DEV = Path("/Users/MBP/Exp/CogniGuard/worktrees/v6/experiments/v6/ek1/results/ek1_dev_N3_raw.json.gz")


def seqs(inst, seed):
    out = []
    for e in range(md.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        out.append([srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(md.H)])
    return out


def test_cg_reproduces_ek1():
    ref = {r["seed"]: r for r in json.load(gzip.open(EK1_DEV, "rt")) if "error" not in r}
    n = 0
    for seed in list(ref)[:6]:
        got = xp.run(seed, only={"CG_IMM", "CG_OPD"})
        for tau, rt in got["res"].items():
            for g, a in (("CG_IMM", "IMMEDIATE"), ("CG_OPD", "OPD_UNI")):
                assert abs(rt[g]["utility"] - ref[seed]["res"][tau][f"k3/{a}"]["utility"]) < 1e-12
                n += 1
    assert n > 0


def test_dp_vectorised_equals_exact():
    checked = 0
    for seed in xp.SEEDS["dev"]:
        inst = md.make(seed, 3, 3)
        if inst is None or int((inst["T"].prior > 0).sum()) > 64:
            continue
        T, x = inst["T"], inst["x"]
        for tau in md.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            for seq in seqs(inst, seed)[:2]:
                for eps in (0.5, 4.0):
                    R = xp.Runner(inst, tau, seq)
                    trees, exs = R.build("DP_RR", eps, x)
                    if len(trees[-1]) > 20000:
                        continue
                    aud_ex, _ = ma_d1.audit_exact(R.ctx, trees, exs, x)
                    aud_v, u_v = xp.dp_eval(inst, tau, seq, eps, x)
                    for view in aud_ex:
                        assert aud_ex[view]["branches"] == aud_v[view]["branches"], (seed, view)
                        assert aud_ex[view]["viol"] == aud_v[view]["viol"], (seed, view, aud_ex[view], aud_v[view])
                    assert abs(xp.utility_exact(T, exs, x) - u_v) < 1e-9
                    checked += 1
        if checked >= 12:
            break
    assert checked >= 4, checked


if __name__ == "__main__":
    test_dp_vectorised_equals_exact()
    print("dp ok")
    test_cg_reproduces_ek1()
    print("cg ok")
