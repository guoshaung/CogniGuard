"""Offline tests of the V54 code.  Usage: python -B test_v54.py
No engine run and no formal instance object is built.  Six tests need V49_BANK (the bank file); without it
they print "skip" instead of "ok"."""
from __future__ import annotations

import hashlib
import json
import os
import random
import tempfile
from fractions import Fraction as F
from pathlib import Path

import numpy as np

import analyze_v54 as A
import freeze_v54 as FZ
import prior_v54 as PR
import run_v54 as RV

HERE = Path(__file__).resolve().parent
SKIPPED = "skipped"


def raises(exc, fn):
    try:
        fn()
    except exc:
        return True
    return False


class Env:
    """temporarily set environment variables and module attributes."""

    def __init__(self, env=None, attrs=()):
        self.env, self.attrs, self.old_env, self.old_attrs = env or {}, attrs, {}, []

    def __enter__(self):
        for k, v in self.env.items():
            self.old_env[k] = os.environ.get(k)
            os.environ[k] = v
        for mod, name, val in self.attrs:
            self.old_attrs.append((mod, name, getattr(mod, name)))
            setattr(mod, name, val)
        return self

    def __exit__(self, *a):
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for mod, name, val in reversed(self.old_attrs):
            setattr(mod, name, val)


# ------------------------------------------------------------------------------------------------ prior_v54
def test_quantize_exact():
    rng = random.Random(1)
    for _ in range(2000):
        m = rng.choice((2, 3, 4))
        xs = [rng.gammavariate(rng.choice((0.5, 1.5, 40.5)), 1.0) for _ in range(m)]
        q = PR.quantize(xs)
        assert sum(q) == 1 and all(x >= F(1, PR.DEN) for x in q) and all(x.denominator <= PR.DEN for x in q)
        s = sum(xs)
        assert all(abs(float(a) - b / s) <= m / PR.DEN + 1e-12 for a, b in zip(q, xs))
    assert PR.quantize([0.0, 0.0]) == [F(1, 2), F(1, 2)]
    assert sum(PR.quantize([1e-300, 5.0, 1e-300])) == 1


def test_candidates_nested_deterministic_positive():
    cnt, sup = {"a": 6, "b": 4, "c": 0}, ["a", "b", "c"]
    c1 = PR.dirichlet_candidates(cnt, sup, "v54/dir/dev/1/0/all")
    c2 = PR.dirichlet_candidates(cnt, sup, "v54/dir/dev/1/0/all")
    assert c1 == c2 and len(c1) == PR.K_MAX
    assert PR.dirichlet_candidates(cnt, sup, "v54/dir/dev/1/0/all", k_max=5) == c1[:5]
    assert c1 != PR.dirichlet_candidates(cnt, sup, "v54/dir/formal/1/0/all")
    for c in c1:
        assert list(c) == sup and sum(c.values()) == 1 and all(v > 0 for v in c.values())


def test_dirichlet_moments():
    cnt, sup = {"a": 6, "b": 4, "c": 2, "d": 2}, ["a", "b", "c", "d"]
    al = [cnt[v] + 0.5 for v in sup]
    a0 = sum(al)
    n = 20000
    draws = PR.dirichlet_candidates(cnt, sup, "moments", k_max=n)
    for j, v in enumerate(sup):
        xs = [float(d[v]) for d in draws]
        mean = sum(xs) / n
        var = sum((x - mean) ** 2 for x in xs) / (n - 1)
        em, evar = al[j] / a0, al[j] * (a0 - al[j]) / (a0 ** 2 * (a0 + 1))
        assert abs(mean - em) < 4 * (evar / n) ** 0.5 + 1e-6, (v, mean, em)
        assert abs(var - evar) / evar < 0.05, (v, var, evar)


def test_posterior_mean_and_subsample():
    sup = ["a", "b", "c"]
    pm = PR.posterior_mean({"a": 0, "b": 0, "c": 0}, sup)
    assert pm == {v: F(1, 3) for v in sup}
    pm = PR.posterior_mean({"a": 3, "b": 0, "c": 1}, sup)
    assert pm == {"a": F(7, 11), "b": F(1, 11), "c": F(3, 11)} and sum(pm.values()) == 1
    pool = ["a"] * 50 + ["b"] * 30 + ["z"] * 20
    s = PR.subsample_counts(pool, ["a", "b"], "v54/sub/dev/1/0")
    assert s == PR.subsample_counts(pool, ["a", "b"], "v54/sub/dev/1/0")
    assert s != PR.subsample_counts(pool, ["a", "b"], "v54/sub/dev/1/1")      # one permutation per instance
    for small, big in zip(PR.N_GRID, PR.N_GRID[1:]):
        assert all(s[small][v] <= s[big][v] for v in ("a", "b"))          # nested subsamples
        assert sum(s[small].values()) <= small
    whole = PR.subsample_counts(pool, ["a", "b"], "x", sizes=(100,))[100]
    assert whole == {"a": 50, "b": 30}                                     # N = pool size is the whole pool
    assert raises(ValueError, lambda: PR.subsample_counts(pool, ["a", "b"], "x", sizes=(101,)))


def test_tv():
    assert PR.tv({"a": F(1, 2), "b": F(1, 2)}, {"a": F(3, 4), "b": F(1, 4)}) == F(1, 4)


# ------------------------------------------------------------------------------------------------ run_v54
def test_grids_and_guards():
    assert RV.DELTAS == (F(1, 50), F(1, 20), F(1, 10)) and PR.K_GRID == (5, 10, 20, 40)
    assert tuple(str(d) for d in RV.DELTAS) == A.DELTAS and tuple(str(r) for r in RV.RHOS) == A.RHOS
    assert tuple(str(d) for d in sorted(RV.DELTAS + RV.DELTAS_DIAG)) == A.DELTAS_ALL
    assert PR.K_GRID == A.K_GRID and RV.TAGS == A.TAGS and RV.K_DIAG + PR.K_GRID == A.K_ALL
    assert tuple(str(n) for n in PR.N_GRID) + ("all",) == A.N_GRID
    assert RV.rho_grid(None) == RV.RHOS
    assert RV.rho_grid({"rho": "1/40"}) == (F(1, 40), F(1, 20))
    assert RV.rho_grid({"rho": "3/20"}) == (F(1, 8), F(3, 20), F(7, 40))
    assert RV.rho_grid({"rho": "1/2"}) == (F(19, 40), F(1, 2))
    for r in ("1/40", "3/20", "1/2"):                                     # runner and analysis agree on the arms
        want = {f"RAND[rho={x}]" for x in RV.rho_grid({"rho": r})} | {"RAND[rho=1/1000]"}
        assert {m for m in A.main_arms({"rho": r}) if m.startswith("RAND")} == want
    assert raises(SystemExit, lambda: RV.need(False, "x")) and RV.need(True, "x") is None
    assert set(RV.code_id()) == set(RV.CODE)
    assert RV.cands_sha(["a", "b"], [{"a": F(1, 3), "b": F(2, 3)}]) != RV.cands_sha(["a", "b"],
                                                                                   [{"a": F(2, 3), "b": F(1, 3)}])
    assert issubclass(RV.UnitTimeout, BaseException) and not issubclass(RV.UnitTimeout, Exception)
    assert RV.RETRY_METHOD != "highs-ds" and "n_lp_retry" in RV.ST_KEYS


