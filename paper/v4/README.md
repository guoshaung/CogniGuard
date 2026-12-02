# CogniGuard V4 论文 Demo（中英文）

| 文件 | 内容 |
|---|---|
| `CogniGuard_V4_EN.pdf` / `CogniGuard_V4_CN.pdf` | 编译好的英文版与中文版（各 37 页） |
| `en/main.tex` | 英文工程（elsarticle，pdfLaTeX） |
| `cn/main.tex` | 中文工程（ctexart，XeLaTeX，Fandol 字体） |
| `shared/common.tex` | 两个工程共用：宏、6 个算法伪代码（`\bi{English}{中文}` 按语言取文字） |
| `shared/tables.tex` | 两个工程共用的 13 张表；数字只写一遍 |
| `shared/refs.bib` | 参考文献（53 条） |
| `figures/` | 16 张图，每张有矢量 PDF 与可编辑 SVG |
| `scripts/make_figures_v4.py` | 生成全部图；示例数值在脚本内精确计算 |
| `data/` | 图表所用的原始结果副本，见 `data/README_DATA.md` |
| `CLAIMS_EVIDENCE.md` | 论文主张—实验结果—原始证据对应表 |
| `CHANGES_V3_TO_V4.md` | V3 到 V4 的主要修改 |
| `TODO_EXPERIMENTS.md` | 待补实验清单，按必要程度排序 |

## 编译

```
python3 paper/v4/scripts/make_figures_v4.py                 # 仓库根目录下执行；需要 matplotlib
cd paper/v4/en && pdflatex main && bibtex main && pdflatex main && pdflatex main
cd paper/v4/cn && xelatex  main && bibtex main && xelatex  main && xelatex  main
```

中文版需要 TeX Live 的 `ctex`（含 Fandol 字体）。两个版本的图、表、算法、公式编号一致。

## 旧版本

`paper/main.tex` 是 V3（标签 `paper-v3-20261130`），`paper/archive/v1_20261130/` 是第一版，均未改动。
