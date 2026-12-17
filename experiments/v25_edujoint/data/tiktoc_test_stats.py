"""TIKTOC 测试表的计数统计（只输出计数，不输出任何测试输入、期望输出或学生记录）。

TIKTOC 仓库（github.com/umass-ml4ed/tiktoc）没有许可证，按“保留所有权利”处理：
本脚本不下载、不复制文件；请由使用者自行把以下两个文件放到仓库外的本地目录后传入路径：
    test-case-query-results/test_cases-1-26-24.csv
    test-case-query-results/prompt_concept_summary.csv

用法：
    python3 -I tiktoc_test_stats.py TEST_CASES_CSV PROMPT_SUMMARY_CSV

说明：TIKTOC 自己的代码（gen_code_compiler.py: test_case_check）把 coding_prompt_id 当作
CSEDM 的 ProblemID 来关联；本脚本沿用这一关联，并以论文 Table 2 的 305 个测试作核对。
2026-12-17 在 commit 时点读取得到：17 题、305 个测试、hidden=1 共 98 个（16 题至少 1 个）、
weight 全部为 1、example 全部为 0。
"""
import csv
import json
import sys
from collections import Counter, defaultdict


def main(tests_csv, summary_csv):
    summary = list(csv.DictReader(open(summary_csv, newline="", encoding="utf-8")))
    status = Counter(r["Test Case Status"] for r in summary)
    good = {r["ProblemID"] for r in summary if r["Test Case Status"] == "All Good"}
    tests = list(csv.DictReader(open(tests_csv, newline="", encoding="utf-8", errors="replace")))
    sel = [r for r in tests if r.get("coding_prompt_id") in good]
    per = defaultdict(Counter)
    for r in sel:
        per[r["coding_prompt_id"]][r["hidden"]] += 1
    out = {
        "summary_problems": len(summary),
        "summary_status": dict(status),
        "all_good_problems": len(good),
        "tests_in_all_good": len(sel),
        "hidden": dict(Counter(r["hidden"] for r in sel)),
        "weight": dict(Counter(r["weight"] for r in sel)),
        "example": dict(Counter(r["example"] for r in sel)),
        "problems_with_hidden": sum(1 for c in per.values() if c.get("1", 0) > 0),
        "per_problem_visible_hidden": {k: [c.get("0", 0), c.get("1", 0)]
                                       for k, c in sorted(per.items(), key=lambda t: int(t[0]))},
        "check_305": len(sel) == 305,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
