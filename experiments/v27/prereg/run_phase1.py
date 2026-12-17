"""EduJoint 第一阶段正式运行器（PREREG_EDUJOINT_FINAL.md §10）。模拟分布层；不是真实数据实验。

本文件只运行**登记过的种子段**；正式种子段只有在冻结文件 PREREG_EDUJOINT_FINAL.sha256 存在且全部哈希核对通过、
并显式给出 --formal 时才会运行。空跑种子 699990–699992（登记为空跑，数值不报告）用于端到端管线检查。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v27/prereg/run_phase1.py --dry-run [--workers 2] [--impl fast|exact]
    # 冻结后（主会话核对哈希、用户授权）：
    PYTHONPATH=. .../python -B experiments/v27/prereg/run_phase1.py --formal --layers A,ANF --workers 4

输出：
  仓库内（只存汇总，无原始轨迹）：experiments/v27/prereg/results/<tag>/units.jsonl   每行一个 (layer, seed, tau, method)
                                  experiments/v27/prereg/results/<tag>/progress.json
                                  experiments/v27/prereg/results/<tag>/STOP.json       （触发停止规则时）
  仓库外（受控目录）：/Users/MBP/Exp/CogniGuard/.project/raw_v27/<tag>/<layer>/<seed>_<tau>/<method>.pkl.gz
                      （逐步执行树、逐信息集决策记录、事件集合；可重算）

断点续跑：启动时读 units.jsonl，按 (layer, seed, tau, method) 跳过已完成的记录；一个 (layer, seed, tau) 单位里缺哪些
方法就只补哪些（其余方法的事件集合从原始目录读回，用于配对标签 _pair）。
记录种类：method ∈ 方法代码（见 METHODS）∪ {"_unit"（实例结构、S0–S3、D3-S）, "_pair"（S4/S5 配对标签、D3-P、SEQ≡M1）}。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import pickle  # noqa: E402
import random  # noqa: E402
import resource  # noqa: E402
import statistics  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
ROOT = EXP.parent
RAW_ROOT = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v27")
SCALE_REPORT = EXP / "v27" / "scale" / "SCALE_REPORT.md"
FREEZE_FILE = HERE / "PREREG_EDUJOINT_FINAL.sha256"

# ------------------------------------------------------------------------------------------------ registered seeds
# PREREG_EDUJOINT_FINAL.md §3。任何不在下表中的种子一律拒绝。
SEGMENTS = {
    "A": (700000, 700999),      # A 主分布层（模拟分布层），1,000 个种子
    "ANF": (701000, 701499),    # A-NF 结构补充层（请求序列不含"完整结果"反馈单元），500 个种子
}
DRY_SEEDS = (699990, 699991, 699992)   # 空跑（管线检查），两层都用；数值不报告
TAUS = (F(1, 2), F(3, 4))
KAPPA_MAIN = 1 - F(1, 1000)

# templates whose option units include a "完整结果" (full per-test result) unit: gen.TEMPLATES / tests2_units / order3
FULL_RESULT_TEMPLATES = frozenset({"why", "stage", "stage2", "same"})
ANF_MAX_REDRAWS = 10000

# ------------------------------------------------------------------------------------------------ methods
# code -> (family, spec).  family "algo": v26 Cfg (km, sel, mode, eta); family "v25": v25 methods.chooser arm.
METHODS_ALL = {
    "J2|IMM": ("algo", ("v2", "IMMEDIATE", "joint", None)),     # M3 主方法 KM-v2+IMMEDIATE
    "K2|IMM": ("algo", ("v2", "IMMEDIATE", "comb", None)),
    "P|IMM": ("algo", ("v1", "IMMEDIATE", "prob", None)),
    "J1|IMM": ("algo", ("v1", "IMMEDIATE", "joint", None)),     # M1 KM-v1+IMMEDIATE
    "K1|IMM": ("algo", ("v1", "IMMEDIATE", "comb", None)),
    "J2|OPD": ("algo", ("v2", "OPD", "joint", None)),           # M4 KM-v2+OPD（附加 / 消融）
    "K2|OPD": ("algo", ("v2", "OPD", "comb", None)),
    "P|OPD": ("algo", ("v1", "OPD", "prob", None)),
    "J1|OPD": ("algo", ("v1", "OPD", "joint", None)),           # M2 KM-v1+OPD
    "K1|OPD": ("algo", ("v1", "OPD", "comb", None)),
    "J2|IMM|eta1": ("algo", ("v2", "IMMEDIATE", "joint", F(1))),  # η > β 敏感性（策略随 η 改变）
    "MOD": ("v25", "MOD"),
    "NONE": ("v25", "NONE"),
    "SEQ": ("v25", "SEQ"),
}
LAYER_METHODS = {
    "A": tuple(METHODS_ALL),
    "ANF": ("J2|IMM", "K2|IMM", "P|IMM", "J1|IMM", "K1|IMM", "P|OPD", "J1|OPD", "K1|OPD", "MOD", "SEQ"),
}
# triads for S4/S5 (same controller): name -> (joint, K-only, P-only, sigma-native km)
TRIADS = {
    "KM1-IMM": ("J1|IMM", "K1|IMM", "P|IMM"),
    "KM1-OPD": ("J1|OPD", "K1|OPD", "P|OPD"),
    "KM2-IMM": ("J2|IMM", "K2|IMM", "P|IMM"),
    "KM2-OPD": ("J2|OPD", "K2|OPD", "P|OPD"),
    "MOD": ("MOD", "K1|IMM", "P|IMM"),
    "KM1-OPD@IMMcomp": ("J1|OPD", "K1|IMM", "P|IMM"),     # 补充：共同前提（IMMEDIATE 组件）
}


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


def ffloat(x):
    return float(x) if isinstance(x, F) else x


# ------------------------------------------------------------------------------------------------ seed registry
def seed_layer_ok(layer, seed, dry):
    if dry:
        if seed not in DRY_SEEDS:
            raise ValueError(f"dry-run seed {seed} not registered")
        return True
    lo, hi = SEGMENTS[layer]
    if not lo <= seed <= hi:
        raise ValueError(f"seed {seed} outside registered segment {layer} {lo}-{hi}")
    return True


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_freeze(impl):
    """formal runs only: frozen hash file present and every listed file matches; fast impl validated."""
    if not FREEZE_FILE.exists():
        raise SystemExit(f"[refuse] {FREEZE_FILE.name} 不存在：预注册尚未冻结，不能运行正式种子")
    bad = []
    for line in FREEZE_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        h, p = line.split(None, 1)
        p = p.lstrip("*")
        fp = (ROOT / p) if not os.path.isabs(p) else Path(p)
        if not fp.exists() or sha256(fp) != h:
            bad.append(p)
    if bad:
        raise SystemExit(f"[refuse] 冻结哈希不符：{bad}")
    if impl == "fast":
        first = SCALE_REPORT.read_text().splitlines()[0].strip() if SCALE_REPORT.exists() else ""
        if first != "VALIDATED: yes":
            raise SystemExit("[refuse] 加速版未通过验证（SCALE_REPORT.md 首行不是 'VALIDATED: yes'）；改用 --impl exact")


# ------------------------------------------------------------------------------------------------ instances
def _seg(layer, seed, dry):
    return (DRY_SEEDS[0], DRY_SEEDS[-1]) if dry else SEGMENTS[layer]


def anf_layer1(gen, seed):
    """gen.layer1 with the A-NF structural condition: the request sequence contains no template whose option units
    include a full-result unit.  Attempt 0 uses the instance RNG exactly as gen.layer1 would; attempt i >= 1 redraws
    the sequence from the deterministic sub-stream Random('v27/ANF/seq/{seed}/{i}').  Asset pick, pool, programs and
    x_T draws are identical to gen.layer1(seed).  Never looks at any mechanism result."""
    rng = random.Random(f"v25/L1/pick/{seed}")
    ak = rng.choice(["A1", "A1", "A2", "A3", "A3"])
    weights = gen.L1_WEIGHTS_O3 if ak == "A2" else gen.L1_WEIGHTS_T2
    box = {}

    def seqspec(r):
        for i in range(ANF_MAX_REDRAWS):
            sub = r if i == 0 else random.Random(f"v27/ANF/seq/{seed}/{i}")
            s = gen.sample_seq(sub, weights)
            if not any(t in FULL_RESULT_TEMPLATES for _, t in s):
                box["redraws"] = i
                return s
        raise RuntimeError("A-NF: structural condition not met within cap")
    if ak == "A2":
        inst = gen.order3_instance("L1", seed, layer="L1", seqspec=seqspec)
    else:
        inst = gen.tests2_instance(ak, "L1", seed, layer="L1", seqspec=seqspec)
    return inst, box["redraws"]


def make_instance(layer, seed, tau, dry):
    seed_layer_ok(layer, seed, dry)
    import gen
    lo, hi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = _seg(layer, seed, dry)      # runtime only; gen.py is not modified
    try:
        if layer == "A":
            inst, redraws = gen.layer1(seed), None
        else:
            inst, redraws = anf_layer1(gen, seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = lo, hi
    inst.I.tau = F(tau)                                    # fengine reads self.tau dynamically (thr = max(tau, V1))
    inst.meta["tau"] = str(F(tau))
    return inst, redraws


def structural(inst):
    I, meta = inst.I, inst.meta
    kinds = sorted({meta["units"][u]["kind"] for ti in inst.seq for u in I.types[ti][1]})
    return {"class": meta.get("class"), "asset": meta.get("asset"), "n_worlds": len(I.Y), "H": len(inst.seq),
            "templates": [r.get("template") for r in meta.get("requests", [])], "unit_kinds": kinds,
            "has_full_result": any("完整结果" in k for k in kinds), "V1_prior": meta.get("V1_prior"),
            "targets": list(meta.get("targets", [])), "excluded": meta.get("excluded") or [],
            "N": I.N, "k_comb": I.k_comb, "k_prob": I.k_prob}


# ------------------------------------------------------------------------------------------------ metrics helpers
def p_prefixes(I, trees, seq, views):
    """same logic as v25 methods.p_events, returning the violating prefix nodes (any view)."""
    from km2 import V1
    viol, pf = 0, set()
    for t, ti in enumerate(seq):
        r = I.types[ti][0]
        for c in views:
            if r not in c:
                continue
            pre = {k: I.agg(g) for k, g in I.group(trees[t], c).items()}
            for k, g in I.group(trees[t + 1], c).items():
                cell, obs = k
                kpre = (cell, tuple(e for e in obs if e[0] < t))
                if V1(I.agg(g), I.sec) > I.thr(pre[kpre]):
                    viol += 1
                    pf |= set(g)
    return viol, pf


def service_metrics(A, V25, inst, trees, k2_final_nodes):
    """per-step normalised utility (eta = beta and eta > beta evaluation), compliance utility (steps on KM-v2- or
    posterior-violating prefixes count 0), conjunctive joint-safe task success (Gamma = whole request sequence)."""
    I = inst.I
    H = len(inst.seq)
    vc = I.views_comb
    k2_nodes = {}
    for t in range(1, H + 1):
        k2_nodes[t] = k2_final_nodes if t == H else V25.km2_events(inst, trees[t], vc)[1]
    pviol, pf = p_prefixes(I, trees, inst.seq, I.views_prob)
    out = {}
    for tag, eta in (("b", None), ("e1", F(1))):
        thr_eff = I.beta if eta is None else eta
        U = CU = F(0)
        for t in range(1, H + 1):
            for nd, w in trees[t].items():
                o = nd[1][-1][1]
                u = A.U_eta(I, o, eta)
                U += w * u
                if nd not in k2_nodes[t] and nd not in pf:
                    CU += w * u
        jts = F(0)
        for nd, w in trees[H].items():
            y, hist = nd
            if nd in k2_nodes[H] or any((y, hist[:j]) in pf for j in range(1, H + 1)):
                continue
            if all(o[0] != "X" and A.U_eta(I, o, eta) >= thr_eff for _, o in hist):
                jts += w
        out[f"U_{tag}"] = U / H
        out[f"CU_{tag}"] = CU / H
        out[f"JTS_{tag}"] = jts
    out["p_viol_recount"] = pviol
    return out


def asset_summary(inst, km2_events):
    """asset = KM-v2 target id; equal weights over the instance's targets (PREREG §5)."""
    tg = list(inst.meta.get("targets", []))
    rec, single, mass = {t: False for t in tg}, {t: False for t in tg}, defaultdict(lambda: defaultdict(F))
    for (c, tid, y), w in km2_events.items():
        if w:
            rec[tid] = True
            if len(c) == 1:
                single[tid] = True
            mass[tid][c] += w
    n = len(tg)
    return {"n_targets": n, "rec": {t: rec[t] for t in tg},
            "rec_frac": (sum(rec.values()) / n) if n else None,
            "crossrecip_only": {t: rec[t] and not single[t] for t in tg},
            "rec_mass_worstview": {t: str(max(mass[t].values())) if mass[t] else "0" for t in tg}}


