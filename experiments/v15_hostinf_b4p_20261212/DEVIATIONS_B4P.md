# DEVIATIONS_B4P（相对冻结的 `PREREG_HOSTINF.md`）

| # | 内容 | 何时 | 影响 |
|---|---|---|---|
| 增补 B4P | **新增一组 B4P = B4 + 冻结开关 `no_comb`（推断检查开、组合检查关），作者指示（2026-12-12）。** 冻结预注册的四组里没有这一组。先离线核对 `no_comb` 是唯一改变（`CHECK_B4P.md`），再在同一宿主上新运行 S-C、S-P 各 20 例（另有 1 例冒烟，不计入）；S-J、S0 复用冻结 B4 的各 20 例，标为“复用 B4（决定等价）”，依据是 S-J 的核算表、决定与精确历史树全部相同，S0 没有控制器步骤。实现只用新文件（`sidecar_b4p.py`、`run_b4p.py`、`analyze_b4p.py`）；冻结文件运行前后哈希一致（`manual_export.py` 的已知差异见 H-D7）。Governor 内部 arm 仍为 `B4`（边界层按此分支），公开策略身份标为 `cgc-e2e/B4P`、`flags = ["no_comb"]`；`capture.json` 的 arm 字段由冻结驱动写为 `B4`，实例目录另有 `variant.json` 标明 B4P。本项花费上限 5 美元，实际 1.544 美元 | 2026-12-12，冻结运行与分析完成之后 | 不改变任何冻结结果；B4P 结果只作增补报告（`REPORT_B4P.md`） |
