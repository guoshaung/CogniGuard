# v36 EduJoint 风险—服务权衡：三线表草案（补充性分析）

### Table 1. Normalised service on the main cohort (v29 parameters; no ranking)

| Method (v29 parameters) | Information availability (%) | Safe service utility (%) | Service-gain retention U_ret (%) [95% CI] | Per-instance mean (%) | Per-instance median (%) | Instances below 0 (%) | Instances above 1 (%) | Refusal rate (%) |
|---|---|---|---|---|---|---|---|---|
| *Joint controllers* | | | | | | | | |
| CogniGuard | 88.0 | 18.0 | 54.7 [53.2, 56.2] | 57.9 | 57.5 | 0.0 | 0.0 | 22.4 |
| Generic probabilistic control | 87.9 | 18.1 | 54.3 [52.8, 55.8] | 57.5 | 57.1 | 0.0 | 0.0 | 22.4 |
| Reconstruction-level joint control | 92.6 | 14.4 | 72.2 [70.9, 73.5] | 74.8 | 77.8 | 0.0 | 0.0 | 16.0 |
| Label-level joint control | 93.0 | 13.4 | 73.9 [72.7, 75.1] | 76.0 | 77.4 | 0.0 | 0.0 | 13.5 |
| Independent combination | 93.0 | 13.8 | 73.7 [72.5, 74.9] | 75.9 | 77.4 | 0.0 | 0.0 | 13.4 |
| *Single components and CogniGuard ablations* | | | | | | | | |
| Absolute cap only | 91.6 | 14.9 | 68.6 [67.4, 69.9] | 71.3 | 74.5 | 0.0 | 0.0 | 16.6 |
| Relative cap only | 88.5 | 18.1 | 56.8 [55.2, 58.4] | 60.0 | 58.3 | 0.0 | 0.0 | 22.4 |
| Knowledge-only | 95.1 | 13.5 | 82.0 [80.7, 83.4] | 84.2 | 87.5 | 0.0 | 0.0 | 2.8 |
| Privacy-only | 94.5 | 13.1 | 79.7 [78.6, 80.8] | 80.1 | 80.6 | 0.0 | 0.0 | 13.3 |
| *References (not ranked)* | | | | | | | | |
| No protection | 99.8 | 10.9 | 100.0 [100.0, 100.0] | 100.0 | 100.0 | 0.0 | 0.0 | 0.0 |
| Refuse all | 73.7 | 73.7 | 0.0 [0.0, 0.0] | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 |
| No-information reply | 73.7 | 73.7 | 0.0 [0.0, 0.0] | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

U_ret = (mean information availability of the method − refuse-all) / (no protection − refuse-all), on units with task coverage. Per-instance columns use units whose denominator is at least 0.02 and are not clipped. No values are bold: the table reports raw metrics.


### Table 2a. Asset guessing rate (%) at a fixed service requirement

| Method | U_ret ≥ 0.3 | U_ret ≥ 0.4 | U_ret ≥ 0.5 | U_ret ≥ 0.6 | U_ret ≥ 0.7 | U_ret ≥ 0.8 | U_ret ≥ 0.9 |
|---|---|---|---|---|---|---|---|
| *Joint controllers* | | | | | | | |
| CogniGuard | 38.5 | 38.5 | 40.9 | — | — | — | — |
| Generic probabilistic control | **38.3** | **38.3** | **40.7** | — | — | — | — |
| Reconstruction-level joint control | 42.2 | 42.2 | 42.2 | 49.4 | — | — | — |
| Label-level joint control | 54.4 | 54.4 | 54.4 | 54.4 | 54.4 | — | — |
| Independent combination | 54.4 | 54.4 | 54.4 | 54.4 | 54.4 | — | — |
| *Single components and CogniGuard ablations* | | | | | | | |
| Absolute cap only | 42.3 | 42.3 | 42.3 | 49.3 | — | — | — |
| Relative cap only | 41.2 | 41.2 | 41.2 | — | — | — | — |
| Knowledge-only | 42.7 | 42.7 | 42.7 | **42.7** | **42.7** | — | — |
| Privacy-only | 58.0 | 58.0 | 58.0 | 58.0 | 58.0 | (58.0) | — |
| *References (not ranked)* | | | | | | | |
| No protection | 65.3 | 65.3 | 65.3 | 65.3 | 65.3 | 65.3 | 65.3 |
| Refuse all | — | — | — | — | — | — | — |
| No-information reply | — | — | — | — | — | — | — |