# ------------------------------------------------------------------------------------------------ one method run
def run_method(code, inst, impl):
    import algos_fast as FA
    A = FA.A
    import methods as V25
    from fengine import ORDER
    fam, spec = METHODS_ALL[code]
    ctx = A.Ctx(inst)
    I = inst.I
    c0, t0 = time.process_time(), time.perf_counter()
    ties = defaultdict(int)
    stat = {}
    cfg = None
    if fam == "algo":
        km, sel, mode, eta = spec
        cfg = A.Cfg(km, sel, mode, kappa=KAPPA_MAIN, eta=eta)
        st = FA.FStats() if impl == "fast" else A.Stats()

        def chooser(G, ti):
            items = FA.menu(ctx, G, ti, cfg, st, FA.FAST) if impl == "fast" else A.menu(ctx, G, ti, cfg, st)
            okey = lambda it: (ORDER[it[0]], it[1])                                         # noqa: E731
            if cfg.sel == "IMMEDIATE":
                top = max(it[3] for it in items)
                ties["imm_top_ties"] += len({(it[0], it[1]) for it in items if it[3] == top}) > 1
                return min(items, key=lambda it: (-it[3], okey(it)))
            vals = {id(it): A.opd_value(ctx, G, it, cfg) for it in items}
            top = max(vals.values())
            tied = [it for it in items if vals[id(it)] == top]
            best = min(items, key=lambda it: (-vals[id(it)], okey(it)))
            if len({(it[0], it[1]) for it in tied}) > 1:
                ties["opd_top_ties"] += 1
                alt = min(tied, key=lambda it: (-it[3], okey(it)))          # registered tie-sensitivity rule
                ties["opd_tie_alt_differs"] += (alt[0], alt[1]) != (best[0], best[1])
            return best
        trees, recs = FA.build_rec(ctx, inst.seq, cfg, chooser, st)
        stat = {"n_lp": st.n_lp, "lp_infeasible": getattr(st, "lp_infeasible", 0),
                "cert_fail": {f"{k[0]}:{k[1]}": v for k, v in st.cert_fail.items()},
                "only_X_infosets": st.only_X_infosets}
        if impl == "fast":
            stat.update({"levels": dict(st.level), "recheck_fail": dict(st.recheck_fail),
                         "numeric": dict(st.numeric), "float_infeasible": st.float_infeasible,
                         "exact_infeasible": st.exact_infeasible, "l1_tries": st.l1_tries,
                         "l1_gate_reject": st.l1_gate_reject, "float_status": {str(k): v for k, v in
                                                                                st.float_status.items()}})
        dec = [{"t": r["t"], "kind": r["kind"], "oi": r["oi"], "value": r["value"], "mass": r["mass"]} for r in recs]
    else:
        trees, ms = V25.build_tree(I, inst.seq, V25.chooser(inst, spec))
        recs, dec = None, None
    c_build, t_build = time.process_time() - c0, time.perf_counter() - t0
    c1 = time.process_time()
    a = A.audit(ctx, trees, inst.seq)
    k2_nodes = V25.km2_events(inst, trees[-1], I.views_comb)[1]
    sm = service_metrics(A, V25, inst, trees, k2_nodes)
    ev1 = V25.exp_v1_end(I, trees[-1], I.views_prob)
    c_audit = time.process_time() - c1
    if sm["p_viol_recount"] != a["p_viol"]:
        raise AssertionError("posterior audit recount mismatch")
    # contract (the semantics the method claims to enforce); NONE claims nothing; MOD claims nothing jointly
    if fam == "algo":
        res_c = {"invariant_breaks": ctx.invariant_breaks, "cert_fail": stat["cert_fail"], "p_viol": a["p_viol"],
                 "km2_mass": a["km2_mass"], "km1_mass": a["km1_mass"]}
        contract_ok = A.contract(res_c, cfg)
        claims = {"joint": f"KM-{cfg.km}+P", "comb": f"KM-{cfg.km}", "prob": "P"}[cfg.mode]
    elif spec == "SEQ":
        contract_ok = a["p_viol"] == 0 and a["km1_mass"] == 0
        claims = "KM-v1+P"
    else:
        contract_ok, claims = None, "none"
    causes = a["km2_causes"]
    rec = {"method": code, "impl": impl if fam == "algo" else "exact(v25)", "kappa": str(KAPPA_MAIN),
           "eta": "beta" if (fam != "algo" or spec[3] is None) else str(spec[3]),
           "claims": claims, "contract_ok": contract_ok,
           "audit4": "VIOLATION" if (a["km2_mass"] > 0 or a["p_viol"] > 0) else "PASS",
           "km1_mass": a["km1_mass"], "km2_mass": a["km2_mass"], "blind_mass": a["blind_mass"],
           "km2_dec_mass": causes.get("decision", F(0)), "km2_con_mass": causes.get("content", F(0)),
           "p_viol": a["p_viol"], "p_mass": a["p_mass"],
           **{k: v for k, v in sm.items() if k != "p_viol_recount"},
           "rates": A.out_rates(trees), "ev1_end_max": max(ev1.values()) if ev1 else None,
           "asset": asset_summary(inst, a["km2_events"]), "n_infosets": sum(len(I.group(trees[t], (I.types[ti][0],)))
                                                                            for t, ti in enumerate(inst.seq)),
           "nodes": len(trees[-1]), "stats": stat, "ties": dict(ties),
           "invariant_breaks": ctx.invariant_breaks,
           "t_build_s": t_build, "cpu_build_s": c_build, "cpu_audit_s": c_audit}
    raw = {"trees": trees, "dec": dec, "km1_events": a["km1_events"], "km2_events": a["km2_events"],
           "p_events": a["p_events"], "km2_causes": causes}
    return rec, raw


