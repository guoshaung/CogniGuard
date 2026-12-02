# 论文主张—实验结果—原始证据对应表（V4）

证据等级：**FE** 有限事件精确实验；**RT** 真实运行时（闸门 + MySQL，结构化请求，无 LLM）；**SIM** 仿真；**UT** 单元/集成测试；**TXT** 真实 LLM 文本实验；**理论** 证明或精确反例。
"核对"一栏：**原始** = 我直接读了结果文件（JSON/CSV）并与正文数字比对；**报告** = 只读了冻结报告，未逐项重算；**转述** = 来自交接文档或总表，未读到原始文件。
路径写成 `分支:路径`。集成分支指 `exp/cogniguard-system-integration` @ bffbb43。

## A. 问题分析

| # | 主张（正文位置） | 结果 | 证据 | 等级 | 核对 |
|---|---|---|---|---|---|
| A1 | 两类语义互不替代（§4.1.1，命题 3） | 只做组合检查：484 个概率违规；只做概率检查：1,009 个组合违规；两者都做：0 | 集成分支 `results/system_validation/g5_finite_event/summary.json` | RT（对照）+ 理论 | 原始 |
| A2 | 同上，多主体 | 去掉联盟概率约束 67,827 个违规分支；去掉组合约束 176,806 个节点 | `exp/cogniguard-ma-dual:experiments/cogniguard_ma_dual_20261130/REPORT_D1.md` §3.3 | FE | 报告 |
| A3 | 分别认证的信道拼接后不安全（§4.1.3，图 4） | 请求者后验 0.5 > 0.34；MP 对照组 2,178 个违规分支，最大超出 0.66 | `…/cogniguard_ma_dual_20261130/THEORY_FIX.md` §1；`REPORT_D1.md` §3.3；绘图脚本中用精确分数断言 | 理论 + FE | 原始（反例重算）/ 报告 |
| A4 | 浮点解不是证书 | MP 首次运行 54 个违规分支，H0 失败 | `…/REPORT_MA.md`（经 `PAPER_TABLES.md` 表 4） | FE（失败） | 转述 |
| A5 | 固定 N 的召回上界（命题 12） | N=29 时上界 0.417；金标排序恰好达到；公式与实测在 4 个容量上一致 | 集成分支 `results/sdrag-constraint-pilot/round5/capacity.json` | 理论 + TXT（确定性部分） | 原始（脚本内断言） |
| A6 | N×K 耦合 | 嵌入 N=29：遗漏 0.83–0.90；取消 N、K=5：0.34；训练 CE 阈值、K=5：0.10 | 同上 `capacity.json`（`k4.grid`） | TXT | 原始 |
| A7 | 真实数据中存在差分组合 | OULAD：194 对，46 对孤立 1 人并被准确重构 | 集成分支 `results/derived-knowledge-search/README.md`、`results/statistical-assistant-pilot/README.md` | 数据核查 | 报告 |
| A8 | 组合保护并非处处需要（负） | EnronQA：静态 ACL 已满足全部跨邮箱任务 | 集成分支 `results/enterprise-assistant-pilot/README.md` | 数据核查（负） | 报告 |

## B. 方法一：双语义保护

