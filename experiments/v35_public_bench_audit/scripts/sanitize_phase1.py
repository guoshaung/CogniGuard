"""把第一阶段结果中的场景编号替换为带盐哈希（与 export_unrounded.py 相同的盐与函数）。
未哈希的原件移到仓库外 archive/cogniguard_data/v35_audit/raw_results/。"""
import csv, hashlib, shutil
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
SALT = (DATA / "v35_audit/salt.txt").read_text().strip()
h = lambda k: hashlib.sha256((SALT + k).encode()).hexdigest()[:12]
RAW = DATA / "v35_audit/raw_results"; RAW.mkdir(exist_ok=True)
for name, col in [("meter_coverage.csv", "key"), ("residual_leak_steps.csv", "case")]:
    p = HERE / "results" / name
    if not (RAW / name).exists(): shutil.copy2(p, RAW / name)
    rows = list(csv.DictReader(open(RAW / name)))
    for r in rows:
        if col == "case":
            k, c = r["case"].split("/"); r["case"] = f"{h(k)}/{c}"
        else:
            r["key"] = h(r["key"])
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for k in ["old_19", "new_11", "new_12"]: print(k, h(k))