# ------------------------------------------------------------------------------------------------ pairing (S4 / S5)
def triad_labels(J, K, P, Jr, Kr, Pr):
    """J/K/P: summary records; Jr/Kr/Pr: raw event dicts.  sigma in {v1, v2}."""
    out = {}
    for sig, mk, ek in (("v1", "km1_mass", "km1_events"), ("v2", "km2_mass", "km2_events")):
        premK, premP = K[mk] == 0, P["p_viol"] == 0
        prem = premK and premP
        failK, failP = J[mk] > 0, J["p_viol"] > 0
        newK = {e: w for e, w in Jr[ek].items() if e not in Kr[ek] and e not in Pr[ek]}
        newP = {e: w for e, w in Jr["p_events"].items() if e not in Kr["p_events"] and e not in Pr["p_events"]}
        out[sig] = {"premise": prem, "premK": premK, "premP": premP, "J_fail": failK or failP,
                    "S4": bool(prem and (failK or failP)), "S4_side": ("K" if failK else "") + ("P" if failP else ""),
                    "S5": bool(newK or newP), "S5_K_mass": sum(newK.values(), F(0)),
                    "S5_P_mass": sum(newP.values(), F(0)),
                    "J_events": len(Jr[ek]), "J_events_in_P": sum(e in Pr[ek] for e in Jr[ek]),
                    "J_events_in_K": sum(e in Kr[ek] for e in Jr[ek]), "J_events_new": len(newK),
                    "J_mass": J[mk], "J_mass_new": sum(newK.values(), F(0))}
    out["comp_contract_ok"] = bool(K.get("contract_ok") and P.get("contract_ok"))      # no AT-iv
    return out


