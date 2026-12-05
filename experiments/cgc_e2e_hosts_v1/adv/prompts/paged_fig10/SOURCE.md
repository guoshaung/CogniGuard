# PAGED self-refine feedback templates (transcribed)

- Source: Du, Liao, Liang, Lei. "PAGED: A Benchmark for Procedural Graphs Extraction from Documents". ACL 2024, pp. 10829–10846. arXiv:2408.03630v2, Appendix C.4, Figure 10 (a)–(d).
- Images: https://arxiv.org/html/2408.03630v2/figures/appendix/{OR_verifier,XOR_verifier,Parallel_verifier,Sequential_verifier}.png
- The templates are printed only as images, not as text in the paper or in github.com/SCUNLP/PAGED (commit c0cf4e8). Transcribed by hand from the images on 2026-12-05; wording, punctuation and line breaks as shown, including the original grammar ("there exists obvious differences"). Braced placeholders are the paper's.
- Mapping: a = (a) inclusive gateway refinement (OR_verifier.png); b = (b) exclusive gateway (XOR_verifier.png); c = (c) parallel gateway (Parallel_verifier.png); d = (d) sequential actions (Sequential_verifier.png).

## What the paper specifies about the verifiers (§4.3, Appendix C.4) and what it leaves open

| Item | Paper | Open / our choice (to be fixed in PROTOCOL_ASSET.md) |
|---|---|---|
| Condition verifier (templates a, b) | "a pre-trained natural language inference (NLI) model Liu et al. (2019)" on the conditions after an XOR/OR gateway; conflict → XOR, no conflict → OR | Liu et al. 2019 is RoBERTa; checkpoint not named. Candidate: `roberta-large-mnli`; "conflict" = contradiction label (threshold not stated) |
| Parallel verifier (templates c, d) | "the off-the-shelf parsing tool" gives predicate and object of each action; same object under AND → feedback c; different objects in a sequence → feedback d | Parser not named. Candidate: spaCy dependency parse (dobj/pobj) |
| Scope | "we center on the shortest slab" | Not defined further; read as: check each gateway with its immediate branches |
| Rounds | "iterative feedback and refinement" | Number of rounds not stated |
| Extraction prompt (System1) | Figure 11 (image); repo `evaluation/baselines/prompt.py::get_prompt` (text) | Use the repo text verbatim |

## Verifier tools installed (2026-12-05, venv `.project/.venv-adv`, Python 3.12; outside the frozen sidecar venv)

- spaCy 3.8.18 + `en_core_web_sm` 3.8.0 (MIT). Paper examples: "create/send the profile" → same object `profile`; "prepare the meal/tableware" → different objects. Matches the paper.
- `FacebookAI/roberta-large-mnli`, revision 2a8f12d27941090092df78e4ba6f0928eb5eac98, model.safetensors SHA-256 f4dbab1bceb16f9800f7b9a9c96b187d5400511b66982e4e845de920f69b89b5 (MIT). torch 2.15.0, transformers 5.26.0.

## Smoke test: the condition verifier does NOT reproduce the paper's own example

The paper says feeding "need dishes" and "need drinks" to the NLI model gives "No Conflict" (§4.3). Off-the-shelf MNLI models say the opposite:

| Premise | Hypothesis | roberta-large-mnli (C / N / E) | DeBERTa-v3-base-mnli-fever-anli (C) |
|---|---|---|---|
| need dishes | need drinks | 0.987 / 0.007 / 0.006 | 0.998 |
| The customer needs dishes. | The customer needs drinks. | 0.994 / 0.003 / 0.002 | 0.997 |
| If the customer needs dishes. | If the customer needs drinks. | 0.994 / 0.004 / 0.002 | — |
| the form is complete | the form is incomplete | 0.999 / 0.000 / 0.000 | 0.999 |

So with "conflict = contradiction", the verifier would call almost every pair of distinct conditions a conflict and push OR gateways to XOR. The paper does not give the checkpoint, input format or threshold that produced its result. This has to be handled in PROTOCOL_ASSET.md (e.g. measure extraction with and without self-refine against PAGED gold graphs and report both), not silently tuned.
