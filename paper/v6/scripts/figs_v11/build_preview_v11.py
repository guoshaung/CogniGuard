"""Stand-alone preview PDF: the method flow figure, then section 5 of cn/main.tex as it stands.

    python3 paper/v6/scripts/figs_v11/build_preview_v11.py OUT_DIR

Section 5 is taken verbatim from cn/main.tex (the tables, figures and texts are in the manuscript itself since 12-12);
the flow figure (v11_flow, intended for section 4) is placed first. Labels of the other sections and of the
supplement resolve through compiled copies of cn/main.tex and cn/supp.tex. Nothing in the repository is modified.
Run scripts/figs_v10/ci_tables.py and scripts/figs_v11/main_figs.py first.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]

FLOW = r"""
\begin{figure*}[!t]
\centering
\includegraphics[width=\textwidth]{v11_flow.pdf}
\caption{CogniGuard 对一条回答的处理流程（方法节主图）。例子为甲已持有线索 $q_1$、乙请求第二条线索 $q_2$。步骤 2 在全体接收者的持有之并上检查见证，对请求者无法区分的同伴状态取交集；步骤 3 对每个相关联盟，分别计算它看到原文、提示或拒绝后对秘密的最大后验，计算时计入策略产生该输出的概率；步骤 4 在通过两项检查的回答策略中按效用选取并执行；步骤 5 以交付事务发出选中的文本并记账。本例的提示不含第二条线索，因此不新增该资产单元，但乙看到提示这件事仍计入观察历史。反向端点（用户侧中介发出请求，观察者为下游服务方）使用同一流程，目前只有形式化与封闭世界演示。}
\label{fig:flow}
\end{figure*}
"""


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True).returncode


def main(out):
    out = Path(out).resolve()
    for d in ("cn", "work"):
        (out / d).mkdir(parents=True, exist_ok=True)
    for name in ("figures", "results", "refs.bib"):
        link = out / name
        if not link.exists():
            link.symlink_to(V6 / name)
    shutil.copy(V6 / "cn/supp.tex", out / "cn/supp.tex")
    shutil.copy(V6 / "cn/main.tex", out / "cn/main.tex")
    for _ in range(2):
        run(["xelatex", "-interaction=nonstopmode", "supp.tex"], out / "cn")
        run(["xelatex", "-interaction=nonstopmode", "main.tex"], out / "cn")
    main_tex = (V6 / "cn/main.tex").read_text()
    pre = main_tex[: main_tex.index(r"\begin{document}")]
    sec = main_tex[main_tex.index(r"\section{实验评估}"): main_tex.index(r"\section{系统实现与运行展示}")]
    # labels of the other sections come from the compiled manuscript; those defined in the preview itself are dropped
    # from that copy so that nothing is defined twice
    own = set(re.findall(r"\\label\{([^}]+)\}", sec + FLOW))
    for inc in re.findall(r"\\input\{\.\./results/([^}]+)\}", sec):
        own |= set(re.findall(r"\\label\{([^}]+)\}", (V6 / "results" / f"{inc}.tex").read_text()))
    aux = (out / "cn/main.aux").read_text().splitlines()
    keep = [l for l in aux if not (l.startswith("\\newlabel{") and l[len("\\newlabel{"):].split("}")[0].split("@cref")[0] in own)]
    (out / "cn/main_ext.aux").write_text("\n".join(keep) + "\n")
    pre = pre.replace(r"\externaldocument[S-]{../cn/supp}", r"\externaldocument[S-]{../cn/supp}" + "\n" + r"\externaldocument{../cn/main_ext}")
    doc = (pre + r"\begin{document}" + "\n"
           + r"{\centering\Large CogniGuard 方法主图与第 5 节实验评估（预览）\par\vspace{6pt}}" + "\n"
           + FLOW + "\n" + r"\setcounter{section}{4}" + "\n" + sec
           + "\n\\bibliographystyle{elsarticle-harv}\n\\bibliography{../refs}\n\\end{document}\n")
    w = out / "work"
    (w / "exp_preview.tex").write_text(doc)
    run(["xelatex", "-interaction=nonstopmode", "exp_preview.tex"], w)
    run(["bibtex", "exp_preview"], w)
    rc = 0
    for _ in range(2):
        rc = run(["xelatex", "-interaction=nonstopmode", "exp_preview.tex"], w)
    print("pdf:", w / "exp_preview.pdf", "exit", rc)


if __name__ == "__main__":
    main(sys.argv[1])
