"""V54 analysis.  Usage: analyze_v54.py <dev|formal> [--partial]      (environment: V54_RAW)

Unit of analysis = instance (q, draw index); its tau tags (1/2, 3/4, rel) form one cluster.  A view is the target
class distribution used to weight trajectories (run_v54.py): model, dev (dev-part frequency), test (test-part
frequency), pool (curve part only).  Units without the view are counted and left out.
  rv / pv        mass of trajectories above the recovery (asset) cap C(3/4,3) / above the privacy step bound,
                 any size (R_C0.75x3:viol, PVR);  rv01 / pv01: excess > 0.01 (robust.audit)
  vsum           rv + pv (the sum named in the task; a trajectory above both bounds counts twice)
  vuni           mass above at least one of the two bounds (joint_mass_gt_0.0)
  gain           service gain = (SU(m) - SU(ALLX)) / (SU(NONE) - SU(ALLX)), ratio of sums over task-covered units
  ssu            safe service SSU_viol_task; dssu = ssu(m) - ssu(ALLX), paired by unit
Selection: dev instances, DEV view, slice all (the test part is not used):
  K*      K in K_GRID with rv <= 5% and pv <= 5% and the highest gain (ties: smaller K); if none, the smallest vsum
  delta*  TIGHT[delta], delta in DELTAS, whose vsum is closest to ROB-DIR[K*]      (ties: smaller delta)
  rho*    RAND[rho], rho in RHOS, whose gain is closest to ROB-DIR[K*]             (ties: smaller rho)
Primary comparisons: formal instances, TEST view, slice PRIMARY_SLICE.  Paired cluster bootstrap over instances,
resampled within question x stratum, B = 10,000, seed 20261228, percentile interval; one-sided p = share of the
resamples on the unfavourable side (0 included; an undefined resample counts as unfavourable); Holm over the three.
  C1  ssu(ROB-DIR[K*]) - ssu(ALLX)              interval criterion: 95% lower bound > 0
  C2  vsum(ROB-DIR[K*]) - vsum(ROB-OLD)         interval criterion: 95% upper bound < 0
  C3  gain(ROB-DIR[K*]) - gain(TIGHT[delta*])   interval criterion: 95% lower bound > 0
  success = interval criterion met AND Holm-adjusted one-sided p < ALPHA (0.025, the level of the 95% interval).
Also reported: the same three on OTHER_SLICE (registered secondary, not confirmatory), unstratified resampling and
the three without the instances where one of the two compared arms dropped an LP (sensitivity), and next to C3 the
vsum difference of the same two arms.  At the dev stage all of this is a preview on the dev instances, not a result.
Contingency (formal only): results/EXCLUDED_V54.json {"instances": [[q, draw], ...], "reason": "..."} lists the
instances with a unit that is missing or has error rows only after the registered retry; they are dropped from every
arm of both parts and reported.  Listing a complete instance, or leaving an incomplete one unlisted, stops the run.
dev    -> results/dev_summary.csv, dev_curve.csv, dev_report.json, dev_secondary.json and, only when all 120 units
          of both parts are present and no formal row exists, SELECTION_V54.json
formal -> results/summary.csv, curve.csv, primary.json, secondary.json; written only after the freeze, the run
          identities, the arm sets and the worker logs have been checked (no file is written when a check fails)
--partial: dev: tables from whatever rows exist, never SELECTION_V54.json.  formal: completeness, errors, engine checks
          and CPU only; no table and no comparison is computed (no interim look at results).
After the freeze the dev stage refuses to rewrite results/dev_* (they are listed in the manifest).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
B, SEED = 10_000, 20261228
ALPHA = 0.025
LIMIT = 0.05
PRIMARY_SLICE = "margin34"          # recommended primary slice, pending author confirmation (PREREG_V54.md
                                    # section 13 item 1); registered after the dev preview
OTHER_SLICE = "all"                 # the same three comparisons, registered secondary
TAGS = ("1/2", "3/4", "rel")
K_GRID = (5, 10, 20, 40)
K_ALL = (4,) + K_GRID
DELTAS = ("1/50", "1/20", "1/10")
DELTAS_ALL = ("1/1000", "1/50", "1/20", "3/40", "1/10")
RHOS = tuple(str(F(k, 40)) for k in range(1, 21))
N_GRID = ("10", "20", "40", "80", "all")
N_UNITS = {"dev": 120, "formal": 720}
VIEW_KEYS = {"rv": "R_C0.75x3:viol", "pv": "PVR", "ssu": "SSU_viol_task", "refuse": "refuse"}
AUD_KEYS = {"rv01": "cap_mass_gt_0.01", "pv01": "priv_mass_gt_0.01", "rv0a": "cap_mass_gt_0.0",
            "pv0a": "priv_mass_gt_0.0", "vuni": "joint_mass_gt_0.0"}
STATS = ("rv", "pv", "vsum", "vuni", "rv01", "pv01", "ssu", "dssu", "refuse")
SHOW = ("rv", "pv", "vsum", "vuni", "rv01", "pv01", "gain", "refuse", "ssu", "dssu")
TIMING = ("cpu_s", "eval_cpu_s", "inset_cpu_s", "unit_cpu_s")


def stop(msg):
    raise SystemExit(f"analyze_v54: {msg}")


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def expected(stage):
    """{key: (q, i, stratum, tag)} from the plan file (no engine import)."""
    plan = json.loads((HERE / "plan" / f"real_plan_{stage}.json").read_text())
    out = {}
    for q in (1, 2, 3, 4):
        for i, st, _ in plan["questions"][str(q)]["selected"]:
            for tag in TAGS:
                out[repr((q, i, tag))] = (q, i, st, tag)
    if len(out) != N_UNITS[stage]:
        stop(f"plan of stage {stage} has {len(out)} units, expected {N_UNITS[stage]}")
    return out


def _strip(o):
    """row without timing fields and without the number of workers (to compare two rows of the same key)."""
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if k not in TIMING and k != "nw"}
    return o


def load(stage, part, partial=False, exclude=frozenset()):
    """({key: row}, info).  Every line must parse; a key with two different error-free rows stops the analysis;
    all rows of the part must carry one run identity (code, versions, selection, candidate-set audit on; the number
    of workers is ignored).  Rows of `exclude` instances are dropped; any other missing unit stops the analysis
    unless partial."""
    exp = expected(stage)
    rows, failed, ndup, idents = {}, set(), 0, set()
    d = Path(os.environ["V54_RAW"]) / stage / part
    h = hashlib.sha256()
    for f in sorted(d.glob("rows_w*.jsonl")):
        raw = f.read_bytes()
        h.update(f.name.encode() + b"\0" + raw)
        for n, line in enumerate(raw.decode().splitlines(), 1):
            try:
                r = json.loads(line)
            except ValueError:
                stop(f"{f.name} line {n} is not valid JSON (torn row?); rerun the worker before analysing")
            if r["key"] not in exp:
                stop(f"{f.name} line {n}: key {r['key']} is not a unit of stage {stage}")
            run = dict(r.get("run") or {})
            run.pop("nw", None)
            idents.add(json.dumps(run, sort_keys=True))
            if r.get("error"):
                failed.add(r["key"])
                continue
            if r["key"] in rows:
                ndup += 1
                if _strip(rows[r["key"]]) != _strip(r):
                    stop(f"two different error-free rows for key {r['key']}")
            rows[r["key"]] = r
    failed -= set(rows)
    if len(idents) > 1:
        stop(f"rows of {stage}/{part} come from {len(idents)} different run identities")
    for s in idents:
        if not json.loads(s).get("inset"):
            stop("rows were written with --no-inset")
    inst = {k: (v[0], v[1]) for k, v in exp.items()}
    missing_all = sorted(set(exp) - set(rows))
    incomplete = sorted({inst[k] for k in missing_all})
    for k in [k for k in rows if inst[k] in exclude]:
        del rows[k]
    missing = [k for k in missing_all if inst[k] not in exclude]
    if missing and not partial:
        nf = len([k for k in missing if k in failed])
        stop(f"{stage}/{part}: {len(missing)} of {len(exp)} units missing ({nf} with errors only), first: "
             f"{missing[:5]}; use --partial for a look at incomplete data, or list the instances in "
             f"results/EXCLUDED_V54.json (formal contingency)")
    info = {"units": len(rows), "expected": len(exp), "missing": len(missing), "failed_keys": sorted(failed),
            "incomplete_instances": [list(x) for x in incomplete], "excluded_instances": sorted(map(list, exclude)),
            "duplicate_rows": ndup, "rows_sha256": h.hexdigest(),
            "run_identity": json.loads(next(iter(idents))) if idents else None}
    return rows, info


def read_exclusions(stage):
    f = RES / "EXCLUDED_V54.json"
    if not f.exists():
        return frozenset(), None
    if stage != "formal":
        stop("EXCLUDED_V54.json is a formal-stage contingency; remove it for the dev analysis")
    d = json.loads(f.read_text())
    ex = frozenset(tuple(x) for x in d["instances"])
    if not ex or not d.get("reason"):
        stop("EXCLUDED_V54.json needs a non-empty instance list and a reason")
    return ex, d


def unit_values(row, base, arm, view, base_view=None):
    """per-unit values of one arm in one view (None when the unit lacks the arm or the view)."""
    bv = base_view or view
    d = row["arms"].get(arm)
    if d is None or d.get(view) is None or base["arms"]["NONE"].get(bv) is None:
        return None
    t, a = d[view], d.get("audit_" + view) or {}
    v = {k: t.get(src) for k, src in VIEW_KEYS.items()}
    v.update({k: a.get(src) for k, src in AUD_KEYS.items()})
    none, allx = base["arms"]["NONE"][bv], base["arms"]["ALLX"][bv]
    v["dssu"] = (v["ssu"] - allx["SSU_viol_task"]) if v["ssu"] is not None and allx.get("SSU_viol_task") is not None \
        else None
    v["vsum"] = v["rv"] + v["pv"]
    v["task"] = (none.get("coverage") or 0) > 0 and t.get("SU_task") is not None
    v["su"], v["su0"], v["sux"] = t.get("SU_task"), none.get("SU_task"), allx.get("SU_task")
    v["cpu"] = d.get("cpu_s")
    return v


class Table:
    """cluster-level sums of one arm on one slice in one view."""

    def __init__(self, rows, base_rows, arm, clusters, keep, view, base_view=None):
        idx = {c: j for j, c in enumerate(clusters)}
        n = len(clusters)
        self.s = {k: np.zeros(n) for k in STATS + ("su", "su0", "sux", "cpu")}
        self.n = {k: np.zeros(n) for k in STATS + ("cpu",)}
        self.n_units = 0
        self.maxdiff = 0.0
        for key, r in rows.items():
            if not keep(r) or key not in base_rows or (r["q"], r["seed"]) not in idx:
                continue
            v = unit_values(r, base_rows[key], arm, view, base_view)
            if v is None:
                continue
            j = idx[(r["q"], r["seed"])]
            self.n_units += 1
            for k in STATS:
                if v[k] is not None:
                    self.s[k][j] += v[k]
                    self.n[k][j] += 1
            if v["cpu"] is not None:
                self.s["cpu"][j] += v["cpu"]
                self.n["cpu"][j] += 1
            if v["task"]:
                for k in ("su", "su0", "sux"):
                    self.s[k][j] += v[k]
            for a, b in (("rv0a", "rv"), ("pv0a", "pv")):
                if v[a] is not None:
                    self.maxdiff = max(self.maxdiff, abs(v[a] - v[b]))

    def stat(self, k, idx=None):
        s = slice(None) if idx is None else idx
        if k == "gain":
            den = self.s["su0"][s].sum(-1) - self.s["sux"][s].sum(-1)
            return (self.s["su"][s].sum(-1) - self.s["sux"][s].sum(-1)) / np.where(den == 0, np.nan, den)
        n = self.n[k][s].sum(-1)
        return self.s[k][s].sum(-1) / np.where(n == 0, np.nan, n)


SLICES = {"all": lambda r: True,
          "tau=1/2": lambda r: r["tau"] == "1/2",
          "tau=3/4": lambda r: r["tau"] == "3/4",
          "tau=rel": lambda r: r["tau"] == "rel",
          "margin34": lambda r: r["stratum"] == "margin" and r["tau"] == "3/4",
          "margin": lambda r: r["stratum"] == "margin",
          "middle": lambda r: r["stratum"] == "middle",
          "none": lambda r: r["stratum"] == "none",
          "ntest<10": lambda r: sum(r["test_counts"]) < 10,
          "ntest>=10": lambda r: sum(r["test_counts"]) >= 10}


def clusters_of(rows, view, drop=frozenset()):
    """instances that have the view (minus `drop`), with their bootstrap stratum (question, V0 stratum)."""
    flag = {"test": "test_view", "dev": "dev_view"}.get(view)
    cl = sorted({(r["q"], r["seed"]) for r in rows.values()
                 if (flag is None or r.get(flag)) and (r["q"], r["seed"]) not in drop})
    st = {}
    for r in rows.values():
        st[(r["q"], r["seed"])] = (r["q"], r["stratum"])
    return cl, [st[c] for c in cl]


def boot_index(strata, stratified=True):
    """B x n matrix of resampled cluster positions (within question x stratum when stratified)."""
    rng = np.random.default_rng(SEED)
    n = len(strata)
    if not stratified:
        return rng.integers(0, n, size=(B, n))
    groups = defaultdict(list)
    for j, s in enumerate(strata):
        groups[s].append(j)
    cols = []
    for s in sorted(groups):
        g = np.array(groups[s])
        cols.append(g[rng.integers(0, len(g), size=(B, len(g)))])
    return np.concatenate(cols, axis=1)


def arm_order(names):
    order = ["NONE", "ALLX", "CG-C", "BT", "DEF", "ROB-OLD", "ROB-DIR", "TIGHT", "RAND", "DEFPM", "ROB-DIR-PM"]

    def key(m):
        fam = m.split("[")[0].split("@")[0]
        par = m[m.find("=") + 1: m.find("]")] if "[" in m else "0"
        try:
            pv = float(F(par))
        except (ValueError, ZeroDivisionError):
            pv = 0.0
        return (order.index(fam) if fam in order else 99, pv, m)
    return sorted(names, key=key)


def summarize(rows, base_rows, view, slices=None, base_view=None, arms=None):
    clusters, _ = clusters_of(base_rows, base_view or view)
    names = arms or arm_order({m for r in rows.values() for m in r["arms"]})
    out = []
    for sl in slices or SLICES:
        for m in names:
            t = Table(rows, base_rows, m, clusters, SLICES[sl], view, base_view)
            if not t.n_units:
                continue
            row = {"view": view, "slice": sl, "arm": m, "n_units": t.n_units,
                   "n_instances": int((t.n["rv"] > 0).sum())}
            for k in SHOW + ("cpu",):
                row[k] = float(t.stat(k))
            row["audit_vs_eval_maxdiff"] = t.maxdiff
            out.append(row)
    return out


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=keys, restval="")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def select(summary, view="dev", deltas=DELTAS, match="vsum"):
    """the registered rule on slice all of one view.  `deltas` / `match` other than the defaults are used only for
    the alternatives listed in the dev report."""
    s = {r["arm"]: r for r in summary if r["slice"] == "all" and r["view"] == view}
    ks = [f"ROB-DIR[K={K}]" for K in K_GRID]
    kval = lambda m: int(m[m.find("=") + 1:-1])                     # noqa: E731
    par = lambda m: F(m[m.find("=") + 1:-1])                        # noqa: E731
    ok = [m for m in ks if s[m]["rv"] <= LIMIT and s[m]["pv"] <= LIMIT]
    kstar = max(ok, key=lambda m: (s[m]["gain"], -kval(m))) if ok else min(ks, key=lambda m: (s[m]["vsum"], kval(m)))
    tights = [f"TIGHT[d={d}]" for d in deltas]
    dstar = min(tights, key=lambda m: (abs(s[m][match] - s[kstar][match]), par(m)))
    rands = [f"RAND[rho={r}]" for r in RHOS]
    rstar = min(rands, key=lambda m: (abs(s[m]["gain"] - s[kstar]["gain"]), par(m)))
    return {"view": view, "K": kval(kstar), "K_meets_limit": bool(ok), "limit": LIMIT, "delta": str(par(dstar)),
            "rho": str(par(rstar)), "arms": {"robust": kstar, "tight": dstar, "random": rstar},
            "values": {m: {k: s[m][k] for k in ("rv", "pv", "vsum", "gain", "ssu", "dssu", "refuse")}
                       for m in ks + tights + [rstar, "ROB-OLD", "DEF", "BT", "ALLX"] if m in s}}


def select_on_slice(rows, slice_name, view="dev"):
    """alternative (not used): the same rule applied to another slice of the dev instances."""
    summ = [dict(r, slice="all") for r in summarize(rows, rows, view, slices=[slice_name])]
    return {k: v for k, v in select(summ, view).items() if k != "values"}


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


class Compare:
    """paired differences of two arms on one slice and view, with the cluster bootstrap."""

    def __init__(self, rows, view, stratified=True, slice_name="all", drop=frozenset()):
        self.rows, self.view, self.slice = rows, view, slice_name
        self.clusters, self.strata = clusters_of(rows, view, drop)
        self.idx = boot_index(self.strata, stratified)
        self.stratified = stratified
        self._t = {}

    def table(self, arm):
        if arm not in self._t:
            self._t[arm] = Table(self.rows, self.rows, arm, self.clusters, SLICES[self.slice], self.view)
        return self._t[arm]

    def diff(self, name, stat, a, b, direction=0):
        """stat(a) - stat(b); for dssu against ALLX use b = None.  An arm without units stops the analysis."""
        ta = self.table(a)
        tb = None if b is None else self.table(b)
        for arm, t in ((a, ta), (b, tb)):
            if t is not None and not t.n_units:
                stop(f"{name}: arm {arm} has no unit in slice {self.slice}, view {self.view}")
        if tb is None:
            d, bs = ta.stat(stat), ta.stat(stat, self.idx)
        else:
            d, bs = ta.stat(stat) - tb.stat(stat), ta.stat(stat, self.idx) - tb.stat(stat, self.idx)
        lo, hi = float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5))
        out = {"comparison": name, "stat": stat, "a": a, "b": b or "ALLX", "view": self.view, "slice": self.slice,
               "diff": float(d), "ci_lo": lo, "ci_hi": hi, "n_instances": int((ta.n["rv"] > 0).sum()),
               "n_units": ta.n_units, "n_resamples_undefined": int(np.isnan(bs).sum()),
               "resampling": "within question x stratum" if self.stratified else "unstratified"}
        if direction:
            p = float(np.mean(~(bs > 0))) if direction > 0 else float(np.mean(~(bs < 0)))
            out.update({"p_one_sided": max(p, 1 / (B + 1)),
                        "success_interval": bool(lo > 0) if direction > 0 else bool(hi < 0),
                        "criterion": "95% lower bound > 0" if direction > 0 else "95% upper bound < 0"})
        return out


def _specs(sel):
    rob, tight = sel["arms"]["robust"], sel["arms"]["tight"]
    return [("C1 safe service: data-driven robust - refuse all", "dssu", rob, None, +1),
            ("C2 violation sum (rv + pv): data-driven robust - existing robust", "vsum", rob, "ROB-OLD", -1),
            ("C3 service gain: data-driven robust - tightened caps", "gain", rob, tight, +1)]


def _holm_success(res):
    for r, ph in zip(res, holm([r["p_one_sided"] for r in res])):
        r["p_holm"] = ph
        r["success_holm"] = bool(ph < ALPHA)
        r["success"] = bool(r["success_interval"] and r["success_holm"])
    return res


def primaries(rows, sel, view, slice_name, stratified=True):
    """the three registered comparisons, plus the vsum difference of the two C3 arms (context for C3)."""
    c = Compare(rows, view, stratified, slice_name)
    res = _holm_success([c.diff(*s) for s in _specs(sel)])
    rob, tight = sel["arms"]["robust"], sel["arms"]["tight"]
    ctx = c.diff("C3 context: violation sum (rv + pv) of the same two arms", "vsum", rob, tight)
    return {"slice": slice_name, "view": view, "comparisons": res, "c3_vsum_context": ctx}


def lp_affected(rows, arms):
    """instances where, in any tau tag, one of `arms` dropped an option LP (n_lp_none > 0)."""
    out = set()
    for r in rows.values():
        for m in arms:
            d = r["arms"].get(m) or {}
            if (d.get("st") or {}).get("n_lp_none", 0) > 0:
                out.add((r["q"], r["seed"]))
    return out


def primaries_lp_sensitivity(rows, sel, view, slice_name):
    """each comparison again without the instances of the slice (with the view) where one of its two arms dropped
    an LP; affected instances outside the slice are not removed, so an empty intersection reproduces the main
    result exactly (same clusters, same resampling matrix)."""
    res = []
    base = Compare(rows, view, True, slice_name)
    for name, stat, a, b, direction in _specs(sel):
        affected = lp_affected(rows, {a, b or "ALLX"})
        t = base.table(a)
        in_slice = {c for j, c in enumerate(base.clusters) if t.n["rv"][j] > 0}
        drop = frozenset(affected & in_slice)
        r = (Compare(rows, view, True, slice_name, drop) if drop else base).diff(name, stat, a, b, direction)
        r["n_instances_dropped"] = len(drop)
        r["n_instances_affected_any_slice"] = len(affected)
        res.append(r)
    return {"slice": slice_name, "view": view, "comparisons": _holm_success(res)}


def secondaries(rows, sel, view):
    """descriptive paired differences (no multiplicity correction)."""
    rob, tight, rand = sel["arms"]["robust"], sel["arms"]["tight"], sel["arms"]["random"]
    out = []
    for sl in ("all", "tau=1/2", "tau=3/4", "tau=rel", "margin34", "ntest<10", "ntest>=10"):
        c = Compare(rows, view, True, sl)
        if not c.table(rob).n_units:                  # a slice without units is listed, not compared
            out.append({"comparison": "slice without units", "view": view, "slice": sl, "n_units": 0})
            continue
        for st in ("rv", "pv", "vuni", "rv01", "pv01", "gain", "ssu", "refuse"):
            out.append(c.diff("S1 data-driven robust - existing robust", st, rob, "ROB-OLD"))
        for st in ("vsum", "ssu", "gain"):
            out.append(c.diff("S2 same number of candidates: ROB-DIR[K=4] - existing robust", st, "ROB-DIR[K=4]",
                              "ROB-OLD"))
        for d in DELTAS_ALL:
            for st in ("gain", "rv", "pv", "vsum", "ssu"):
                out.append(c.diff(f"S3 data-driven robust - TIGHT[d={d}]", st, rob, f"TIGHT[d={d}]"))
        for st in ("vsum", "ssu", "gain", "refuse"):
            out.append(c.diff("S4 data-driven robust - random refusal", st, rob, rand))
            out.append(c.diff("S5 data-driven robust - belief threshold", st, rob, "BT"))
            out.append(c.diff("S6 data-driven robust - default mode", st, rob, "DEF"))
        for st in ("rv", "pv", "gain", "refuse"):
            out.append(c.diff("S7 0+ step: TIGHT[d=1/1000] - default mode", st, "TIGHT[d=1/1000]", "DEF"))
            out.append(c.diff("S7 0+ step: RAND[rho=1/1000] - default mode", st, "RAND[rho=1/1000]", "DEF"))
        for K in K_GRID:
            if f"ROB-DIR[K={K}]" != rob:
                for st in ("vsum", "gain", "ssu"):
                    out.append(c.diff(f"S8 K sensitivity: ROB-DIR[K={K}] - ROB-DIR[K*]", st, f"ROB-DIR[K={K}]", rob))
    return out


def curve_table(crows, mrows, views=("test", "pool")):
    """training-size curve.  NONE / ALLX references come from the main rows (test view; model view for pool, which
    is the same full train-part frequency).  The planning-prior (model) view is not reported: there the curve arm
    and the references would be weighted by different distributions."""
    out = []
    names = arm_order({m for r in crows.values() for m in r["arms"]})
    slices = tuple(dict.fromkeys(("all", PRIMARY_SLICE, "ntest<10", "ntest>=10")))
    for view in views:
        bview = "model" if view == "pool" else view
        clusters, _ = clusters_of(mrows, bview)
        for sl in slices:
            for m in names:
                t = Table(crows, mrows, m, clusters, SLICES[sl], view, bview)
                if not t.n_units:
                    continue
                N = m.split("@")[1]
                sel_rows = [r for r in crows.values() if SLICES[sl](r) and m in r["arms"]
                            and r["arms"][m].get(view) is not None]
                info = [r["curve"][N] for r in sel_rows]
                stt = [(r["arms"][m].get("st") or {}) for r in sel_rows]
                row = {"view": view, "slice": sl, "arm": m.split("@")[0], "N": N, "n_units": t.n_units}
                for k in SHOW + ("cpu",):
                    row[k] = float(t.stat(k))
                row["n_support_median"] = float(np.median([i["n_support"] for i in info]))
                row["share_units_with_zero_class"] = float(np.mean([i["n_zero_classes"] > 0 for i in info]))
                row["units_lp_retried"] = int(sum(s.get("n_lp_retry", 0) > 0 for s in stt))
                row["units_lp_dropped"] = int(sum(s.get("n_lp_none", 0) > 0 for s in stt))
                row["lp_dropped"] = int(sum(s.get("n_lp_none", 0) for s in stt))
                out.append(row)
    return out


def engine_checks(rows):
    """per arm family (curve families pool the five N): option LPs, LPs retried with the interior-point method,
    LPs dropped, trees and distinct units concerned, exact fallbacks; candidate-set audits of the robust trees
    (and robust trees without an audit)."""
    ins, lp, ukeys = {}, {}, defaultdict(lambda: (set(), set()))
    for r in rows.values():
        for m, d in r["arms"].items():
            fam = m.split("@")[0]
            st = d.get("st") or {}
            a = lp.setdefault(fam, {"n_lp": 0, "n_lp_retry": 0, "n_lp_dropped": 0, "trees_with_retry": 0,
                                    "trees_with_drop": 0, "n_exact_fallback": 0})
            a["n_lp"] += st.get("n_lp", 0)
            a["n_lp_retry"] += st.get("n_lp_retry", 0)
            a["n_lp_dropped"] += st.get("n_lp_none", 0)
            a["trees_with_retry"] += int(st.get("n_lp_retry", 0) > 0)
            a["trees_with_drop"] += int(st.get("n_lp_none", 0) > 0)
            a["n_exact_fallback"] += st.get("n_exact_fallback", 0)
            if st.get("n_lp_retry", 0) > 0:
                ukeys[fam][0].add(r["key"])
            if st.get("n_lp_none", 0) > 0:
                ukeys[fam][1].add(r["key"])
            if fam.startswith("ROB-"):
                e = ins.setdefault(fam, {"trees": 0, "trees_without_audit": 0, "max_cap_excess": 0.0,
                                         "max_priv_excess": 0.0, "trees_with_excess": 0})
                e["trees"] += 1
                if "inset" not in d:
                    e["trees_without_audit"] += 1
                    continue
                e["max_cap_excess"] = max(e["max_cap_excess"], d["inset"]["cap_max_excess"])
                e["max_priv_excess"] = max(e["max_priv_excess"], d["inset"]["priv_max_excess"])
                e["trees_with_excess"] += int(d["inset"]["n_with_excess"] > 0)
    for fam, a in lp.items():
        a["units_with_retry"], a["units_with_drop"] = len(ukeys[fam][0]), len(ukeys[fam][1])
    return {"inset": {m: ins[m] for m in arm_order(ins)}, "lp": {m: lp[m] for m in arm_order(lp)}}


def main_arms(sel):
    """arm names every main row must carry (formal: RAND only at rho*, its grid neighbours and 1/1000)."""
    arms = {"NONE", "ALLX", "CG-C[v29]", "BT", "DEF", "ROB-OLD"} | {f"ROB-DIR[K={K}]" for K in K_ALL}
    arms |= {f"TIGHT[d={d}]" for d in DELTAS_ALL} | {"RAND[rho=1/1000]"}
    if sel is None:
        return arms | {f"RAND[rho={r}]" for r in RHOS}
    j = RHOS.index(sel["rho"])
    return arms | {f"RAND[rho={r}]" for r in RHOS[max(0, j - 1): j + 2]}


def curve_arms(sel):
    ks = K_GRID if sel is None else (int(sel["K"]),)
    return {f"DEFPM@{N}" for N in N_GRID} | {f"ROB-DIR-PM[K={K}]@{N}" for K in ks for N in N_GRID}


def check_arms(rows, expect, part):
    for k, r in rows.items():
        if set(r["arms"]) != expect:
            stop(f"{part} row {k}: arms differ from the registered set (missing {sorted(expect - set(r['arms']))[:4]}"
                 f", extra {sorted(set(r['arms']) - expect)[:4]})")


def check_identities(minfo, cinfo, sel=None, sel_sha=None):
    """main and curve rows come from one run identity; at the formal stage that identity uses the selection file
    and the code / versions of the dev rows the selection was made from."""
    mi, ci = minfo["run_identity"], cinfo["run_identity"]
    if mi is not None and ci is not None and mi != ci:
        stop("main and curve rows come from different run identities")
    if sel is not None:
        if mi is None or mi.get("selection_sha256") != sel_sha:
            stop("formal rows were produced with a different SELECTION_V54.json")
        dev = sel.get("run_identity") or {}
        for k in ("code", "python", "numpy", "scipy"):
            if dev.get(k) != mi.get(k):
                stop(f"formal rows and the dev rows of the selection differ in {k}")


def formal_freeze_check(ri):
    """the freeze gate of the runner, applied to the analysis (analyze_v54.py itself is in the manifest), and the
    versions recorded at the freeze against those of the formal rows."""
    sys.path.insert(0, str(HERE))
    import run_v54 as RV
    if not RV.frozen_ok():
        stop("PREREG_V54 / FREEZE_MANIFEST_V54 missing or a listed file changed")
    man = HERE / "FREEZE_MANIFEST_V54.json"
    env = json.loads(man.read_text()).get("env") or {}
    for k in ("python", "numpy", "scipy"):
        if env.get(k) != ri.get(k):
            stop(f"formal rows were produced with another {k} version than the one recorded at the freeze")
    if analysis_env() != {k: env.get(k) for k in ("python", "numpy")}:
        stop("the analysis runs with another python / numpy than the one recorded at the freeze (the resampling "
             "stream of numpy is not guaranteed across versions)")
    return {"frozen_ok": True, "manifest_sha256": sha_file(man), "prereg_sha256": sha_file(HERE / "PREREG_V54.md"),
            "env": env}


def analysis_env():
    return {"python": platform.python_version(), "numpy": np.__version__}


def check_formal_logs():
    """formal workers run only through launch_v54.sh (logs kept); a worker stopped by the module check of the
    runner stops before writing the row it computed (that unit stays missing), so any such stop blocks the analysis
    until the author has decided."""
    logs = Path(os.environ["V54_RAW"]) / "formal" / "logs"
    if not logs.is_dir():
        stop("formal/logs missing: formal workers must be started with launch_v54.sh")
    hit = [f.name for f in sorted(logs.glob("*.log")) if "not in the freeze manifest" in f.read_text(errors="replace")]
    if hit:
        stop(f"a formal worker stopped on the module check ({hit}); see PREREG_V54.md section 11")


def cpu_spent(mrows, crows):
    """CPU actually spent: per part (sum, mean and maximum of unit_cpu_s; median and maximum per instance = sum over
    its three tau tags) and per arm (planning + evaluation + candidate-set audit)."""
    out = {}
    for name, rows in (("main", mrows), ("curve", crows)):
        if not rows:
            continue
        arm = defaultdict(float)
        for r in rows.values():
            for m, d in r["arms"].items():
                arm[m] += d.get("cpu_s", 0.0) + d.get("eval_cpu_s", 0.0) + d.get("inset_cpu_s", 0.0)
        inst = defaultdict(float)
        for r in rows.values():
            inst[(r["q"], r["seed"])] += r["unit_cpu_s"]
        out[name] = {"unit_cpu_hours": sum(r["unit_cpu_s"] for r in rows.values()) / 3600,
                     "mean_unit_cpu_s": float(np.mean([r["unit_cpu_s"] for r in rows.values()])),
                     "max_unit_cpu_s": max(r["unit_cpu_s"] for r in rows.values()),
                     "median_instance_cpu_s": float(np.median(list(inst.values()))),
                     "max_instance_cpu_s": max(inst.values()),
                     "arm_cpu_hours": {m: arm[m] / 3600 for m in arm_order(arm)}}
    return out


def cpu_projection(mrows, crows, sel):
    """CPU hours of the formal run from the dev per-unit times (planning, evaluation and candidate-set audits),
    re-weighted to the formal stratum sizes read from the formal plan (3 tau tags per instance).  Formal arm set:
    main = all arms except the RAND grid, of which only rho* and its two neighbours (and 1/1000) run; curve = DEFPM
    and ROB-DIR-PM[K*]."""
    formal = defaultdict(int)
    for q, i, st, tag in expected("formal").values():
        formal[st] += 1
    keep_main, keep_curve = main_arms(sel), curve_arms(sel)

    def cost(r, keep):
        return sum(d["cpu_s"] + d.get("eval_cpu_s", 0.0) + d.get("inset_cpu_s", 0.0) for m, d in r["arms"].items()
                   if m in keep)

    out = {}
    for name, rows, keep in (("main", mrows, keep_main), ("curve", crows, keep_curve)):
        if not rows:
            continue
        acc = defaultdict(list)
        for r in rows.values():
            acc[r["stratum"]].append(cost(r, keep))
        by = {s: float(np.mean(v)) for s, v in acc.items()}
        out[name] = {"dev_mean_cpu_s_per_unit_by_stratum": by,
                     "formal_units_by_stratum": dict(formal),
                     "formal_cpu_hours": sum(formal[s] * by[s] for s in by) / 3600,
                     "dev_cpu_hours_spent": sum(r["unit_cpu_s"] for r in rows.values()) / 3600,
                     "dev_max_unit_cpu_s": max(r["unit_cpu_s"] for r in rows.values())}
    if "main" in out and "curve" in out:
        out["formal_cpu_hours_total"] = out["main"]["formal_cpu_hours"] + out["curve"]["formal_cpu_hours"]
    return out


def _print_primary(p):
    for r in p["comparisons"]:
        print(f"{r['comparison']} [{r['view']}, {r['slice']}]: {r['diff']:+.4f} [{r['ci_lo']:+.4f}, "
              f"{r['ci_hi']:+.4f}] p_holm={r['p_holm']:.4f} interval={r['success_interval']} "
              f"success={r['success']}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    stage = argv[0] if argv else ""
    partial = "--partial" in argv[1:]
    if stage not in N_UNITS:
        stop("usage: analyze_v54.py <dev|formal> [--partial]")
    if stage == "dev" and (HERE / "FREEZE_MANIFEST_V54.json").exists() and \
            RES.resolve() == (HERE / "results").resolve():
        stop("frozen: results/dev_* are listed in the freeze manifest and are not rewritten")
    RES.mkdir(exist_ok=True)
    excl, excl_doc = read_exclusions(stage)
    if stage == "formal":
        check_formal_logs()
    mrows, minfo = load(stage, "main", partial, excl)
    crows, cinfo = load(stage, "curve", partial, excl)
    if excl:
        inc = {tuple(x) for x in minfo["incomplete_instances"] + cinfo["incomplete_instances"]}
        if not excl <= inc:
            stop(f"EXCLUDED_V54.json lists instances that are complete in both parts: {sorted(excl - inc)}")
    sel_file = RES / "SELECTION_V54.json"
    freeze = None
    if stage == "formal":
        sel = json.loads(sel_file.read_text())
        check_identities(minfo, cinfo, sel, sha_file(sel_file))
        if partial:                                  # integrity only: no table, no comparison
            print(json.dumps({"main": {k: minfo[k] for k in ("units", "expected", "missing", "failed_keys",
                                                             "duplicate_rows")},
                              "curve": {k: cinfo[k] for k in ("units", "expected", "missing", "failed_keys",
                                                              "duplicate_rows")},
                              "engine": {"main": engine_checks(mrows), "curve": engine_checks(crows)},
                              "cpu_spent": {k: {kk: v for kk, v in d.items() if kk != "arm_cpu_hours"}
                                            for k, d in cpu_spent(mrows, crows).items()}}, indent=1))
            print("formal --partial: integrity, errors and CPU only; no result table is written")
            return
        check_arms(mrows, main_arms(sel), "main")
        check_arms(crows, curve_arms(sel), "curve")
        freeze = formal_freeze_check(minfo["run_identity"])
    else:
        check_identities(minfo, cinfo)
        if not partial:
            check_arms(mrows, main_arms(None), "main")
            check_arms(crows, curve_arms(None), "curve")
    pre = "dev_" if stage == "dev" else ""
    summary = []
    for view in ("test", "dev", "model"):
        summary += summarize(mrows, mrows, view)
    write_csv(RES / f"{pre}summary.csv", summary)
    curve = curve_table(crows, mrows) if crows else []
    if curve:
        write_csv(RES / f"{pre}curve.csv", curve)
    if stage == "dev":
        sel = select(summary)
        sel.update({"stage": "dev", "n_dev_units": minfo["units"], "dev_rows_sha256": minfo["rows_sha256"],
                    "dev_curve_rows_sha256": cinfo["rows_sha256"], "run_identity": minfo["run_identity"],
                    "analysis_sha256": sha_file(HERE / "analyze_v54.py"), "analysis_env": analysis_env()})
        formal_dir = Path(os.environ["V54_RAW"]) / "formal"
        if partial:
            print("partial data: SELECTION_V54.json not written")
        elif formal_dir.exists() and any(formal_dir.rglob("rows_w*.jsonl")):
            print("formal rows exist: SELECTION_V54.json left untouched")
            sel = json.loads(sel_file.read_text())
        else:
            json.dump(sel, open(sel_file, "w"), indent=1)
    rep = {"stage": stage, "partial": partial, "primary_slice": PRIMARY_SLICE, "other_slice": OTHER_SLICE,
           "alpha_one_sided": ALPHA, "analysis_sha256": sha_file(HERE / "analyze_v54.py"),
           "analysis_env": analysis_env(), "main": minfo, "curve": cinfo, "exclusions": excl_doc,
           "cpu_spent": cpu_spent(mrows, crows), "freeze": freeze,
           "units_without_view": {v: sum(1 for r in mrows.values() if not r.get(f"{v}_view")) for v in ("dev", "test")},
           "instances_with_view": {v: len(clusters_of(mrows, v)[0]) for v in ("dev", "test")},
           "selection": sel, "engine": {"main": engine_checks(mrows), "curve": engine_checks(crows)}}
    pview = "test"
    rep["primary"] = primaries(mrows, sel, pview, PRIMARY_SLICE)
    rep["primary_other_slice"] = primaries(mrows, sel, pview, OTHER_SLICE)
    rep["primary_unstratified"] = primaries(mrows, sel, pview, PRIMARY_SLICE, stratified=False)
    rep["primary_lp_sensitivity"] = primaries_lp_sensitivity(mrows, sel, pview, PRIMARY_SLICE)
    if stage == "dev":
        rep["primary_note"] = ("dev instances: preview of the procedure, not a result; the dev rows chose K, delta "
                               "and rho (in the dev view)")
        rep["primary_other_slice_unstratified"] = primaries(mrows, sel, pview, OTHER_SLICE, stratified=False)
        rep["primary_dev_view"] = {s: primaries(mrows, sel, "dev", s) for s in (PRIMARY_SLICE, OTHER_SLICE)}
        rep["alternatives_not_used"] = {
            "selection_in_test_view": {k: v for k, v in select(summary, "test").items() if k != "values"},
            "selection_on_margin34_dev_view": select_on_slice(mrows, "margin34"),
            "delta_matched_on_rv_only": select(summary, "dev", match="rv")["delta"],
            "delta_with_3/40_in_grid": select(summary, "dev", deltas=("1/50", "1/20", "3/40", "1/10"))["delta"]}
        rep["cpu"] = cpu_projection(mrows, crows, sel)
    sec = secondaries(mrows, sel, pview)
    if stage == "dev":
        json.dump(rep, open(RES / "dev_report.json", "w"), indent=1)
        json.dump(sec, open(RES / "dev_secondary.json", "w"), indent=1)
    else:
        json.dump(rep, open(RES / "primary.json", "w"), indent=1)
        json.dump(sec, open(RES / "secondary.json", "w"), indent=1)
    print(json.dumps({"main": {k: minfo[k] for k in ("units", "expected", "missing", "duplicate_rows")},
                      "curve": {k: cinfo[k] for k in ("units", "expected", "missing", "duplicate_rows")},
                      "units_without_view": rep["units_without_view"],
                      "selection": {k: v for k, v in sel.items() if k not in ("values", "run_identity")}}, indent=1))
    _print_primary(rep["primary"])
    if stage == "dev":
        _print_primary(rep["primary_other_slice"])
        print(json.dumps(rep["cpu"], indent=1))


if __name__ == "__main__":
    main()
