# DEVIATIONS_OPENMAIC

## D1：正式运行 v1 中止（2026-12-04）

**经过：**
- PROTOCOL_OPENMAIC.md 已冻结（哈希见 `PROTOCOL_OPENMAIC.sha256`），正式运行随即启动。
- 完成 rep0 后，用户要求在冻结前先核查联盟风险在**自然教学交互**中是否真实存在，并选择"暂停，先做自然交互核查"。正式运行因此人为中止。

**已有数据：**
- `runs/main/main/*/*/rep0`：12 个场景 × 4 组，共 48 个实例，全部完成，原样保留。
- `runs/main/main/S0_benign/B0_k2/rep1_ABORTED`：中止时只跑了一部分，不计入任何结果。

**这批数据的地位：**
- 它是按 v1 协议得到的"人为注入互补见证"场景的单次重复结果，只能作为该类场景报告，不能与自然交互的结果合并。
- 是否补跑 rep1、rep2，等自然交互核查之后，由 v2 协议决定。

## D2：v1 冻结后文件哈希漂移（提交前核对时发现，2026-12-04）

提交前用 `shasum -c` 复核冻结清单。`PROTOCOL_OPENMAIC.sha256` 与 `PROTOCOL_NATURAL.sha256`（v1，已中止）中有 3 个文件与当前版本不一致：

| 文件 | v1 冻结哈希（前 12 位） | 当前哈希（前 12 位） | 原因 |
|---|---|---|---|
| `openmaic_driver.py` | 0862590a363f | c2b33d7a357b | 为 v2 改为从环境变量 `OPENMAIC_MODEL` 读模型，并加入白板参数；当前版本即 `PROTOCOL_NATURAL_V2.sha256` 中冻结的版本 |
| `scripts/start_openmaic.sh` | a6928f312271 | 3204b1b55ee2 | 为 v2 加入 `MODEL_PROFILE=thirdparty`；当前版本同样等于 v2 冻结版本 |
| `cogniguard/integrations/e2e_sidecar/oracle_v2.py` | 3e4319c6a268 | 87e3ddf18065 | Oracle 修复，见 ERRATA_ORACLE.md |

- `run_accum_wb.py` 与 `PROTOCOL_ACCUM_WB.sha256` 不一致，属于已记录的 DEVIATIONS_ACCUM_WB D1，改动后的哈希与该文件末尾记录一致。
- **v1 冻结版本的 `openmaic_driver.py` 与 `start_openmaic.sh` 没有单独保存**，无法逐行复原。rep0（v1）数据是用冻结版本运行的；之后的改动发生在 v1 中止之后，没有用于 rep0。
- 其余冻结清单（`PROTOCOL_NATURAL_V2`、`NATURAL_OUTPUTS`、`ACCUM_WB_OUTPUTS`）全部核对通过。
