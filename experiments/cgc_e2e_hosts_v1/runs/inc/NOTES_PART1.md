# INC part 1 results notes (C3, C4; offline, 0 model calls; 2026-12-06)

Inputs: qwen2.5:7b rep0 (`runs/main/main`, 48 instances) and gpt-5.6-sol rep1–rep10
(`exp/cgc-e2e-rep0-supp` @ f3adfee, `runs/supp_rep0/main`, 480 instances, 0 excluded).

## C3 meter grid (`c3/grid_*.json`)
- Validity: at the deployed point (4, 0.5, 0.3) the replay reproduces every recorded decision
  (qwen: B0 30/30, B1 45/45, B2 44/44, B3 38/38; gpt: B0 653/653, B1 696/696, B2 796/796, B3 768/768).
- gpt data: n and cov have no effect on any number; only lcs matters.
  - lcs 0.3 (deployed): unit miss 64/1155, false-detect 41/1132; B3 VDR 155/158, FPR 0/610; B2 FPR 128/739.
  - lcs 0.4: unit false-detect 30/1121; gate numbers identical to lcs 0.3.
  - lcs 0.2: unit false-detect 3918/5073; B3 FPR 90/610, B2 FPR 231/739, B1 FPR 89/642; VDR unchanged (B1 49/54).
- qwen data: 59/60 points identical to deployed; only (3, 0.3, 0.2) differs (false-detect 112/246, FPR 2/30).
- Counterfactual caveat (PROTOCOL_INC §2) applies to every non-deployed point.

## C4 gate latency from sidecar ledgers (`c4/latency_*.json`, inside Governor.decide only)
- gpt: p50 0.25–0.41 ms, p95 0.98–1.38 ms, max 27 ms (B3).  qwen: p50 0.4–0.7 ms, p95 ≤ 1.94 ms.

## C4 scale micro-benchmark (`c4/bench.json`; Apple M1 Pro, 32 GB, Python 3.13.18, 100 reps after 3 warm-ups)
- Median ms, size 8: W=1000 → B2 6.7 (A=2) … 110.0 (A=32); B3 4.8 … 77.8.  W=10 → both ≤ 1.1 ms.
- Observed scaling: both arms roughly linear in accounts × witnesses × size.
  The task sheet expected B2 to be independent of the account count and B3 to grow quadratically; neither holds
  in this benchmark. Code facts: B2 (`governor._ledger_rule`) unions every account's delivered units on each
  decision; B3 goes through `ReleaseGate._reconstruction` -> `check_release` over the holders of the units of the
  witnesses the release touches (a minimum-helper cover, not explicit pair enumeration). The benchmark times the whole
  `Governor.decide`, so it does not isolate which part (rule, ledger reads, decision log) drives the growth in W and A;
  not decomposed further. Reported as measured.