def test_read_done_torn_line_and_identity():
    ident = {"code": {"x": "1"}, "inset": True}
    with tempfile.TemporaryDirectory() as d:
        fn = Path(d) / "rows_w0.jsonl"
        assert RV.read_done(fn, ident) == set()
        good = json.dumps({"key": "k1", "error": None, "run": ident}) + "\n"
        bad = json.dumps({"key": "k2", "error": "E", "run": ident}) + "\n"
        fn.write_text(good + bad + '{"key": "k3", "err')
        assert RV.read_done(fn, ident) == {"k1"}                         # error row is redone, torn row cut off
        assert fn.read_text() == good + bad
        fn.write_text(good + "not json\n" + good)
        assert raises(SystemExit, lambda: RV.read_done(fn, ident))
        fn.write_text(good)
        assert raises(SystemExit, lambda: RV.read_done(fn, {"code": {"x": "2"}, "inset": True}))


def test_scan_dir_other_workers():
    ident = {"code": {"x": "1"}, "nw": 2}
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        line = json.dumps({"key": "k1", "error": None, "run": ident}) + "\n"
        (out / "rows_w0.jsonl").write_text(line + '{"key": "k9"')            # torn tail of another worker
        RV.scan_dir(out, ident)
        assert (out / "rows_w0.jsonl").read_text().endswith('"k9"')          # left alone (read-only)
        assert raises(SystemExit, lambda: RV.scan_dir(out, dict(ident, nw=4)))   # other number of workers
        (out / "rows_w1.jsonl").write_text("garbage\n")
        assert raises(SystemExit, lambda: RV.scan_dir(out, ident))


def _sandbox(root):
    """a minimal repository tree with a valid freeze for run_v54.frozen_ok."""
    here = root / "experiments" / "v54_data_prior"
    for f in RV.CODE + ("analyze_v54.py", "results/SELECTION_V54.json", "plan/real_plan_dev.json",
                        "plan/real_plan_formal.json", "plan/v53_real_plan_formal.json", "PREREG_V54.md"):
        (here / f).parent.mkdir(parents=True, exist_ok=True)
        (here / f).write_text(f"content of {f}\n")
    imp = root / "experiments" / "other" / "mod.py"
    imp.parent.mkdir(parents=True)
    imp.write_text("x = 1\n")
    files = [f"experiments/v54_data_prior/{f}" for f in RV.CODE + ("analyze_v54.py", "results/SELECTION_V54.json",
                                                                   "plan/real_plan_dev.json",
                                                                   "plan/real_plan_formal.json",
                                                                   "plan/v53_real_plan_formal.json")]
    files.append("experiments/other/mod.py")
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()           # noqa: E731
    (here / "PREREG_V54.sha256").write_text(f"{sha(here / 'PREREG_V54.md')}  PREREG_V54.md\n")
    man = {"files": {f: sha(root / f) for f in files}, "env": {}}
    (here / "FREEZE_MANIFEST_V54.json").write_text(json.dumps(man))
    return here, man


def test_formal_needs_freeze():
    """the real directory: without the freeze files the formal stage is refused."""
    if not (HERE / "FREEZE_MANIFEST_V54.json").exists():
        assert RV.frozen_ok() is False


def test_frozen_ok_sandbox():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        here, man = _sandbox(root)
        with Env(attrs=((RV, "HERE", here), (RV, "ROOT", root))):
            assert RV.frozen_ok() is True
            mod = root / "experiments" / "other" / "mod.py"
            mod.write_text("x = 2\n")
            assert RV.frozen_ok() is False                               # a listed imported module changed
            mod.write_text("x = 1\n")
            assert RV.frozen_ok() is True
            short = dict(man, files={k: v for k, v in man["files"].items() if not k.endswith("analyze_v54.py")})
            (here / "FREEZE_MANIFEST_V54.json").write_text(json.dumps(short))
            assert RV.frozen_ok() is False                               # a required file not in the manifest
            (here / "FREEZE_MANIFEST_V54.json").write_text(json.dumps(man))
            (here / "PREREG_V54.md").write_text("edited\n")
            assert RV.frozen_ok() is False                               # protocol changed after the freeze


# ------------------------------------------------------------------------------------------------ freeze_v54
def _sel(**kw):
    s = {"K": 40, "delta": "1/10", "rho": "7/40", "stage": "dev", "n_dev_units": 120, "dev_rows_sha256": "m",
         "dev_curve_rows_sha256": "c", "run_identity": {"code": {"run_v54.py": "a"}}}
    s.update(kw)
    return s


def test_freeze_problems():
    good = "# PREREG\n\n状态：已冻结\n\n选定值：K* = 40，δ* = 1/10，ρ* = 7/40\n登记的主要切面：margin34（…）\n"
    sel = _sel()
    assert FZ.prereg_problems(good, sel, "margin34") == []
    assert FZ.prereg_problems(good.replace("已冻结", "草案，未冻结"), sel, "margin34")
    assert FZ.prereg_problems(good + "〔待填〕\n", sel, "margin34")
    assert FZ.prereg_problems(good + "\n## 13. 待作者确认\n", sel, "margin34")
    assert FZ.prereg_problems(good, _sel(K=20), "margin34")                # selection line differs
    assert FZ.prereg_problems(good, sel, "all")                            # primary slice differs from the code
    with tempfile.TemporaryDirectory() as d:
        here = Path(d)
        (here / "results").mkdir()
        (here / "PREREG_V54.md").write_text(good)
        assert "missing" in FZ.problems(here, {"run_v54.py": "a"}, "margin34")[0]
        rep = {"partial": False, "main": {"units": 120}, "curve": {"units": 120}, "primary_slice": "margin34",
               "selection": {k: sel[k] for k in ("K", "delta", "rho", "dev_rows_sha256", "dev_curve_rows_sha256")}}
        (here / "results" / "SELECTION_V54.json").write_text(json.dumps(sel))
        (here / "results" / "dev_report.json").write_text(json.dumps(rep))
        assert FZ.problems(here, {"run_v54.py": "a"}, "margin34") == []
        assert FZ.problems(here, {"run_v54.py": "b"}, "margin34")         # selection made with other code
        (here / "results" / "dev_report.json").write_text(json.dumps(dict(rep, partial=True)))
        assert FZ.problems(here, {"run_v54.py": "a"}, "margin34")
        bad = dict(rep, selection=dict(rep["selection"], rho="1/4"))
        (here / "results" / "dev_report.json").write_text(json.dumps(bad))
        assert FZ.problems(here, {"run_v54.py": "a"}, "margin34")
        (here / "results" / "dev_report.json").write_text(json.dumps(rep))
        (here / "PREREG_V54.sha256").write_text("x\n")
        assert FZ.problems(here, {"run_v54.py": "a"}, "margin34") == [
            "already frozen; changes after the freeze are recorded as deviations"]
    with tempfile.TemporaryDirectory() as d:                               # dev rows and worker markers
        raw = Path(d)
        for part in ("main", "curve"):
            (raw / "dev" / part).mkdir(parents=True)
            (raw / "dev" / part / "rows_w0.jsonl").write_text(f"{part}\n")
        s = _sel(dev_rows_sha256=FZ.rows_sha(raw / "dev" / "main"), dev_curve_rows_sha256=FZ.rows_sha(raw / "dev" /
                                                                                                         "curve"))
        probs, _ = FZ.dev_problems(raw, s, {"run_v54.py": "a"})
        assert len(probs) == 2 and all("markers" in p for p in probs)
        for part in ("main", "curve"):
            (raw / "dev" / part / "done_w0_of_1").write_text(json.dumps(
                {"run": {"code": {"run_v54.py": "a"}}, "loaded_repo_files": [f"experiments/{part}.py"]}))
        probs, files = FZ.dev_problems(raw, s, {"run_v54.py": "a"})
        assert probs == [] and files == {"experiments/main.py", "experiments/curve.py"}
        assert FZ.dev_problems(raw, s, {"run_v54.py": "b"})[0]             # markers written by other code
        (raw / "dev" / "main" / "rows_w0.jsonl").write_text("changed\n")
        assert FZ.dev_problems(raw, s, {"run_v54.py": "a"})[0]             # rows differ from the selection's


