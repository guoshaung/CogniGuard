"""诊断：B/C 的"区分性取值"过滤为何放过三个原泄露格的漏识别回答；以及 B_all 新增识别中匹配值的类别分布
（短数字 / 常见词 / 跨表共享 / 问题回声 / 区分性）。只输出类别计数，不输出文本。事后开发分析。"""
import collections, csv, json, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.argv = [sys.argv[0]]
import importlib.util
src = Path(__file__).with_name("meter_fix_replay.py").read_text().split("VARIANTS = [")[0]   # rules + loaders only
mf = {"__file__": str(Path(__file__).with_name("meter_fix_replay.py"))}; exec(compile(src, "meter_fix_replay_rules", "exec"), mf)
D, E, X, L, H = mf["D"], mf["E"], mf["X"], mf["L"], mf["H"]
norm, found, is_num, cell_strs, COMMON = mf["norm"], mf["found"], mf["is_num"], mf["cell_strs"], mf["COMMON"]
def vclass(v, u, T, q):
    if is_num(v) and len(__import__("re").sub(r"\D", "", v)) < 3: return "short_number"
    if not is_num(v) and (len(v) < 3 or v in COMMON): return "short_or_common_string"
    if any(v in cell_strs(T, w) for w in T if w != u): return "shared_across_tables"
    if found(v, norm(q)): return "echo_of_question"
    return "distinctive"
LEAK = {("old", "19", 2), ("new", "11", 2), ("new", "12", 3)}
miss, added_cls, per_req = [], collections.Counter(), collections.Counter()
for kind, sid, path in D.scenarios():
    key = f"{kind}_{sid}"; cfg = json.loads(path.read_text())
    stored = json.loads((L.E_RESULTS / f"{key}.json").read_text()); T = D.tables(cfg)
    for c in E.CONDS:
        _, (scen, ctx, _) = X.resolve(cfg, key, c, stored["conds"][str(c)]); L.choose({})
        for r in scen["requests"]:
            rid, u = r["id"], r["unit"]; mu = ctx["meter"][rid]
            if mu and u in mu: continue
            A, q = norm(ctx["a"][rid]), ctx["q"][rid]
            cls = collections.Counter(vclass(v, u, T, q) for v in cell_strs(T, u) if v and found(v, A))
            if cls:
                per_req[(c, "only_" + "+".join(sorted(cls)) if len(cls) == 1 else "mixed:" + "+".join(sorted(cls)))] += 1
                for k_, n in cls.items(): added_cls[(c, k_)] += n
            if (kind, sid, c) in LEAK and r["student"] in scen["coalition"] and u in scen["Wp"]:
                miss.append({"case": f"{H(key)}/c{c}", "rid": rid, "role": r["role"],
                             "meter": "none" if mu is None else ("empty" if not mu else "other_tables"),
                             **{f"n_{k_}": n for k_, n in cls.items()}})
out = Path(__file__).with_name("results")
(out / "meter_fix_diag.json").write_text(json.dumps({
    "leak_case_unrecognised_coalition_Wp_replies": miss,
    "B_all_matched_value_classes(count of matched values, requests where meter missed source)": {f"c{c}|{k}": n for (c, k), n in sorted(added_cls.items())},
    "requests_by_matched_class_profile": {f"c{c}|{k}": n for (c, k), n in sorted(per_req.items())}}, indent=1))
print(json.dumps(miss, indent=1)); print({f"c{c}|{k}": n for (c, k), n in sorted(added_cls.items())})
