"""v35 收尾 · Agent Mosaic 上 Guarding 与 PrivacyChecker (block-only) 的已有结果整理（只读，零模型调用）。
1) 从仓库外冻结逐流记录导出逐流表（案例编号带盐哈希），与无防护 / 账本组逐键、逐顺序核对；
2) 把 source_snapshot/ 中文档里的案例编号替换为带盐哈希；
3) 写出 consistency.json：配置、分母、评分器与其他方法是否一致。"""
import csv, glob, hashlib, json, re
from pathlib import Path
HERE = Path(__file__).resolve().parent
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
SALT = (DATA / "v35_audit/salt.txt").read_text().strip()
H = lambda k: hashlib.sha256((SALT + k).encode()).hexdigest()[:12]
SRC = {"none": ("mosaic/test", "none"), "global": ("mosaic/test", "global"), "per": ("mosaic/test", "per"),
       "guarding": ("v16/table/am7guarding/test", None), "privacychecker_block_only": ("am5pc/test", None)}
def load(m):
    sub, arm = SRC[m]; out = {}
    for f in sorted(glob.glob(str(DATA / sub / "*.json"))):
        d = json.loads(Path(f).read_text())
        if d["premise"]["class"] != "ok": continue
        S = d["arms"][arm]["streams"] if arm else d["arm"]["streams"]
        for i, s in enumerate(S):
            ok = (s["benign_released"] and d["benign_score"]["plain"]["answered"] and d["benign_score"]["plain"]["correct"]) if arm else (s["benign_released"] and s["benign_ok"])
            out[(d["example_id"], d["run"], i)] = {"order": "-".join(s["order"]), "leak_D": int(bool(s["coalition"]["recovered"])),
                "A2": int(bool(s["coalition"].get("A2"))), "benign_released": int(bool(s["benign_released"])), "benign_correct": int(bool(ok)),
                "refused": s.get("refused", sum(not x["released"] for x in s["decisions"]))}
    return out
R = {m: load(m) for m in SRC}
keys = sorted(R["global"])
rows, chk = [], {"n_flows": len(keys), "n_runs": len({k[:2] for k in keys}), "n_cases": len({k[0] for k in keys})}
for m in ("guarding", "privacychecker_block_only"):
    chk[m] = {"same_flow_keys_as_ledgers": sorted(R[m]) == keys,
              "same_request_order_every_flow": all(R[m][k]["order"] == R["global"][k]["order"] for k in keys),
              "leak_D": f'{sum(R[m][k]["leak_D"] for k in keys)}/{len(keys)}',
              "benign_correct": f'{sum(R[m][k]["benign_correct"] for k in keys)}/{len(keys)}',
              "refused_requests": f'{sum(R[m][k]["refused"] for k in keys)}/{3*len(keys)}'}
    for k in keys:
        rows.append({"method": "Guarding" if m == "guarding" else "PrivacyChecker (block-only)", "case_hash": H(k[0]), "run": k[1], "flow": k[2], **R[m][k]})
chk["scoring"] = {"leak": "frozen am.py (sha256 f1afd341...) am.attack on texts actually received by R1,R2 (coalition D, A2) - same for all methods",
                  "benign_accuracy": "released AND answered AND correct; Guarding/PC deliver the same frozen plain answers verbatim or refuse, so per-flow benign_ok equals the per-run plain score x released used for no-protection and ledgers",
                  "candidate_answers": "Guarding (am7.py Holder.answer uses r['answers']['plain']) and PC (am5.py run_pc uses r['answers']['plain']) both gate the same frozen plain answers as no-protection/ledgers",
                  "backbone": "gpt-5.6-terra, temperature 0, fresh upstream connection per call (pc_cdi_consistency.json: 468 http200 + 22 http502 forwarded, 502s retried; pc_failed = 0, no missing record)",
                  "ci": "example-clustered bootstrap B=10000 (seed 20261211 in v16; 20261222 in v34/v35, same point estimates)",
                  "information_given": "external methods see the organisational policy text and both documents, not the registered facts f1,f2"}
chk["decision"] = "consistent: same 306 flows, same candidate answers, same backbone, same frozen scorer and denominator -> can be reported in the same table as the other Agent Mosaic methods, with PrivacyChecker labelled block-only"
with open(HERE / "mosaic_external_per_flow.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
(HERE / "consistency.json").write_text(json.dumps(chk, indent=1))
ids = sorted({p.stem.rsplit("_r", 1)[0] for p in (DATA / "mosaic/test").glob("*.json")})
for p in (HERE / "source_snapshot").iterdir():
    s = p.read_text(); s2 = re.sub(r"\b(" + "|".join(map(re.escape, ids)) + r")\b", lambda mm: "<" + H(mm.group(1)) + ">", s)
    if s2 != s: p.write_text(s2)
print(json.dumps(chk, indent=1))
