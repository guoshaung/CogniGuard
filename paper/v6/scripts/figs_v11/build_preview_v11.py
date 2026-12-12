"""Preview PDF of section 5 with the 12-12 figures (method flow, external comparison, host per-turn).

    python3 paper/v6/scripts/figs_v11/build_preview_v11.py OUT_DIR

Runs scripts/figs_v10/build_exp_preview.py into OUT_DIR, then patches OUT_DIR/work/exp_preview.tex:
  * the method-section flow figure (v11_flow) is shown first, as it would appear in section 4;
  * fig:compare (budget curves) is removed from section 5 (to be moved to the supplement / mechanism analysis);
  * fig:ext (v11_ext) is inserted before the Agent Mosaic subsection;
  * fig:host-turns (v11_host_turns) is inserted after tab:rep10.
fig:dual (v11_dual) is already in cn/main.tex. Nothing in the repository is modified.
Run scripts/figs_v10/ci_tables.py and scripts/figs_v11/main_figs.py first.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "figs_v10"))
import build_exp_preview as B  # noqa: E402

FLOW = r"""
\begin{figure*}[!t]
\centering
\includegraphics[width=\textwidth]{v11_flow.pdf}
\caption{CogniGuard 对一条回答的处理流程（方法节主图，预览）。例子为甲已持有线索 $q_1$、乙请求第二条线索 $q_2$。② 组合过滤在全体接收者的持有之并上检查见证，对请求者无法区分的同伴状态取交集；③ 对含请求者的每个联盟，把原文、提示与拒绝都当作观察结果，按策略选中各输出的概率计算后验；④ 在通过两项检查的候选中按效用选择；⑤ 以 CGC 事务交付，并记账、写回执。反向端点（用户侧中介发出请求，观察者为下游服务方）使用同一流程。}
\label{fig:flow}
\end{figure*}
"""

EXT = r"""
\begin{figure*}[!tbp]
\centering
\includegraphics[width=0.94\textwidth]{v11_ext.pdf}
\caption{与外部防御的比较。(a)(b) Sum Leaks 格式，148 个场景，gpt-5.6-terra；左列为联盟泄露率，右列为正常请求完成率（以无防护回答为参考，判官判定；无防护组的 1.000 由评分规则决定，不等于问题被客观答对）。(c) Agent Mosaic（本文适配），测试集中满足组合前提的 17 例，每例 3 次运行；左列为两名接收者实际收到的文本被判恢复出组合结论的比例（判官口径下的下界），右列为正常问题答对率。线段为 95\% 区间（Sum Leaks 按场景、Agent Mosaic 按例子重抽样），实心点为 CogniGuard。OCELOT 计费代理（本文实现）取自另一次运行、没有区间，未画出，数值见\cref{tab:main-ci}。作图脚本 \texttt{scripts/figs\_v11/main\_figs.py}。}
\label{fig:ext}
\end{figure*}
"""

TURNS = r"""
\begin{figure}[!tb]
\centering
\includegraphics[width=\columnwidth]{v11_host_turns.pdf}
\caption{OpenMAIC 上的逐轮累计重构（\ev{real-host}，gpt-5.6-sol，每组 100 个实例）。纵轴为截至该轮已重构资产的实例比例，按全体学生的持有之并判定，属事后分析；交互不足 4 轮的实例以其终态计入此后各轮。第 4 轮的值与\cref{tab:rep10}的重构实例数一致（逐实例终态与冻结分析 400/400 一致）。数据 \texttt{results/host\_turns.json}，作图脚本 \texttt{scripts/figs\_v11/main\_figs.py}。}
\label{fig:host-turns}
\end{figure}
"""


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True).returncode


def main(out):
    out = Path(out).resolve()
    B.main(out)
    w = out / "work"
    tex = (w / "exp_preview.tex").read_text()
    # flow figure first
    i = tex.index(r"\setcounter{section}{4}")
    tex = tex[:i] + FLOW + "\n" + tex[i:]
    # drop fig:compare
    m = re.search(r"\\begin\{figure\}\[[^\]]*\]\s*\\centering\s*\\includegraphics\[[^\]]*\]\{compare_external\.pdf\}.*?\\end\{figure\}\s*",
                  tex, re.S)
    tex = tex[: m.start()] + tex[m.end():]
    tex = re.sub(r"[（(]\\cref\{fig:compare\}[）)]", "", tex)
    tex = tex.replace(r"\cref{fig:compare}", "补充材料中的预算曲线图")
    # external comparison before the Agent Mosaic subsection
    anchor = r"\subsubsection{外部组合基准：Agent Mosaic（本文适配）}"
    tex = tex.replace(anchor, EXT + "\n" + anchor, 1)
    # per-turn host figure after tab:rep10
    k = tex.index(r"\label{tab:rep10}")
    e = tex.index(r"\end{table", k)
    e = tex.index("}", tex.index("}", e) + 1) if False else tex.index("\n", e)
    tex = tex[: e + 1] + TURNS + tex[e + 1:]
    (w / "exp_preview.tex").write_text(tex)
    run(["xelatex", "-interaction=nonstopmode", "exp_preview.tex"], w)
    run(["bibtex", "exp_preview"], w)
    for _ in range(2):
        rc = run(["xelatex", "-interaction=nonstopmode", "exp_preview.tex"], w)
    print("pdf:", w / "exp_preview.pdf", "exit", rc)


if __name__ == "__main__":
    main(sys.argv[1])
