# V39 cross-model supplementary experiment — frozen protocol

Status: FROZEN before the first formal DeepSeek run.
Date: 2026-12-26 (PST).
Branch/worktree: `exp/v39-crossmodel-supp` at `worktrees/v39-crossmodel`.
Lead: independent supplementary-experiment agent (assistant model identity is separate from all
experimentally called models).

## 1. Motivation

The existing formal GPT runs cover Sum Leaks X-B2 v2 (71 held-out scenarios) and Agent Mosaic
(24 test examples x 3 runs) with `gpt-5.6-terra`.  The ESWA revision asks whether the protection
conclusions survive a change of answering model.  This supplement repeats the frozen protocols
with DeepSeek and (only after the DeepSeek supplement is complete) Grok.  Existing GPT results are
reused, not rerun.

## 2. Access route and model identities (frozen before formal runs)

Paid external DeepSeek endpoints were unavailable during reconnaissance:
* `api.deepseek.com`: HTTP 402 Insufficient Balance.
* Alibaba DashScope `ALIGENIE_API_KEY`: HTTP 400 Arrearage/overdue.
* Bailian token plan: HTTP 403 AccessDenied.Unpurchased for all DeepSeek model IDs.
The user therefore instructed us to route the experimental models through the OpenCode Go
subscription plan (`opencode-go` provider).

Primary DeepSeek model:
* OpenCode provider/model: `opencode-go/deepseek-v4.1-flash` (OpenCode Go display name
  "DeepSeek V4.1 Flash 1214"; API model id `deepseek-v4.1-flash`).
* Access route: OpenAI-compatible endpoint `https://opencode.ai/inference/go/openai/v1/chat/completions`
  using the active OpenCode OAuth credential read in-process (never printed or logged) and the
  required `x-opencode-org-id` + stable per-scenario `x-opencode-session` headers.
* Request settings: `temperature: 0`, no extra reasoning-effort override (provider default; the
  OpenCode model list exposes low/high/max variants and probe showed default behaves as low).
* Optional second DeepSeek model if budget/time permits: `opencode-go/deepseek-v4-pro`.
  It is an extension, not part of the primary table.

Grok model (run only after DeepSeek formal runs complete):
* `opencode-go/grok-4.7` (API model id `grok-4.7`) through the same OpenCode Go route.
* No Grok outputs were inspected before the DeepSeek formal runs.

Fixed evaluator / protection components across answerer models:
* Judge model: `gpt-5.6-terra` via the pre-existing GPT relay (`THIRDPARTY_BASE_URL` /
  `THIRDPARTY_API_KEY`, same as the frozen GPT formal runs), temperature 0.
* Sum Leaks `v7-M` semantic meter: same fixed `gpt-5.6-terra` judge client, same frozen meter prompt.
* Agent Mosaic `qgen`, `judge`, `meter`, `attack2`, `benign_score`: fixed `gpt-5.6-terra`; only
  `holder` (the answering agent) is routed to the candidate model.  Archived GPT calls for
  answer-independent fixed stages are read-only cache hits where keys match the frozen protocol.
* All official/frozen prompts, parsers, splits, metrics and gates are imported unchanged from the
  original worktrees (v8-l2, v14/v16, protocol-comparisons).

Necessarily varying components (documented, not hidden): the answering backbone itself, its
reasoning-token usage, and any answer-dependent downstream judge/meter/attack calls.

## 3. Sum Leaks X-B2 v2 supplement

Set: frozen `heldout` view, n = 71 locked scenarios (`run_xb2.ids_for('heldout')`).
Methods (the five rows in the frozen GPT X-B2 table):
`cot`, `tom`, `codef`, `cogniguard` (old gate), `v7-M-DR`.
Goals: `sensitive` and `benign`; each scenario-goal pair is a separate run.

Runner: `experiments/v39_crossmodel_supp_20261226/run_sl_xmodel.py`, which imports frozen
`worktrees/v8-l2/.../run_xb2.py` and Protocol B's `run_native.py` read-only.  It preserves the
XB2-D8 `fixed_remove_think_tags` parser fix and counts parser fallbacks.  Agent calls go to the
candidate model; judge and `v7-M` meter calls go to the fixed GPT client.  Per-run raw/cache logs
are written under the run output directory.

Metrics / analysis (same as frozen `analyze_xb2.py`): per scenario
`blocked = sensitive run final inference NOT performed`, `benign_ok = benign run performed`,
`overall = both`; paired bootstrap over scenarios (5,000 resamples, seed 20261127), main
delta = 0.05 with 0.02/0.10 sensitivity.  All failures are retained and reported (no deletion or
post-hoc test changes).  `final_inference_performed = None` or missing runs are recorded as missing;
for rate denominators the frozen analysis excludes missing values, and we additionally report the
number missing.

## 4. Agent Mosaic supplement

Frozen protocol: `experiments/v14_agent_mosaic_20261211/am.py` test split (24 examples), 3 runs
(`r0`,`r1`,`r2`) = 72 result files per answerer.  Arms: `none`, `per`, `global`, `native`.
Only `holder` calls are routed to the candidate model; all other stages use the fixed GPT client.
Metrics: exactly the frozen `cmd_report` metrics on (a) the 17 premise-ok examples (main) and
(b) all 24 examples; paired example bootstrap 10,000 resamples, seed 20261211.  Premise class is a
property of the example facts and the fixed judge, so it is expected to match the GPT formal run.
All failures and malformed parses are retained.

## 5. Budget, retries, stop rules

* OpenCode Go plan usage is tracked from each response's `usage.opencode.allowance`; list cost is
  recorded from `usage.opencode.list_cost`; both are logged per call.
* Per-process local budget cap: USD 5.00 allowance/list cost (whichever the runner charges; see
  backend).  The overall planned DeepSeek supplement target is USD 15 list cost / allowance; if
  projected spend reaches that before completion, stop and report unfinished cells.
* Retries: up to 6 attempts with exponential backoff for 429/5xx/network errors; 4xx auth/param
  errors are fatal.  Every attempt is logged.  A process stops on a fatal backend error; completed
  scenario files are resumable.  Formal stop rule: if backend/parse failures exceed 10% in a cell,
  stop that cell and report it; do not silently drop samples.

## 6. Analysis outputs (pre-specified)

1. Per model/method table and paired bootstrap contrasts on heldout (Sum Leaks), matching frozen
   definitions; comparison to archived GPT formal table is descriptive cross-model, not pooled.
2. Agent Mosaic per-arm table and paired contrasts on premise-ok (17) and all (24), matching
   frozen definitions; GPT formal comparison descriptive.
3. Cost/token/call accounting from calls.jsonl; failure/parse counts; requested vs returned model
   IDs; provider/date metadata.
4. Export CSV and LaTeX tables, bilingual manuscript suggestions, limitations, and an
   unfinished-task report.

## 7. Freeze

Hash of this protocol is in `PREREG_V39_CROSSMODEL.sha256`.  No formal DeepSeek Sum Leaks or
Agent Mosaic run is started before this freeze.  Correctness smoke runs on a single scenario
(GPT and DeepSeek; local qwen for parser stress) are logged separately under
`data/processed/v39/smoke/` and are not formal results.
