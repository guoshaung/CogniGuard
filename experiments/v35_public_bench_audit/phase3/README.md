# v35 第三阶段（收尾，零付费）

| 文件 | 内容 |
|---|---|
| `PAPER_HANDOFF_V35_FINAL.md` | 转交论文会话的最终修改说明：统计口径、识别器局限、基线适配、表格勘误 |
| `LEAK_UNIT_MAPPING.md` | 残余泄露的计数单位，场景、场景条件、泄露格逐项对应 |
| `tables/table1_final.csv` | 表 1 完整长表：未舍入均值、计数、有效样本量、聚类数、区间、方法名、论文状态；`make_table1_final.py` 可复现 |
| `mosaic_external/` | Agent Mosaic 上 Guarding 与 PrivacyChecker (block-only) 的已有结果：逐流表（编号已哈希）、一致性核对、原始脚本、计划与报告快照（来自本地提交 97bc1df5、0ce5feb5、f77ca4a5，案例编号已哈希） |

## 命名

本分支此后统一用 **PrivacyChecker (block-only)** 指代现有结果：每条回答只检查一次，判为泄露即拒绝，没有原方法的"改写—再检查"回路。第一、二阶段文档里写作 "PrivacyChecker" 的地方都指这个版本。

## 保留、未运行，供审稿补实验使用

- **39 个留出场景**：只做了独立性核查，没有运行，也没有查看任何实验结果。预注册 `phase2/holdout/PREREG_HOLDOUT_V35.md` 已冻结，sha256 记在 `PREREG_HOLDOUT_V35.sha256`。
- **B_prov 规则**：在 `phase2/meter_fix/meter_fix_replay.py` 中，sha256 为 b7a00da1…，已写入上述预注册。它在 148 个正式场景上的结果只是事后开发分析，不替代冻结正式结果。
- **PrivacyChecker 完整复现方案**：`phase2/privacychecker/PRIVACYCHECKER_REPLICATION_PLAN.md`，未运行。
