# CogniGuard 代码可运行性与集成审计（2026-12-02，只读）

范围：`.project`（分支 `exp/cogniguard-sdrag-pilot`，HEAD `4468b22`），以及 `exp/cogniguard-cgc-v4`、`origin/paper/eswa-manuscript`、`archive/worktrees/*`。没有改动任何已有文件，没有调用 LLM。测试输出写在 scratchpad。

## 1. 最新可运行版本与运行时路径

- **最新版本是 `exp/cogniguard-sdrag-pilot` 的工作区，不是某个提交。** 宿主接入 `cogniguard/integrations/host_release.py`、`integrations/hosts/` 和 `tests/test_host_release.py` 都**未跟踪**（`git status` 显示 `??`），不在任何分支里。工作区里还有未提交的删除：`experiments/cogniguard_vertical_v1_dev/*` 已挪到未跟踪的 `experiments/knowledge-service/`。`origin/paper/eswa-manuscript`（cf627ff）比 HEAD 少了 `governance/degc.py` 和 `provenance/*`，闸门代码与 HEAD 相同。
- 包结构：`governance/`（targets、reconstruction、access_policy、audit、degc，只用标准库）→ `runtime/`（release_gate、disclosure_store〔MySQL〕、meters、gateway、sessions）→ `workflows/pipeline.py`（LangGraph）→ `applications/{education,code}`、`integrations/{education,host_release,hosts}`。
- 入口：`python -m cogniguard`（cli.py）、`python -m cogniguard.api`、`integrations.education.run_protected_education()`、`examples/code_domain_demo.py`。
- **宿主路径（运行时）：** `guard_yuxi_reply / guard_openmaic_completion / guard_medagentsim_message`（hosts/yuxi.py:43、openmaic.py:42、medagentsim.py:52）→ `release_model_text`（host_release.py:103）→ `ReleaseGate.select_and_reserve`（release_gate.py:187）：先用计量器展开（`_expand` :119，`LexicalMeter` 判出单元），再按候选做授权检查（:254）和联盟检查（`check_release`，:260/reconstruction.py:23），按剩余距离定价（`residual_distance`，:314/reconstruction.py:67），只预留选中的候选（:277）→ `gate.commit`（:227，复核策略版本和授权）。候选只有两个：原样交付，或固定拒绝（host_release.py:129-138）。
- **教育路径：** `run_protected_education` → `core.pipeline.ProtectionPipeline`（= `LangGraphProtectionPipeline`）→ `control_resource`（pipeline.py:430）→ `_refuse_reconstructable_release`（:361）→ `select_and_reserve`（:406）；`gateway.py:65-90` 负责 commit 或 cancel。**但是** `disclosure_store / target_registry / coalition_k` 默认都是 `None`（pipeline.py:788-790），API、applications、integrations 里没有任何地方构造 `DisclosureStore` 或 `TargetRegistry`（用 git grep 确认）。所以在线教育服务实际**不启用**联盟闸门，只有测试和 `examples/`、`applications/code` 会配置它。
- 宿主适配器只被测试和 `experiments/host-audit-comparison/compare.py:20` 调用。后者使用测试里的 `MemoryReceiptStore`（:23），回放的是冻结的 SD-RAG 轨迹。目前没有任何真实宿主服务在调用它们。

## 2. 机制逐项状态

