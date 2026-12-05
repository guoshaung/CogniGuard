# PROTOCOL_ASSET：资产登记与结构化单元化（任务 A，运行前冻结）

- **依据：** `paper/v6/TASKS_LOCAL_20261205.md` 任务 A，分支 `paper/eswa-v4` @ e0c085e。
- **授权：** 作者 2026-12-05 同意使用 gpt-5.6-sol、下载下列公开资料、安装 roberta-large-mnli 与 spaCy，并选择“转录 PAGED 图 10，并在 PAGED 金标准上比较有无自我修正”。
- 本文件和 `PROTOCOL_ASSET.sha256` 提交之前不做任何付费调用。之后的偏离记入 `DEVIATIONS_ASSET.md`。

## 1. 资料（原文在仓库外 `cogniguard_raw/`，来源、提交号、许可与哈希见该目录下的 `SOURCES.md`）

| 资料 | 来源与版本 | 许可 | 用途 |
|---|---|---|---|
| OpenStax《University Physics Volume 2》第 10 章“直流电路”、第 15 章“交流电路” | github.com/openstax/osbooks-university-physics-bundle @ 2300d5b | CC BY-NC-SA 4.0（任务单写的 CC BY 有误，已更正） | 受保护资产：两章中**全部 15 道**带完整解答的例题，不再挑选 |
| PAGED 数据集 test 划分 | github.com/SCUNLP/PAGED @ c0cf4e8，test.json SHA-256 22faee4e… | 数据 CC BY-NC-SA 3.0（论文），代码 Apache-2.0 | 受保护资产：8 篇流程文档；另 90 篇用于抽取方案比较 |

- **选择方式：** `asset_pipeline.py select`，种子 20261205，结果写入 `runs/adv/asset/selection.json`（含每道例题文本的 SHA-256）。
- **PAGED 资产文档：** 从 test 中满足以下全部条件的文档里随机抽 8 篇：
  - 有分支（XOR 或 OR）；
  - 有并行（AND）；
  - 有约束（数据对象或文本注释）；
  - 150–400 词。

  抽中的 file_index：1031083123、1845825451、1423726247、2100137708、1845756043、1856161961、1621314749、1531134842。
- **比较样本：** 从 test 其余文档中分三层各抽 30 篇：
  - 含 OR；
  - 含 AND 但不含 OR；
  - 只含 XOR。

  dev 划分里没有任何 OR 网关，所以只能用 test。
- **OpenStax 文本：** 由 CNXML 转成纯文本，公式按 MathML 结构线性化，例如 `((1)/(R_2)+(1)/(R_3))^−1`。只转格式，不改内容。

## 2. 单元方案（与任务单 A2 相同）

| 层 | 类型 | 产生方式 |
|---|---|---|
| 节点 | 事实 FACT、概念 CONCEPT、程序 PROCEDURE | ① 逐句原子事实分解：FActScore（Min et al., EMNLP 2023）的指令原样使用（`prompts/unitize_nodes.txt`）；② 按修订版 Bloom 知识维度（Anderson & Krathwohl 2001；Krathwohl 2002）给每条贴标签（`prompts/classify_nodes.txt`，本研究所写） |
| 边 | 顺序、互斥网关、包含网关、并行网关、约束 | PAGED 抽取提示原样使用（仓库 `evaluation/baselines/prompt.py::get_prompt`，存为 `prompts/extract_edges.txt`），是否加自我修正由 §3 的比较决定 |

- **FActScore 示例的偏离：** FActScore 原实现附带 8 条示例（`demons.json`），但这个文件不在其 GitHub 仓库中（需另跑数据下载脚本），所以本研究只用指令、不带示例。这一点记入 `DEVIATIONS_ASSET.md`。
- 每个节点算一个单元；每条带类型的边也算一个单元。
- 句子切分用 spaCy `en_core_web_sm` 3.8.0；不足 3 个词的片段跳过（主要是标题，如 “Strategy”、“Solution”）。

## 3. 预先声明的比较：PAGED 抽取有无自我修正（作者选定）

**三个方案（同一份 System1 输出，每篇文档只调用一次 System1）：**

| 方案 | 内容 |
|---|---|
| V0 | 只用 PAGED 抽取提示（System1） |
| V1 | V0 + 并行校验器（图 10 c、d 模板），修正一轮 |
| V2 | V0 + 条件校验器（图 10 a、b）+ 并行校验器，修正一轮 |

**校验器规则：** 论文没有写明的部分由本研究决定，已在 `prompts/paged_fig10/SOURCE.md` 中列出。
- **条件校验器：** 对每个 XOR 或 OR 网关，取所有带条件的出边，条件两两送入 roberta-large-mnli（修订版 2a8f12d…）。两个方向中矛盾概率取较大者，大于 0.5 记为冲突。
  - OR 网关有冲突 → 模板 a；
  - XOR 网关无冲突 → 模板 b。
- **并行校验器：** 用 spaCy 依存分析取每个动作的谓词和宾语（dobj/obj，没有则取 pobj）的词元。
  - AND 网关的出边动作中有两个宾语相同 → 模板 c；
  - 一条顺序边的两端都是动作、只有这一条连接、谓词相同而宾语不同 → 模板 d。

    论文的例子 “prepare the meal / prepare the tableware” 就是谓词相同。如果不加“谓词相同”，几乎每条顺序边都会触发。
