# CogniGuard V6 论文材料包（交给 Fable 写作用，2026-12-04）

**目标：** 一份可以发给导师审阅的 V6 完整初稿。本材料包只提供**有证据的内容**及其边界。写作时不得超出这里给出的强度。

## 1. 证据标签（每条主张必须带一个）

| 标签 | 含义 | 可以写成 |
|---|---|---|
| **THEORETICAL** | 有证明或反例（写在仓库的理论文件中） | "我们证明……" / "命题 X 表明……" |
| **OFFLINE** | 有限世界模型上的精确枚举或仿真，没有 LLM，也不是运行时路径 | "在合成有限实例上……" |
| **RUNTIME** | 真实运行时代码路径（ReleaseGate、sidecar、MySQL / SQLite），使用结构化输入，没有 LLM | "运行时实现在结构化测试中……" |
| **REAL-HOST** | 真实宿主（OpenMAIC）加真实 LLM 的端到端运行 | "在 OpenMAIC 上……"，并且必须同时写出 n 和模型 |
| **UNVERIFIED** | 只有设计，或证据不足、为负面 | 只能写成设计、局限或未来工作 |

## 2. 文件

| 文件 | 内容 |
|---|---|
| `PAPER_OUTLINE.md` | 论文结构，按 §8 的模块顺序，每节列出可用的主张编号 |
| `CLAIM_LEDGER.md` | **全部主张**：编号、标签、数字、出处。写作的唯一依据 |
| `RESULTS_TABLES.md` | 各实验的标准数字表，可以直接改写成论文表格 |
| `RELATED_WORK.md` | 外部方法与先行工作，含核实程度、复现类型，以及"不能作为贡献"的清单 |
| `LIMITATIONS.md` | 必须保留的负面结果与局限 |

## 3. 写作规则

1. **只引用 RELATED_WORK.md 中列出的文献。** 标为 [书目] 的只核对过题名和出处，内容未读，只能作一般性引用，不能转述其中的具体结论。不得自行补充引用。
2. **不同类型的结果不能合并：** 自然交互与人为注入分开；离线与真实宿主分开；内部实验与外部基线分开。
3. **数字以 CLAIM_LEDGER 和 RESULTS_TABLES 为准。** 不要自行四舍五入成更有利的数字。
4. **不得写的内容：**
   - "闭环"：审计到控制器的状态对账没有实现；
   - "完整 CogniGuard 已部署于真实宿主"；
   - "优于 OCELOT"；
   - "自然课堂中存在联盟风险"；
   - "已防护时序或确认信道"；
   - "Yuxi、MedAgentSim 已验证"。
5. **B3 的称呼：** sidecar 的 B3 一律称为"组合型有界联盟闸门 + 部分 CGC"，**不**称为 CogniGuard。
6. **论文草稿：** 本仓库中的旧论文草稿没有修改。V6 是新稿。

## 4. 待更新的数字（本材料包生成时仍在运行）

- **E-K1 的 N = 4 部分：** 写作时先用 N = 3 的结果，N = 4 由本会话补入 RESULTS_TABLES §E-K1。
- **E-C2 确认信道：** 完成后由本会话补入 RESULTS_TABLES §E-C2 和 CLAIM_LEDGER 的 C-CH 系列。

## 5. 仓库位置

| 内容 | 分支 | 目录 |
|---|---|---|
| V6 工作 | `exp/cogniguard-v6` | `experiments/v6/` |
| OpenMAIC 及三宿主 | `exp/cgc-e2e-hosts-v1`（V6 分支包含） | `experiments/cgc_e2e_hosts_v1/` |
| OPD 理论、E-V1、K-OPD、外部比较 | `exp/cogniguard-opd-theory` | `experiments/opd_vfa_20261203/`、`experiments/external_compare_20261203/`、`experiments/ev1_trace_diag_20261203/` |
| 系统集成（G5、线 B、结构化端到端） | `exp/cogniguard-system-integration` | `V4_PAPER_HANDOFF.md`、`results/system_validation/` |
| DS、D1 | 各分支都包含 | `experiments/cogniguard_dual_20261129/`、`experiments/cogniguard_ma_dual_20261130/` |
