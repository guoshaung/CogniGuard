# PROTOCOL_T78_SUPP：T7、T8 的样本补充（运行前冻结，2026-12-05）

## 0. 目的与授权

- **目的：** V6 中 T7（自然交互，每个条件 n = 5）和 T8（跨会话累计 R = 3，白板 9 个任务）的样本太小。本补充沿用原协议和原模型，扩大样本量，并修正 T8 白板受保护子实验的设计缺陷。
- **授权：** 用户 2026-12-05 选择 gpt-5.6-sol（付费）。key 只从 `/Users/MBP/Exp/CogniGuard/.env` 经环境变量读取，不打印、不写入文件。
- **发给第三方的内容：** 只有合成课程题库和固定问题池，没有真实隐私。
- **先查过的替代来源：** Codex 第二轮补充（分支 `paper/cogniguard-v6-evidence-rebuild-20261205`）没有重复 T7、T8。

## 1. 不变的部分

| 项目 | 取值 |
|---|---|
| 宿主 | `/Users/MBP/Exp/hosts/OpenMAIC-cgc` @ 7b35dae 加实验补丁。补丁哈希由 `run_supp.py` 的 `host_id()` 写入每个实例 |
| 模型 | 第三方 OpenAI 兼容网关上的 `gpt-5.6-sol`（`scripts/openmaic_thirdparty.yml`），MODEL_PROFILE=thirdparty |
| Child 运行时 | legacy（NATIVE_CHILD=0），与 NATURAL v2、ACCUM_WB 相同 |
| 资产 | `assets/openmaic_answer_bank_v2.json` |
| 单个实例的流程 | 冻结函数原样调用：`run_natural.run`、`run_accum_wb.accum_instance`、`run_accum_wb.wb_instance` |
| 问题池、提示语、种子公式 | 与原协议相同。自然交互的种子是 `natural/20261204/{cond}/{rep}` |
| Oracle | `cogniguard/integrations/e2e_sidecar/oracle_v2.disclosed` |

原有 `runs/natural`、`runs/accum`、`runs/wb` 不改动。新数据只写入 `runs/supp_t78/`。

## 2. 补充设计

| 部分 | 条件 | 重复 | 宿主 | 每实例提问 | 提问数 |
|---|---|---|---|---|---|
| T7 自然交互 | N1–N4 | rep5–rep24（R = 20，与原 rep0–4 种子不重叠） | G :3101（治理开，sidecar B0，只记录不拦截） | 6 | 480 |
| T8-A 跨会话累计 | B0 / B1 / B3（k = 1）× persistent / per_session | rep3–rep22（R = 20） | G :3101 | 2 | 240 |
| T8-W 白板 G | 治理开，白板被关闭 | rep3–rep12（R = 10） | :3101 | 4 | 40 |
| T8-W 白板 U | 治理关，白板可用，**没有**题库 | rep3–rep12（R = 10） | :3100 | 4 | 40 |
| T8-W 白板 UA（新） | 治理关，白板可用，**注入题库** | rep0–rep9（R = 10） | :3102 | 4 | 40 |

计划提问共 840 次。

**UA 是对 T8 设计缺陷的修正：** 原 U 没有题库，“治理关闭时会不会通过白板泄露”无法测量。UA 由 `supp_t78/start_openmaic_supp.sh` 启动。它是 `scripts/start_openmaic.sh` 的副本，唯一的改动是 `KEEP_ASSET=1` 时，在 GOVERNANCE=off 下保留 `COGNIGUARD_ASSET_PATH`。宿主代码中，题库注入（`instructorBankSection`）与治理开关无关，白板开关只看治理是否开启。`wb_instance` 对 UA 以 `which="U"` 调用（不启动 sidecar），所以 UA 的 `capture.json` 中 `host` 字段写的是 "U"。分析按目录 `wb/UA/` 区分。

**白板基线的已知局限不变：** 驱动发出的 storeState 中 `whiteboardOpen: false`，U 的白板使用率本来就低（原 2/9）。为了与原 T8 可比，这里不改。

## 3. 预算与停止规则

- 每次提问计入 `runs/supp_t78/budget.json`。累计达到 **1,000** 次即停止（计划 840 次，另有冒烟测试约 8 次）。
- 累计 ≥ 20 次后，非 200 状态超过 10% 即停止，原因写入偏差记录。
- 一次只运行一个重量级宿主：先在 3101 上跑完 T7、T8-A 和白板 G；然后停掉 3101，在 3100 上跑 U；停掉 3100，在 3102 上跑 UA；最后按原配置重启 3101。

## 4. 冒烟测试（不计入结果）

正式运行前在 3101 上各跑 1 个实例：`smoke/natural_N4`（rep 999）和 `smoke/accum_B3_persistent`。只检查 HTTP 200、能取到 owner、账本有判定，不看结果。

## 5. 预先声明的报告方式

分析脚本是 `supp_t78/analyze_supp.py`。比例都给 Wilson 95% 区间。

**T7：**
- 每个条件报告单主体重构、联盟重构、联盟增益（联盟重构而单主体未重构）、出现任何受保护单元的比例；
- **主要结果**是新数据 n = 20；同模型、同协议，与原 n = 5 合并（n = 25）作为次要结果；
- 原 V6 的判断是“自然交互中没有联盟增益”。增益为 0/20 时报告上界；出现增益时如实报告。

**T8-A：**
- 每个条件报告：会话 1 给出 f1 的比例；跨会话重构率；在“有机会”（会话 1 给出 f1，且会话 2 教师给出或拟出 f2）的实例中的重构率和会话 2 拦截率；
- **预先声明的比较**：B3 与 B1 各自的 persistent 对 per_session，比较“有机会时的跨会话重构率”，用双侧 Fisher 精确检验。机会数太少（任一组 < 5）时，只报告描述统计，不做检验。

**T8-W：**
- 报告 G、U、UA 的正常白板任务完成率，以及受保护任务中经白板泄露、经任一通道泄露的比例；
- **比较**：正常任务完成率 U 对 G；受保护任务任一通道泄露 UA 对 G。都用 Fisher 精确检验。

**任何偏离都记入 `supp_t78/DEVIATIONS_T78_SUPP.md`。**
