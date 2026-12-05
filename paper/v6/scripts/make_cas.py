"""Generate the Elsevier CAS (cas-dc) version of the Chinese draft.

Run from paper/v6:  python scripts/make_cas.py
Reads cn/main.tex (the source of truth) and writes cn_cas/main.tex, so the body text is never
edited twice. Only the preamble and front matter are replaced; the body is copied verbatim.

The CAS class and style files in cn_cas/ come from Elsevier's els-cas-templates v2.4. Two
hard-coded English strings in cn_cas/cas-common.sty were replaced by macros
(\\articleinfoname, \\preprintnote) so they can be set in Chinese below.
"""
import re
from pathlib import Path

V6 = Path(__file__).resolve().parents[1]
src = (V6 / "cn" / "main.tex").read_text(encoding="utf-8")

pre = src[: src.index(r"\begin{document}")]
front = src[src.index(r"\begin{frontmatter}") : src.index(r"\end{frontmatter}")]
body = src[src.index(r"\end{frontmatter}") + len(r"\end{frontmatter}") : src.index(r"\bibliographystyle")]

title = re.search(r"\\title\{(.+?)\}\n", front).group(1)
abstract = re.search(r"\\begin\{abstract\}\n(.+?)\n\\end\{abstract\}", front, re.S).group(1)
keywords = re.search(r"\\begin\{keyword\}\n(.+?)\n\\end\{keyword\}", front, re.S).group(1)

# keep the draft's own macro and cleveref setup, drop the elsarticle-specific lines
keep = pre[pre.index(r"\graphicspath") :]
keep = re.sub(r"\\(abstracttitle|keywordtitle|keywordtitlesep|journal)\{.*?\}\n", "", keep)
keep = keep.replace(r"\renewcommand{\proofname}{证明}", "")
keep = keep.replace(r"\graphicspath{{../figures/zh/}}", r"\graphicspath{{../figures/zh/}}")

out = rf"""%% 由 scripts/make_cas.py 自动生成，请勿直接编辑；正文来源为 ../cn/main.tex。
%% 编译：cd paper/v6/cn_cas && xelatex main && bibtex main && xelatex main && xelatex main
\documentclass[a4paper,fleqn]{{cas-dc}}

\usepackage[fontset=fandol,scheme=plain,linespread=1.08]{{ctex}}
\usepackage[authoryear]{{natbib}}
\usepackage{{amsthm}}
\usepackage{{tabularx}}
\usepackage{{algorithm}}
\usepackage[noend]{{algpseudocode}}
\usepackage{{cleveref}}
\hypersetup{{colorlinks=true,linkcolor=blue!60!black,citecolor=blue!60!black,urlcolor=blue!60!black}}
\renewcommand{{\proofname}}{{证明}}
% cas-common.sty (v2.4) 使用的 \vbox_unpack_clear:N 在新版 expl3 中已更名
\ExplSyntaxOn
\cs_if_exist:NF \vbox_unpack_clear:N {{ \cs_new_eq:NN \vbox_unpack_clear:N \vbox_unpack_drop:N }}
\ExplSyntaxOff
\setlength{{\mathindent}}{{0.5em}}  % fleqn 默认缩进会使双栏中的长公式溢出
\renewcommand{{\printorcid}}{{}}  % 未提供 ORCID 时不输出空行

\newcommand{{\articleinfoname}}{{\textbf{{文章信息}}}}
\newcommand{{\preprintnote}}{{投稿至 Expert Systems with Applications（中文工作稿）}}
\renewcommand{{\abstractname}}{{\textbf{{摘要}}}}

{keep}
\begin{{document}}
\let\WriteBookmarks\relax
\def\floatpagepagefraction{{1}}
\def\textpagefraction{{.001}}

\shorttitle{{CogniGuard：双语义披露治理与可审计交付}}
\shortauthors{{郭爽，牛磊}}

\title[mode=title]{{\sffamily {title}}}

\author[1]{{郭爽}}
\author[1]{{牛磊}}
\cormark[1]

\affiliation[1]{{organization={{华中师范大学}},
    city={{武汉}},
    country={{中国}}}}

\cortext[1]{{通讯作者。}}

\begin{{abstract}}
{abstract}
\end{{abstract}}

\begin{{keywords}}[关键词]
{keywords}
\end{{keywords}}

\maketitle
{body}
\bibliographystyle{{cas-model2-names}}
\bibliography{{../refs}}

\end{{document}}
"""
(V6 / "cn_cas" / "main.tex").write_text(out, encoding="utf-8")
print("wrote", V6 / "cn_cas" / "main.tex")
