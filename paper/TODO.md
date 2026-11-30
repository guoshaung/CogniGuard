# Evidence gaps and items to verify before submission

Kept out of the PDF on purpose. Items marked **blocker** must be resolved before submission.

## A. Bibliographic and factual checks

| # | Item | Status |
|---|---|---|
| A1 | **blocker** OCELOT (arXiv 2606.12341): author list missing in `refs.bib`; the sentence "also considers budgets shared across recipients and a posterior audit" rests on the user's reading of §IV-C/IV-D, I could not open the paper | verify wording and add authors |
| A2 | **blocker** PrivacyFlow (arXiv 2610.40714): exact title and authors unverified; description ("per-fact allow sets") from an abstract-level reading | verify |
| A3 | Eedi: citation form requested by the organisers, and licence terms | verify |
| A4 | Full-text check of Staddon 2003, Woodruff & Staddon 2004, Toland et al. 2010, Chen & Chu 2008, Biskup & Bonatti 2004 against how Section 2 describes them | abstracts / secondary sources only so far |
| A5 | Five conference entries lack page numbers (BibTeX warnings); DOIs not checked one by one | fill in |
| A6 | Author list, affiliations, corresponding author, funding, CRediT statement, highlights, cover letter | not written |

## B. Evidence gaps (stated as limitations in the paper)

| # | Gap | Where it is acknowledged |
|---|---|---|
| B1 | Dual-semantics experiment is single-attacker (k = 1), finite events. Multi-recipient extension (N = 3, k = 2) stopped: C2 fails (4.7% mechanism dependence, 0.18% threshold violations at step 1; `DIAG_P1.md`); needs a robust mechanism = new method | §8.6, §10 |
| B2 | No estimator for natural-language channels; probabilistic judge validated only on predefined events | §3.3, §10 |
| B3 | Observation sufficiency failed on paraphrased text (E3b-v2): 39–41% of units missed | §9.3 |
| B4 | Protocol E verdict is STOP (6 of 8); not audited whether ToM-R / CoDef-R received the same sensitive-combination specification as CAIC | §8.3 |
| B5 | No like-for-like comparison with OCELOT; ledger baselines are our re-implementations | §2, §8.3, §10 |
| B6 | Resolved 2026-11-30: supplementary benchmark on `exp/cogniguard-dual-followup` @ e3e46ec (OPD 1.36 ms vs MPC(2) 4.77 ms; 1.7× immediate). Benchmark is post hoc, not preregistered; machine-dependent | §8.6, Table 5 |
| B7 | E10's Eedi data were regenerated from a mirror (manifest differs from E6); not mentioned in the PDF | add a footnote or rerun on the E6 manifest |
| B8 | OPD's margin over OCOST is about 1 pp and zero on Eedi-derived sequences; the dual-setting gains have per-structure medians of 0 | §8.4, §8.6 |
| B9 | CGC4-B: 17.3% of candidate views start above the threshold; guarantee there is non-worsening only | §8.5 |
| B10 | Refusal channel when witnesses depend on the secret (condition C2) is not closed for the structural CAIC gate | §3.5, §10 |

## C. Conservative choices made while drafting (no question was asked)

1. The watermark module, the self-evolving/lineage line (LCC, R3–R5) and Gates 0–2/W0 are left out; self-evolving agents appear only as future work.
2. Experiments have short paper names (PE, L5, JC, DS, T2); the mapping is in `README.md`.
3. Table 4 reports instance-clustered intervals that I recomputed; the frozen report's intervals differ in the third decimal.
4. "About 77% of the headroom" = (OPD_UNI − IMMEDIATE)/(OPT_MENU − IMMEDIATE) from the means.
5. The 162,000-decision audit and the MySQL tests are reported as implementation checks, not as contributions.
6. Fig. 6(c) shows four of the nine CGC5 conditions; the other five are in `REPORT_CGC5.md` and should go to supplementary material.
7. Single-column preprint layout, numeric citations; ESWA formatting details (highlights, word limits) not yet applied.

## D. Not done tonight

- Supplementary material (full per-cell tables for E10, E11, CGC5).
- A language pass by a second reader; a check of every number in the text against `data/` by someone other than the drafter.
