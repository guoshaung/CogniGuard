"""EduJoint 本地数据只读盘点（标准库；不写入原始数据目录，不复制任何记录）。

用法：
    python3 -I inventory_local.py [RAW_DIR] > inventory_local.json

RAW_DIR 默认取环境变量 COGNIGUARD_RAW_DIR，否则 /Users/MBP/Exp/CogniGuard/data/raw。
只输出计数、列名、取值分布和 sha256；不输出任何逐学生记录。
"""
import csv
import hashlib
import json
import os
import sys
from collections import Counter

RAW = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
    "COGNIGUARD_RAW_DIR", "/Users/MBP/Exp/CogniGuard/data/raw")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rows(path):
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        yield from csv.DictReader(f)


def header(path):
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        return next(csv.reader(f))


def oulad():
    d = os.path.join(RAW, "oulad", "extracted")
    if not os.path.isdir(d):
        return {"present": False}
    out = {"present": True, "zip_sha256": sha256(os.path.join(RAW, "oulad", "oulad.zip")),
           "files": {}}
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".csv"):
            continue
        p = os.path.join(d, fn)
        n = sum(1 for _ in open(p, "rb")) - 1
        out["files"][fn] = {"rows": n, "columns": header(p), "bytes": os.path.getsize(p)}
    info = list(rows(os.path.join(d, "studentInfo.csv")))
    out["studentInfo"] = {
        "distinct_id_student": len({r["id_student"] for r in info}),
        "registrations": len(info),
        "disability": dict(Counter(r["disability"] for r in info)),
        "gender": dict(Counter(r["gender"] for r in info)),
        "age_band": dict(Counter(r["age_band"] for r in info)),
        "imd_band_missing": sum(r["imd_band"] in ("", "?") for r in info),
        "final_result": dict(Counter(r["final_result"] for r in info)),
        "modules": dict(Counter(r["code_module"] for r in info)),
    }
    asm = list(rows(os.path.join(d, "assessments.csv")))
    out["assessments"] = {"n": len(asm), "type": dict(Counter(r["assessment_type"] for r in asm)),
                          "weight_values": dict(Counter(r["weight"] for r in asm))}
    sa = list(rows(os.path.join(d, "studentAssessment.csv")))
    out["studentAssessment"] = {"n": len(sa), "score_missing": sum(r["score"] in ("", "?") for r in sa),
                                "is_banked": dict(Counter(r["is_banked"] for r in sa))}
    return out


def eedi():
    d = os.path.join(RAW, "eedi")
    if not os.path.isdir(d):
        return {"present": False}
    out = {"present": True, "files": {}}
    for fn in sorted(os.listdir(d)):
        p = os.path.join(d, fn)
        out["files"][fn] = {"rows": sum(1 for _ in rows(p)), "columns": header(p),
                            "bytes": os.path.getsize(p), "sha256": sha256(p)}
    tr = list(rows(os.path.join(d, "train.csv")))
    labelled = sum(1 for r in tr for k in "ABCD"
                   if k != r["CorrectAnswer"] and r[f"Misconception{k}Id"] not in ("", "nan"))
    out["train"] = {"questions": len(tr), "subjects": len({r["SubjectId"] for r in tr}),
                    "constructs": len({r["ConstructId"] for r in tr}),
                    "labelled_distractors": labelled,
                    "has_student_level_records": False}
    return out


if __name__ == "__main__":
    json.dump({"raw_dir": RAW, "oulad": oulad(), "eedi": eedi()}, sys.stdout,
              ensure_ascii=False, indent=1)
    print()
