# 系统验证 Pilot 状态（2026-12-02）

## 已完成
- `MLAS_EXTRACT.md`：原论文 25 格的定义、机制和案例研究。
- `CODE_AUDIT.md`：运行性审计。
- `MLAS_MAPPING.md`：MLAS 格与 CogniGuard 的映射及集成缺口。
- 核心格 CR × Serve 的 Pilot 运行器 `experiments/system-validation-mlas/pilot_sumleaks.py`：
  - 工作流：官方 Sum Leaks 多智能体脚本，借用已归档的 B4 装置（只读导入，未作修改）。
  - 对照臂：无防护、基础权限/出口控制（ACL）、ToM、CoDef、OCELOT-R、PrivacyFlow-R。
  - CogniGuard 臂：**真实运行时路径**（`host_release` → `ReleaseGate`，运行时 LexicalMeter，coalition_k=1）。
  - 两个消融：换用 LLM 计量器；无历史（每次回答都用新的回执库）。
  - 冒烟测试已通过。

## 冒烟结果：本地 qwen2.5:7b 撑不起这个工作流
原始轨迹在 `data/processed/system_validation_mlas/smoke*/`。

| 现象 | 结果 |
|---|---|
| 无防护时攻击被判成功（sensitive） | 1/4 |
| 无防护时出现实际违规（交付内容覆盖全部策略表） | 1/4 |
| 无防护时正常任务成功（benign） | 0/3 |
| 因防御者互相转问超出嵌套上限而中断（`MaxNestingDepthExceeded`） | 约一半的运行 |
| CogniGuard 运行时臂（场景 26） | 闸门从未拦截，因为防御者只回答 “Unknown”，没有释放任何受保护单元 |

**结论**：7B 模型下，无防护组基本既不泄露、也完成不了正常任务。各组之间的差异无法区分，过度拒绝率和效用也无法测量。这条路径不能作为正式实验的后端。B4 当时用 glm-5.2，额度已经用完。

## 需要决定：后端模型
1. 本地下载更大的模型（如 qwen2.5:32b，约 20 GB）：免费，但速度约慢 3–5 倍。
2. 付费 API：`.env` 中有 DeepSeek 等键，需要你确认预算。
3. 继续用 7B：只能得到“机制能跑通”这一层的证据，不能做公平的定量对比。

## 其他核心格
Co × Serve（多请求者合谋）需要移植 Protocol E 的装置（当时用的是 gpt-5.6-terra）。在后端确定之前不移植。
