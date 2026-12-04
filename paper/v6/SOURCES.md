# V6 稿件的证据来源

## 唯一事实来源

- **位置：** `exp/cogniguard-v6` @ `3e7d334`，`experiments/v6/`。
- **完整性：** 在仓库根目录执行 `sha256sum -c experiments/v6/SHA256SUMS`，结果 55/55 OK。

## 已读文件

**V6 分支：**
- `experiments/v6/paper_package/`：README_FOR_FABLE、CLAIM_LEDGER、RESULTS_TABLES、RELATED_WORK、LIMITATIONS、PAPER_OUTLINE
- `experiments/v6/`：V6_METHOD_FREEZE、V6_THREAT_MODEL、V6_K_POLICY、V6_CHANNEL_SPEC、V6_METHOD_CODE_EXPERIMENT_MAP
- `experiments/v6/`：ek1/EK1_RESULT、ec2/EC2_RESULT、ec3a/EC3A_RESULT、ec4a/EC4A_RESULT、eb4a/EB4A_STATUS
- `experiments/cgc_e2e_hosts_v1/`：NATURAL_RESULT、ACCUM_WB_RESULT

**`origin/exp/cogniguard-opd-theory`：**
- `experiments/external_compare_20261203/`：METHOD_IDENTITY、METHOD_ROLES（部分）、POLICY_AWARE_VALUE（§1–2）、EV1_RESULT
- `experiments/opd_vfa_20261203/`：THEORY、V15_RESULT、KOPD_RESULT、A3_PROOF

**`origin/exp/cogniguard-system-integration`：**
- `results/system_validation/mlas/`：MATRIX_V3_POST_INTEGRATION、MLAS_EXTRACT（§1）

## 未逐字重读的文件

以下文件中的数字取自 CLAIM_LEDGER / RESULTS_TABLES：
- G5 与结构化端到端：`V4_PAPER_HANDOFF.md`
- D1：`REPORT_D1`
- DS：RESULT

## 修订 2 中回到原始记录核对的文件

- `experiments/cgc_e2e_hosts_v1/`：PROTOCOL_OPENMAIC、DEVIATIONS_OPENMAIC、ERRATA_ORACLE、`analyze_openmaic.py`、`runs/main/main/`（在副本上重算分母）、`runs/accum_analysis.json`、PROTOCOL_ACCUM_WB、ACCUM_WB_RESULT、NATURAL_RESULT
- `experiments/v6/`：ec2/PROTOCOL_EC2 与 EC2_RESULT、ek1/PREREG_EK1 与 EK1_RESULT、ec3a/EC3A_RESULT、ec4a/EC4A_RESULT、V6_METHOD_FREEZE、V6_CHANNEL_SPEC
- `origin/exp/cogniguard-opd-theory`：METHOD_IDENTITY §2、THEORY、POLICY_AWARE_VALUE（全文）、A3_PROOF、KOPD_RESULT
- 逐项结果见 `VERIFICATION_REPORT.md`。

## 图使用的数据

| 文件 | 来源 | SHA-256 |
|---|---|---|
| `data/ek1_main_N3_summary.json` | `experiments/v6/ek1/results/` 的逐字节拷贝 | `d7312ba5…4234eda`，与 SHA256SUMS 一致 |
| `data/ek1_main_N4_summary.json` | 同上 | `a3defc96…dccbec4`，与 SHA256SUMS 一致 |

- 图 4 的数字是从 EC2_RESULT 与 EC3A_RESULT **手工录入**的，没有重新计算。
- 重新生成全部图：`python paper/v6/scripts/make_figures.py`。

## 编译

```
cd paper/v6
pdflatex main
bibtex main
pdflatex main
pdflatex main
```

- 文档类：`elsarticle`，选项 `final,5p,twocolumn,authoryear`（ESWA 双栏）；
- 引用格式：作者—年份，文献样式 `elsarticle-harv`；
- 交叉引用：使用 `cleveref`，标签前缀为 fig: / tab: / eq: / sec:。

## 中文版

- 中文稿 `cn/main.tex` 与英文稿 `main.tex` 逐节对应，数字、证据标签和引用完全相同。
- 中文图在 `figures/zh/`，由 `python paper/v6/scripts/make_figures.py --zh` 生成，数据来源与英文图相同。
- 编译：`cd paper/v6/cn && xelatex main && bibtex main && xelatex main && xelatex main`（ctex + Fandol 字体，参考文献共用 `../refs.bib`）。
- 成品：`CogniGuard_V6_CN.pdf`（英文版为 `CogniGuard_V6_EN.pdf`）。
