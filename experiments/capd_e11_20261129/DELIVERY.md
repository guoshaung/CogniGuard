# 交付报告：E11 与双语义联合实验（2026-11-29）

| 实验 | 分支 | 预注册冻结 | 结果提交 | 判定 |
|---|---|---|---|---|
| E11 高阶组合 | `exp/cogniguard-e11-dual`（从 main @ 5827e4e） | 09ba4d5 | 52b5a81 | H1 支持；H2 支持（40/48 个单元格）；H3、H4 只描述 |
| 双语义联合 | `exp/cogniguard-dual-semantics`（从 cgc-v4 @ 8491a84） | 9d9ef99 | 673482f | H0、H1、H2、H3 都支持；H4 只描述 |
| 遗留核对 | `exp/cogniguard-e11-dual` | — | d64a9e1 | 见 `legacy/LEGACY_CHECKS.md` |

- 两个实验都没有偏离，没有 DEVIATIONS.md。只用 CPU，没有调用 API。
- 没有修改任何冻结分支或冻结文件。

**测试：**
- 全套测试命令（在 `exp/cogniguard-e11-dual` 上）：
  `python -m pytest cogniguard/tests core/tests protection/common protection/teacher_resource protection/student_profile -q`
  结果为 **355 passed，7 skipped，3 failed**。3 个失败正是已知的 `test_paths` 1 个和 `test_supplychain` 2 个，与本任务无关。
- 实验自带测试：`test_e11.py` 5 项通过；`test_dual.py` 3 项通过。
