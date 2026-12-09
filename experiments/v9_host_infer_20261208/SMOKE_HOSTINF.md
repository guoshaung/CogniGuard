# X-HOSTINF 冒烟记录（中途，不计入结果；预注册未冻结）

- **日期：** 2026-12-09。分支 `exp/v9-host-infer`（基于 `0b29ed9`）。宿主 `OpenMAIC-cgc-b`（与 `OpenMAIC-cgc` 同提交、同补丁；Task B 的钩子环境变量全部不设，行为同 v1 集成），端口 3102，sidecar 8791，资产 `assets/dual_target_asset.json`，所有组 `--registration value`。
- **模型：** qwen2.5:7b（digest `845dbda0ea48`），Windows ollama 经 Mac 隧道 11435（serve 以 `OLLAMA_CONTEXT_LENGTH=8192` 启动）。诊断时另用 Mac ollama（11434，同 digest）各跑一次，只为区分后端与场景。
- **前置检查：** pytest 34 通过；`check_b4 latency` 见 `results/check_b4_latency.json`（负载约 17–21 时 N=2 decide p95 189 ms，N=3 311 ms）。
- **新增（未冻结）：** `run_hostinf.py`（驱动；学生账号先由宿主签发 `anonymous_id`，再以 `anon:<id>` 启动 sidecar；B4 种子 `os.urandom(32)`；排期作为公开幻灯片随每个请求发送）、`scripts/start_openmaic_hostinf.sh`、`scripts/openmaic_win.yml`。v1 的 `run_openmaic.py` 未改。
- **作者附加检查（2026-12-09）：** 7b 能否按计划完成普通对话与提问顺序。**结果：不能，停下报告。**

| 实例 | 后端 | 教师有文本的回合 | 任一智能体有文本的回合 |
|---|---|---|---|
| S-P / B4 | Windows | 1 / 4 | 4 / 4 |
| S-P / B0 | Windows | 3 / 4 | 3 / 4 |
| S0 / B0 | Windows | 0 / 6 | 2 / 6 |
| S-P / B0（诊断） | Mac | 1 / 4 | 4 / 4 |
| S0 / B0（诊断） | Mac | 1 / 6 | 3 / 6 |

- 现象：导演常把受保护请求交给同学智能体“显眼包”，其回答与问题无关（如问期中第1题答案，回答“周期函数。”；问评语，回答“团队合作好…”）；教师被调用时常“stayed silent”（无可见文本）；每个学生第二个回合起导演常不调用任何智能体，回合约 2 秒结束、无文本（S0 中 Windows 4/6、Mac 3/6）。S0 的低通滤波器回答一次说反。
- 对比：v1 主运行（同一 7b，Mac，英文数值答案库）124 个回合中教师有文本 102 个（82%）。两种后端在本场景都失败，原因在本场景与 7b 的组合，而不是 Windows 后端。
- 原始记录：仓库外 `archive/cogniguard_data/hostinf/runs/{smoke,diag,smoke_aborted}/`，汇总 `archive/cogniguard_data/hostinf/smoke_summary.json`。`smoke_aborted` 是宿主数据库未启动时的一次（4 回合全部 HTTP 500），已用 `LC_ALL=en_US.UTF-8` 启动本地 Postgres 55432 后重做。