Each method's parameter is chosen on the selection segment (706000–706199) as the lowest asset guessing rate among grid points with U_ret at or above the floor; the cell is its value on the main cohort. — : no grid point meets the requirement on the selection segment. Parentheses: met on the selection segment but not on the main cohort (not re-selected; not ranked). Bold: lowest value among methods meeting the requirement on the main cohort, ties included; references are not ranked. Single-point methods have one candidate only.


### Table 2b. Asset guessing rate (%) at a fixed service requirement and the privacy posterior bound

| Method | U_ret ≥ 0.3 | U_ret ≥ 0.4 | U_ret ≥ 0.5 | U_ret ≥ 0.6 | U_ret ≥ 0.7 | U_ret ≥ 0.8 | U_ret ≥ 0.9 |
|---|---|---|---|---|---|---|---|
| *Joint controllers* | | | | | | | |
| CogniGuard | 38.5 | 38.5 | 40.9 | — | — | — | — |
| Generic probabilistic control | **38.3** | **38.3** | **40.7** | — | — | — | — |
| Reconstruction-level joint control | 42.2 | 42.2 | 42.2 | 49.4 | — | — | — |
| Label-level joint control | 54.4 | 54.4 | 54.4 | 54.4 | **54.4** | — | — |
| Independent combination | 54.4 | 54.4 | 54.4 | 54.4 | **54.4** | — | — |
| *Single components and CogniGuard ablations* | | | | | | | |
| Absolute cap only | 42.3 | 42.3 | 42.3 | **49.3** | — | — | — |
| Relative cap only | 41.2 | 41.2 | 41.2 | — | — | — | — |
| Knowledge-only | — | — | — | — | — | — | — |
| Privacy-only | 58.0 | 58.0 | 58.0 | 58.0 | 58.0 | (58.0) | — |
| *References (not ranked)* | | | | | | | |
| No protection | — | — | — | — | — | — | — |
| Refuse all | — | — | — | — | — | — | — |
| No-information reply | — | — | — | — | — | — | — |

Each method's parameter is chosen on the selection segment (706000–706199) as the lowest asset guessing rate among grid points with U_ret at or above the floor; the cell is its value on the main cohort. — : no grid point meets the requirement on the selection segment. Parentheses: met on the selection segment but not on the main cohort (not re-selected; not ranked). Bold: lowest value among methods meeting the requirement on the main cohort, ties included; references are not ranked. Single-point methods have one candidate only.


### Table 3a. Normalised service retention U_ret (%) under external asset requirements

| Method | A1 no exact reconstruction | A2 no high-confidence recovery | A2s no recovery at q>=0.75 | A3 asset guessing <= 0.40 | A3 asset guessing <= 0.45 | A3 asset guessing <= 0.50 | A3 asset guessing <= 0.55 | A3 asset guessing <= 0.60 | A4 recovery cap C(0.75,3) | A4s stricter recovery cap C(0.5,2) |
|---|---|---|---|---|---|---|---|---|---|---|
| *Joint controllers* | | | | | | | | | | |
| CogniGuard | 62.1 | 62.1 | 52.5 | **52.5** | 56.1 | 62.1 | 62.1 | 62.1 | **54.7** | — |
| Generic probabilistic control | 62.6 | 62.6 | 51.6 | 51.6 | 55.7 | 62.6 | 62.6 | 62.6 | 54.3 | — |
| Reconstruction-level joint control | 72.2 | 62.4 | (62.4) | — | 60.2 | 68.8 | 72.2 | 72.2 | — | — |
| Label-level joint control | — | — | — | — | — | — | — | 73.9 | — | — |
| Independent combination | — | — | — | — | — | — | 73.7 | 73.7 | — | — |
| *Single components and CogniGuard ablations* | | | | | | | | | | |
| Absolute cap only | 72.4 | 68.6 | **62.5** | — | 60.4 | 68.6 | 72.4 | 72.4 | — | — |
| Relative cap only | 56.8 | — | — | — | 56.8 | 56.8 | 56.8 | 56.8 | — | — |
| Knowledge-only | **82.0** | **79.7** | — | — | **75.0** | **82.0** | **82.0** | **82.0** | — | — |
| Privacy-only | — | — | — | — | — | — | — | — | — | — |
| *References (not ranked)* | | | | | | | | | | |
| No protection | — | — | — | — | — | — | — | — | — | — |
| Refuse all | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| No-information reply | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

