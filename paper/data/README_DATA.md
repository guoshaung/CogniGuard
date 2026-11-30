# Data provenance for the figures and tables

Every number in the manuscript is transcribed from a frozen report or recomputed from frozen raw results.
Nothing here is a new experiment.

| File | Used in | Source |
|---|---|---|
| `sources.json` | Fig. 6(a–c) in PDF, Tables 3 and text | Protocol E: `experiments/cogniguard_comparison_phase2/protocol_e/REPORT_E.md` at commit 65bb728. E10: `experiments/capd_e10_20261124/` on `main`. CGC5: `REPORT_CGC5.md` on `exp/cogniguard-cgc-v5`. E3b-v2: `experiments/capd_e3b2_20261124/RESULT.md` on `main`. |
| `dual_cluster_bootstrap.json` | Table 4, Fig. 6(d) | Recomputed from `experiments/cogniguard_dual_20261129/results/dual_raw.json.gz` at 673482f (`exp/cogniguard-dual-semantics`). Paired bootstrap, 5000 draws, seed 20261129, resampling the 370 instances as clusters. The frozen report resampled the 690 instance–threshold units; verdicts are identical. |
| `dual_recluster_followup.json` | Table 4 (cited intervals), abstract | Copy of `experiments/cogniguard_dual_followup_20261130/results/recluster.json` at e3e46ec (`exp/cogniguard-dual-followup`); agrees with `dual_cluster_bootstrap.json` to the third decimal. Table 5 (cost) and the multi-recipient diagnostic are transcribed from `REPORT_FOLLOWUP.md` and `DIAG_P1.md` at the same commit. |
| `e11_judgments.json` | Fig. 7(a,b) | `experiments/capd_e11_20261129/` at 52b5a81 (`exp/cogniguard-e11-dual`). |
| `e9_summary.csv` | Fig. 7(c) | Copy of `experiments/capd_e9_20261124/results/summary.csv` on `main`. |

Worked examples (Figs. 1, 3, 4, 5 in the PDF) are computed inside `scripts/make_figures.py`; they are illustrations, not results.

## Added for the second version

| File | Used in | Source |
|---|---|---|
| `heldout.json` | Table 4, Figs. 7(a), 8(a), held-out paragraph | `exp/cogniguard-ma-dual` @ 6a84b91, `experiments/cogniguard_closeout_20261130/results/heldout.json` (all and held-out, both settings; cluster bootstrap) |
| `analysis_d1_main.json`, `analysis_d1_main_extra.json` | Tables 4–6, Figs. 8(b), 9(a,b) | same branch, `experiments/cogniguard_ma_dual_20261130/results/` (rerun D1) |
| `audit_single.json` | Table 5 | same branch, `experiments/cogniguard_closeout_20261130/results/audit_single.json` |

Numbers transcribed from reports on that branch (not from JSON): safety-constraint ablation counts and certification counts (`REPORT_D1.md` §3), first-run failure (`REPORT_MA.md` via `PAPER_TABLES.md`), single-adversary cost (`REPORT_FOLLOWUP.md`), Protocol C and B4 (`PAPER_TABLES.md` table 5), counterexample (`THEORY_FIX.md` §1, re-derived exactly in the figure script). The figure and table numbers quoted in the first part of this file refer to the first version in `archive/`.

Third-party data (Eedi, Sum Leaks) are not included: Sum Leaks carries no licence and Eedi's terms are unverified.
