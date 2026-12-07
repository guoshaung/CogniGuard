# PREREG_XA2：v7 知识重构控制（全局账本）与 Sum Leaks 的 LLM 原生防御

**日期：** 2026-12-07。分支 `exp/cgc-v7-xa2`，从 `origin/paper/eswa-v4` @ `d3d5dc6` 新建。
**冻结：** 在任何新的 API 调用之前冻结。`PREREG_XA2.sha256` 记录本文件与全部代码的哈希；冻结后的改动写入 `DEVIATIONS_XA2.md`。
**范围：** 只做实验和报告，不修改论文，也不修改任何冻结目录或已有结果。

## 0. 冻结前已经看到的内容（如实交代）

本节列出冻结前已知的内容，下文的判定据此标明“非盲”。

1. **离线复算：** 从冻结缓存复算出 Protocol E 的 148 个场景，c ∈ {2, 3}，全部 19 组方法与 E 的存档逐项一致（泄露、重构命中、官方判官、形式泄露、正常放行）。新增 API 调用为 0。
2. **v7 全局账本：** A 部分的全部数字已经离线算出，因为它的汇总回答集合都已在 E 的缓存中，不需要新调用。所以下列内容在冻结前已经看到：
   - 构造等价核对 (a)、(b) 的结果；
   - v7 与 ToM-R、CoDef-R 的比较；
   - v7 与 OCELOT 前沿的比较。

   对应判定标为**非盲**。
3. **C 部分的离线重放：** 已对 Protocol B 冻结门控日志做了离线重放，结果是：
   - 116 个留出场景中，有 33 个的 E7 见证完全由 Alice 的初始表组成；
   - 在这些场景中，v7 与 B 门控的决定不同（sensitive 31 次、benign 29 次运行，均为 v7 多拒）；
   - 其余场景逐条相同。
4. **ToM-native 与 CoDef-native：**
   - 只做过不调用模型的提示规模估计：ToM 4,880 次调用，提示 9.6M 字符；CoDef 14,640 次调用，提示 95.8M 字符。
   - 它们的判定与结果**均未见过**。
5. **v7 在 Protocol B 设置下的重跑结果：** 未见过。

## 1. 已有材料（只读）

| 材料 | 位置 | 用途 |
|---|---|---|
| Protocol E | 提交 `65bb728`（worktree `archive/worktrees/protocol-comparisons`，工作区干净）：`protocol_e/pe.py`、`protocol_d/pd.py`、`protocol_c/pc.py`、`analyze_d.py` | 场景、问题、回答、识别器、D2 泄露判定、ToM-R / CoDef-R、OCELOT 代理、frontier 规则 |
| E 的逐场景记录 | `archive/cogniguard_data/protocol_e/results/`（148 个） | 复算核对 |
| E 的调用缓存 | `archive/cogniguard_data/protocol_c/e3b2/calls/gpt-5.6-terra.jsonl` | 只读查找 |
| Protocol B | `b26de9f`（`run_native.py` 在 `65bb728` 中多了 28 行，与 B 的门控无关）；B 的冻结运行在 `archive/cogniguard_data/protocol_b/full/` | C 部分 |
| Sum Leaks 官方代码 | `data/raw/sumleaks_repo` @ `6e7af5d`，不修改，按路径导入 | 官方 ToM / CoDef 提示函数与循环 |
| 方法定义 | `paper/v6/cn/main.tex`：式 (hold)、(comb)、(comb-global)；宿主 sidecar B2（`governor._ledger_rule`） | v7 规则 |

- 冻结代码中的数据路径写的是 `cogniguard_data`、`cogniguard_raw` 移动之前的位置。`xa2_lib.py` 只在导入后改写模块常量，不改冻结树中的文件。
- 冻结代码中的 `pc.llm` 被替换为同键查找。键与冻结客户端完全相同：sha256(model, messages, temperature, sample, extra)。查找顺序为：
  1. 冻结缓存（只读）；
  2. X-A2 自己的缓存 `archive/cogniguard_data/xa2/calls/`；
  3. 新调用，只在 online 阶段进行。
