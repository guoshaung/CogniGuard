"""After-the-fact descriptive figures quoted in REPORT_V57.md (not registered; no new model calls). Writes results/extra_formal.json."""
import collections
import json
import statistics as st

import analyze_v57 as A

D = A.Data("formal", "v57p1")
strat = lambda f: st.mean(st.mean(f(I) for I in D.Is if I.q == q) for q in (1, 2, 3, 4))  # noqa: E731
out = {}
for v in ("model", "test"):
    by = collections.defaultdict(list)
    for I in D.Is:
        a, b = A.h1(D, I, v, ok=lambda *z: True)
        by[I.q].append(a - b)
    out["H1_if_every_answer_were_read_correctly_" + v] = A.strat_boot(by)
d1 = {I.id: (lambda t: t[0] - t[1])(A.h1(D, I, "model")) for I in D.Is}
d2 = {I.id: A.hits(D, I, "CG-C", "model", A.C.ASSET) - A.hits(D, I, "J2|IMM", "model", A.C.ASSET) for I in D.Is}
for n, d in (("H1", d1), ("H2", d2)):
    out[n + "_sign_counts"] = {"positive": sum(x > 1e-9 for x in d.values()), "negative": sum(x < -1e-9 for x in d.values()),
                               "zero": sum(abs(x) <= 1e-9 for x in d.values())}
    out[n + "_by_question"] = {q: st.mean(d[I.id] for I in D.Is if I.q == q) for q in (1, 2, 3, 4)}
co = {I.id: A.cobinding(I) for I in D.Is}
out["state_shares_at_cgc_states"] = {k: strat(lambda I: co[I.id][k]) for k in co[D.Is[0].id]}
n, w = collections.Counter(), collections.Counter()
for x in D.read.values():
    k = x["o"][0] + ":" + ("/".join(map(str, x["o"][1:])) if x["o"][0] != "X" and x["o"][1] in ("hintA", "hintB") else x["o"][1] if len(x["o"]) > 1 else "-")
    n[k] += 1
    w[k] += not x["correct"]
out["reading_errors_by_output"] = {k: {"wrong": w[k], "n": n[k]} for k in n if w[k]}
(A.C.HERE / "results/extra_formal.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps(out, ensure_ascii=False))
