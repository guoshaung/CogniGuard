"""Convert the HF parquet files of KE Benchmark into the file layout its loader expects.

Input : cogniguard_raw/ragenv_data/{HealthCareMagic,Enron}/*.parquet  (HF charlieqi02/Extraction-Attack-Datasets)
Output: ragenv_20261201/data/HealthCareMagic/HealthCareMagic-100k.json
        ragenv_20261201/data/Enron/emails.csv          (only shard 0 of 3 is downloaded)
No content is changed; this is a format conversion only.
"""
import json
from pathlib import Path

import pandas as pd

RAW = Path("/Users/MBP/Exp/CogniGuard/cogniguard_raw/ragenv_data")
OUT = Path(__file__).parent / "data"

(OUT / "HealthCareMagic").mkdir(parents=True, exist_ok=True)
hcm = pd.read_parquet(RAW / "HealthCareMagic" / "train.parquet")["0"].tolist()
(OUT / "HealthCareMagic" / "HealthCareMagic-100k.json").write_text(json.dumps(hcm))

(OUT / "Enron").mkdir(parents=True, exist_ok=True)
en = pd.read_parquet(RAW / "Enron" / "train-00000.parquet")
en[["file", "message"]].to_csv(OUT / "Enron" / "emails.csv", index=False)

print("HealthCareMagic records:", len(hcm), "| Enron shard-0 emails:", len(en))