def test_freeze_problems_round3():
    good = "# PREREG\n\n状态：已冻结\n\n选定值：K* = 40，δ* = 1/10，ρ* = 1/40\n登记的主要切面：margin34（…）\n"
    assert FZ.prereg_problems(good, _sel(rho="1/40"), "margin34") == []
    assert FZ.prereg_problems(good, _sel(rho="1/4"), "margin34")            # 1/4 is not 1/40
    assert FZ.prereg_problems(good, _sel(rho="1/40"), "margin")             # margin is not margin34
    env = {"python": "3", "numpy": "2", "scipy": "1"}
    assert FZ.version_problems(env, {"run_identity": dict(env)}) == []
    assert FZ.version_problems(env, {"run_identity": dict(env, numpy="1")})
    with tempfile.TemporaryDirectory() as d:
        here = Path(d)
        (here / "results").mkdir()
        (here / "PREREG_V54.md").write_text(good)
        sel = _sel(rho="1/40", analysis_sha256="A")
        rep = {"partial": False, "main": {"units": 120}, "curve": {"units": 120}, "primary_slice": "margin34",
               "analysis_sha256": "A",
               "selection": {k: sel[k] for k in ("K", "delta", "rho", "dev_rows_sha256", "dev_curve_rows_sha256")}}
        (here / "results" / "SELECTION_V54.json").write_text(json.dumps(sel))
        (here / "results" / "dev_report.json").write_text(json.dumps(rep))
        assert FZ.problems(here, {"run_v54.py": "a"}, "margin34", "A") == []
        assert FZ.problems(here, {"run_v54.py": "a"}, "margin34", "B")    # written by another analyze_v54.py
    with tempfile.TemporaryDirectory() as d:                               # one marker of two workers
        raw = Path(d)
        for part in ("main", "curve"):
            (raw / "dev" / part).mkdir(parents=True)
            (raw / "dev" / part / "done_w0_of_2").write_text(json.dumps({"run": {"code": {"x": "1"}}}))
        s = _sel(dev_rows_sha256=FZ.rows_sha(raw / "dev" / "main"),
                 dev_curve_rows_sha256=FZ.rows_sha(raw / "dev" / "curve"))
        probs, _ = FZ.dev_problems(raw, s, {"x": "1"})
        assert len(probs) == 2 and all("incomplete" in p for p in probs)


def test_retry_wrapper_counts():
    """the LP wrapper of the runner: retry once with another method, count once, restore the configuration
    (needs the bank to build the closure)."""
    if not os.environ.get("V49_BANK"):
        return SKIPPED
    from types import SimpleNamespace
    m = RV.mods()
    cells = dict(zip(m["plan"].__code__.co_freevars, (c.cell_contents for c in m["plan"].__closure__)))
    count = cells["ExecNF"].__mro__[1]
    assert count.__name__ == "_Count" and cells["RobustNF"].__mro__[1] is count

    class Fake:
        def __init__(self, ok_methods, boom=False):
            self.cfg = m["RB"].cfg(F(0))
            self.st = SimpleNamespace(n_lp=0)
            self.ok, self.boom, self.methods = ok_methods, boom, []

        def solve_problem(self, *a, **k):
            self.st.n_lp += 1
            self.methods.append(self.cfg.method)
            if self.boom and self.cfg.method == RV.RETRY_METHOD:
                raise RuntimeError("solver crashed")
            return "solution" if self.cfg.method in self.ok else None

    class T(count, Fake):
        pass

    for ok, want in (({"highs-ds"}, (0, 0)), ({RV.RETRY_METHOD}, (1, 0)), (set(), (1, 1))):
        t = T(ok)
        cfg0 = t.cfg
        out = t.solve_problem()
        assert (t.n_lp_retry, t.n_lp_none) == want and t.st.n_lp == 1 and t.cfg is cfg0
        assert (out is None) == (want == (1, 1))
        assert t.methods == (["highs-ds"] if want == (0, 0) else ["highs-ds", RV.RETRY_METHOD])
    t = T(set(), boom=True)
    cfg0 = t.cfg
    assert raises(RuntimeError, t.solve_problem) and t.cfg is cfg0       # configuration restored on errors


def test_worker_loop_timeout_and_marker():
    """the worker loop with stubbed planning: a unit over the CPU limit leaves a UnitTimeout error row, the next
    unit is written normally, and the done marker lists the imported repository modules."""
    import signal
    import sys

    def fake_run_unit(q, i, st, tag, stage, part, sel, inset=True):
        if i == 0:
            while True:                                                  # spins until the CPU timer fires
                pass
        return {"q": q, "seed": i, "tau": tag, "arms": {}}

    units = [(1, 0, "none", "1/2"), (1, 1, "none", "1/2")]
    old_handler = signal.getsignal(signal.SIGPROF)
    with tempfile.TemporaryDirectory() as d, Env({"V54_RAW": d}, ((RV, "mods", lambda: {}),
                                                                 (RV, "units", lambda stage: units),
                                                                 (RV, "run_unit", fake_run_unit),
                                                                 (RV, "UNIT_CPU_LIMIT", 0.2),
                                                                 (sys, "argv", ["run_v54.py", "dev", "main", "0",
                                                                                "1"]))):
        try:
            RV.main()
        finally:
            signal.signal(signal.SIGPROF, old_handler)
        rows = [json.loads(x) for x in (Path(d) / "dev" / "main" / "rows_w0.jsonl").read_text().splitlines()]
        assert rows[0]["error"].startswith("UnitTimeout") and rows[1]["error"] is None
        assert rows[0]["run"] == rows[1]["run"] and rows[0]["run"]["nw"] == 1 and "numpy" in rows[0]["run"]
        mark = json.loads((Path(d) / "dev" / "main" / "done_w0_of_1").read_text())
        assert "experiments/v54_data_prior/run_v54.py" in mark["loaded_repo_files"] and mark["run"] == rows[0]["run"]
        assert signal.getitimer(signal.ITIMER_PROF) == (0.0, 0.0)


