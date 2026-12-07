# v7 对比实验补跑（2026-12-06）

依据 `paper/v6/EXPERIMENT_GAPS_v7.md`（`origin/paper/eswa-v4` @ 78d5d02）。每个子目录各有：

- 预注册 `PREREG_*.md` 与 `*.sha256`；
- 结果 `RESULT_*.md`；
- 原始结果 `results/`；
- 只作参考的冻结副本 `base/`。

| 编号 | 状态 | 结果 | 要点 |
|---|---|---|---|
| X-P | 完成 | [xp/RESULT_XP.md](xp/RESULT_XP.md) | H1–H3 全部成立。CG 在全部视图上零违规；SA、STATELESS、OCELOT-ME（按人 / 共用）、DP-RR 在整条网格上都没有零违规点 |
| X-A1 | 完成 | [xa1/RESULT_XA1.md](xa1/RESULT_XA1.md) | 复现 `tab:structured`。WS04 c=1 被二人组重构 51/51；c=2 的正常交付率为 0.850，因种子持有超出配额而有 2 次重构。按请求者的 OCELOT 在任何预算下都做不到二人零重构且正常交付不低于 CG；共用预算的 OCELOT 与 CG 相当 |
| X-AU1 | 完成 | [xau/RESULT_XAU1.md](xau/RESULT_XAU1.md) | 只核验哈希链的审计在全部真实违规上 FAR = 1；E-V1 原有审计器逐项复现 |
| X-AU2 | 已冻结，等任务 B 结束后自动运行 | [xau/PREREG_XAU2.md](xau/PREREG_XAU2.md) | llama3.1:8b 主评审、qwen2.5:7b 第二评审；只报告与文本 Oracle 的一致率 |
| X-C | 完成 | [xc/RESULT_XC.md](xc/RESULT_XC.md) | XC1–XC5 全部成立。尾部截断是所有组共同的盲点 |
| X-A2 | 不运行（作者决定，2026-12-07） | — | 可选项（P2） |

**运行环境：** macOS（32 GB），Python 解释器为 `/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python`，与任务 B 同机运行。X-P 用 4 个进程、`nice 19`。

**预测的时间点：** 所有预测都是在看过开发运行之后写的，各预注册的“已知事项”一节已说明。
