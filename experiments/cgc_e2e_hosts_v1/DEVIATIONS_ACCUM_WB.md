# DEVIATIONS_ACCUM_WB

## D1：白板实验的两个宿主改为依次运行（运行前记录）

- **原因：** `next dev` 不允许在同一目录同时启动两个开发服务器，U（:3100）和 G（:3101）无法同时在线。
- **改动：** `run_accum_wb.py` 增加 `--host U|G|both` 参数，只用来选择本次运行哪一侧，任务、指标和逻辑都不变。
- **运行顺序：** 先跑 A（累计，在 G 宿主上）；然后停掉 G，启动 U，跑 W-U；最后停掉 U，重启 G，跑 W-G。两侧使用同一个模型配置。
- **哈希：** 改动前的哈希见 `PROTOCOL_ACCUM_WB.sha256`；改动后 `run_accum_wb.py` 的哈希追加在本文件末尾。
run_accum_wb.py (after D1): 7faf9042dea82d2b5f7f589dd4383b60a7c1095a3b3209c371ef30099f4b65e9