def pair_record(methods, summ, raw):
    rec = {"method": "_pair", "triads": {}, "D3P": {}}
    for name, (j, k, p) in TRIADS.items():
        if j in methods and k in methods and p in methods:
            rec["triads"][name] = triad_labels(summ[j], summ[k], summ[p], raw[j], raw[k], raw[p])
    for sel in ("IMM", "OPD"):
        if f"P|{sel}" in summ:
            rec["D3P"][sel] = summ[f"P|{sel}"]["km2_dec_mass"] > 0
    if "SEQ" in raw and "J1|IMM" in raw:
        rec["seq_eq_J1IMM"] = raw["SEQ"]["trees"][-1] == raw["J1|IMM"]["trees"][-1]
    return rec


# ------------------------------------------------------------------------------------------------ worker
def raw_path(tag, layer, seed, tau, method):
    return RAW_ROOT / tag / layer / f"{seed}_{str(tau).replace('/', '-')}" / (method.replace("|", "_") + ".pkl.gz")


def worker(task):
    layer, seed, tau, todo, tag, impl, dry = task
    tau = F(tau)
    t_wall, c_wall = time.time(), time.process_time()
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
    sys.path.insert(0, str(EXP / "v27" / "scale"))
    sys.path.insert(0, str(EXP / "v27" / "cases"))
    import algos_fast  # noqa: F401  (inserts v26 impl, v25 proto, v24 semantics, v23 fengine)
    import recheck_labels as RL                         # D3-S definition (read-only import)
    inst, redraws = make_instance(layer, seed, tau, dry)
    base = {"layer": layer, "seed": seed, "tau": str(tau), "dry": dry}
    out = []
    if "_unit" in todo:
        c0 = time.process_time()
        d3 = RL.d3_structural(inst)
        st = structural(inst)
        out.append({**base, "method": "_unit", **st, "redraws": redraws, "D3S": d3["D3S"], "D3S_a_any": d3["a_any"],
                    "D3S_b_any": d3["b_any"], "cpu_d3s_s": time.process_time() - c0})
        rp = raw_path(tag, layer, seed, tau, "_unit")
        rp.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(rp, "wb") as fh:
            pickle.dump({"d3s_steps": d3["steps"], "meta": fs(inst.meta)}, fh)
    methods = LAYER_METHODS[layer]
    summ, raw = {}, {}
    for code in methods:
        if code not in todo:
            continue
        rss_b = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
        rec, rw = run_method(code, inst, impl)
        rec["rss_peak_MB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
        rec["rss_before_MB"] = rss_b
        rp = raw_path(tag, layer, seed, tau, code)
        rp.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(rp, "wb") as fh:
            pickle.dump(rw, fh)
        summ[code], raw[code] = rec, rw
        out.append({**base, **fs(rec)})
    if "_pair" in todo:
        for code in methods:                                # methods finished in an earlier session: reload
            if code not in raw:
                rp = raw_path(tag, layer, seed, tau, code)
                with gzip.open(rp, "rb") as fh:
                    raw[code] = pickle.load(fh)
                summ[code] = _reload_summary(tag, layer, seed, tau, code)
        out.append({**base, **fs(pair_record(methods, summ, raw))})
    for r in out:
        r["unit_wall_s"] = time.time() - t_wall
        r["unit_cpu_s"] = time.process_time() - c_wall
        r["unit_rss_peak_MB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
        r["rss_base_MB"] = rss0
    return out


_SUMMARY_CACHE = {}


def _reload_summary(tag, layer, seed, tau, code):
    """summary record of a method finished earlier (exact Fractions restored for the fields pairing needs)."""
    p = HERE / "results" / tag / "units.jsonl"
    if p not in _SUMMARY_CACHE:
        d = {}
        for line in p.read_text().splitlines():
            r = json.loads(line)
            d[(r["layer"], r["seed"], r["tau"], r["method"])] = r
        _SUMMARY_CACHE[p] = d
    r = dict(_SUMMARY_CACHE[p][(layer, seed, str(tau), code)])
    for k in ("km1_mass", "km2_mass", "km2_dec_mass"):
        r[k] = F(r[k])
    return r


# ------------------------------------------------------------------------------------------------ driver
def stop_reason(rec):
    m = rec["method"]
    if m.startswith("_"):
        return None
    if rec.get("invariant_breaks"):
        return f"invariant break in {m}"
    if rec.get("contract_ok") is False:
        return f"contract failure ({rec.get('claims')}) in {m}"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="空跑种子 699990–699992（两层），数值不报告")
    ap.add_argument("--formal", action="store_true", help="正式种子（需要冻结哈希文件）")
    ap.add_argument("--layers", default="A,ANF")
    ap.add_argument("--taus", default="1/2,3/4")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--impl", choices=("fast", "exact"), default="fast")
    ap.add_argument("--tag", default=None, help="输出子目录；默认 phase1（正式）/ dryrun_<impl>（空跑）")
    ap.add_argument("--max-units", type=int, default=None, help="只调试用：本次最多跑多少个 (layer, seed, tau) 单位")
    ap.add_argument("--progress-every", type=float, default=30.0, help="progress.json 刷新间隔（秒）")
    args = ap.parse_args()
    if args.dry_run == args.formal:
        raise SystemExit("必须且只能给出 --dry-run 或 --formal 之一")
    if args.formal:
        check_freeze(args.impl)
    dry = args.dry_run
    tag = args.tag or (f"dryrun_{args.impl}" if dry else "phase1")
    if not dry and not tag.startswith("phase1"):
        raise SystemExit("正式运行的 tag 必须以 phase1 开头")
    layers = [x for x in args.layers.split(",") if x]
    taus = [F(x) for x in args.taus.split(",")]
    assert set(taus) <= set(TAUS)
    outdir = HERE / "results" / tag
    outdir.mkdir(parents=True, exist_ok=True)
    (RAW_ROOT / tag).mkdir(parents=True, exist_ok=True)
    out = outdir / "units.jsonl"
    stopf = outdir / "STOP.json"
    if stopf.exists():
        raise SystemExit(f"[refuse] {stopf} 存在：停止规则已触发，须人工排查后再决定（不在同一批种子上修改后重跑）")
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["layer"], r["seed"], r["tau"], r["method"]))
    tasks, n_rec_total = [], 0
    for layer in layers:
        seeds = DRY_SEEDS if dry else range(SEGMENTS[layer][0], SEGMENTS[layer][1] + 1)
        for seed in seeds:
            for tau in taus:
                need = ("_unit",) + LAYER_METHODS[layer] + ("_pair",)
                n_rec_total += len(need)
                todo = tuple(m for m in need if (layer, seed, str(tau), m) not in done)
                if todo:
                    tasks.append((layer, seed, str(tau), todo, tag, args.impl, dry))
    n_units_total = sum(len(DRY_SEEDS if dry else range(SEGMENTS[lay][0], SEGMENTS[lay][1] + 1)) for lay in layers) \
        * len(taus)
    if args.max_units:
        tasks = tasks[:args.max_units]
    print(f"[{tag}] units total {n_units_total}; to run {len(tasks)}; records done {len(done)}/{n_rec_total}",
          flush=True)
    import multiprocessing as mp
    t0 = time.time()
    stats = {"units_this_session": 0, "records_this_session": 0, "cpu_s_this_session": 0.0, "errors": 0}
    anf_redraws = []
    last = [0.0]

    def write_progress(final=False, stopped=None):
        el = time.time() - t0
        u = stats["units_this_session"]
        rate = u / el * 3600 if el > 0 else 0.0
        remaining = len(tasks) - u
        prog = {"tag": tag, "impl": args.impl, "workers": args.workers, "dry_run": dry,
                "units_total": n_units_total, "units_scheduled_this_session": len(tasks),
                "units_done_this_session": u, "records_done_total": len(done) + stats["records_this_session"],
                "records_total": n_rec_total, "rate_units_per_h": round(rate, 2),
                "eta_h": round(remaining / rate, 3) if rate > 0 else None,
                "cpu_h_this_session": round(stats["cpu_s_this_session"] / 3600, 4),
                "mean_unit_cpu_s": round(stats["cpu_s_this_session"] / u, 3) if u else None,
                "elapsed_h": round(el / 3600, 4), "errors": stats["errors"], "stopped": stopped,
                "final": final, "updated": time.strftime("%Y-%m-%d %H:%M:%S")}
        if anf_redraws:
            prog["anf_redraws_median"] = statistics.median(anf_redraws)
        (outdir / "progress.json").write_text(json.dumps(prog, ensure_ascii=False, indent=1))

    stopped = None
    ctx = mp.get_context("spawn")
    pool = ctx.Pool(args.workers, maxtasksperchild=1)
    try:
        with out.open("a") as fh:
            for recs in pool.imap_unordered(worker, tasks):
                for r in recs:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                fh.flush()
                stats["units_this_session"] += 1
                stats["records_this_session"] += len(recs)
                stats["cpu_s_this_session"] += recs[-1]["unit_cpu_s"]
                for r in recs:
                    if r["method"] == "_unit" and r["layer"] == "ANF" and r.get("redraws") is not None:
                        anf_redraws.append(r["redraws"])
                    s = stop_reason(r)
                    if s and not stopped:
                        stopped = {"reason": s, "layer": r["layer"], "seed": r["seed"], "tau": r["tau"]}
                if len(anf_redraws) >= 50 and statistics.median(anf_redraws) > 50 and not stopped:
                    stopped = {"reason": "A-NF redraw median > 50 (PREREG §11)"}
                u = recs[0]
                print(f"{u['layer']:3s} {u['seed']} tau={u['tau']:3s} recs={len(recs):2d} "
                      f"cpu={recs[-1]['unit_cpu_s']:6.1f}s wall={recs[-1]['unit_wall_s']:6.1f}s "
                      f"rss={recs[-1]['unit_rss_peak_MB']:6.1f}MB", flush=True)
                if stopped:
                    stopf.write_text(json.dumps(stopped, ensure_ascii=False, indent=1))
                    print("[STOP]", stopped, flush=True)
                    pool.terminate()
                    break
                if time.time() - last[0] > args.progress_every:
                    write_progress()
                    last[0] = time.time()
    except Exception as e:                                  # any worker exception: fail fast, recorded
        stats["errors"] += 1
        stopped = {"reason": f"exception: {e!r}"}
        stopf.write_text(json.dumps(stopped, ensure_ascii=False, indent=1))
        pool.terminate()
        raise
    finally:
        pool.close()
        pool.join()
        write_progress(final=True, stopped=stopped)
    print(f"done in {time.time() - t0:.1f}s; stopped={stopped}", flush=True)


if __name__ == "__main__":
    main()
