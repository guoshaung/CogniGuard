# PREREG_XAU：审计侧外部基线

**日期：** 2026-12-06。
**来源：** `paper/v6/EXPERIMENT_GAPS_v7.md` §4。

## X-AU1：只核验日志完整性的审计（OFFLINE，冻结证据，不重跑）

- **代码：** `xau1.py`，哈希见 `PREREG_XAU.sha256`。
- **输入：** E-V1 的正式输出 `base/results/ev1_main.json.gz`，取自提交 c060ae5。运行时用 `EV1_MAIN_OUTPUTS.sha256` 中的哈希核对。审计单位与真值都沿用 E-V1：Oracle 判定，有理数精确运算，零容差。
- **HC 规则：** 参照 Snodgrass 等（2004）、Crosby & Wallach（2009）一类审计，只核验决策日志的哈希链与回执是否完整。链完整，则全部单位判 PASS；链断裂，则断点及之后的单位判 EVIDENCE_INVALID。HC 不评估披露内容。
- **各条件下链的状态：** E-V1 中没有篡改，所以 C-full、C-ver、C-nov 下链都完整。C-rec 下 R 型回执缺失，有两种理解，都报告：
  - HC-omit：回执从未写入，链完整，判 PASS；
  - HC-delete：回执写入后被删，链断裂。E-V1 没有记录具体哪些单位缺了回执，所以只报告上界（全部单位判 EVIDENCE_INVALID）。
- **指标：** 与 `tab:ev1` / `summ_ev1.py` 相同，全分母：VDR、FAR、FPR、Insufficient、Coverage、EvidenceInvalid。表中同时列出 A1、A1R、A4，数据取自同一文件。
- **预注册判定：**
  - **XAU1-0（复现）：** A1、A1R、A4 各行与 `ev1_main_summary.txt` 一致，否则 FAIL。
  - **XAU1-1：** 对每个有真实违规的组与条件，HC 的 FAR = 1。
- **说明：** HC 的结果由其定义直接决定。本项的作用是把“链完整 ≠ 合规”量化到与 `tab:ev1` 同口径的表中，不是对 HC 方法的实证检验。

## X-AU2：语言模型评审式审计（冻结宿主记录 + 本地开源模型）

**状态：尚未冻结，也未运行。** 以下几点需要作者先决定：

1. **模型与时间。** 本机为 32 GB 内存，已装 qwen2.5:7b 与 llama3.1:8b。任务 B 的 qwen 链正在用同一个 ollama，预计 2026-12-07 傍晚结束。若现在并行跑 8B 评审，会拖慢任务 B；32B 级模型约需 20 GB 内存，要等任务 B 结束后再下载（下载须经作者同意）。
2. **真值口径。** 480 个实例（`runs/supp_rep0/main`，gpt-5.6-sol 十次重复）的真值来自文本 Oracle（合成资产，程序判定），不是人工双标注金标准。按作者此前的规则（`external-comparison-constraints`：真实记录上的 VDR/FPR 需人工金标准），X-AU2 只能报告“与文本 Oracle 的一致率”，并标明为合成资产上的程序真值。若要报告 VDR/FAR，须先补人工标注。
3. **设计草案（待冻结）：**
   - 两种提示：给出见证规格；只给资产描述；
   - 对每个实例，把全部学生收到的文本交给评审模型，判断是否有学生或学生组合拿全了受保护答案；
   - 每个实例判 1 次，温度 0；
   - 指标：按实例与按决策行，与文本 Oracle、v7 宿主组合审计器的一致率，以及四类输出的比例。
