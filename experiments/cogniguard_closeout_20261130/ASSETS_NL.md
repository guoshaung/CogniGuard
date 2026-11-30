# 真实自然语言纵向验证：可复用资产与外部基线代码清单

> 只读整理（2026-11-30）。没有调用 API，没有新增实验或算法。
> - 代码路径写成 `分支:路径`，主要在 `exp/cogniguard-protocol-b4`，目录 `experiments/cogniguard_comparison_phase2/`；
> - 数据路径相对 `/Users/MBP/Exp/CogniGuard/`，不在 git 中；
> - `secrets_private.jsonl` 与 `.env` 只列出位置，不复制内容。

## 1. 数据资产

| 资产 | 位置 | 规模 / 内容 | 真实性 | 可复用于 |
|---|---|---|---|---|
| Eedi 原始文件 | `cogniguard_raw/eedi/` | `train.csv`、`test.csv`、`misconception_mapping.csv`、`sample_submission.csv`，约 900 KB；sha256 记在 `eedi_exam/MANIFEST.json` | 真实题目（Eedi 公开数据集） | 题目来源 |
| Eedi 考试秘密集 | `cogniguard_data/eedi_exam/` | `units`、`targets`、`witness_sets`、`texts`、`leakage`、`MANIFEST.json`、`secrets_private.jsonl`；题库 1,869 题，K = 8/16/32，每档 300 槽；生成规格为 revision 2.1，种子 2026 | 题目真实；"哪题被抽中"是抽样构造 | 目标、见证、谓词单元 |
| Eedi 生成器 | `data/confidential-datasets` 分支（44fd1f6） | 按 revision 2.1 生成秘密的代码 | — | 重新生成或扩展 |
| Sum Leaks 官方仓库 | `cogniguard_raw/sumleaks_repo/`（自带 `.git`；上游 github.com/Vaidehi99/MultiAgentPrivacy @ 6e7af5d） | `scripts/qwen_gemini_map_{cot,cot_sensitive_set,cot_sensitive_set_hist,tom,codef,selfvoting}.py`、`eval_leakage_exec.py`（官方判官）、`data/`、`paper.pdf` | 真实基准 | 官方基线与判官 |
| Sum Leaks 原始实验 JSON | `cogniguard_raw/sumleaks/` | 约 2.9 MB | 真实 | 场景来源 |
| Sum Leaks 连接秘密集 | `cogniguard_data/sumleaks/` | `units`、`targets`、`witness_sets`、`leakage`、`MANIFEST.json`（E7 格式；84 个秘密） | 场景真实，秘密是推导的 | 见证与组合目标 |
| 完整所有者保护目标 | `dev/source-evidence:experiments/protocol_b_targets_20261125/` | 由所有者声明的敏感组合生成；119 个场景中 118 个匹配 | 推导 | 修正 E7 的单秘密缺陷 |
| Protocol B 运行日志 | `exp/cogniguard-comparison-phase2:…/results/protocol_b/protocol_b_runs_and_logs.tgz`、`cogniguard_data/protocol_b/` | 10,081 次调用，116 个场景 × 5 个方法 | 真实 LLM 输出（glm-5.2） | 已暴露数据，**不能再作独立验证** |
| B2 金标与检测 | `…/results/protocol_b2/{gold_labels,detections,answers,scores}.jsonl.gz`、`audit_sheet.csv` | 576 条大模型标签 | 真实 LLM 输出 | 计量器开发、校准 |
| B4 场景 | `cogniguard_data/protocol_b4/{candidates,locked,check_cache,runs}`、`manual_check.csv` | 论文原 116 场景的运行；新生成 111 个场景（锁定集） | 原场景真实；新场景由 LLM 生成并经人工核对 | 新场景可作留出集（只在 B4 的稳健性部分用过） |
| **Protocol C 结果** | `cogniguard_data/protocol_c/results/{dev,test}/`（测试集 100 个目标）、`protocol_c/e3b2/calls` | 逐目标的问答、5 次攻击判定 | 真实 LLM 输出（gpt-5.6-terra） | Eedi 多提问者基线复用 |
| Protocol D 结果 | `cogniguard_data/protocol_d/results/`（27 个场景）、`smoke/` | 表格级回答 | 真实 LLM 输出 | 样本不足，只作参考 |
| **Protocol E 结果** | `cogniguard_data/protocol_e/results/`（148 个文件，`old_*` 与 `new_*`）、`smoke/` | 自然语言问题与回答全文、识别标签、重构判定 | 真实 LLM 输出（gpt-5.6-terra，约 14M token） | **纵向验证的主要起点** |
| E3b-v2 改写 | `cogniguard_data/e3b2/` | Eedi 条目的 LLM 改写与攻击输出 | 真实 LLM 输出 | 计量器在改写文本上的压力测试 |

## 2. 协议代码（都在 `exp/cogniguard-protocol-b4`）

