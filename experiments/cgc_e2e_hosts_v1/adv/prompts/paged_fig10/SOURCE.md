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