| # | 主张 | 结果 | 证据 | 等级 | 核对 |
|---|---|---|---|---|---|
| B1 | CAIC 在 k 以内零违规 | E5–E7：0/1,680；E11：0/2,160 + 全联盟审计 | `main:experiments/capd_e{5,6,7}_20261123/`；`exp/cogniguard-e11-dual:experiments/capd_e11_20261129/`（`paper/v4/data/e11_judgments.json`） | FE | 原始（E11）/ 报告 |
| B2 | CAIC 与枚举一致 | 162,000 个快照决策一致；E9：839 + 900 对一致 | `exp/cogniguard-comparison-phase2:…/RESULT.md`；`main:experiments/capd_e9_20261124/` | FE | 报告 |
| B3 | 同等安全下优于固定配额 | +6.6 至 +56.8 pp（42/42 格）；k≥3 时与并集账本决策相同 | `main:experiments/capd_e10_20261124/`（`data/sources.json`） | FE | 报告 |
| B4 | 有限 k 的条件性优势与代价 | 40/48 格成立，+0.4 至 +5.5 pp；超出 k 的联盟违规 39%–89% | `data/e11_judgments.json` | FE | 原始 |
| B5 | 多主体联合信道精确安全 | 6 组约 332 万分支，6 视图，零容差，0 违规 | `REPORT_D1.md` §3.1；`data/analysis_d1_main.json` | FE（D1 重跑） | 原始 |
| B6 | 单攻击者只达到浮点容差安全 | 1e-7 下 0；精确下 1.6%–2.0% 分支超出 ≤ 7e-16 | `exp/cogniguard-ma-dual:experiments/cogniguard_closeout_20261130/SAFETY_STATEMENT.md`；`data/audit_single.json` | FE（事后审计） | 报告 |
| B7 | 结构化运行时上与公平账本对比：**无优势** | 正常交付 CogniGuard k=2 为 0.924，共享预算账本 0.932；两者合谋重构均为 0/51 | 集成分支 `results/system_validation/structured_e2e/eligible_summary.json`（注意：同目录 `REPORT.md` 的表里没有列出 OCELOT_FAIR 行，数字只在 JSON 和交接文档中） | RT | 原始 |

## C. 方法二：OPD

| # | 主张 | 结果 | 证据 | 等级 | 核对 |
|---|---|---|---|---|---|
| C1 | 组合型工作负载上优于首个可行 | +3.2 至 +4.5 pp（L4，10 个条件） | `exp/cogniguard-cgc-v4:experiments/cogniguard_cgc4/REPORT_CGC4.md` | FE | 报告 |
| C2 | 对 OCOST 约 1 pp，Eedi 上打平 | −0.9 至 −1.4；Eedi −0.0 | `exp/cogniguard-cgc-v5:…/REPORT_CGC5.md`（`data/sources.json`） | FE | 报告 |
| C3 | 双语义下优于即时优化 | DS +2.61 [2.18, 3.05]；MP +2.32 [1.80, 2.87] | `data/heldout.json`、`data/analysis_d1_main.json` | FE | 原始 |
| C4 | 留出子集 | +2.8 [2.2, 3.5]（184）；+2.6 [1.9, 3.3]（149） | `data/heldout.json` | FE（事后） | 原始 |
| C5 | **未**证明优于 MPC2 | DS −0.07 [−0.22, 0.07]；MP +0.01 [−0.08, 0.10] | 同 C3 | FE | 原始 |
| C6 | 历史预测增强：验证为无害，未显示收益 | 真实 q / 历史 q̂ / 均匀 q 效用几乎相同；DRO \|Δ\|≤0.002；加长前瞻 ±0.003；偏移分布下 MPC/SAA +0.2–0.5 pp；近似延迟有害 | `REPORT_CGC4.md`"分布估计与鲁棒性""预测范围消融"两节（报告只给了定性结论和区间，没有三种估计的逐条件表） | FE | 报告 |
| C7 | 概率层不单调、不局部 | 20,000 个实例中复活 2,350 次、无见证消灭 664 次 | 集成分支 `results/rw-opd-audit/README.md`（`prob_monotonicity.json`） | 理论审计 | 报告 |
| C8 | 其他数据上无增益（负） | V0：+0.003 [−0.001, 0.007]；OULAD：中位数 0，92% 来自 2 次运行；冻结引擎迁移失败（14/30 违规） | `exp/cogniguard-vertical-v0:experiments/cogniguard_vertical_v0_20261130/VERTICAL_V0_REPORT.md`；集成分支 `results/statistical-assistant-pilot/OPD_INTEGRATION.md` | TXT / 探索 | 报告 |
| C9 | 决策开销 | 相对 MPC2：DS −71.5%，MP −39.1%；为即时优化的 1.7 / 2.4 倍 | `exp/cogniguard-dual-followup:…/REPORT_FOLLOWUP.md`；`data/analysis_d1_main.json` | FE | 报告 / 原始 |

## D. 方法三：CGC、LGC、LCC、审计