def _formal_rows(part, sel, ident, seed=3):
    rng = random.Random(seed)
    arms = A.main_arms(sel) if part == "main" else A.curve_arms(sel)
    keys = ("model", "test", "dev") if part == "main" else ("model", "test", "pool")
    rows = []
    for k, (q, i, st, tag) in sorted(A.expected("formal").items()):
        r = {"key": k, "q": q, "seed": i, "tau": tag, "stratum": st, "error": None, "run": ident,
             "test_view": True, "dev_view": True, "test_counts": [5, 6], "unit_cpu_s": 1.0, "arms": {}}
        for m in sorted(arms):
            dd = _views(rng, keys)
            dd.update({"cpu_s": 0.1, "eval_cpu_s": 0.01,
                       "st": {"n_lp": 3, "n_lp_retry": 0, "n_lp_none": 0, "n_exact_fallback": 0}})
            r["arms"][m] = dd
        if part == "main":
            for v in keys:
                r["arms"]["NONE"][v]["SU_task"], r["arms"]["ALLX"][v]["SU_task"] = 1.0, 0.0
        else:
            r["curve"] = {N: {"n_support": 10, "n_zero_classes": 0} for N in A.N_GRID}
        rows.append(r)
    return rows


def test_analysis_formal_flow_sandbox():
    """formal analysis end to end in a sandbox: --partial writes no table; the full run writes primary.json only
    with an intact freeze, matching identities and arms and clean worker logs; any failed check writes nothing."""
    import platform
    import scipy
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "repo"
        here = root / "experiments" / "v54_data_prior"
        (here / "plan").mkdir(parents=True)
        (here / "results").mkdir()
        for f in ("plan/real_plan_dev.json", "plan/real_plan_formal.json", "plan/v53_real_plan_formal.json",
                  "analyze_v54.py") + RV.CODE:
            (here / f).write_bytes((HERE / f).read_bytes())
        (here / "PREREG_V54.md").write_text("frozen protocol\n")
        env = {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}
        sel = {"K": 40, "delta": "1/10", "rho": "7/40", "stage": "dev", "n_dev_units": 120,
               "arms": {"robust": "ROB-DIR[K=40]", "tight": "TIGHT[d=1/10]", "random": "RAND[rho=7/40]"},
               "run_identity": dict(env, code={"run_v54.py": "c"}, inset=True, selection_sha256=None)}
        (here / "results" / "SELECTION_V54.json").write_text(json.dumps(sel))
        sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()   # noqa: E731
        files = [f"experiments/v54_data_prior/{f}" for f in RV.CODE + ("analyze_v54.py", "results/SELECTION_V54.json",
                                                                       "plan/real_plan_dev.json",
                                                                       "plan/real_plan_formal.json",
                                                                       "plan/v53_real_plan_formal.json")]
        (here / "PREREG_V54.sha256").write_text(f"{sha(here / 'PREREG_V54.md')}  PREREG_V54.md\n")
        (here / "FREEZE_MANIFEST_V54.json").write_text(json.dumps({"files": {f: sha(root / f) for f in files},
                                                                   "env": env}))
        ident = dict(env, code={"run_v54.py": "c"}, inset=True, nw=2,
                     selection_sha256=sha(here / "results" / "SELECTION_V54.json"))
        raw = Path(d) / "raw"
        for part in ("main", "curve"):
            (raw / "formal" / part).mkdir(parents=True)
            (raw / "formal" / part / "rows_w0.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in _formal_rows(part, sel, ident)))
        (raw / "formal" / "logs").mkdir()
        (raw / "formal" / "logs" / "main_w0.log").write_text("=== start\n=== ok\n")
        res = here / "results"
        outs = ("summary.csv", "curve.csv", "primary.json", "secondary.json")
        with Env({"V54_RAW": str(raw)}, ((A, "HERE", here), (A, "RES", res), (A, "B", 300), (RV, "HERE", here),
                                         (RV, "ROOT", root))):
            A.main(["formal", "--partial"])
            assert not any((res / f).exists() for f in outs)               # no interim table
            A.main(["formal"])
            assert all((res / f).exists() for f in outs)
            p = json.loads((res / "primary.json").read_text())
            assert p["freeze"]["frozen_ok"] and p["primary"]["slice"] == A.PRIMARY_SLICE
            assert len(p["primary"]["comparisons"]) == 3 and p["cpu_spent"]["main"]["unit_cpu_hours"] > 0

            def clean():
                for f in outs:
                    (res / f).unlink(missing_ok=True)

            clean()
            (raw / "formal" / "logs" / "main_w1.log").write_text("run_v54: repository modules not in the freeze "
                                                                  "manifest were imported: [...]\n")
            assert raises(SystemExit, lambda: A.main(["formal"])) and not any((res / f).exists() for f in outs)
            (raw / "formal" / "logs" / "main_w1.log").unlink()
            (here / "PREREG_V54.md").write_text("edited after the freeze\n")
            assert raises(SystemExit, lambda: A.main(["formal"])) and not any((res / f).exists() for f in outs)
            (here / "PREREG_V54.md").write_text("frozen protocol\n")
            rows = _formal_rows("curve", dict(sel, K=20), ident)
            (raw / "formal" / "curve" / "rows_w0.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            assert raises(SystemExit, lambda: A.main(["formal"])) and not any((res / f).exists() for f in outs)
            (raw / "formal" / "logs").rename(raw / "formal" / "logs_gone")
            assert raises(SystemExit, lambda: A.main(["formal", "--partial"]))   # workers not run via launch


def test_lp_sensitivity_stays_in_the_slice():
    """an instance outside the slice with a dropped LP changes nothing; one inside the slice is dropped."""
    ident = {"code": {"x": "1"}, "inset": True}
    rows = {r["key"]: r for r in _synthetic("main", ident, seed=5)}
    sel = {"arms": {"robust": "ROB-DIR[K=40]", "tight": "TIGHT[d=1/10]", "random": "RAND[rho=7/40]"}}
    with Env(attrs=((A, "B", 400),)):
        base = A.primaries(rows, sel, "test", "margin34")
        out_key = next(k for k, r in rows.items() if r["stratum"] == "none")
        rows[out_key]["arms"]["ROB-DIR[K=40]"]["st"]["n_lp_none"] = 1
        s = A.primaries_lp_sensitivity(rows, sel, "test", "margin34")
        for a, b in zip(base["comparisons"], s["comparisons"]):
            assert b["n_instances_dropped"] == 0 and b["n_instances_affected_any_slice"] == 1
            assert (a["diff"], a["ci_lo"], a["ci_hi"], a["p_one_sided"]) == (b["diff"], b["ci_lo"], b["ci_hi"],
                                                                            b["p_one_sided"])
        in_key = next(k for k, r in rows.items() if r["stratum"] == "margin" and r["tau"] == "3/4")
        rows[in_key]["arms"]["ROB-DIR[K=40]"]["st"]["n_lp_none"] = 1
        s = A.primaries_lp_sensitivity(rows, sel, "test", "margin34")
        assert all(b["n_instances_dropped"] == 1 for b in s["comparisons"])
        assert all(b["n_instances"] == base["comparisons"][0]["n_instances"] - 1 for b in s["comparisons"])


def test_dev_results_not_rewritten_after_freeze():
    with tempfile.TemporaryDirectory() as d:
        here = Path(d)
        (here / "results").mkdir()
        (here / "FREEZE_MANIFEST_V54.json").write_text("{}")
        with Env(attrs=((A, "HERE", here), (A, "RES", here / "results"))):
            assert raises(SystemExit, lambda: A.main(["dev", "--partial"]))


def test_manifest_floor_is_loaded():
    """the modules every freeze must list are really imported by the runner (needs the bank)."""
    if not os.environ.get("V49_BANK"):
        return SKIPPED
    RV.mods()
    loaded = RV.loaded_repo_files()
    assert set(FZ.FLOOR) <= loaded, sorted(set(FZ.FLOOR) - loaded)
    assert all(f.startswith(("experiments/", "cogniguard/")) for f in loaded)


# ------------------------------------------------------------------------------------------------ analyze_v54
def test_expected_units():
    for stage, n in (("dev", 120), ("formal", 720)):
        e = A.expected(stage)
        assert len(e) == n and len({(q, i) for q, i, _, _ in e.values()}) == n // 3
        assert all(k == repr((q, i, tag)) for k, (q, i, _, tag) in e.items())
    f = [st for _, _, st, tag in A.expected("formal").values() if tag == "1/2"]
    assert {s: f.count(s) for s in set(f)} == {"margin": 120, "middle": 40, "none": 80}


def test_holm():
    assert A.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
    assert A.holm([0.5, 0.5, 0.5]) == [1.0, 1.0, 1.0]
    assert A.holm([0.0001]) == [0.0001]


def test_boot_index():
    strata = [(1, "a")] * 3 + [(1, "b")] * 2 + [(2, "a")] * 4
    idx = A.boot_index(strata)
    assert idx.shape == (A.B, 9)
    assert set(np.unique(idx[:, :3])) <= {0, 1, 2} and set(np.unique(idx[:, 3:5])) <= {3, 4}
    assert set(np.unique(idx[:, 5:])) <= {5, 6, 7, 8}
    assert (idx == A.boot_index(strata)).all()                           # seeded
    un = A.boot_index(strata, stratified=False)
    assert un.shape == (A.B, 9) and set(np.unique(un)) == set(range(9))
    inter = [(2, "a"), (1, "a"), (2, "a"), (1, "b"), (1, "a")]           # strata interleaved in cluster order
    idx = A.boot_index(inter)
    for j in range(idx.shape[1]):
        col = set(np.unique(idx[:, j]))
        assert len({inter[c] for c in col}) == 1                         # every column stays in one stratum


def _summary(view, vals):
    return [{"view": view, "slice": "all", "arm": m, "rv": v[0], "pv": v[1], "vsum": v[0] + v[1], "gain": v[2],
             "ssu": 0.0, "dssu": 0.0, "refuse": 0.0} for m, v in vals.items()]


def test_selection_rule():
    base = {"ROB-OLD": (0.1, 0.1, 0.45), "DEF": (0.3, 0.3, 0.5), "BT": (0.08, 0.03, 0.34), "ALLX": (0, 0, 0)}
    base.update({f"TIGHT[d={d}]": v for d, v in zip(A.DELTAS, ((0.10, 0.28, 0.41), (0.07, 0.25, 0.37),
                                                               (0.0, 0.17, 0.08)))})
    base.update({f"RAND[rho={r}]": (0.2, 0.3, 0.50 - 0.011 * (j + 1)) for j, r in enumerate(A.RHOS)})
    rob = {"ROB-DIR[K=5]": (0.076, 0.067, 0.448), "ROB-DIR[K=10]": (0.067, 0.061, 0.439),
           "ROB-DIR[K=20]": (0.052, 0.056, 0.432), "ROB-DIR[K=40]": (0.057, 0.045, 0.428)}
    s = A.select(_summary("dev", {**base, **rob}))
    assert s["K"] == 40 and not s["K_meets_limit"]                       # none within 5% / 5%: smallest sum
    assert s["delta"] == "1/10" and s["arms"]["tight"] == "TIGHT[d=1/10]"
    assert s["rho"] == "7/40"                                             # gain 0.423 is the closest to 0.428
    rob2 = dict(rob, **{"ROB-DIR[K=10]": (0.05, 0.05, 0.439), "ROB-DIR[K=20]": (0.04, 0.04, 0.432),
                        "ROB-DIR[K=40]": (0.01, 0.01, 0.439)})
    s = A.select(_summary("dev", {**base, **rob2}))
    assert s["K"] == 10 and s["K_meets_limit"]                           # within the limit: highest gain, smaller K
    assert A.select(_summary("dev", {**base, **rob}), match="rv")["delta"] == "1/20"
    assert raises(KeyError, lambda: A.select(_summary("test", {**base, **rob})))   # dev view is required


def _row(key, q, i, tag, ident, val=0.1, error=None):
    if error:
        return {"key": key, "q": q, "seed": i, "tau": tag, "error": error, "run": ident}
    view = {"R_C0.75x3:viol": val, "PVR": val, "SSU_viol_task": 0.5, "refuse": 0.2, "SU_task": 0.4, "coverage": 1.0}
    aud = {"cap_mass_gt_0.01": val, "priv_mass_gt_0.01": val, "cap_mass_gt_0.0": val, "priv_mass_gt_0.0": val,
           "joint_mass_gt_0.0": val}
    arm = {"model": view, "test": view, "dev": view, "audit_model": aud, "audit_test": aud, "audit_dev": aud,
           "cpu_s": 1.0, "eval_cpu_s": 0.1}
    return {"key": key, "q": q, "seed": i, "tau": tag, "stratum": "margin", "error": None, "run": ident,
            "test_view": True, "dev_view": True, "test_counts": [5, 6], "unit_cpu_s": 2.0,
            "arms": {"NONE": arm, "ALLX": arm, "DEF": arm}}


def test_load_checks():
    exp = A.expected("dev")
    ident = {"code": {"x": "1"}, "inset": True, "nw": 2}
    keys = sorted(exp)
    with tempfile.TemporaryDirectory() as d, Env({"V54_RAW": d}):
        p = Path(d) / "dev" / "main"
        p.mkdir(parents=True)

        def write(rows, name="rows_w0.jsonl", tail=""):
            (p / name).write_text("".join(json.dumps(r) + "\n" for r in rows) + tail)

        full = [_row(k, exp[k][0], exp[k][1], exp[k][3], ident) for k in keys]
        write(full)
        rows, info = A.load("dev", "main")
        assert len(rows) == 120 and info["missing"] == 0 and info["duplicate_rows"] == 0
        write(full[:100])
        assert raises(SystemExit, lambda: A.load("dev", "main"))              # incomplete
        rows, info = A.load("dev", "main", partial=True)
        assert len(rows) == 100 and info["missing"] == 20
        write(full, tail='{"key": "(1, 0')
        assert raises(SystemExit, lambda: A.load("dev", "main", partial=True))   # torn row
        write(full + [dict(full[0], unit_cpu_s=9.0)])
        assert A.load("dev", "main")[1]["duplicate_rows"] == 1                # same row twice: allowed
        write(full + [dict(full[0], run=dict(ident, nw=4))])
        assert A.load("dev", "main")[1]["duplicate_rows"] == 1                # ... also from another worker count
        write(full + [_row(keys[0], *[exp[keys[0]][j] for j in (0, 1, 3)], ident, val=0.2)])
        assert raises(SystemExit, lambda: A.load("dev", "main"))              # two different rows of one key
        write(full[:-1] + [_row(keys[-1], 1, 0, "1/2", ident, error="E")])
        assert raises(SystemExit, lambda: A.load("dev", "main"))              # a unit with errors only
        assert A.load("dev", "main", partial=True)[1]["failed_keys"] == [keys[-1]]
        inst = exp[keys[-1]][:2]
        rows, info = A.load("dev", "main", exclude=frozenset({inst}))        # contingency: drop the instance
        assert len(rows) == 117 and info["missing"] == 0 and info["incomplete_instances"] == [list(inst)]
        write(full[:60])
        write([_row(k, exp[k][0], exp[k][1], exp[k][3], dict(ident, code={"x": "2"})) for k in keys[60:]],
              "rows_w1.jsonl")
        assert raises(SystemExit, lambda: A.load("dev", "main"))              # two code identities
        (p / "rows_w1.jsonl").unlink()
        write([_row(k, exp[k][0], exp[k][1], exp[k][3], dict(ident, inset=False)) for k in keys])
        assert raises(SystemExit, lambda: A.load("dev", "main"))              # audit switched off
        write(full + [_row("(9, 9, '1/2')", 9, 9, "1/2", ident)])
        assert raises(SystemExit, lambda: A.load("dev", "main"))              # unknown unit


def test_exclusion_file_only_formal():
    with tempfile.TemporaryDirectory() as d, Env(attrs=((A, "RES", Path(d)),)):
        assert A.read_exclusions("dev") == (frozenset(), None)
        (Path(d) / "EXCLUDED_V54.json").write_text(json.dumps({"instances": [[1, 0]], "reason": "error"}))
        assert raises(SystemExit, lambda: A.read_exclusions("dev"))
        assert A.read_exclusions("formal")[0] == frozenset({(1, 0)})
        (Path(d) / "EXCLUDED_V54.json").write_text(json.dumps({"instances": [[1, 0]]}))
        assert raises(SystemExit, lambda: A.read_exclusions("formal"))      # a reason is required


def test_table_and_compare():
    exp = A.expected("dev")
    ident = {"code": {}, "inset": True}
    rows = {}
    for k, (q, i, st, tag) in exp.items():
        r = _row(k, q, i, tag, ident)
        r["stratum"] = st
        r["arms"]["DEF"] = json.loads(json.dumps(r["arms"]["DEF"]))
        r["arms"]["DEF"]["test"].update({"R_C0.75x3:viol": 0.3, "SSU_viol_task": 0.7, "SU_task": 0.6})
        r["arms"]["NONE"] = json.loads(json.dumps(r["arms"]["NONE"]))
        r["arms"]["NONE"]["test"]["SU_task"] = 1.0
        rows[k] = r
    s = {x["arm"]: x for x in A.summarize(rows, rows, "test", slices=("all",))}
    assert abs(s["DEF"]["rv"] - 0.3) < 1e-12 and abs(s["DEF"]["vsum"] - 0.4) < 1e-12
    assert abs(s["DEF"]["dssu"] - 0.2) < 1e-12 and s["DEF"]["n_units"] == 120 and s["DEF"]["n_instances"] == 40
    assert abs(s["DEF"]["gain"] - (0.6 - 0.4) / (1.0 - 0.4)) < 1e-12
    c = A.Compare(rows, "test")
    d = c.diff("x", "rv", "DEF", "ALLX", -1)
    assert abs(d["diff"] - 0.2) < 1e-12 and abs(d["ci_lo"] - 0.2) < 1e-9 and not d["success_interval"]
    d = c.diff("x", "dssu", "DEF", None, +1)
    assert abs(d["diff"] - 0.2) < 1e-12 and d["success_interval"] and d["p_one_sided"] == 1 / (A.B + 1)
    assert raises(SystemExit, lambda: c.diff("x", "rv", "DEF", "ROB-OLD", -1))   # missing arm stops
    assert raises(SystemExit, lambda: A.Compare(rows, "test", slice_name="tau=1/2").diff("x", "rv", "NOPE", None))
    d = c.diff("x", "gain", "ALLX", None, +1)                             # gain of ALLX is 0 in every resample
    assert d["p_one_sided"] == 1.0
    for r in rows.values():                                              # gain undefined: NONE = ALLX
        r["arms"]["NONE"]["test"]["SU_task"] = 0.4
    d = A.Compare(rows, "test").diff("x", "gain", "DEF", None, +1)
    assert np.isnan(d["diff"]) and d["n_resamples_undefined"] == A.B and d["p_one_sided"] == 1.0


def test_paired_bootstrap_by_hand():
    """Compare.diff equals a hand-made paired cluster bootstrap with the same index matrix; an instance without
    the test view is left out."""
    exp = A.expected("dev")
    rng = random.Random(7)
    ident = {"code": {}, "inset": True}
    rows, noview = {}, (1, sorted({i for q, i, _, _ in exp.values() if q == 1})[0])
    for k, (q, i, st, tag) in exp.items():
        r = _row(k, q, i, tag, ident)
        r["stratum"] = st
        for m in ("DEF", "ROB-OLD", "NONE", "ALLX"):
            r["arms"][m] = json.loads(json.dumps(r["arms"]["DEF"]))
        base = rng.random() * 0.4
        r["arms"]["DEF"]["test"].update({"R_C0.75x3:viol": base, "SU_task": 0.3 + base})
        r["arms"]["ROB-OLD"]["test"].update({"R_C0.75x3:viol": base * 0.5 + 0.01 * rng.random(), "SU_task": 0.3})
        r["arms"]["NONE"]["test"]["SU_task"] = 1.0
        r["arms"]["ALLX"]["test"]["SU_task"] = 0.0
        if (q, i) == noview:
            r["test_view"] = False
            for m in r["arms"]:
                r["arms"][m]["test"] = None
        rows[k] = r
    c = A.Compare(rows, "test")
    assert noview not in c.clusters and len(c.clusters) == 39
    pos = {cl: j for j, cl in enumerate(c.clusters)}
    sums = {m: np.zeros((2, 39)) for m in ("DEF", "ROB-OLD")}
    su = {m: np.zeros(39) for m in ("DEF", "ROB-OLD")}
    for r in rows.values():
        if (r["q"], r["seed"]) == noview:
            continue
        j = pos[(r["q"], r["seed"])]
        for m in sums:
            sums[m][0, j] += r["arms"][m]["test"]["R_C0.75x3:viol"]
            sums[m][1, j] += 1
            su[m][j] += r["arms"][m]["test"]["SU_task"]
    idx = c.idx
    rv = {m: sums[m][0][idx].sum(1) / sums[m][1][idx].sum(1) for m in sums}
    hand = rv["DEF"] - rv["ROB-OLD"]
    d = c.diff("x", "rv", "DEF", "ROB-OLD", -1)
    assert abs(d["ci_lo"] - np.percentile(hand, 2.5)) < 1e-12 and abs(d["ci_hi"] - np.percentile(hand, 97.5)) < 1e-12
    n_units = sums["DEF"][1][idx].sum(1)
    gain = {m: su[m][idx].sum(1) / n_units for m in su}                  # NONE = 1, ALLX = 0 in every unit
    hand = gain["DEF"] - gain["ROB-OLD"]
    d = c.diff("x", "gain", "DEF", "ROB-OLD", +1)
    assert abs(d["ci_lo"] - np.percentile(hand, 2.5)) < 1e-12
    assert abs(d["p_one_sided"] - max(np.mean(hand <= 0), 1 / (A.B + 1))) < 1e-12


def test_success_needs_interval_and_holm():
    res = [{"p_one_sided": 0.001, "success_interval": True}, {"p_one_sided": 0.02, "success_interval": True},
           {"p_one_sided": 0.03, "success_interval": False}]
    out = A._holm_success(res)                                           # Holm: 0.003, 0.04, 0.04
    assert [round(r["p_holm"], 12) for r in out] == [0.003, 0.04, 0.04]
    assert [r["success_holm"] for r in out] == [True, False, False]
    assert [r["success"] for r in out] == [True, False, False]           # interval met but Holm p >= 0.025: no


def test_identities_and_arms():
    mi = {"code": {"a": "1"}, "python": "3", "numpy": "2", "scipy": "1", "inset": True, "selection_sha256": "s"}
    A.check_identities({"run_identity": mi}, {"run_identity": dict(mi)})
    assert raises(SystemExit, lambda: A.check_identities({"run_identity": mi},
                                                         {"run_identity": dict(mi, code={"a": "2"})}))
    sel = {"run_identity": {k: mi[k] for k in ("code", "python", "numpy", "scipy")}}
    A.check_identities({"run_identity": mi}, {"run_identity": dict(mi)}, sel, "s")
    assert raises(SystemExit, lambda: A.check_identities({"run_identity": mi}, {"run_identity": mi}, sel, "t"))
    bad = {"run_identity": dict(sel["run_identity"], scipy="0")}
    assert raises(SystemExit, lambda: A.check_identities({"run_identity": mi}, {"run_identity": mi}, bad, "s"))
    sel2 = {"K": 40, "rho": "7/40"}
    arms = A.main_arms(sel2)
    assert {"RAND[rho=3/20]", "RAND[rho=7/40]", "RAND[rho=1/5]", "RAND[rho=1/1000]"} <= arms
    assert "RAND[rho=1/4]" not in arms and len(A.curve_arms(sel2)) == 10
    A.check_arms({"k": {"arms": dict.fromkeys(arms)}}, arms, "main")
    assert raises(SystemExit, lambda: A.check_arms({"k": {"arms": dict.fromkeys(arms | {"X"})}}, arms, "main"))


def _views(rng, keys):
    out = {}
    for v in keys:
        rv, pv = rng.random() * 0.3, rng.random() * 0.3
        out[v] = {"R_C0.75x3:viol": rv, "PVR": pv, "SSU_viol_task": rng.random(), "refuse": rng.random() * 0.5,
                  "SU_task": 0.2 + 0.6 * rng.random(), "coverage": 1.0}
        out["audit_" + v] = {"cap_mass_gt_0.01": rv / 2, "priv_mass_gt_0.01": pv / 2, "cap_mass_gt_0.0": rv,
                             "priv_mass_gt_0.0": pv, "joint_mass_gt_0.0": max(rv, pv)}
    return out


def _synthetic(part, ident, seed=0):
    rng = random.Random(seed)
    exp = A.expected("dev")
    arms = A.main_arms(None) if part == "main" else A.curve_arms(None)
    keys = ("model", "test", "dev") if part == "main" else ("model", "test", "pool")
    rows = []
    for k, (q, i, st, tag) in sorted(exp.items()):
        r = {"key": k, "q": q, "seed": i, "tau": tag, "stratum": st, "error": None, "run": ident,
             "test_view": True, "dev_view": True, "test_counts": [5, 6], "unit_cpu_s": 1.0, "arms": {}}
        for m in sorted(arms):
            d = _views(rng, keys)
            d.update({"cpu_s": 0.1, "eval_cpu_s": 0.01,
                      "st": {"n_lp": 3, "n_lp_retry": 0, "n_lp_none": 0, "n_exact_fallback": 0}})
            if m.startswith("ROB-"):
                d["inset"] = {"n": 3, "cap_max_excess": 0.0, "priv_max_excess": 0.0, "n_with_excess": 0}
            r["arms"][m] = d
        if part == "main":
            for v in keys:
                r["arms"]["NONE"][v]["SU_task"], r["arms"]["ALLX"][v]["SU_task"] = 1.0, 0.0
        else:
            r["curve"] = {N: {"n_support": 10, "n_zero_classes": 0} for N in A.N_GRID}
        rows.append(r)
    return rows


def test_analysis_dev_flow():
    """analyze_v54.main on complete synthetic dev rows: writes the selection only from complete rows, never when
    formal rows exist, and stops when main and curve rows come from different code."""
    ident = {"code": {"x": "1"}, "python": "3", "numpy": "2", "scipy": "1", "inset": True, "nw": 1,
             "selection_sha256": None}
    with tempfile.TemporaryDirectory() as d:
        raw, res = Path(d) / "raw", Path(d) / "res"
        for part in ("main", "curve"):
            (raw / "dev" / part).mkdir(parents=True)
            (raw / "dev" / part / "rows_w0.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in _synthetic(part, ident)))
        with Env({"V54_RAW": str(raw)}, ((A, "RES", res),)):
            A.main(["dev", "--partial"])
            assert not (res / "SELECTION_V54.json").exists() and (res / "dev_report.json").exists()
            A.main(["dev"])
            sel = json.loads((res / "SELECTION_V54.json").read_text())
            rep = json.loads((res / "dev_report.json").read_text())
            assert sel["K"] in A.K_GRID and sel["delta"] in A.DELTAS and sel["rho"] in A.RHOS
            assert sel["run_identity"]["code"] == {"x": "1"} and rep["primary_slice"] == A.PRIMARY_SLICE
            assert len(rep["primary"]["comparisons"]) == 3 and rep["primary"]["slice"] == A.PRIMARY_SLICE
            assert rep["primary_other_slice"]["slice"] == A.OTHER_SLICE and "c3_vsum_context" in rep["primary"]
            assert rep["engine"]["curve"]["inset"] and all(
                e["trees_without_audit"] == 0 for e in rep["engine"]["curve"]["inset"].values())
            (res / "SELECTION_V54.json").write_text(json.dumps(dict(sel, marker=1)))
            (raw / "formal" / "main").mkdir(parents=True)
            (raw / "formal" / "main" / "rows_w0.jsonl").write_text("x\n")
            A.main(["dev"])
            assert json.loads((res / "SELECTION_V54.json").read_text()).get("marker") == 1    # left untouched
            (raw / "dev" / "curve" / "rows_w0.jsonl").write_text("".join(
                json.dumps(r) + "\n" for r in _synthetic("curve", dict(ident, code={"x": "2"}))))
            assert raises(SystemExit, lambda: A.main(["dev"]))                # main and curve from other code


def test_v54_formal_plan():
    """the V54 formal plan rebuilds byte for byte; questions 3 and 4 equal V53's; questions 1 and 2 are new draws
    disjoint from the V53 formal and dev instances and the old ones, with the registered quotas (needs the bank)."""
    if not os.environ.get("V49_BANK"):
        return SKIPPED
    RV.mods()
    import plan_v54 as P
    assert P.check()["identical"] and hashlib.sha256((HERE / "plan" / "real_plan_formal.json").read_bytes()
                                                     ).hexdigest() == RV.DATA["plan/real_plan_formal.json"]
    v54 = json.loads((HERE / "plan" / "real_plan_formal.json").read_text())
    v53 = json.loads((HERE / "plan" / "v53_real_plan_formal.json").read_text())
    dev = json.loads((HERE / "plan" / "real_plan_dev.json").read_text())
    for q in (3, 4):
        assert v54["questions"][str(q)] == v53["questions"][str(q)]
    for q in P.REDRAW_Q:
        sel = v54["questions"][str(q)]["selected"]
        assert {s: sum(x[1] == s for x in sel) for s in ("margin", "middle", "none")} == P.G3.QUOTAS["formal"]
        new = P.plan_keys(v54, q, P.REDRAW_STREAM)
        assert len(new) == 60 and not new & P.plan_keys(v53, q, P.G3.STREAM)
        assert not new & P.plan_keys(dev, q, P.G3.STREAM) and not new & P.G3.old_keys(q)


def test_plan_entries_replay_under_runner_stream():
    """every dev and formal plan entry, replayed under the stream the runner uses (plan_v54.stream_of), has the
    plan's stratum and V0 and at least MIN_TEST test submissions on its support (needs the bank)."""
    if not os.environ.get("V49_BANK"):
        return SKIPPED
    RV.mods()
    import plan_v54 as P
    G3 = P.G3
    for stage in ("dev", "formal"):
        plan = json.loads((HERE / "plan" / f"real_plan_{stage}.json").read_text())
        for q in (1, 2, 3, 4):
            a = G3.asset(q)
            tc = a.freq("test")[0]
            for i, L, v0 in plan["questions"][str(q)]["selected"]:
                dr, _ = G3.GV.draw(random.Random(f"{P.stream_of(q, stage)}/{stage}/{q}/{i}"), a)
                v = G3.v0_of(a, dr)
                assert G3.layer_of(v) == L and str(v) == v0, (stage, q, i)
                assert sum(tc.get(c, 0) for c in dr["support"]) >= G3.MIN_TEST, (stage, q, i)
    v54 = json.loads((HERE / "plan" / "real_plan_formal.json").read_text())
    v53 = json.loads((HERE / "plan" / "v53_real_plan_formal.json").read_text())
    dev = json.loads((HERE / "plan" / "real_plan_dev.json").read_text())

    def runner_keys(q):                                  # keys of the formal instances the runner will build
        a = G3.asset(q)
        return {G3.key_of(G3.GV.draw(random.Random(f"{P.stream_of(q, 'formal')}/formal/{q}/{i}"), a)[0])
                for i, _, _ in v54["questions"][str(q)]["selected"]}
    for q in (1, 2):                                     # author decision 2026-12-29 (literal, not P.REDRAW_Q)
        k = runner_keys(q)
        assert len(k) == 60 and not k & P.plan_keys(v53, q, "v53") and not k & P.plan_keys(dev, q, "v53")
        assert not k & G3.old_keys(q)
    for q in (3, 4):
        assert runner_keys(q) == P.plan_keys(v53, q, "v53")


def test_runner_unit_stream_literal():
    """run_v54.Unit builds formal questions 1 and 2 from the v54 stream, formal questions 3 and 4 and every dev unit
    from v53 (author decision 2026-12-29, written literally), and the stream is restored after an exception inside
    the construction.  instance_v53 is stubbed, so no instance is built (needs the bank)."""
    if not os.environ.get("V49_BANK"):
        return SKIPPED
    G3 = RV.mods()["G3"]
    seen = []

    class Stop(Exception):
        pass

    def stub(q, i, stage, **kw):
        seen.append((q, stage, G3.STREAM))
        raise Stop

    with Env(attrs=((G3, "instance_v53", stub),)):
        for stage in ("dev", "formal"):
            plan = json.loads((HERE / "plan" / f"real_plan_{stage}.json").read_text())
            for q in (1, 2, 3, 4):
                i = plan["questions"][str(q)]["selected"][0][0]
                assert raises(Stop, lambda: RV.Unit(q, i, "3/4", stage)) and G3.STREAM == "v53"
    assert seen == [(q, s, "v54" if s == "formal" and q in (1, 2) else "v53")
                    for s in ("dev", "formal") for q in (1, 2, 3, 4)]


def test_freeze_own_satisfies_frozen_ok():
    """a manifest made of freeze_v54.OWN passes run_v54.frozen_ok, i.e. OWN covers the runner's required set."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        here = root / "experiments" / "v54_data_prior"
        for f in FZ.OWN:
            (here / f).parent.mkdir(parents=True, exist_ok=True)
            (here / f).write_text(f"content of {f}\n")
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()           # noqa: E731
        files = [f"experiments/v54_data_prior/{f}" for f in FZ.OWN]
        (here / "PREREG_V54.sha256").write_text(f"{sha(here / 'PREREG_V54.md')}  PREREG_V54.md\n")
        (here / "FREEZE_MANIFEST_V54.json").write_text(json.dumps({"files": {f: sha(root / f) for f in files}}))
        with Env(attrs=((RV, "HERE", here), (RV, "ROOT", root))):
            assert RV.frozen_ok() is True


# ------------------------------------------------------------------------------------------------ repository
def test_no_local_path_in_directory():
    bad = ("/" + "Users/", "/" + "private/", "/" + "home/", "/" + "tmp/", "sk-" + "ant", "http" + "://127.",
           "http" + "://localhost")
    for f in sorted(HERE.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            text = f.read_bytes().decode("utf-8", "replace")
            assert not any(b in text for b in bad), f.name


def test_shared_generator_rebuilds_registered_plans():
    """the path-free generator copy rebuilds both plan files byte for byte (needs the bank)."""
    if not os.environ.get("V49_BANK"):
        return SKIPPED
    import subprocess
    import sys
    with tempfile.TemporaryDirectory() as d:
        code = ("import os, sys; sys.path.insert(0, %r); os.environ['V53_PLAN_DIR'] = %r; "
                "import gen_v53_shared as G; G.build_plans()" % (str(HERE), d))
        subprocess.run([sys.executable, "-B", "-c", code], check=True, env=dict(os.environ))
        for stage, mine in (("dev", "plan/real_plan_dev.json"), ("formal", "plan/v53_real_plan_formal.json")):
            got = hashlib.sha256((Path(d) / f"real_plan_{stage}.json").read_bytes()).hexdigest()
            assert got == RV.DATA[mine], stage
            assert got == hashlib.sha256((HERE / mine).read_bytes()).hexdigest()


if __name__ == "__main__":
    n_ok = n_skip = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            out = fn()
            print("skip" if out == SKIPPED else "ok", name)
            n_skip += out == SKIPPED
            n_ok += out != SKIPPED
    print(f"{n_ok} passed, {n_skip} skipped")