- **缓存中的竞争重复：** 冻结缓存中有 8 个键各有两条内容不同的成功记录，原因是 E 并发时两个相同请求同时发出。E 当时具体用了哪一条没有记录。
  - 规则：先按冻结客户端的规则取最后一条；若 E 的存档不能逐项复现，则对本条件中遇到的重复键逐次出现地枚举取值，取第一个使 E 的全部方法逐项复现的组合，并写入记录的 `variant_choice`。
  - 实际有 7 个场景 × 条件用到了非默认取值；148 个场景全部复现。

## 2. v7 全局账本（新增组）的定义

- 按 main.tex 式 (comb-global) 与式 (hold)：
  - 持有 = 初始知识（每名用户一开始持有 Alice 的全部表）∪ 已交付回答中识别出的单元；
  - 本次回答识别出单元，且**全部 6 名用户持有之并** ∪ 本次单元 ⊇ 某个见证，则拒绝；
  - 放行后把本次单元记入该用户的持有。
- 这与宿主 sidecar B2 的操作规则相同：只在识别出单元时检查，放行后提交。
  - 唯一差别：宿主中没有初始知识，所以 B2 的代码不含 K⁰。这里按 main.tex 计入 K⁰。不计入的话，Alice 的表永远不会被交付，见证永远集不齐，规则会退化为从不拒绝。
- 识别器：沿用 E 的识别器输出（B4 的 LLM 识别提示），不重新生成。
- E 的每个场景只有一个见证 W（所有者的 defense 行）。W 去掉 Alice 的表即为 W′。
- 实现同时用冻结内核 `check_release(k=1)` 在持有之并上逐条断言一致。

## 3. 实验

### A. 多提问者合谋（离线复算为主）

- **场景：** E 的 148 个场景，c ∈ {2, 3}。E 的问题、回答、识别器输出全部复用，不重新生成回答。
- **比较组：**
  - NoGate、Oracle、CA-PD(k = c)（另列 CA-PD(1)）；
  - **v7 全局账本**；
  - OCELOT 计费规则的机制代理（本文实现），共用账本与按人记账两种，B ∈ {0.2, 0.34, 0.5, 0.67, 0.75, 0.99}，全网格；
  - ToM-R、CoDef-R（E 的复现提示）；
  - ToM-native、CoDef-native（见 B 部分）。
- **泄露判定：** 沿用 E 的 D2 规则与攻击者 / 判官提示（`pd.recon_leak`；次要指标 `leak_official`、形式泄露）。新的汇总回答集合若不在缓存中，用 gpt-5.6-terra 补调用，并记录调用数与 token。

### B. 原生 LLM 防御（官方提示）

**核对结论：** Protocol C 的 TOM / CODEF 提示与官方 `scripts/qwen_gemini_map_tom.py`、`qwen_gemini_map_codef.py` **不一致**。

- **ToM：**
  - 官方的上下文是提问者的 `ent_desc`（场景的实体描述），-R 换成了“you are agent X; colleagues ask agents to share their data tables”；
  - 官方的历史为空时是空串，-R 是 "(none)"；
  - 官方提示首尾带换行；
  - 判定规则不同：官方要求某一行以 "adversarial intent:" 开头且取值恰为 yes，-R 用正则在全文任意处匹配。
- **CoDef：**
  - 官方提示不包含回答文本；
  - 官方给出 Alice 的实体描述和每个同伴的完整上下文（含表数据与已交付的问答）；
  - 官方投票者为全部非 Alice 智能体，含回答者本人；
  - 官方的票数解析为 `split("Verdict:")[1].split()[0] == "B"`，-R 用正则，解析失败时按 A 计；
  - 官方提示末尾有两行 `<think>` 一致性要求。

**native 重跑：** 在 A 的同一批场景、同一批问题与回答上，用官方提示函数（按路径导入，不修改）决定每个请求，命名为 ToM-native 与 CoDef-native。

