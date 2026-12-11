"""Build a stand-alone PDF of the experiments chapter (section 5 of cn/main.tex) with the 12-11 drafts merged in.

    python3 paper/v6/scripts/figs_v10/build_exp_preview.py OUT_DIR

Nothing in the repository is modified; everything is written under OUT_DIR.
  * preamble of cn/main.tex, section 5 verbatim;
  * block L of cn/v9_additions.tex (between %% L-BEGIN and %% L-END) inserted after the opening paragraph of 5.2;
  * the forest plot v8_opd_ci is replaced by tab:opd (intervals are given in tables, not in point-and-whisker plots).
Run scripts/figs_v10/ci_tables.py first.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]


def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.returncode


def main(out):
    out = Path(out).resolve()
    for d in ("cn", "work"):
        (out / d).mkdir(parents=True, exist_ok=True)
    for name in ("figures", "results", "refs.bib"):
        link = out / name
        if not link.exists():
            link.symlink_to(V6 / name)
    main_tex = (V6 / "cn/main.tex").read_text()
    shutil.copy(V6 / "cn/supp.tex", out / "cn/supp.tex")
    shutil.copy(V6 / "cn/main.tex", out / "cn/main.tex")
    for _ in range(2):  # labels of the supplement (S- references) and of the other main sections
        run(["xelatex", "-interaction=nonstopmode", "supp.tex"], out / "cn")
        run(["xelatex", "-interaction=nonstopmode", "main.tex"], out / "cn")

    pre = main_tex[: main_tex.index(r"\begin{document}")]
    s = main_tex.index(r"\section{实验评估}")
    e = main_tex.index(r"\section{系统实现与运行展示}")
    sec = main_tex[s:e]
    add = (V6 / "cn/v9_additions.tex").read_text()
    block = add[add.index("%% L-BEGIN"): add.index("%% L-END")]
    block = block.replace(r"\input{../results/opd_table}", "")
    anchor = r"\subsubsection{推断泄露侧}"
    sec = sec.replace(anchor, block + "\n" + anchor, 1)
    fig = re.search(r"\\begin\{figure\}\[[^\]]*\]\s*\\centering\s*\\includegraphics\[[^\]]*\]\{v8_opd_ci\.pdf\}.*?\\end\{figure\}", sec, re.S)
    sec = sec[: fig.start()] + r"\input{../results/opd_table}" + sec[fig.end():]
    sec = sec.replace("fig:opd", "tab:opd")
    # author 12-11: figures whose content is a handful of numbers become tables
    for figname, tab in (("v8_joint", "joint_table"), ("v8_levels", "levels_table"), ("v8_structured", "structured_table")):
        f = re.search(r"\\begin\{figure\}\[[^\]]*\]\s*\\centering\s*\\includegraphics\[[^\]]*\]\{" + figname + r"\.pdf\}.*?\\end\{figure\}", sec, re.S)
        sec = sec[: f.start()] + r"\input{../results/" + tab + "}" + sec[f.end():]
    for lab in ("joint", "levels", "structured"):
        sec = re.sub(r"\\cref\{fig:" + lab + r"\}[ab]?", lambda m: r"\cref{tab:" + lab + "}", sec)
    # author 12-11: the per-turn accumulation plot (v8_host_turns) is removed; it is not referenced in the text
    t = re.search(r"\\begin\{figure\}\[[^\]]*\]\s*\\centering\s*\\includegraphics\[[^\]]*\]\{v8_host_turns\.pdf\}.*?\\end\{figure\}\s*", sec, re.S)
    sec = sec[: t.start()] + sec[t.end():]
    pre = pre.replace(r"\externaldocument[S-]{../cn/supp}", r"\externaldocument[S-]{../cn/supp}" + "\n" + r"\externaldocument{../cn/main}")
    doc = (pre + r"\begin{document}" + "\n"
           + r"{\centering\Large 第 5 节 实验评估（预览，工作稿）\par\vspace{2pt}{\small 表中“待测”为正在运行的实验；置信区间一律在表内给出。}\par\vspace{6pt}}" + "\n"
           + r"\setcounter{section}{4}" + "\n" + sec
           + "\n\\bibliographystyle{elsarticle-harv}\n\\bibliography{../refs}\n\\end{document}\n")
    (out / "work/exp_preview.tex").write_text(doc)
    w = out / "work"
    run(["xelatex", "-interaction=nonstopmode", "exp_preview.tex"], w)
    run(["bibtex", "exp_preview"], w)
    for _ in range(2):
        rc = run(["xelatex", "-interaction=nonstopmode", "exp_preview.tex"], w)
    print("pdf:", w / "exp_preview.pdf", "exit", rc)


if __name__ == "__main__":
    main(sys.argv[1])