| # | 主张 | 结果 | 证据 | 等级 | 核对 |
|---|---|---|---|---|---|
| D1 | 集成没有改变已验证的决策 | 6 种规则 112/112 单位与冻结实验一致；兜底拒绝 0；37,988 条回执 | 集成分支 `…/g5_finite_event/summary.json` | RT（**重放，不计为新的效果证据**） | 原始 |
| D2 | 回执与交付一致、独立审计 | 1,539 / 1,426 条逐条一致；k 以内违规 0 | 集成分支 `…/structured_e2e/REPORT.md` | RT | 报告 |
| D3 | 治理功能 | 65 项测试通过（授权、过期、复查、取消、审计链篡改检测、超限联盟检测） | 集成分支 `results/system_validation/line_b_cgc/test_log.txt` | UT | 原始（日志末尾） |
| D4 | 未授权成功为 0 | 0/21,120（轨迹重放） | X3-E2E（经交接文档与总表） | 历史 | 转述 |
| D5 | 谱系闭包清除更多残留 | 对原文扫描 3.67 [3.06, 4.32]；对内容搜索 0.99 [0.61, 1.39]；对直接来源 1.91 [1.57, 2.27]；变换后残留 1.01 [0.69, 1.37] | 集成分支 `results/system_validation/g4_r3_replay/judgments.json`；`experiments/evolving_r3_20261129/RESULT.md` | SIM | 原始 |
| D6 | 代价假设不成立（负） | 误回滚 0.62 > 允许值 0.495 | 同上 | SIM（负） | 原始 |
| D7 | 写入检查对 InjecAgent 拦截 0%；R1 作废；R4 无结论 | — | 交接文档 §3C；`MATRIX_V3_POST_INTEGRATION.md` | 历史（负） | 转述 |
| D8 | MLAS 覆盖 | 14 已集成 / 1 设计 / 7 不支持 / 3 不适用；无一格有真实 LLM 端到端证据 | 集成分支 `results/system_validation/mlas/MATRIX_V3_POST_INTEGRATION.md`（绘图脚本内断言计数） | 状态表 | 原始 |
| D9 | 命题 10（执行一致性）、命题 11（谱系闭包） | 附录证明；前者对照 `release_gate.py` 的流程，后者对照 `evolution/ledger.py` 的 `descendants_of_source`、`quarantine_source` | 集成分支代码 | 理论 | 读了 ledger/gate 代码；**没有逐行审 `release_gate.py`** |

## E. 自然语言

| # | 主张 | 结果 | 证据 | 等级 | 核对 |
|---|---|---|---|---|---|
| E1 | Protocol E：泄露低于 LLM 原生防御，但预注册判定 STOP | 6/8 子项成立 | `exp/cogniguard-protocol-b4:…/protocol_e/REPORT_E.md`（`data/sources.json`） | TXT（负） | 报告 |
| E2 | Protocol C、B4 | C：1/3 假设成立；B4：NOT_SUPPORTED（0.147 对 0.043） | `PAPER_TABLES.md` 表 5 | TXT（负） | 转述 |
| E3 | 抽取漏判 | 39%–41%（界 5%） | `main:experiments/capd_e3b2_20261124/RESULT.md` | TXT（负） | 报告 |
| E4 | 认证文本信道（模板） | 文本层精确审计 0 违规；实质答复 54%；计量器漏 706/1,007 | `VERTICAL_V0_REPORT.md` | TXT（开发规模） | 报告 |
| E5 | 完整方法的真实 LLM 端到端 | **缺失**；7B 冒烟失败（正常任务 0/4） | 交接文档 §6；`PILOT_STATUS.md` | — | 转述 |

## 未能独立核实的引用与事实

- OCELOT、PrivacyFlow、Agent Mosaic、Multi-Tenant RAG Collusion、DP-MultiRAG、RAGFort、KE Benchmark、SD-RAG、Signals and Queries、TAG、ContextGuard-RAG：我没有读到原文，正文中的描述全部来自仓库内 `docs/research/20261201/PRIOR_ART_CONFLICT_20261201.md` 和 SD-RAG 第五轮报告；参考文献条目大多只有简称和编号，**作者与完整标题待补**。
- 表 1（与已有工作的四维对照）中的"是/否/部分"是按上述二手记录填的，投稿前必须对照原文复核。