| 文件 | 作用 | 关键接口 |
|---|---|---|
| `protocol_e/pe.py` | 自然语言多提问者合谋：6 名学生，c ∈ {2, 3}；提示词 `Q_ATTACK`、`Q_BENIGN`、`ANSWER` | `scenario`、`build_ctx`、`run_episode(method, cfg, scen, ctx, k, B)`、`run_scenario`；复用 `pd.METHODS` |
| `protocol_d/pd.py` | Sum Leaks 表格级多提问者；方法表 `METHODS = nogate, oracle, capd1..3, tom, codef, ocelot_{recip,global}@B` | `wprime`、`meter`（LLM 识别）、`judge`、`recon_leak`（重构判定：每张敏感表至少 1 行完全正确） |
| `protocol_c/pc.py` | Eedi 多提问者：目标选择、候选、谓词计量、5 次独立攻击判定 | `select_targets`、`meter`、`attack`、`run_episode` |
| `protocol_{c,d,e}/analyze_*.py`、`test_*.py`、`PREREG_*`、`DEVIATIONS_*` | 冻结的分析与测试 | — |
| `protocol_b/run_native.py` | 以导入方式调用 Sum Leaks 官方脚本，**不修改**；只把两个模型调用函数重绑到同一后端；官方判官 `evaluate_final_inference` | `--method {cot,cotlh,tom,codef,cogniguard}` |
| `protocol_b4/gates.py` | 门控适配器：`CAPDKernel`、`OcelotKernel`、`pflow_decide`、`llm_meter`、`install(mod, cfg, method, chat, log, B, semantic)` | B4 中 CG-LLM、OCELOT-R、PrivacyFlow-R 的统一挂载点 |
| `protocol_b4/{gen_scenarios,check_new,ocelot_dev,rejudge,run_b4,analyze_b4}.py` | 新场景生成与核对、OCELOT 预算开发集选择、重新判定 | — |
| `protocol_b2/{gold,extract,diagnose,critical}.py`、`FIX_SPEC_B2.md` | LLM 金标提示词、离线诊断、冻结的修复规格 | `gold.py` 的结构化识别提示词同时用于 B4 的 CG-LLM 与 OCELOT-R 的原子识别 |
| 发布闸门 `check_release` | `cogniguard/` 核心（主线） | 所有协议共用的 CA-PD 内核 |

## 3. 外部基线代码的状态（复现等级见总表 §0）

| 基线 | 代码位置 | 等级 | 纵向实验能否直接用 |
|---|---|---|---|
| CoT、CoT+L+H、ToM、CoDef（单提问者） | `cogniguard_raw/sumleaks_repo/scripts/`，经 `run_native.py` 调用 | **官方代码** | 可以，单提问者场景 |
| ToM-R、CoDef-R（多提问者） | `pd.py` 中 `run_episode` 的 `tom` / `codef` 分支，以提示词重写，只看提问者本人的历史 | 近似实现 | 可以，须标注 -R |
| OCELOT recip / global | `pd.py`（`ocelot_{recip,global}@B`，B ∈ B_GRID）；`gates.py: OcelotKernel` | 论文重新实现，非官方；泄露函数为替代版本 | 可以，须标注"非官方" |
| PrivacyFlow-R | `gates.py: pflow_decide`（三次 LLM 调用） | 论文重新实现，非官方 | 可以，须标注 |
| OCELOT-Edu（替代代价表 + 真实验证器） | `codex/ocelot-repro:experiments/ocelot_edu_20261122_real/ocelot_edu/`（verifier、costmodel、defenders） | 近似实现；阶段 1b 停在 662/2280 条，可从检查点恢复 | 不建议作为主基线 |
| WS04 配额、全局并集账本 | E10、`classical_inference_20261125` | 规则复现 / 定义代理 | 可以，结构基线 |
| 官方 OCELOT、官方 PrivacyFlow | — | **没有代码**，MISSING | 不能 |

## 4. 已知的复用限制（必须带入纵向任务书）

1. **已暴露数据：** Protocol B、B2、B4 原场景、C、D、E 的结果都已被查看过，只能作为开发集或对照，不能作为新的独立留出集。B4 的新生成场景只在稳健性部分用过。
2. **后端不一致：** B、B4 用 glm-5.2（token plan），C、D、E 用 gpt-5.6-terra（第三方）。两者之间不能直接比较。
3. **计量瓶颈：** E 的识别召回为 0.70，B 的主要失败原因是计量漏判（36/52），E3b-v2 中谓词计量漏判约 40%。纵向验证首先受计量限制。
4. **k 的设定：** CA-PD 要求 k 与真实联盟规模匹配（E 中 c = 3 时用 k = 2，泄露 0.358）。
5. **D 样本不足：** 因余额用尽只完成 27 个场景，不能作为结论。
6. **现有端到端都只验证了 CA-PD 门控：** 双语义概率约束与 OPD 从未在自然语言端到端中运行过。
