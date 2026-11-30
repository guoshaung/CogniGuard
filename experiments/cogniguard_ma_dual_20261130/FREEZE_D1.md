# 冻结声明：多主体双语义实验（含 D1）

- 2026-11-30 冻结。按用户指示，横向多主体算法扩展正式结束：不再增加主体数量、调整参数、增加算法或重复正式实验。
- `FREEZE_D1.sha256` 记录本目录全部代码、预注册、偏差、报告、原始数据与分析结果的哈希。
- 校验命令（在本目录下）：`shasum -a 256 -c FREEZE_D1.sha256`。
- 对应的 git 标签：`cogniguard-ma-dual-d1-final`。

## 冻结清单

| 类别 | 文件 |
|---|---|
| 预注册（9ac3ed7） | `PREREG_MA.md`、`PREREG_MA.sha256`、`THEORY_FIX.md` |
| 原冻结代码 | `ma.py`、`analyze_ma.py`、`test_ma.py`、`toy_full.py`、`scan_md.py` |
| 偏差 D1（2fea0d4） | `DEVIATIONS_MA.md`、`DEVIATIONS_MA.sha256`、`ma_d1.py`、`test_d1.py`、`analyze_d1_extra.py` |
| 第一次正式运行（H0 FAIL，93799a4） | `REPORT_MA.md`、`diag_violation.py`、`results/ma_main_raw.json.gz`、`results/analysis_main.json`、`results/diag_violation.json` |
| D1 唯一一次重跑（43dde3d） | `REPORT_D1.md`、`results/ma_d1_main_raw.json.gz`、`results/analysis_d1_main.json`、`results/analysis_d1_main_extra.json` |
| 空跑与对照 | `results/ma_dry_raw.json.gz`、`results/analysis_dry.json`、`results/ma_d1_dry_raw.json.gz`、`results/analysis_d1_dry*.json`、`results/scan_md_control.json`、`results/toy_full.json` |

## 认证处理的最终口径（用户已接受）

无法通过精确认证、且认证修复后仍失败的候选机制，一律从菜单中删除，只保留已认证的机制。D1 重跑中，每个主要组最多删除 1 个 LP 项。
