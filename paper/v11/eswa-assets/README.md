# CogniGuard · ESWA tables 1–2 and figures 3–7

This is a self-contained typesetting kit, not a replacement manuscript. It preserves the approved seven floats. Import only this directory into your working copy; do not merge the parent paper branch. Figures 1 and 2 stay in the manuscript.

## Use in the paper

The floats in `export/` use `booktabs` and `graphicx`. When copying this folder next to the main TeX file, use e.g. `\usepackage{import}` and `\import{export/}{fig_joint.tex}` so the nested inputs resolve. Alternatively keep these files in the TeX working directory. Only the standalone preview sets a figure counter. In the manuscript use the automatic counter, `\label` and `\ref`; put captions in TeX rather than baking them into the artwork.

| Location | Float | Source | Evidence |
|---|---|---|---|
| §5.2 Table 1 | table1.tex | tab_reconstruction.tex, src/tables.py | inputs/text_benchmarks.txt; inputs/sum.csv |
| §5.3 Table 2 | table2.tex | tab_privacy.tex, src/tables.py | inputs/privacy_selection.csv |
| §5.4 Fig. 3 | fig_joint.tex | CogniGuard_joint_clean.pdf, src/figures.py | inputs/panel_values.csv; inputs/paired_contrasts.csv |
| §5.5 Fig. 4 | fig4.tex | CogniGuard_Fig4.pdf, src/plots.py | data/risk_pairs.csv, exceedance.csv, pooled_intervals.csv, tolerance_check.csv |
| §5.6 Fig. 5 | fig5.tex | CogniGuard_Fig5.pdf, src/plots.py | data/cost.csv |
| §6.1, §6.3 Fig. 6 | fig_replay.tex | CogniGuard_replay.png, replay/compose_fig_tight.py | replay/raw/; original screenshots and composite from v9 |
| §6.2 Fig. 7 | fig_hosts.tex | CogniGuard_hosts.pdf, src/figures.py | inputs/host_aggregates.csv |

Use both tables as editable LaTeX, not images. The four quantitative figures have PDF and editable SVG exports. Figure 6 is a raster composite of recorded application screens, not vector artwork or a live deployment claim. The replay script and original screenshots are included for provenance. Do not replace the charts with the older alternative renderings of Tables 1 and 2.

## Build

1. With a TeX installation, run `make preview` here (or run pdfLaTeX twice on preview.tex from export/). This needs neither the experiment repository nor Python. The 180 mm preview places the floats on separate pages for inspection; the manuscript controls their final positions.
2. `make check` verifies source identifiers and internal counts using Python 3.10+. `make rebuild` regenerates the two tabular bodies, chart aggregates for Fig. 3, and the four charts, then compiles the preview. Requires Matplotlib 3.7+ and the Inter font to match the approved typesetting. The saved Python plot inputs are aggregate records.
3. Optional: `make cn` for Chinese chart proofs (Noto Sans CJK SC); `make replay` reassembles only the saved screenshots using Pillow and Liberation Sans at the original script's font path. The supplied composite can be used unchanged.
4. To recompute Figs. 4–5 aggregates rather than just replot them, use `python3 src/compute.py /path/to/CogniGuard` with NumPy 1.22+ and a clone containing commits 93bde1a and 7c95f1ac. This reads Git objects and verifies blob IDs without checking out other branches or running experiments. It is not required to typeset the paper.

## Evidence and scope

- Table 1: comparisons of ledger scopes on Sum Leaks use the same 148 scenarios per coalition size. The per-recipient row is k=1, not the coalition-aware k=c row. Agent Mosaic reports accuracy, not retention. The other methods were transcribed from the v9 benchmark table, not rerun. The dashes indicate untested configurations.
- Table 2: body rows only from the corrected MAIN_TABLE_FULL_v2.csv at 7c95f1ac. U ≥ 0.75 is a development target, not guaranteed on test data. The dagger marks the three misses. P2 denotes the privacy component. These are independent attacker results, not the model reference.
- Fig. 3: v29 simulated world model, separate A and A-NF cohorts, and a distinct simulated program repair task. The two thresholds per seed do not double the independent sample size. For group contrasts use the unrounded estimates; the plot shows rounded levels. The intervals for attribute success and gain over prior come from distinct exports; use the matching metric.
- Fig. 4: exploratory pairing by seed and threshold, not by realised output. In panel (b) the denominator is the number of pairs in which asset guessing decreased (933 and 928), with an absolute tolerance of 1e-10. Of the 928 pairs, 154 have an increased attribute guessing gain. This is neither a violation rate nor evidence of leakage created only by the combination. Panel (c) removes return values from the observation of the same tree; the two views do not form an additive decomposition. Panel (d) changes comparators to K2 vs no protection and uses nested thresholds.
- Fig. 5: CPU seconds per method, seed and threshold measured around run_arm, not request latency. Main and repair tasks are separate. Only eight repair seeds have 96 worlds. Percentiles are descriptive, not confidence intervals. Do not fit a common scaling law across tasks.
- Figs. 6–7: recorded replay and deployment-component evidence from v9. Check against any newer locally held draft. Do not pool across applications or report the host figures as full CG-C guarantees. The masked MedAgentSim review is a model review, not a clinical judgement.
- Source maps: inputs/sources.json, inputs/sources_joint.json, data/sources.json, replay/sources.json. No raw student records, model credentials, or per-seed execution trees are bundled.
