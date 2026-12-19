"""v30 交稿前审计 · 第 4 项：MODEL 参照（控制器模型后验）的全局缓存 _POST_CACHE 是否因对象标识重用而串值。
小型诊断（UCI 期末成绩 S1 正式划分，只算 MODEL 参照与服务，不训练独立攻击者；不改冻结代码）：
  A 按网格顺序连续运行、不清缓存（复现正式运行的条件）；
  B 每个配置前清空缓存；
  C 反向顺序、不清缓存；
并比较三个 τ 下策略的哈希（输出分布完全相同则哈希相同）。"""
import hashlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "rp"))
import evalx as E  # noqa: E402
import mech as M  # noqa: E402

GRID = [("P1", 0.5), ("P2", 0.5), ("P2", 0.55), ("P2", 0.6), ("P2", 0.65), ("E1", 0.2), ("P2", 0.75)]


def phash(S, meth, par):
    w = S["worlds"]["UCI-por"]
    pol = E.make_policy(w, meth, par, M.unit_mi_order(w)[0])
    blob = json.dumps({str(x): sorted((str(k), round(v, 12)) for k, v in pol.dist(x).items()) for x in M.XS})
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def rmodel(rows):
    ev = [r for r in rows if r["attacker"] == "MODEL" and r["coalition"] in ("0", "1", "2", "01", "02", "12")]
    return max(0.0, max(r["auroc"] for r in ev) - 0.5)


def main():
    S = E.prepare("uci", "S1", "formal", "main")
    out = {"hash": {f"{m}:{p}": phash(S, m, p) for m, p in GRID}}
    for mode, order in (("A_grid_no_clear", GRID), ("B_clear_each", GRID), ("C_reverse_no_clear", GRID[::-1])):
        E._POST_CACHE.clear()
        res = {}
        for m, p in order:
            if mode == "B_clear_each":
                E._POST_CACHE.clear()
            res[f"{m}:{p}"] = round(rmodel(E.run_config(S, m, p, attackers=())), 5)
        out[mode] = res
    (HERE / "audit/model_cache_diag.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
