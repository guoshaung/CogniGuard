# CogniGuard — ESWA manuscript package (first complete draft)

## Build

```
cd paper
python3 scripts/make_figures.py      # optional: regenerates figures/*.pdf and *.svg (needs matplotlib)
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Requires TeX Live with `elsarticle`, `algorithm`/`algpseudocode` (algorithmicx), `booktabs`, `float`, `natbib`.
The compiled draft is `main.pdf` (24 pages, single column, `elsarticle` preprint layout).

## Layout

| Path | Content |
|---|---|
| `main.tex` | Whole manuscript: front matter, Sections 1–11, Appendix A (proofs), Appendix B (configuration) |
| `refs.bib` | BibTeX database (40 entries; three have unverified details, see `TODO.md`) |
| `figures/` | Seven figures, each as vector `.pdf` (used by LaTeX) and editable `.svg` |
| `scripts/make_figures.py` | Single Matplotlib script that draws every figure |
| `data/` | Numbers behind the result figures, with provenance (`data/README_DATA.md`) |
| `TODO.md` | Evidence gaps, unverified items and conservative choices made while drafting |

## Figure numbering

File names follow the drafting order; numbers in the PDF follow first citation.

| File | Number in PDF | Content |
|---|---|---|
| `fig1_motivation` | Fig. 1 | compositional leakage; myopic disclosure |
| `fig2_architecture` | Fig. 2 | three-layer architecture with implementation status |
| `fig3_caic` | Fig. 3 | CAIC worked example (minimum-helper table) |
| `fig4_opd` | Fig. 4 | OPD worked example |
| `fig7_joint_channel` | Fig. 5 | value-dependent vs simulatable vs joint-channel mechanism |
| `fig5_main_results` | Fig. 6 | Protocol E, E10, CGC5, dual experiment |
| `fig6_boundary` | Fig. 7 | E11 gain and cost, E9 latency, E3b-v2 extractor misses |

## Names: paper vs repository

| Paper | Code / experiment directories |
|---|---|
| CAIC | CA-PD (`cogniguard/governance/reconstruction.py`) |
| OPD | A1 (`experiments/cogniguard_cgc4/a_engine.py`) |
| PE | Protocol E |
| L5 | CGC5 |
| JC | CGC4 candidate B |
| DS | `experiments/cogniguard_dual_20261129` |
| T2 | E3b-v2 |

No experiment was run and no frozen file was changed to produce this package.
