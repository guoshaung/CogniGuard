# CogniGuard V14.2 审阅包

| 文件 | 内容 | 页数 |
|---|---|---|
| [CogniGuard_v14.2_cn.pdf](CogniGuard_v14.2_cn.pdf) | 中文全文 | 22 |
| [CogniGuard_v14.2_en.pdf](CogniGuard_v14.2_en.pdf) | 英文全文 | 26 |
| [CogniGuard_v14.2_supplement.pdf](CogniGuard_v14.2_supplement.pdf) | 补充材料（英文） | 46 |
| [notes/00_changes.md](notes/00_changes.md) | 修改说明与检查结果 | |
| [notes/01_diff_v14.1_to_v14.2.html](notes/01_diff_v14.1_to_v14.2.html) | V14.1 至 V14.2 逐段差异，下载后用浏览器打开 | |
| [notes/02_to_confirm.md](notes/02_to_confirm.md) | 作者待确认清单 | |
| [notes/03_math_audit_check.md](notes/03_math_audit_check.md) | 数学与审计核查说明 | |
| [notes/04_supplement_structure.md](notes/04_supplement_structure.md) | 补充材料目录、篇幅与精简建议 | |
| [source/](source/) | 可独立编译的源码与全部图件 | |

## 编译

```bash
cd paper/review_v14.2/source && ./build.sh
```

依次编译中文稿（XeLaTeX）、英文稿与补充材料（pdfLaTeX）。补充材料的交叉引用读取 `cn/main.aux`，因此须先编译中文稿。需要 TeX Live 及 `elsarticle`、`ctex`、`fandol`、`algorithmicx`、`cleveref` 等宏包；不需要本目录以外的任何文件。

本目录是 `paper/v14.2/` 的审阅快照，正文修改仍在 `paper/v14.2/` 中进行。通讯作者邮箱与投稿声明尚未确认，PDF 与源码中均未填写，状态见 `notes/02_to_confirm.md`。
