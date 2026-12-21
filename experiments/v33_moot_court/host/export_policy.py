"""把冻结 v29 CG-C（或 NONE）在一个开发实例上的精确执行树导出成宿主运行时策略表（只含真实世界可达的部分）。

    export_policy.py <seed> <env> <arm: CG-C|NONE>

输出 raw_v33/host/policy_<seed>_<env>_<arm>.json（仓库外；内含真实世界，属于受控数据）：
  steps: 登记请求序列 [(requester index, template, units)]
  table: {t: {repr(hist): {repr(output): prob}}}   hist = 截至第 t 步全体已送达输出（系统内部状态）
  y_true: 真实世界编号（由登记种子 v33/dev2/true/<seed> 抽取，与服务检查相同）
运行时 sidecar 用真实世界与实际已送达历史查表，按登记种子抽样随机化机制。策略选择本身由执行树保证只依赖请求者信息集。
"""
from __future__ import annotations

import hashlib
import json
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(V33 / "dev2"))
sys.path.insert(0, str(V33 / "offline"))
import memo_net as M  # noqa: E402
import service_check as S  # noqa: E402
import offline_test as OT  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/host")


def main(seed, env, arm):
    inst = M.instance(seed, env, k=2)
    w0 = S.true_world(seed)
    cand = [y for y, w in enumerate(inst.worlds) if all(w[k] == w0[k] for k in ("E", "C", "R", "Q", "JD")) and w["Z"] == 0]
    assert len(cand) == 1, cand
    y_true = cand[0]
    rec, raw, st = OT.DX.run_arm(inst, arm)
    trees = raw["trees"]
    table = {}
    for t in range(len(trees) - 1):
        par = {h: w for (y, h), w in trees[t].items() if y == y_true}
        nxt = {}
        for (y, h), w in trees[t + 1].items():
            if y == y_true:
                nxt.setdefault(h[:-1], {})[h[-1]] = w
        table[t] = {repr(h): {repr(o): str(F(wc) / par[h]) for o, wc in kids.items()} for h, kids in nxt.items()}
    pol = {"seed": seed, "env": env, "arm": arm, "y_true": y_true, "world_true": inst.worlds[y_true],
           "steps": [[r, t, us] for r, t, us in M.REQ], "X": inst.meta["X"], "table": table,
           "solver": "v29 cgc_algo (frozen)" if arm == "CG-C" else "NONE", "tau": "3/4", "k": 2}
    blob = json.dumps(pol, ensure_ascii=False, sort_keys=True, default=str)
    pol["policy_sha256"] = hashlib.sha256(blob.encode()).hexdigest()
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f"policy_{seed}_{env}_{arm.replace('|', '_')}.json"
    out.write_text(json.dumps(pol, ensure_ascii=False, default=str))
    print(out, pol["policy_sha256"][:16], {t: len(v) for t, v in table.items()})


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3])
