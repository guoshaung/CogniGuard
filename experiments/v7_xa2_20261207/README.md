# v7_xa2_20261207：v7 全局账本与 Sum Leaks LLM 原生防御（X-A2）

- 预注册：`PREREG_XA2.md`，哈希 `PREREG_XA2.sha256`；偏离：`DEVIATIONS_XA2.md`；结果：`RESULT_XA2.md`（运行后）。
- 代码：
  - `xa2_lib.py`：冻结代码导入、路径改写、同键缓存查找；
  - `xa2.py`：A、B 部分；
  - `xa2_c_replay.py`：C 部分离线重放；
  - `xa2_c_run.py`：C 部分在 Protocol B 设置下重跑；
  - `xa2_analyze.py`：分析；
  - `run_xa2_online.sh`：在任务 B 结束后启动 online 阶段。
- 原始逐场景记录在仓库外 `/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa2/`；本目录 `results/` 只放汇总与少量示例。
