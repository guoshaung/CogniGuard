#!/bin/bash
# 单独编译若干章节文件做语法检查： ./check.sh sec3 [sec4 ...]   输出目录：$CHK（默认 /tmp/cgchk_en_<第一个参数>）
set -u
here="$(cd "$(dirname "$0")" && pwd)"; d="${CHK:-/tmp/cgchk_en_$1}"; mkdir -p "$d"
{ printf '\\input{preamble}\n\\begin{document}\n'; for s in "$@"; do printf '\\input{%s}\n' "$s"; done; printf '\\end{document}\n'; } > "$d/w.tex"
cd "$here" && pdflatex -interaction=nonstopmode -halt-on-error -output-directory="$d" "$d/w.tex" > "$d/out.txt" 2>&1
grep -nE "^!|LaTeX Error|Undefined control|Overfull \\\\hbox|Missing|Runaway" "$d/out.txt" | head -40
echo "pages: $(pdfinfo "$d/w.pdf" 2>/dev/null | grep Pages)  pdf: $d/w.pdf"
