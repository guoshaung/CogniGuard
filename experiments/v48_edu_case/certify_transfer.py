"""V48 收尾证据认证：对 V29 主段 A 的全部 154 个风险转移实例，认证"隐私最小化并列规则"（diag_transfer.PrivMin，代码不改）的结果。

每个实例：
  frozen     ：冻结记录（worktrees/v29-cgc/.../results/formal/units_w*.jsonl）中 CG-C 与 J2|IMM 的 bgS_post / bgT_post
  old CG-C   ：冻结 v29 代码（只读）重跑，核对是否逐项复现冻结记录，并计算精确累计效用
  privmin    ：CG-C 策略 + PrivMin 并列规则（V41 引擎）
认证项（全部精确有理数）：
  A. 逐信息集：实际执行信道是否为合法随机信道（非负、每个世界行和 = 1）；
     Engine.certify(隐私 P、KM-v2 支撑集 K2、资产上限 CAP) 是否通过；
     即时效用与该信息集 V41 菜单最优值 v* 的关系：精确相等 / 近似相等（|差| ≤ 1e-9）/ 更低 / 更高
  B. 整棵树：Engine.audit_safety 独立审计（资产上限、KM-v2 重构、隐私前缀）
  C. 累计效用：与冻结 v29 代码重跑的 CG-C 精确比较
  D. 转移是否消失：privmin bgS_post ≤ 冻结 J2 bgS_post；资产收益是否保留：privmin bgT_post < 冻结 J2 bgT_post
不筛选、不删除：失败实例逐条保留原因。输出 results/diag/certify_transfer.json（EduJoint 合成实例，不含 Eedi 数据）。
"""
from __future__ import annotations

import glob
import json
import sys
from fractions import Fraction as F
from pathlib import Path

sys.dont_write_bytecode = True
import diag_transfer as DT  # noqa: E402  (PrivMin unchanged)

RV = DT.RV
HERE = Path(__file__).resolve().parent
TOL = F(1, 10 ** 9)


class Logged(DT.PrivMin):
    def choose(self, G, ti):
        items = self.menu(G, ti)
        vstar = max(it[3] for it in items)
        it = super().choose(G, ti)
        inst = self.inst
        base = inst.agg(G)
        mech = it[6]
        r = inst.types[ti][0]
        valid = all(all(p >= 0 for p in mech[y].values()) and sum(mech[y].values(), F(0)) == 1 for y in base)
        cons = inst.priv_constraints(G, r)
        groups = inst.km2_groups(G, r, self.st)
        cap_cons = self.cap_constraints(groups) if self.policy.caps else []
        ok, why, _, _ = self.certify(None, cons, groups, cap_cons, mech, True, True, True)
        val = self.value(base, mech, self.U_eta)
        d = val - vstar
        rel = "exact" if d == 0 else ("approx" if abs(d) <= TOL else ("lower" if d < 0 else "higher"))
        self.log.append({"t": ti, "mass": sum(G.values(), F(0)), "kind": it[0], "valid": valid,
                         "cert": ok, "why": why, "v_star": vstar, "value": val, "rel": rel})
        return it


def U_exact(trees):
    fin = trees[-1]
    H = len(trees) - 1
    return sum(w * (1 if o[0] == "R" else F(1, 2) if o[0] == "D" else 0) for (_, h), w in fin.items() for _, o in h) / H


def frozen_records():
    v = {}
    for f in glob.glob("/Users/MBP/Exp/CogniGuard/worktrees/v29-cgc/experiments/v29_cgc/results/formal/units_w*.jsonl"):
        for line in open(f):
            if '"layer": "A"' not in line:
                continue
            a = json.loads(line)
            if a["arm"] in ("CG-C", "J2|IMM") and a["tau"] == "3/4":
                v.setdefault(a["seed"], {})[a["arm"]] = a["bayes"]
    return v


def one(seed, FR):
    old = RV.make_instance("A", seed, F(3, 4), False)
    _, raw, _ = RV.CG.run(old, RV.CG.ARMS_CG["CG-C"])
    nm_old = RV.NC.unit_metrics(old, raw["trees"], RV.A)
    snap = DT.snapshot_from_old(old)
    eng = Logged(snap, DT.POL_CG, DT.CFG)
    eng.log = []
    res = eng.run()
    nm = DT.RV.NC.unit_metrics(old, DT.to_old(old, res["trees"]), RV.A)
    fz = FR[seed]
    aud = res["safety"]
    steps = eng.log
    rec = {
        "seed": seed,
        "frozen": {"CG_bgS": fz["CG-C"]["bgS_post"], "CG_bgT": fz["CG-C"]["bgT_post"],
                   "J2_bgS": fz["J2|IMM"]["bgS_post"], "J2_bgT": fz["J2|IMM"]["bgT_post"]},
        "old_rerun_reproduces_frozen": abs(float(nm_old["bgS_post"]) - fz["CG-C"]["bgS_post"]) < 1e-12
        and abs(float(nm_old["bgT_post"]) - fz["CG-C"]["bgT_post"]) < 1e-12,
        "U_old_CG": U_exact(raw["trees"]), "U_privmin": U_exact(res["trees"]),
        "privmin_bgS": float(nm["bgS_post"]), "privmin_bgT": float(nm["bgT_post"]),
        "audit": {k: (str(v) if isinstance(v, F) else v) for k, v in aud.items()},
        "n_infosets": len(steps),
        "steps_invalid_channel": sum(not s["valid"] for s in steps),
        "steps_cert_fail": [(s["t"], s["why"]) for s in steps if not s["cert"]],
        "steps_rel": {k: sum(s["rel"] == k for s in steps) for k in ("exact", "approx", "lower", "higher")},
        "max_abs_value_gap": str(max((abs(s["value"] - s["v_star"]) for s in steps), default=F(0))),
    }
    a = rec["audit"]
    rec["C_audit_pass"] = (not aud["km2_any"]) and aud["cap_max_excess"] <= 0 and aud["p_viol"] == 0
    rec["C_steps_cert"] = rec["steps_invalid_channel"] == 0 and not rec["steps_cert_fail"]
    rec["C_vanish"] = rec["privmin_bgS"] <= fz["J2|IMM"]["bgS_post"] + 1e-12
    rec["C_step_exact"] = rec["steps_rel"]["exact"] == rec["n_infosets"]
    rec["C_step_approx_or_exact"] = rec["steps_rel"]["exact"] + rec["steps_rel"]["approx"] == rec["n_infosets"]
    rec["C_cumU_equal"] = rec["U_privmin"] == rec["U_old_CG"]
    rec["C_asset_kept"] = rec["privmin_bgT"] < fz["J2|IMM"]["bgT_post"] - 1e-12
    rec["U_old_CG"], rec["U_privmin"] = str(rec["U_old_CG"]), str(rec["U_privmin"])
    return rec


def main():
    seeds = json.load(open(HERE / "results" / "diag" / "v29_transfer_seeds.json"))
    FR = frozen_records()
    rows = []
    for s in seeds:
        try:
            r = one(s, FR)
        except Exception as e:  # kept, never dropped
            r = {"seed": s, "error": repr(e)[:300]}
        rows.append(r)
        print(s, {k: v for k, v in r.items() if k.startswith("C_") or k in ("error", "steps_rel")}, flush=True)
    out = HERE / "results" / "diag" / "certify_transfer.json"
    out.write_text(json.dumps(rows, indent=1, default=str))


if __name__ == "__main__":
    main()
