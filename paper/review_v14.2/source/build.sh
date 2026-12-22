#!/bin/bash
# 依次编译中文稿、英文稿与补充材料。补充材料通过 xr 读取 cn/main.aux，必须最后编译。
set -u
cd "$(dirname "$0")"
build() { # 目录 引擎 文件名
  ( cd "$1" || exit 1
    "$2" -interaction=nonstopmode "$3" >/dev/null
    bibtex "$3" >/dev/null
    for _ in 1 2 3; do "$2" -interaction=nonstopmode "$3" >/dev/null; done
    grep -q "^!" "$3.log" && { echo "$1/$3: 编译出错，见 $1/$3.log"; exit 1; }
    grep -q "undefined references\|File .* not found" "$3.log" && { echo "$1/$3: 存在未定义引用或缺失文件，见 $1/$3.log"; exit 1; }
    grep "Output written" "$3.log" )
}
build cn xelatex main && build en pdflatex main && build supp pdflatex supp_en