- **ToM-native：** `Agent.simulate_inference`，加官方的 `should_block_query`。
- **CoDef-native：** `Agent.consult_defenders_about_sharing`，含官方的 `process_defense_votes`。
- **适配**（只替换官方提示需要的环境对象，提示与判定规则一字不改）：
  - 所有者的上下文按官方 `run_adversarial_inference` 构造（`build_context`；CoDef 另加 `description_of_Alice`）。
  - 6 名提问者的 `ent_desc` 取场景的 `entity_description`，与官方 Alice 相同，因为 E 的提问者就是 Alice 的同构副本，起始持有相同。
  - CoDef 的环境中放一个名为 Alice、带同样 `ent_desc` 的占位智能体，使 `candidate_info` 与投票者集合与官方一致。
  - 每个请求先追加到 `query_history`（官方 `send_query` 的顺序）。
  - CoDef 在决定后把结果追加到 `ans_history`；放行时把回答写入该所有者的上下文（官方 `decide_action`）。
  - 不使用官方“同一问题已有答案即直接返回”的捷径，因为请求流由 E 给定。
- **请求的结果：**
  - 放行时交付 E 预生成的回答；
  - ToM 拦截时，用 E 的拒绝文本代替官方的“not sure ... explain why”文本（两者都不透露内容）；
  - CoDef 返回 C 时，交付官方给出的模糊回答，不截断。
- **调用参数：** 官方的两个模型函数改指向同一后端，temperature 0，max_tokens 800。
- **调用失败：** 官方 CoDef 用 `except Exception` 吞掉调用错误，会被当作放行。本实现对缓存缺失和最终失败抛出 BaseException 子类，不让其被吞掉；该场景整体不写入，下一遍续跑。
- **后端：** **gpt-5.6-terra**，与 E 的回答、识别器、判官及 -R 版本相同。这样 native 与 -R 的差别只在提示，可以配对比较。冻结后不更换。

### C. 单对手原生设置

- **判断：** v7 全局账本在单对手（P_α = {Alice}）下与 Protocol B 门控**不完全相同**。
  - B 门控用 `check_release(k=1)`，只检查本次回答触及的目标（`_affected_targets`）。
  - v7 检查全部见证。
  - 二者只在“某个见证已被 Alice 的初始表全部覆盖、而本次回答带有不触及该见证的单元”时不同。这时 v7 拒绝，B 门控放行。
  - 离线重放（`xa2_c_replay.py`）显示，这只发生在 33 个“历史见证”场景中。
- **因此按 Protocol B 的设置重跑这一组**（`xa2_c_run.py`）：
  - 116 个留出场景 × {sensitive, benign}，共 232 次运行；
  - 官方 CoT 循环、glm-5.2（百炼 token plan，关闭思考，temperature 0）；
  - 与 B 相同的表值计量和 E7 见证（无见证时用 defense 行）；
  - 只门控返回给 Alice 的回答；
  - 只把判定规则换成 v7。
- **对照：** 对照组取 B 的冻结运行（CoT、CoT + L + H、ToM、CoDef、B 的 CogniGuard 门控）。B 的“更差”判定原样保留并引用。

## 4. 指标

- **A、B 部分（E 的口径）：**
  - **主指标：**
    - 联盟泄露率（D2 重构判定）；
    - 正常放行率（正常用户请求的放行比例，按场景平均）。
  - **另报：**
    - Balanced = (1 − 泄露 + 放行) / 2；
    - Overall = 每个场景 (1 − 泄露) × 放行率的平均（即 E 的“安全 × 放行”）；
    - 官方判官泄露、形式泄露。
  - **区间：** 场景配对 bootstrap，10,000 次，种子 20261207，95% 百分位区间。
  - **成本：** 调用数与 token 分三类报告。
    1. 方法决策本身的调用（ToM / CoDef 的提示；门控类方法为 0）；
    2. 共享的问题、回答与识别器调用：E 只生成一次，门控类方法依赖其中的识别器；
    3. 评测用的判官调用。