| 机制 | 位置 / API | 输入 → 输出 | 状态 |
|---|---|---|---|
| 组合（见证集）保护 CA-PD | `governance/reconstruction.py:23 check_release`、`:67 residual_distance`；`targets.py:40 ProtectedTarget / :58 TargetRegistry` | 接收者、本次放行单元、`holders_of` 持有表、k → `ReconstructionVerdict`、各目标距离 | **INTEGRATED**（宿主路径、code 场景）；在教育路径中**代码已接上但默认关闭** |
| 概率保护（后验阈值 V1(post) ≤ max(τ,V1(pre))，LP 机制） | `experiments/cogniguard_ma_dual_20261130/ma.py:202 menu`、`ma_d1.py:155 certify / :204 menu_cert`；`dual.py:158` | 世界先验、视图、τ → 菜单项（R/D/LP/X） | **STANDALONE-VALIDATED**（Dual、D1、closeout）。运行时没有后验预算 |
| 熵 / 后验预算 DEGC | `cogniguard/governance/degc.py:302 DegcPolicy.decide`、`:204 reconstruction_risk`、`:266 leakage_entropy` | `KnowledgeBelief`、Obs → `DegcDecision` | 在包里，**NOT INTEGRATED**，只被 `experiments/cogniguard_degc/*` 调用（已 STOP） |
| OPD（双语义前瞻） | `ma.py:47 ARMS`（OPD_UNI/COMB/PROB），`ma.py:317 choose`（:324-327 用 phi 做前瞻）；冻结文件与 `exp/cogniguard-ma-dual` 无差异 | 节点集、菜单 → 选中项 | **STANDALONE-VALIDATED**（D1；V0 报告“OPD 无增益”）。不在包里 |
| CAIC（全文覆盖、联盟感知） | `experiments/knowledge-service/caic.py:51 cov_choose`、`:26 violations`、`:101 knowledge_audit`（包装 `ma_d1.choose`） | 节点、菜单项、精确权重 → 被拒的项或违规 | **STANDALONE-VALIDATED**（V1 dev；未冻结、未预注册）；文件**未跟踪** |
| 保护约束绑定 | CogniGuard：宿主建索引时声明见证（`host_release.py:87 witness_target`）、`targets.py:96 load_asset_pack_targets`（只有测试调用，`COGNIGUARD_ASSET_PACK` 未设置时跳过）。SD-RAG：`experiments/sdrag-constraint-pilot/sdrag_core.py:72 SDRAGIndex`、`round5_binding.py` | 规则文本 → 片段绑定 | CogniGuard **没有自然语言约束到单元的自动绑定**，属于 NOT SUPPORTED；SD-RAG 侧为 STANDALONE |
| CGC 运行时执行 | (a) 联盟闸门（上文）；(b) CG v2 `protection/cg/protocol.py`（:256 BudgetManager、:334 PolicyRouter、:456 AuditChain），经 `agents/protected_orchestrator.py:50 CGController` 被 `workflows/education/protected_turn.py:20`、`case_study.py:75` 调用 | 消息信封 → allow/degrade/block | (b) **INTEGRATED**（教育编排），但只是启发式标量预算；(a) 见上 |
| 保密审计 | 运行时：`disclosure_store.py` 回执（只存哈希，reserved/delivered/cancelled）、`GateDecision.evidence`（只有计数）、`governance/audit.py:15 AuditLedger`（哈希链，供 text_provenance、lifecycle 使用）。离线：`ma_d1.py:312 audit_exact`、`caic.py:101`、`closeout/audit_single.py` | — | 运行时有记录，但**没有读取回执做事后联盟审计的模块**：`coalition_exposure / history / exposure_by_recipient` 只有测试调用。离线审计为 STANDALONE |

## 3. 模块间接口与缺口

- 实际存在的数据流：`DisclosureStore.holders_of` → 闸门的持有表 → `check_release / residual_distance`；`LexicalMeter.measure` → 单元集合 → 闸门；`GateDecision`（receipt_ids、unit_versions、commit_context）→ `commit`。
- 缺口：
  1. **两套 “CG”** 账本互不相通：CG v2 的 `BudgetManager` 和 `AuditChain` 与 `DisclosureStore` 回执、`AuditLedger` 之间没有共享，教育编排的预算决策不会进入联盟检查。
  2. 概率机制、OPD、CAIC 全部依赖 `experiments.cogniguard_cgc4.ab_exp` 里的有限世界模型（`AB.val`、`AB.instances`），**无法接收**运行时的 `(resource_id, unit_id)` 单元、见证集或回执；运行时也不维护后验。
  3. 闸门的 evidence 只有计数，不能给 `audit_exact` 这类精确审计当输入。
  4. 宿主接入没有生产用的回执存储（不用 MySQL 时只能拿测试的 `MemoryReceiptStore`），计量器只有词面版（`CalibratedMeter` 是占位，meters.py:193）。

## 4. 调用真实 LLM 的多智能体实验装置

| 装置 | 位置 / 运行方式 | 后端与开销 | 能否把 CogniGuard 作为一臂 |
|---|---|---|---|
| Sum Leaks Protocol B / B4 | `archive/worktrees/protocol-comparisons/.../protocol_b/run_native.py`、`protocol_b4/run_b4.py --method {cot,cotlh,tom,codef,cg_llm,cg_b2,ocelot_r,pflow_r}` | glm-5.2，阿里百炼 token plan（`run_native.py:44-45`）；B：10,081 次调用；B4：CG-LLM 每次运行约 8 次调用、14.6k token，月度额度已用尽（DEVIATIONS_B4 D5） | 已经是一臂（`gates.py:62 CAPDKernel`，k=1）。**路径已失效**：`OFFICIAL=ROOT/cogniguard_raw`（现为 `data/raw/sumleaks_repo`），`NEW=.../cogniguard_data/protocol_b4/locked`（现为 `data/processed/...`）。端点硬编码，要换 Ollama 需另写包装 |
| Protocol C/D/E | `protocol_e/pe.py`（`PC_MODEL=gpt-5.6-terra ... pe smoke|run`） | 第三方 gpt-5.6-terra；E 约 14M token，D 因余额用尽中止 | 已经是一臂（CA-PD k=c） |
| X3-E2E | `education-provenance/experiments/x3_e2e_integration/run.py`（replay/online/mock） | 回放 Qwen2.5-7B 生成的轨迹；运行时不调用模型 | 已接 `cogniguard.provenance` |
| 自进化记忆 R1–R5 | `evolving-memory/experiments/evolving_r4_20261129/llm.py` | DeepSeek（需要 `DEEPSEEK_MODEL`，.env 里没有） | 需要改造 |
| SD-RAG pilot | `experiments/sdrag-constraint-pilot/step_b.py N K` | 本地 Ollama qwen2.5:7b-instruct，**免费** | 可以；`host-audit-comparison` 已有离线回放 |
| V0 自然语言信道 | `cogniguard_vertical_v0_20261130/recog.py:30` | 本地 Ollama qwen2.5:7b | 现有臂为 OPD 和 IMMEDIATE |
| 教育 pipeline | `cogniguard/providers/mimo.py` | MiMo（.env 里没有对应 key） | 可行，但需要配置联盟闸门 |
| ToM / CoDef | 官方 Sum Leaks 脚本（B4 的 `OFFICIAL_METHODS`）；C/E 中的 ToM-R、CoDef-R 是近似实现 | 同 B4 / C/E | — |

