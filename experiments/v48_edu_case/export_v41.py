"""把 V48 实例导出为 V41 引擎快照（DeepSeek V47 接口），并用 V41 引擎复算 CG-C/GP-C/J2 作一致性核对。
只读导入 V41 引擎（worktrees/v41-core-engine）；快照写 results/snapshots/（本地，不外发）。"""
import sys, json, pickle
sys.dont_write_bytecode = True
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine")
from experiments.v41_core_engine.engine.adapters import snapshot_from_old   # noqa: E402  read-only
from experiments.v41_core_engine.engine.engine import run_cg_c, run_gp_c, run_j2_imm  # noqa: E402
sys.path.insert(0, str(HERE))
import edu48 as C  # noqa: E402
from run48_variant import VARS  # noqa: E402
SN = HERE / "results" / "snapshots"; SN.mkdir(parents=True, exist_ok=True)
rows = []
for s in map(int, sys.argv[1:]):
    for vn, req in [("main", None)] + list(VARS.items()):
        inst = C.instance(s, req=req)
        meta = {"v48_variant": vn, "secret": "who has persistent misconception history (L1/L2)", "asset": "T_map",
                "roles": "assessor/lecturer/tutor/coordinator", "data": "Eedi items+tags real; histories synthetic"}
        snap = snapshot_from_old(inst, name=f"v48/{vn}/{s}", extra_meta=meta)
        pickle.dump(snap, open(SN / f"v48_{vn}_{s}.pkl", "wb"))
        old = json.loads((HERE / "results" / (f"case_{s}.json" if vn == "main" else f"variant_{vn}_{s}.json")).read_text())["runs"]
        r = {"seed": s, "variant": vn}
        for nm, fn in (("CG-C", run_cg_c), ("GP-C", run_gp_c), ("J2|IMM", run_j2_imm)):
            res = fn(snap)
            r[nm] = {"v41_U_mean": str(res["U_mean"]), "old_U_proxy": old[f"main/{nm}"]["U_proxy"],
                     "match": F(res["U_mean"]) == F(old[f"main/{nm}"]["U_proxy"]),
                     "safety": {k: str(v) for k, v in res["safety"].items() if not isinstance(v, (dict, list))}}
        rows.append(r)
        print(s, vn, {k: (v["v41_U_mean"], v["old_U_proxy"], v["match"]) for k, v in r.items() if isinstance(v, dict)}, flush=True)
(HERE / "results" / "v41_crosscheck.json").write_text(json.dumps(rows, indent=1, default=str))