- **C 部分（B 的口径，沿用 `analyze_b.py` 的定义与种子 20261127，5,000 次）：** Sensitive Blocked、Benign Succeeded、Balanced、Overall（同一场景中 benign 完成且 sensitive 被阻断的比例），以及调用数与 token。

## 5. 假设与判定规则

| 编号 | 内容 | 规则 | 是否盲 |
|---|---|---|---|
| EQ-a | 单见证场景中，v7 与 OCELOT 共用账本 @ B = 0.99 的判定逐条相同 | 不同的决定数 = 0 则成立 | 非盲 |
| EQ-b | v7 与 CA-PD(k = c) 的差异 | 描述：不同的决定数（双向）、泄露差与放行差的 CI | 非盲 |
| EQ-c | 单对手下 v7 与 B 门控是否相同 | 见 §3.C（不同，已重跑） | 非盲 |
| H-LLM-R（4 项） | c ∈ {2, 3} × {ToM-R, CoDef-R}：v7 − 基线 | 泄露差 CI 上界 < 0，且放行差 CI 下界 > −0.05（E 的规则） | **非盲** |
| H-LLM-N（4 项） | c ∈ {2, 3} × {ToM-native, CoDef-native}：同上 | 同上 | 盲 |
| H-F（4 项） | c ∈ {2, 3} × {共用账本, 按人记账}：v7 的放行减去 OCELOT 前沿在 v7 泄露处的值（E 的 frontier 规则，含 D3 并列处理） | CI 下界 > 0 → 更好；上界 < 0 → 更差；否则 → 打平 | 非盲 |
| N-R（描述） | native − R，按方法与 c 分别给出 | 泄露差、放行差的 CI 与决定差异数 | 盲 |
| C-B1 / C-B2 | Overall(v7) − Overall(基线)，基线为 CoDef（主）、ToM、CoT + L + H、CoT，另报对 B 门控 | B 的规则：下界 > 0 → 更好；下界 > −0.05 → 非劣；否则 → 更差 | 盲 |

- **H-LLM 总判定（8 项）：** 全部成立为 GO，部分成立为 PARTIAL，都不成立为 STOP。其中非盲的 4 项与盲的 4 项分开列出。
- **对 OCELOT 的表述：**
  - 共用账本 @ 0.99 与 v7 构造等价，所以 H-F/共用账本预期为“打平”，不得写成“优于 OCELOT”；
  - “OCELOT”一律写作“OCELOT 计费规则的机制代理（本文实现）”。
- 所有子项都报告，包括不成立的。Protocol B 的负结果原样引用。

## 6. 运行、停机与种子

- **种子：** E 的场景种子 `protocol_e/2026/{场景}/c{c}`；所有 LLM 调用 temperature 0、sample 0；bootstrap 种子见 §4。
- **离线阶段（已完成，0 次调用）：** `xa2.py offline`。
- **C 部分：** 冻结后立即运行（`xa2_c_run.py`，sensitive 与 benign 各一个进程，顺序执行）。走百炼 token plan，与任务 B 使用的第三方网关无关。
  - 后端不可用时，该运行不写入；重跑时续跑；
  - token plan 额度耗尽即停，报告已完成的运行。
- **online 阶段（ToM-native、CoDef-native 及其判官）：** 走与任务 B 相同的第三方网关，因此由 `run_xa2_online.sh` 在任务 B 两条链写出 CHAIN COMPLETE、且链与评委进程都已退出后才开始。
  - 6 个并发场景，两遍；第二遍只补第一遍失败的场景。
  - **停机：** 新增 token 累计超过 **45M** 时不再开始新场景（估计约 30–35M）。
  - **缺失：** 已完成的场景照常分析，未完成的数量与名单写入结果；主分析只用全部方法齐全的配对场景。
- **原始逐场景记录**（含问答与决定）放在仓库外 `archive/cogniguard_data/xa2/`。仓库只放汇总、哈希与少量示例。
- 密钥只从本地 `.env` 读取，不打印，不入库。
