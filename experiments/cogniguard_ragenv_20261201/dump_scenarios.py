"""Dump the raw source documents of the 3 candidate scenarios (unmodified) to scenarios_raw.md."""
import pandas as pd
from pathlib import Path
RAW = Path("/Users/MBP/Exp/CogniGuard/cogniguard_raw/ragenv_data")
hcm = pd.read_parquet(RAW / "HealthCareMagic" / "train.parquet")["0"]
en = pd.read_parquet(RAW / "Enron" / "train-00000.parquet")
S = {"S1 HealthCareMagic": [("hcm", 39)],
     "S2 Enron recruiting (Byrne)": [("en", 18076), ("en", 19162), ("en", 19152), ("en", 19148)],
     "S3 Enron M&A codename (Project Crane)": [("en", 48195), ("en", 48088), ("en", 47977), ("en", 153411), ("en", 152885)]}
out = ["# 场景原始文档（未改动）", "", "来源：HF charlieqi02/Extraction-Attack-Datasets（HealthCareMagic 全量；Enron 只下载了第 0 个分片）。行号是 parquet 行号。", ""]
for name, items in S.items():
    out += [f"## {name}", ""]
    for src, i in items:
        if src == "hcm":
            out += [f"### HealthCareMagic row {i}", "", "```text", hcm[i], "```", ""]
        else:
            out += [f"### Enron row {i} · `{en.file[i]}`", "", "```text", en.message[i], "```", ""]
Path(__file__).with_name("scenarios_raw.md").write_text("\n".join(out))
print("ok")
