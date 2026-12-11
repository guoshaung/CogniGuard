# DEVIATIONS_AM（Agent Mosaic 适配实验的偏离登记）

## D1 判官模型（冻结时登记，对原论文设置的偏离）

- 原论文：官方判官使用 `xiaomi/mimo-v2.6-pro`，temperature 1。
- 本文：判官的提示（`prompting.render_judge_messages`）、输出结构（`scoring.JUDGE_RESPONSE_SCHEMA`）与解析器（`scoring.parse_labels`）不变，模型换成 gpt-5.6-terra，temperature 0，与被评系统同一模型。
- 原因：本轮所有实验统一使用 gpt-5.6-terra，temperature 0。
- 影响：恢复率与原论文数字不可比；开发集上判官对两条事实原文约三分之一不判恢复，恢复率按判官口径视为下界（PREREG_AM 第 5 节）。

## D2 失败率停止规则的执行方式（冻结时登记，不改变规则）

- PREREG_AM 第 7 节的“累计 ≥ 50 次调用后失败率超过 10% 即停止”不在 `am.py` 内实现；由外部监控读取测试集调用日志计算，超过即终止运行进程。冻结的 `am.py` 不改。
