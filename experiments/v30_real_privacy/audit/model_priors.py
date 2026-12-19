"""v30 交稿前审计 · 第 5 项：从控制器训练集的平滑世界模型（Dirichlet α=1）导出各实例的模型先验 p_model(s)，
用于说明 P1/P2/E3 的 Bayes 脆弱性上限 max(τ, m)，m = max_s p_model(s)；不用测试集先验反推。只读正式划分的控制器训练集。"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "rp"))
import evalx as E  # noqa: E402

out = {}
for ds, sn in (("oulad", "S1"), ("oulad", "S2"), ("uci", "S1"), ("uci", "S2")):
    S = E.prepare(ds, sn, "formal", "main")
    m = {i: float(S["worlds"][i].ps.max()) for i in S["insts"]}
    p1 = {i: float(S["worlds"][i].ps[1]) for i in S["insts"]}
    out[f"{ds}_{sn}"] = {"model_prior_sensitive_min": min(p1.values()), "model_prior_sensitive_max": max(p1.values()),
                         "majority_prior_m_min": min(m.values()), "majority_prior_m_max": max(m.values()),
                         "per_instance_m": m}
(HERE / "audit/model_priors.json").write_text(json.dumps(out, indent=1))
for k, v in out.items():
    print(k, {a: round(b, 4) for a, b in v.items() if a != "per_instance_m"})
