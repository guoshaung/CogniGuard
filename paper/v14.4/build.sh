#!/bin/bash
# 并行编译中文稿与英文稿，再编译补充材料。补充材料通过 xr 读取 en/main.aux，必须最后编译。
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
build cn xelatex main & c=$!
build en pdflatex main & e=$!
wait $c && wait $e && build supp pdflatex supp_en || exit 1
# 正文写死的两处补充材料编号须与编译结果一致
num() { sed -n "s/^.newlabel{$1}{{\([^}]*\)}.*/\1/p" supp/supp_en.aux; }
syn=$(sed -n 's/.*newcommand{\\Ssynth}{\([^}]*\)}.*/\1/p' en/preamble.tex)
[ "$(num sec:S4-synth)" = "$syn" ] || { echo "联合合成小节编号不一致：正文 $syn，补充材料 $(num sec:S4-synth)"; exit 1; }
[ "$(num prop:S-keep)" = "S1.11" ] || { echo "命题编号不一致：正文 S1.11，补充材料 $(num prop:S-keep)"; exit 1; }
for x in Tfull:tab:slfull Tmosaic:tab:amstress; do
  m=${x%%:*}; l=${x#*:}
  for d in en cn; do
    v=$(sed -n "s/^.newcommand{.$m}{\([^}]*\)}.*/\1/p" $d/preamble.tex)
    [ "$(num $l)" = "$v" ] || { echo "补充材料表号不一致：$d 正文 $m=$v，补充材料 $(num $l)"; exit 1; }
  done
done
echo "补充材料编号与正文一致"
