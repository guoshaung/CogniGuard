# CogniGuard — ESWA manuscript package (second version, 2026-11-30)

## Build

```
python3 paper/scripts/make_figures_v2.py     # from the repository root; redraws Figs. 3-10 (needs matplotlib)
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Requires TeX Live with `elsarticle`, `algorithmicx`, `booktabs`, `float`, `natbib`. Output: `main.pdf`, 30 pages.

## Layout

| Path | Content |
|---|---|
| `main.tex` | Manuscript: Sections 1–11, Appendix A (proofs), B (configuration), C (abandoned mechanisms) |
| `refs.bib` | Bibliography (40 entries) |
| `figures/` | Figs. 1–2 supplied artwork (PNG); Figs. 3–10 as vector PDF and editable SVG |
| `scripts/make_figures_v2.py` | Draws Figs. 3–10; worked examples are computed exactly inside the script |
| `data/` | Numbers behind the figures and tables (`data/README_DATA.md`) |
| `REVISION_REPORT.md` | What changed from the first version and why |
| `TODO.md` | Missing experiments and open issues |
| `archive/v1_20261130/` | First version (tex, pdf, bib, figures, script); also tag `paper-v1-20261130` |

## Figures

| No. | File | Content |
|---|---|---|
| 1 | `fig1_classroom.png` | motivation (supplied) |
| 2 | `fig2_overview.png` | framework overview (supplied; one caption line patched, original kept as `fig2_overview_as_supplied.png`) |
| 3 | `fig3_caic_dp` | CAIC: incidence matrix, subset-lattice DP, step counts |
| 4 | `fig4_opd_objective` | OPD: successor-by-option serviceability matrix and objective |
| 5 | `fig5_joint_channel` | stitched-channel counterexample, exact margins, certification pipeline |
| 6 | `fig6_rq1_caic` | E10 and E11 |
| 7 | `fig7_rq2_opd` | dual-semantics forest plot; L5 |
| 8 | `fig8_rq3_ablation` | opportunity-value and safety-constraint ablations |
| 9 | `fig9_rq4_cost` | latency, solver calls, E9 scaling |
| 10 | `fig10_rq5_text` | Protocol E, Protocol B4, E3b-v2 |

## Names: paper vs repository

| Paper | Repository |
|---|---|
| CAIC | CA-PD (`cogniguard/governance/reconstruction.py`) |
| OPD / unified OPD | A1 / `OPD_UNI` |
| DS | `experiments/cogniguard_dual_20261129` |
| MP (first run, rerun D1) | `experiments/cogniguard_ma_dual_20261130` |
| L5, JC | CGC5, CGC4 candidate B |
| PE, PC, PB4 | Protocol E, C, B4 |
| T2 | E3b-v2 |
