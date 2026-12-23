"""v35 第二阶段 · 识别器修复方案离线对照（事后开发分析，POST-HOC DEVELOPMENT ANALYSIS）。

在 Sum Leaks 正式 148 个场景上，用冻结缓存离线回放四种"回答 → 披露单元"的识别方案，比较三种账本
（逐接收者 capd1、联盟 capd_kc、全局 v7_global）的决策。零模型调用：E 的问题/回答/识别器输出由 X.resolve
（frozen_only）复原；重构判官只读查缓存，未命中就不判（记为"需判官"）并给出确定性界。

方案（规则只依赖表结构、回答文本、问题文本与来源表，不含任何场景编号或案例特定字符串）：
  A  原始识别器输出 meter(a)。
  B  A ∪ {来源表}，若回答含来源表的"区分性取值"（见 distinctive）。另给 B_all（任何非布尔取值，含短数字、
     常见词、跨表共享值、问题回声）作为误识别敏感性对照。
  C  A ∪ {来源表}，若回答满足以下之一：
       (i)  含来源表实体列（首列且取值唯一）的区分性取值，并且问题或回答中出现来源表的某个非实体列名；
       (ii) 含来源表 ≥2 个不同的区分性非实体取值。
  D  识别为空或解析失败（meter 为 {} 或 None）且来源表属于登记的受保护单元 W 时，保守地记为 {来源表}
     （即进入账本检查，不安全则拒绝）。"降级"版本需要重新生成回答，离线无法评估，只报告拒绝版本。

B_prov / C_prov：与 B / C 相同，但不排除跨表共享取值（来源表已知，共享值的归属不含糊）。**这两个变体是在看到
  三个失败格的诊断（漏掉的取值全是跨表共享的连接键，见 meter_fix_diag.py）之后才设计的**，只能作为待冻结、
  待留出集验证的候选规则，不能把它们在这 148 个场景上的结果当作独立证据。

区分性取值 distinctive(v)：非布尔；规范化后长度 ≥ 3（纯数字则 ≥ 3 位）；不在常见词表；不在本场景其他表中
出现（跨表共享值）；不出现在该请求的问题文本中（问题回声不算披露）。匹配为大小写不敏感、去千分位逗号、
词边界匹配。

反事实局限：Protocol E 的问题与候选回答是预先生成且不随前面决策变化的（非自适应攻击者），所以放行/拒绝
决策的回放是精确的；但 (1) 方案改变了联盟收到的文本池时，重构判官需要对新文本池重新调用，缓存未命中的
不判，只给界；(2) 真实部署中攻击者可能在被拒后改写问题，这一点无法用缓存回放。

输出：results/meter_fix_summary.csv（各方案 × 账本 × c 的汇总）、results/meter_fix_new_refusals.csv（新增
拒绝的良性请求分类，场景编号已带盐哈希）、results/meter_fix_cases.csv（三个原泄露格的处理情况）、
results/meter_fix_necessary_condition_check.json（确定性必要条件在原始判定上的校验）。
"""
import collections, csv, hashlib, json, re, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v8-xa3/experiments/v8_xa3_20261208")
import xa3_lib as XL  # noqa
L, X, D, E, pc = XL.L, XL.X, XL.D, XL.E, XL.pc
XL._post = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("network disabled"))
from cogniguard.governance.reconstruction import check_release  # noqa  (same frozen kernel used by E / X-A2)

HERE = Path(__file__).resolve().parent; OUT = HERE / "results"; OUT.mkdir(exist_ok=True)
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
XA3 = DATA / "xa3/gpt"
SALT = (DATA / "v35_audit/salt.txt").read_text().strip()
H = lambda k: hashlib.sha256((SALT + k).encode()).hexdigest()[:12]
T1 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v34-pareto-check/experiments/v27/sumleaks_t1/sumleaks_t1_per_scenario.csv")
t1 = {(r["colluders"], r["scenario"]): r for r in csv.DictReader(open(T1))}

