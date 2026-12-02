# V4 图表数据来源

本目录是冻结结果的只读副本，没有任何新实验。

| 文件 | 用于 | 来源 |
|---|---|---|
| `g5_finite_event_summary.json` | 图 2(c)、图 14(b,c)、表 6、表 11 | `exp/cogniguard-system-integration` @ bffbb43，`results/system_validation/g5_finite_event/summary.json` |
| `structured_e2e_eligible.json` | 表 7、图 14(a) | 同分支，`results/system_validation/structured_e2e/eligible_summary.json` |
| `sdrag_capacity.json` | 图 9、命题 12 的数值核对 | 同分支，`results/sdrag-constraint-pilot/round5/capacity.json` |
| `r3_judgments.json` | 图 15(b,c) | 同分支，`results/system_validation/g4_r3_replay/judgments.json` |
| `heldout.json`、`analysis_d1_main*.json`、`audit_single.json` | 表 6、表 10、图 11–13 | `exp/cogniguard-ma-dual` @ 6a84b91 |
| `sources.json`、`e11_judgments.json`、`e9_summary.csv`、`dual_*.json` | 图 10、11(b)、13(c)、16 | 见 `paper/data/README_DATA.md`（V3） |

直接抄自报告而非 JSON 的数字：表 5 的绑定方法对比与表 8、表 9（CGC4 报告）、图 15(a) 的残留均值（R3 `RESULT.md` 条件均值表）、V0 与 OULAD 试点的数字、Protocol C/B4 的数字。图 2(b) 的后验 1/8、1/5、1/3 来自 V0 报告 §3 的信道示例。图 7 的谱系例子是脚本内构造并计算的示意，不是实验结果。
