# Fig. 8 capture

Read-only replay of one recorded OpenMAIC session through the CogniGuard console and its Inspector.
No model or paid API is called; no experiment code, record, number or verdict is changed.

1. `WORK=<scratch dir> sh prepare_record.sh` (inside a clone of this repository) extracts the frozen code and the
   recorded session of commit `6df96b0` into `$WORK/e2e`; the ledger is only ever opened from this copy.
2. Copy the console source (`.project/visualization`, as captured in commit `40409a1c`) to a scratch directory,
   apply `console_fig8.patch` there (adds `src/pages/Fig8.jsx` and the `#fig8/a|b|c` route in `src/main.jsx`).
3. Start `inspector_fig8.py` (env `WORK`, `CONSOLE_DIR`, `PORT=8768`) and `vite_fig8.mjs` (same env).
   The Inspector imports the console's own `inspector/host_state.py` unchanged and runs its frozen audit
   (`analyze_openmaic.py` + `e2e_sidecar/audit.py`) on the copied ledger.
4. `CHROME=<Chrome executable> OUT=<dir> PROFILE=<scratch dir> sh shoot.sh` writes the three PNGs
   (headless Chrome, device pixel ratio 4, window equal to the panel size, no post-processing).