## 5. 测试结果（`.project/.venv-langgraph`，Python 3.13.18，pytest 9.1.1；本机 MySQL:3306 可用）

- `cogniguard/tests` + `protection/cg/test_policy_engine.py`：**306 通过 / 1 失败 / 2 跳过**。失败的是 `test_frontend_api_endpoints.py::test_single_and_batch_attack_execution_endpoints`：`/api/attacks/run-batch` 返回 200 后连接被重置，可复现，属于旧 demo API。跳过原因是缺少 jsonschema，以及未设置 `COGNIGUARD_ASSET_PACK`。闸门、回执、宿主、DEGC 相关测试全部通过（其中 release_gate、store、host 三个文件共 25 项）。
- `tests/` + `core/tests` + `test_unified_gate.py`：**315 通过 / 4 失败 / 27 跳过**。失败原因：pytest 9 不认识 `cache_dir` 配置（`test_repository_entrypoints`）、缺少 `third_party/editguard`（`core/tests/test_paths.py`）、`test_supplychain` 两项。跳过原因：没有 nemoguardrails（NeMo 原生网关相关 18 项）、InjecAgent 快照。
- 导入冒烟（只导入，不执行）：`ma_d1`、`dual`、`v0`、`degc`、`hosts`、`knowledge-service.dev_caic` 在 `.venv-langgraph` 下都能导入。`data/rag-environment/.venv` 缺少 scipy 和 pymysql，无法运行这些实验。

## 6. 现在能直接运行的基线

- 官方 Sum Leaks CoT / CoT+L+H / ToM / CoDef：数据在 `data/raw/sumleaks_repo`，runner 路径需要修正，依赖 token plan 额度。
- OCELOT-R（`protocol_b4/gates.py:78 OcelotKernel`、`ocelot_dev.py`；`baselines.py`、`protocol_c/pc.py`、`protocol_e/pe.py`）、PrivacyFlow-R（`gates.py:153 pflow_decide`，每次 3 个 LLM 调用）：都是**近似实现**。官方 OCELOT 复现停在 662/2280（`codex/ocelot-repro`）。
- SD-RAG 重实现：`sdrag_core.py`（官方没有公开代码），可以在 Ollama 上运行。
- OPD 对照臂：`ma.py:47-48` 的 IMMEDIATE、MINLEAK、MPC2、MD_IMM、I_ONLY_IMM、NO_COMB_IMM，以及 `caic.py` 的 PROB_ONLY_IMM。纯计算，可以运行。
- 基础权限和外发控制：`governance/access_policy.py`（RBAC/ABAC 加组织约束）；`experiments/baselines/privacy_baselines.py`（RBAC-only、ABAC-purpose、PII 脱敏、DP-noisy-topk）。
- 护栏：NeMo 适配器在 `protection/cg/nemo_guardrails_adapter.py`，但**未安装** nemoguardrails；`PresidioStyle-PII-Masking`（privacy_baselines.py:153）是正则风格，presidio 未安装；**仓库里没有 Llama Guard**。
- `baselines/` 目录（未跟踪）只有 README，列出的 KE Bench、DP-MultiRAG、RAGFort 都还没有接入。

## 7. 不需付费 API 的后端

- `ollama list`：`qwen2.5:7b`、`qwen2.5:7b-instruct`（与前者同一 ID）、`llama3.1:8b`。
- `/Users/MBP/Exp/CogniGuard/.env` 里的键名（只列名称）：`ALIGENIE_API_KEY`、`BAILIAN_TOKEN_PLAN_API_KEY`、`BAILIAN_TOKEN_PLAN_BASE_URL`、`DEEPSEEK_API_KEY`、`THIRDPARTY_API_KEY`、`THIRDPARTY_BASE_URL`。都属于付费或订阅额度，没有 `DEEPSEEK_MODEL` 或 MiMo 相关键。`.project/.env` 不存在。