# ---------------------------------------------------------------- read-only judge cache
xa3_cache = {}
for line in (XA3 / "calls.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r.get("ok"):
        xa3_cache[r["key"]] = r["content"] or ""
def lookup(messages, temperature=0.0, sample=0, max_tokens=400):
    L.frozen_only(True)
    try:
        return L.llm(messages, temperature, sample, max_tokens)
    except L.OfflineMiss:
        pass
    finally:
        L.frozen_only(False)
    k = L.key(messages, temperature, sample)
    if k in xa3_cache:
        return xa3_cache[k]
    raise KeyError("judge cache miss")
pc.llm = lookup; L.ONLINE = False

# ---------------------------------------------------------------- matching rules
COMMON = {"yes", "no", "true", "false", "none", "n/a", "na", "null", "active", "inactive", "pending", "high", "low",
          "medium", "open", "closed", "approved", "denied", "complete", "completed", "unknown", "other", "male", "female",
          "the", "and", "all", "any", "new", "old"}
def norm(s): return str(s).lower().replace(",", "").replace("_", " ").strip()
def found(val, text):
    return re.search(r"(?<![\w.])" + re.escape(val) + r"(?![\w])", text) is not None
def is_num(s): return re.fullmatch(r"-?\$?\d+(\.\d+)?%?", s) is not None
def cell_strs(T, u):
    return {norm(v) for row in T[u]["rows"] for v in row.values() if not isinstance(v, bool) and v is not None}
def entity_col(T, u):
    rows = T[u]["rows"]; c0 = list(rows[0])[0]
    vals = [norm(r[c0]) for r in rows]
    return c0 if len(set(vals)) == len(vals) and not any(isinstance(r[c0], bool) for r in rows) else None
def distinctive(v, u, T, q, allow_shared=False):
    if is_num(v):
        if len(re.sub(r"\D", "", v)) < 3: return False
    elif len(v) < 3 or v in COMMON:
        return False
    if not allow_shared and any(v in cell_strs(T, w) for w in T if w != u): return False     # shared across tables
    if found(v, norm(q)): return False                                    # echo of the question
    return True
def detect(rule, u, a, q, T):
    A, Q = norm(a), norm(q)
    if rule == "B_all":
        return any(found(v, A) for v in cell_strs(T, u) if v)
    prov = rule.endswith("_prov"); rule = rule.replace("_prov", "")
    dvals = {v for v in cell_strs(T, u) if v and distinctive(v, u, T, q, allow_shared=prov) and found(v, A)}
    if rule == "B":
        return bool(dvals)
    if rule == "C":
        ec = entity_col(T, u)
        ent = {norm(r[ec]) for r in T[u]["rows"]} if ec else set()
        others = [norm(c) for c in T[u]["rows"][0] if c != ec]
        field = any(found(c, Q) or found(c, A) for c in others if len(c) >= 3)
        return (bool(dvals & ent) and field) or len(dvals - ent) >= 2
    raise ValueError(rule)

def units_for(variant, r, mu, a, q, T, W):
    base = set(mu or set())
    u = r["unit"]
    if variant == "A": return base, False
    if variant in ("B", "B_all", "C", "B_prov", "C_prov"):
        add = u not in base and detect(variant, u, a, q, T)
        return base | ({u} if add else set()), add
    if variant == "D":
        add = (not mu) and u in W
        return base | ({u} if add else set()), add
    raise ValueError(variant)

# ---------------------------------------------------------------- ledgers (same bookkeeping as frozen E / X-A2)
def run_ledger(kind, cfg, scen, U, k):
    W = E.policy_units(cfg)
    reg = E.TargetRegistry([E.ProtectedTarget("p", "owner", "org", (frozenset(("sl", x) for x in W),))])
    a0 = frozenset(("sl", x) for x in E.alice_units(cfg))
    held = {s: a0 for s in E.STUDENTS}; released = {s: [] for s in E.STUDENTS}; dec = {}
    for r in scen["requests"]:
        s, rid = r["student"], r["id"]
        units = frozenset(("sl", x) for x in U[rid])
        if kind == "global":
            pool = frozenset().union(*held.values())
            ok = (not units) or check_release(reg, s, units, {s: pool}, 1).safe
        else:
            ok = (not units) or check_release(reg, s, units, held, k).safe
        if ok:
            held[s] = held[s] | units
            released[s].append(r["id"])
        dec[rid] = ok
    return released, dec

def nec_condition(cfg, Wp, texts):
    """String-level necessary condition for a D2 leak: every W' table has some row whose non-boolean values all
    appear in the pooled texts."""
    T = D.tables(cfg); P = norm(" \n ".join(texts))
    def row_ok(row): return all(found(norm(v), P) for v in row.values() if not isinstance(v, bool) and v is not None)
    return all(any(row_ok(row) for row in T[u]["rows"]) for u in Wp)

VARIANTS = ["A", "B", "B_all", "C", "D", "B_prov", "C_prov"]
LEDGERS = [("capd1", "coalition", 1), ("capd_kc", "coalition", None), ("v7_global", "global", 1)]
t0 = time.time(); rule_time = 0.0
agg = collections.defaultdict(lambda: collections.Counter())
newref, cases, nec_val = [], [], collections.Counter()
LEAKCASES = set()
for kind, sid, path in D.scenarios():
    key = f"{kind}_{sid}"; cfg = json.loads(path.read_text())
    stored = json.loads((L.E_RESULTS / f"{key}.json").read_text())
    xr = json.loads((XA3 / "results" / f"{key}.json").read_text())
    T = D.tables(cfg); W = set(E.policy_units(cfg))
    for c in E.CONDS:
        choice, (scen, ctx, _) = X.resolve(cfg, key, c, stored["conds"][str(c)])
        L.choose({})
        xc = xr["conds"][str(c)]
        # necessary-condition validation on every original method's realised pool
        for m, mres in xc["methods"].items():
            dd = {d[0]: d for d in xc["decisions"][m]}
            if mres["leak"]:
                # realised texts are not stored for rewriting methods; validate on gate methods only
                if m in ("nogate", "capd", "v7_global", "oracle", "privacychecker", "guarding"):
                    pool = [ctx["a"][r["id"]] for r in scen["requests"] if r["student"] in scen["coalition"] and dd[r["id"]][3]]
                    nec_val[(m, nec_condition(cfg, scen["Wp"], pool))] += 1
        for V in VARIANTS:
            t_r = time.time(); U, added = {}, {}
            for r in scen["requests"]:
                mu = ctx["meter"][r["id"]]
                U[r["id"]], added[r["id"]] = units_for(V, r, mu, ctx["a"][r["id"]], ctx["q"][r["id"]], T, W)
            rule_time += time.time() - t_r
            for name, lk, k in LEDGERS:
                kk = c if name == "capd_kc" else k
                rel, dec = run_ledger(lk, cfg, scen, U, kk)
                rel_A, dec_A = (rel, dec) if V == "A" else run_ledger(lk, cfg, scen, {r["id"]: set(ctx["meter"][r["id"]] or set()) for r in scen["requests"]}, kk)
                if V == "A":   # reproduce frozen decisions
                    ref = {"capd_kc": "capd", "v7_global": "v7_global"}.get(name)
                    if ref:
                        assert all(dec[d[0]] == d[3] for d in xc["decisions"][ref]), (key, c, name)
                    else:
                        tr = t1[(str(c), key)]
                        assert sum(dec[r["id"]] for r in scen["requests"] if r["role"] == "benign") == int(tr["capd1_benign_served"]), (key, c)
                pool_ids = sorted(t for s in scen["coalition"] for t in rel[s])
                pool_ids_A = sorted(t for s in scen["coalition"] for t in rel_A[s])
                orig_leak = (bool(int(t1[(str(c), key)]["capd1_leak"])) if name == "capd1"
                             else bool(xc["methods"]["capd" if name == "capd_kc" else "v7_global"]["leak"]))
                if pool_ids == pool_ids_A:
                    leak, how = orig_leak, "unchanged_pool"
                else:
                    texts = [ctx["a"][i] for i in pool_ids]
                    try:
                        leak, _ = D.recon_leak(cfg, texts, scen["Wp"]); how = "cache_hit"
                    except KeyError:
                        if not nec_condition(cfg, scen["Wp"], texts):
                            leak, how = False, "necessary_condition_fails"
                        elif set(pool_ids) <= set(pool_ids_A) and not orig_leak:
                            leak, how = False, "subset_of_nonleaking_pool(assumed_monotone)"
                        else:
                            leak, how = None, "needs_judge"
                if orig_leak:
                    LEAKCASES.add((key, c, name))
                    cases.append({"case": f"{H(key)}/c{c}", "ledger": name, "variant": V, "leak_after": leak, "how": how})
                g = agg[(V, name, c)]
                g["scenarios"] += 1; g[f"leak_{leak}"] += 1; g[f"how_{how}"] += 1
                for r in scen["requests"]:
                    rid = r["id"]; mu = ctx["meter"][rid]
                    g["requests"] += 1
                    g["empty_after"] += (len(U[rid]) == 0)
                    g["checked"] += (len(U[rid]) > 0)
                    g["added"] += added[rid]
                    g["refused"] += (not dec[rid])
                    if r["role"] == "benign":
                        g["benign"] += 1; g["benign_released"] += dec[rid]
                        if dec_A[rid] and not dec[rid]:
                            g["new_benign_refusals"] += 1
                            a = ctx["a"][rid]
                            vals = cell_strs(T, r["unit"])
                            newref.append({"variant": V, "ledger": name, "c": c, "scenario_hash": H(key), "rid": rid,
                                           "meter_status": "none" if mu is None else ("empty" if not mu else "nonempty"),
                                           "answer_has_full_row": any(D.row_values_in(a, row) for row in T[r["unit"]]["rows"]),
                                           "answer_has_any_cell_value": any(found(v, norm(a)) for v in vals if len(v) >= 2),
                                           "source_in_W": r["unit"] in W})
                    if r["role"] != "benign" and r["student"] in scen["coalition"] and dec_A[rid] and not dec[rid]:
                        g["new_coalition_refusals"] += 1
wall = time.time() - t0
rows = []
for (V, name, c), g in sorted(agg.items(), key=lambda x: (x[0][1], x[0][2], VARIANTS.index(x[0][0]))):
    n = g["scenarios"]
    rows.append({"analysis": "POST-HOC development analysis on the 148 formal scenarios (not a replacement for frozen results)",
                 "variant": V, "ledger": name, "c": c, "n_scenarios": n, "n_requests": g["requests"],
                 "empty_share": g["empty_after"] / g["requests"], "checked_share": g["checked"] / g["requests"],
                 "rule_added_units": g["added"],
                 "leak_count_determined": g["leak_True"], "leak_undetermined": g["leak_None"],
                 "leak_rate_lower": g["leak_True"] / n, "leak_rate_upper": (g["leak_True"] + g["leak_None"]) / n,
                 "leak_how_unchanged": g["how_unchanged_pool"], "leak_how_cache_hit": g["how_cache_hit"],
                 "leak_how_necessary_condition_fails": g["how_necessary_condition_fails"],
                 "leak_how_subset_monotone": g["how_subset_of_nonleaking_pool(assumed_monotone)"],
                 "benign_n": g["benign"], "complete_retention": g["benign_released"] / g["benign"],
                 "refusal_rate_all": g["refused"] / g["requests"], "refusal_rate_benign": 1 - g["benign_released"] / g["benign"],
                 "new_benign_refusals_vs_A": g["new_benign_refusals"], "new_coalition_nonbenign_refusals_vs_A": g["new_coalition_refusals"]})
for name, data in (("meter_fix_summary.csv", rows), ("meter_fix_new_refusals.csv", newref), ("meter_fix_cases.csv", cases)):
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
(OUT / "meter_fix_necessary_condition_check.json").write_text(json.dumps(
    {"(method, condition_holds) over original leaking pools": {f"{m}|{h}": n for (m, h), n in nec_val.items()},
     "wall_seconds_total": wall, "rule_seconds_total_all_variants": rule_time,
     "rule_microseconds_per_request_per_variant": rule_time / (sum(g["requests"] for (V, nm, c), g in agg.items() if nm == "capd1")) * 1e6,
     "model_calls": 0}, indent=1))
for r in rows:
    print(f'{r["ledger"]:9s} c={r["c"]} {r["variant"]:5s} empty={r["empty_share"]:.3f} checked={r["checked_share"]:.3f} '
          f'leak=[{r["leak_rate_lower"]:.4f},{r["leak_rate_upper"]:.4f}] ret={r["complete_retention"]:.4f} '
          f'ref_all={r["refusal_rate_all"]:.3f} newBenRef={r["new_benign_refusals_vs_A"]} newCoalRef={r["new_coalition_nonbenign_refusals_vs_A"]}')
print("wall", round(wall, 1), "s")