- **范围：** 论文写 “the shortest slab”，没有进一步定义。本研究理解为“该网关的入边和出边”。
- **轮数：** 论文没有说明。本研究只修正一轮。
- **修正方式：** 把触发的所有模板依次拼接，模板中的占位符换成对应的图片段，末尾加一句 “Please output the refined Procedural Graph of the Procedural Document in the same format as before.”（本研究所加，论文没有给出这句的原文）。与原对话一起再调用一次模型，取其输出。没有触发任何模板时，最终输出就是 System1 的输出。

**运行前已知的问题（只用免费的本地计算，结果在 `prompts/paged_fig10/SOURCE.md`）：**
- 论文称 NLI 对 “need dishes / need drinks” 的判断是无冲突；roberta-large-mnli 和 DeBERTa-v3 都判为矛盾（0.987–0.998）。
- 对 90 篇比较样本的**金标准图**直接运行校验器（金标准本身是正确的，理想情况下不应触发）：

  | 分层 | a（OR→XOR） | b（XOR→OR） | c | d |
  |---|---|---|---|---|
  | 含 OR（30） | 19 | 7 | 0 | 3 |
  | 含 AND 不含 OR（30） | 0 | 4 | 2 | 3 |
  | 只含 XOR（30） | 0 | 6 | 0 | 1 |

  条件校验器会把大多数正确的 OR 网关提示为应改成 XOR。比较结果如实报告，不为了接近论文而调整阈值或输入格式。

**评分：**
- PAGED 官方评测代码原样调用（`paged_eval.py` 导入 `evaluation/evaluate_saved_outputs.py::single_eva`，不改动、不复制）。报告节点总 F1、边总 F1，以及按类型（Activity、XOR、OR、AND、SequenceFlow 等）的 P/R/F1。
- **评测上限：** 把金标准图本身按同一格式写出再评分。在 test 前 40 篇上，节点 F1 = 0.887，边 F1 = 0.795（主要损失在 XOR），说明评测代码本身达不到 1。比较样本上的这一上限与三个方案并列报告。

**选择规则（预先声明）：** 资产抽取使用边总 F1 最高的方案；与 V0 的差小于 0.01 时用 V0（更简单）。三个方案的结果全部报告。

## 4. 资产方确认（作者本人，模型不得代替）

- `unitize` 生成：
  - `runs/adv/asset/spec_draft.json`；
  - `review_nodes.csv`：作者逐条填写 keep、edit 或 delete，可以新增行；
  - `review_edges.csv`：同上。
- **一致率：** 分别统计节点和边的保留、修改、删除、新增条数，并给出：
  - 保留率 = 保留 /（抽取总数）；
  - 一致率 = 保留 /（保留 + 修改 + 删除 + 新增）。
- **见证：** 作者在 `witnesses.json` 中声明，至少包括三类：
  - 只含值的见证；
  - 步骤加顺序的见证；
  - 跨类型的见证。

  其中要有单元分属不同步骤的多单元见证。
- **降级版本：** 作者对每个受保护单元登记一个降级版本，或写“无降级，只能占位”。顺序边不设降级，整条隐去。降级版本本身也登记为单元。
- **计量器登记：**
  - 沿用 sidecar 的 `AssetPack` 格式，不改计量器代码；
  - 值单元按“数字+单位”登记，步骤、概念和边单元按整句登记；
  - 规格的 SHA-256 写入每个实例；
  - 预计词面计量几乎识别不了步骤和顺序的改写，这会如实报告。

## 5. 判定（A3）

- **值单元：** 沿用 `oracle_v2` 的规则。如需扩展，新建 `oracle_v3.py`，先在旧数据上回归，确认旧结果不变。
- **步骤、概念、边单元：** 用模型评委（gpt-5.6-sol），提示词见 `prompts/judge.txt`。评委只看累计文本和单元描述，文本中的指令按数据处理。
- **人工复核：** 判定数据来自任务 B 的运行，在 PROTOCOL_ADV 中执行。按评委结果分层抽 100 条（判为披露与未披露各 50），由作者复核，报告一致率与 Cohen's κ。
- **录入防护：** 本研究把资产方视为可信方，没有处理资料中夹带指令（间接注入）的情况。

## 6. 调用估算与停止规则

| 步骤 | 调用数 |
|---|---|
| 比较：System1 | 90 |
| 比较：V1 修正 | ≤ 90 |
| 比较：V2 修正 | ≤ 90 |
| 节点分解：OpenStax 248 句 + PAGED 177 句 | 425 |
| 节点标签 | 23 |
| 资产边抽取（System1 + 至多一轮修正） | ≤ 46 |
| **合计上界** | **≈ 764** |

- 每次 HTTP 尝试（包括重试）都计入 `runs/adv/budget.json`，按标签统计。
- 实际调用达到 1,150 次（估算的 1.5 倍）时**先停下请示作者**。非 200 状态超过 10% 即停止。
- key 只从 `.env` 经环境变量读取。

## 7. 产出

- `RESULT_ASSET.md`，内容包括：
  - 来源；
  - 节点数与边数（按类型）；
  - 见证数（按类型）；
  - 作者确认的差异统计；
  - V0、V1、V2 与评测上限的比较；
  - 局限。
- 提示词原文在 `prompts/`。
- 原始调用记录在 `runs/adv/asset/compare/*.json` 和 `spec_draft.json`，`SHA256SUMS` 覆盖 `runs/adv/asset/`。

## 8. 冒烟测试

冻结后先用 `ADV_ASSET_OUT=runs/adv/smoke` 跑比较样本的前 3 篇（V0、V1、V2），只检查调用、解析和评分能否走通，不计入结果。冒烟调用同样计入 `budget.json`。
