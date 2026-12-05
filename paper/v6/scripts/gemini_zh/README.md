# Chinese Figures 1 and 2 from the Gemini assets

Sources: branch `assets/gemini-figures-20261205`,
`artifacts/cogniguard-figure/figure1_problem/figure1_classroom_editable.svg` and
`artifacts/cogniguard-figure/figure2_redesign/figure2_print_editable.svg`.

`localize.py` translates the labels to Chinese and removes the coalition-size parameter:
- Figure 1(c): the starting notes become a1: u1, a2: ∅, a3: ∅, so that the example stays valid when the union of all recipients is checked.
- Figure 2: the combinatorial panel becomes a single global-ledger check; a2's u2 holding is cleared so the OPD example stays valid; the status notes are rewritten to match the deployment.

`render.js` renders the resulting SVGs with the preinstalled Chromium (Playwright).

```
mkdir gem && git show origin/assets/gemini-figures-20261205:artifacts/cogniguard-figure/figure1_problem/figure1_classroom_editable.svg > gem/f1e.svg
git show origin/assets/gemini-figures-20261205:artifacts/cogniguard-figure/figure2_redesign/figure2_print_editable.svg > gem/f2e.svg
python3 localize.py gem out && node render.js out fig1_zh fig2_zh
cp out/fig1_zh.pdf ../../figures/zh/problem.pdf; cp out/fig2_zh.pdf ../../figures/zh/framework.pdf
```

Open issue: the character sprites closely resemble existing anime characters. Their publication licence is unverified, so they must be replaced before submission.
