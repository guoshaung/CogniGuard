"""GP vs CG equivalence check: identical LP rows (GP-*K) isolates the possibilistic layer; also count k2 rejections."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cgc"))
import cgc_algo as CG  # noqa: E402
import dev_run as DR  # noqa: E402
specs = [("NEW", s) for s in (680069, 680076, 680082, 680000, 680001, 680002, 680003, 680004)] + \
        [("V25", ("CTRL", 650200)), ("V25", ("L2", ("w_horn", 650102))), ("V25", ("L2", ("f5_multi_recipient", 650102)))]
out = {}
for spec in specs:
    inst = DR.make(spec)
    tr, st = {}, {}
    for name, pol in {**CG.ARMS_CG, **CG.ARMS_GP, **CG.ARMS_GPK}.items():
        rec, raw, s = CG.run(inst, pol)
        tr[name] = raw["trees"][-1]
        st[name] = dict(s)
    out[str(spec)] = {k: {"GP==CG": tr[f"GP-{k}"] == tr[f"CG-{k}"], "GPK==CG": tr[f"GP-{k}K"] == tr[f"CG-{k}"],
                          "CG_k2_rejects": st[f"CG-{k}"].get("cert_reject_K2", 0)} for k in "ABC"}
    print(spec, out[str(spec)], flush=True)
summ = {k: {m: sum(v[k][m] if m != "CG_k2_rejects" else v[k][m] > 0 for v in out.values()) for m in ("GP==CG", "GPK==CG", "CG_k2_rejects")} for k in "ABC"}
print("SUMMARY (of", len(out), "):", summ)
(HERE / "equiv_results.json").write_text(json.dumps({"per_instance": out, "summary": summ, "n": len(out)}, indent=1, default=str))