Each method's parameter is chosen on the selection segment as the highest U_ret among grid points meeting the requirement there; the cell is its main-cohort value. Zero-event requirements must hold on every unit. A4 is CogniGuard's own recovery cap and is circular; A4s is a stricter external cap. — : infeasible on the selection segment. Parentheses: not met on the main cohort (not ranked). Bold: highest value among methods meeting the requirement on the main cohort, ties included; references are not ranked.


### Table 3b. Normalised service retention U_ret (%) under external privacy requirements

| Method | P1 privacy posterior bound | P2 attribute-inference gain <= 0.005 | P2 attribute-inference gain <= 0.010 | P2 attribute-inference gain <= 0.015 | P2 attribute-inference gain <= 0.020 |
|---|---|---|---|---|---|
| *Joint controllers* | | | | | |
| CogniGuard | 62.1 | — | 62.1 | 62.1 | 62.1 |
| Generic probabilistic control | 62.6 | — | 62.6 | 62.6 | 62.6 |
| Reconstruction-level joint control | 72.2 | 72.2 | 72.2 | 72.2 | 72.2 |
| Label-level joint control | 73.9 | 73.9 | 73.9 | 73.9 | 73.9 |
| Independent combination | 73.7 | 73.7 | 73.7 | 73.7 | 73.7 |
| *Single components and CogniGuard ablations* | | | | | |
| Absolute cap only | 72.4 | 72.4 | 72.4 | 72.4 | 72.4 |
| Relative cap only | 56.8 | 56.8 | 56.8 | 56.8 | 56.8 |
| Knowledge-only | — | — | — | — | — |
| Privacy-only | **79.7** | **79.7** | **79.7** | **79.7** | **79.7** |
| *References (not ranked)* | | | | | |
| No protection | — | — | — | — | — |
| Refuse all | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| No-information reply | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

Each method's parameter is chosen on the selection segment as the highest U_ret among grid points meeting the requirement there; the cell is its main-cohort value. Zero-event requirements must hold on every unit. A4 is CogniGuard's own recovery cap and is circular; A4s is a stricter external cap. — : infeasible on the selection segment. Parentheses: not met on the main cohort (not ranked). Bold: highest value among methods meeting the requirement on the main cohort, ties included; references are not ranked.


### Table 5. Normalised service retention U_ret (%) under asset and privacy requirements together

| Method | A1 no exact reconstruction + P1 | A2 no high-confidence recovery + P1 | A4 recovery cap C(0.75,3) + P1 | A4s stricter recovery cap C(0.5,2) + P1 | A3 asset guessing <= 0.40 + P1 | A3 asset guessing <= 0.45 + P1 | A3 asset guessing <= 0.50 + P1 | A3 asset guessing <= 0.55 + P1 | A3 asset guessing <= 0.60 + P1 |
|---|---|---|---|---|---|---|---|---|---|
| *Joint controllers* | | | | | | | | | |
| CogniGuard | 62.1 | 62.1 | **54.7** | — | **52.5** | 56.1 | 62.1 | 62.1 | 62.1 |
| Generic probabilistic control | 62.6 | 62.6 | 54.3 | — | 51.6 | 55.7 | 62.6 | 62.6 | 62.6 |
| Reconstruction-level joint control | 72.2 | 62.4 | — | — | — | 60.2 | **68.8** | 72.2 | 72.2 |
| Label-level joint control | — | — | — | — | — | — | — | — | **73.9** |
| Independent combination | — | — | — | — | — | — | — | **73.7** | 73.7 |
| *Single components and CogniGuard ablations* | | | | | | | | | |
| Absolute cap only | **72.4** | **68.6** | — | — | — | **60.4** | 68.6 | 72.4 | 72.4 |
| Relative cap only | 56.8 | — | — | — | — | 56.8 | 56.8 | 56.8 | 56.8 |
| Knowledge-only | — | — | — | — | — | — | — | — | — |
| Privacy-only | — | — | — | — | — | — | — | — | — |
| *References (not ranked)* | | | | | | | | | |
| No protection | — | — | — | — | — | — | — | — | — |
| Refuse all | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| No-information reply | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

Each method's parameter is chosen on the selection segment as the highest U_ret among grid points meeting the requirement there; the cell is its main-cohort value. Zero-event requirements must hold on every unit. A4 is CogniGuard's own recovery cap and is circular; A4s is a stricter external cap. — : infeasible on the selection segment. Parentheses: not met on the main cohort (not ranked). Bold: highest value among methods meeting the requirement on the main cohort, ties included; references are not ranked.

