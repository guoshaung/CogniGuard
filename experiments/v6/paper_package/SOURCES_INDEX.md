# SOURCES_INDEX：出处缩写 → 本分支可读路径（2026-12-04）

CLAIM_LEDGER 的"出处"一栏用了缩写。下表给出每个缩写在 **`exp/cogniguard-v6`** 上能直接打开的文件。所有路径相对仓库根目录。

## 1. 从 `exp/cogniguard-opd-theory`（a2ac883）复制进来的文件

这些文件原本不在 V6 分支上。`paper_package/sources/` 中是**逐字副本**，没有改动，括号内是原文件的 git blob。

| 缩写 | 本分支路径 | 原路径（opd-theory 分支） | 内容 |
|---|---|---|---|
| OPD/THEORY.md | `experiments/v6/paper_package/sources/opd_vfa_20261203/THEORY.md` | `experiments/opd_vfa_20261203/THEORY.md`（d5e8647） | 引理 1–3、命题 2、4、5、6、7 的陈述与证明 |
| OPD/RESULT | `…/sources/opd_vfa_20261203/RESULT.md` | 同目录 RESULT.md（a90ac94） | 价值函数实验 E1–E4，命题 4、7 的实例统计 |
| OPD/V15_RESULT | `…/sources/opd_vfa_20261203/V15_RESULT.md` | 同目录（36781d9） | J\* 序列上的竞争比 |
| OPD/KOPD_RESULT | `…/sources/opd_vfa_20261203/KOPD_RESULT.md` | 同目录（3e4538c） | K-OPD 定理检验 G1、G2，P1、P2 |
| EXT/METHOD_IDENTITY | `…/sources/external_compare_20261203/METHOD_IDENTITY.md` | `experiments/external_compare_20261203/METHOD_IDENTITY.md`（2c5f5ca） | §2.5：命题 L、L′、M、N，定理 S；与先行工作的对照 |
| EXT/METHOD_ROLES | `…/sources/external_compare_20261203/METHOD_ROLES.md` | 同目录（3e4eca2） | 外部方法的角色与复现类型 |
| EXT/POLICY_AWARE_VALUE | `…/sources/external_compare_20261203/POLICY_AWARE_VALUE.md` | 同目录（511d802） | 命题 V（严格版）、条件 C2、E-V3 判定 PIVOT |
| EV1_RESULT | `…/sources/external_compare_20261203/EV1_RESULT.md` | 同目录（ed6628e） | E-V1 H1–H5 |
| EV1 诊断 | `…/sources/ev1_trace_diag_20261203/DIAG_RESULT.md` | `experiments/ev1_trace_diag_20261203/DIAG_RESULT.md`（d289a57） | 逐节点诊断 |

## 2. 本分支原有的文件

| 缩写 | 路径 |
|---|---|
| V4、V4 §3A、§3B | `V4_PAPER_HANDOFF.md` |
| REPORT_D1 | `experiments/cogniguard_ma_dual_20261130/REPORT_D1.md` |
| THEORY_FIX（命题 L 的反例 0.340 对 0.500） | `experiments/cogniguard_ma_dual_20261130/THEORY_FIX.md` |
| DS RESULT | `experiments/cogniguard_dual_20261129/RESULT.md` |
| E2E/NATURAL_RESULT | `experiments/cgc_e2e_hosts_v1/NATURAL_RESULT.md` |
| E2E/ACCUM_WB_RESULT | `experiments/cgc_e2e_hosts_v1/ACCUM_WB_RESULT.md` |
| E2E/HOST_AUDIT、IMPLEMENTATION | `experiments/cgc_e2e_hosts_v1/HOST_AUDIT.md`、`IMPLEMENTATION.md` |
| CLAIM_EVIDENCE_V6 | `experiments/cgc_e2e_hosts_v1/CLAIM_EVIDENCE_V6.md` |
| rep0、E2E/runs/main | `experiments/cgc_e2e_hosts_v1/runs/`（只读，不要打开 SQLite 写入） |
| 偏差记录 | `experiments/cgc_e2e_hosts_v1/DEVIATIONS_OPENMAIC.md`、`DEVIATIONS_ACCUM_WB.md`、`ERRATA_ORACLE.md` |
| V6 设计文档 | `experiments/v6/V6_*.md`（7 份） |
| V6 实验 | `experiments/v6/{ek1,ec2,ec3a,ec4a,eb4a}/` |
| 冻结算法 | `experiments/cogniguard_ma_dual_20261130/ma.py`、`ma_d1.py`；`experiments/cogniguard_dual_followup_20261130/md.py` |
| 运行时 | `cogniguard/runtime/release_gate.py`、`disclosure_policy.py`；`cogniguard/integrations/e2e_sidecar/` |

## 3. 图的数据

| 图 | 数据文件 |
|---|---|
| 图 2、图 3（E-K1） | `experiments/v6/ek1/results/ek1_main_N3_summary.json`、`ek1_main_N4_summary.json` |
| 图 4（E-C2） | `experiments/v6/ec2/runs/main/summary.json`、`refusal_counterfactual.json` |
| 图 4（E-C3a） | `experiments/v6/ec3a/results/ec3a.json` |
