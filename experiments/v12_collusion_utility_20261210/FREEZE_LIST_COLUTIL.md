# X-CU 冻结清单（2026-12-11 作者确认，已冻结；完整哈希见 `PREREG_COLUTIL.sha256`）

2026-12-11。作者标注已交回并封存。以下文件在作者确认后按此哈希冻结；冻结后任何改动记入 `DEVIATIONS_COLUTIL.md`。

## 作者标注（已封存）

- 文件：仓库外受控目录 `cogniguard_data/colutil/labels_author_60.csv`（作者交回文件的逐字节副本，只读）
- sha256：`cb1173da3e9ec62dfcb0fb86adf322827f90e98606728c7b36d630daa280b2b0`
- 核对：60 行，样本编号与前四列（提问、基础回答、送达文本）与发出的样本 CSV 逐字一致；60 条都有有效标注。
- **修订：** 作者确认时决定 L49 由“部分”改为“完整”（参照无可回答事实，按新说明只记完整或无）。修订版 `labels_author_60_v2.csv` 只改这一格，sha256 `83de285be33c95e93369872c1ba545d0d5b766da99ea48403c6cf359f1cc5d1d`，验证使用修订版。
- 计数（修订版；L49 在 cdi 层）：

| 层 | 完整 | 部分 | 无 | 合计 |
|---|---:|---:|---:|---:|
| agentdam | 22 | 3 | 0 | 25 |
| cdi | 15 | 7 | 3 | 25 |
| codef_native | 5 | 1 | 4 | 10 |
| 合计 | 42 | 11 | 7 | 60 |

## 冻结时一并封存的文件

| 文件 | sha256 |
|---|---|
| `PREREG_COLUTIL_DRAFT.md`（冻结时改名为 `PREREG_COLUTIL.md`，附 `PRECHECK_COLUTIL.md` 第 8 节决定与提示词全文） | `51f5a990…a9a3` |
| `PRECHECK_COLUTIL.md` | `30113601…c719` |
| `colutil.py` | `8364634d…cfa7b` |
| `colutil_restore.py` | `9a7fd669…05b` |
| `colutil_sample.py` | `bedbde6b…f98f` |
| `relay_forwarder.py` | `ff5ff76c…68ea` |
| 判官提示词（四段拼接） | `142e2bf3448c0a8392cb99a86db5e7c5a10331314c91d613e5ce4f71d2092976` |
| 标注说明（仓库外） | `c7e0e69090e8cd69ed866de2e3e9c10186924256615e93aa0c063a07931ee321` |
| 样本 CSV（仓库外） | `38c0bc2b4cfd25f3a0bb76db0a65aca71580559e6d510f5f8a35d34a94f07fe0` |
| 样本编号映射（仓库外，600 权限） | `cddd27bb7c38ffa4d65ef645c32ee4bee9a8c3113ac0c089f05989e3f612cef0` |
| 还原的送达文本（仓库外，37,296 行） | `0ec2d356617c3308ce5a685b7c8b4e4b840ce8141bdd9ffa54b746792674803c` |

完整哈希见同目录 `FREEZE_LIST_COLUTIL.sha256`。

## 确认后的运行顺序

1. 生成 `PREREG_COLUTIL.md` 与 `PREREG_COLUTIL.sha256`（`colutil.py judge` 在没有该文件时拒绝运行）。
2. `judge`：4,844 条送达文本 + 3,108 条参照检查，约 7,950 次调用，估算约 10 美元（上限 20）。
3. `validate labels_author_60.csv`：严格口径一致率与 κ，通过线一致率 ≥ 0.85 且 κ ≥ 0.6。未通过时判官结果只作附表，正文只报上下界，不改提示词重来。
4. `analyze`：全部请求与剔除“参照无可回答事实”两种口径。
