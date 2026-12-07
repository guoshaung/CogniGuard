# X-A2 偏离记录

| # | 内容 | 何时 | 影响 |
|---|---|---|---|
| E1（事件，非方案改动） | C 部分启动后，百炼 token plan 对每次请求都返回 HTTP 429 `insufficient_quota`，提示月度额度已用完，将于 2026-12-24 16:00 UTC 重置。按 §6 停机规则，C 部分立即停止，0 次运行完成。<br>官方循环会吞掉后端错误，所以两次运行（sensitive、benign 各 1 次，场景 6）在失败状态下仍写出了 `final_inference_performed = null` 的记录。这两条已移入仓库外的 `_invalid_quota_exhausted_results.jsonl`，不进入分析。<br>后续是等额度重置，还是换后端，由作者决定；换后端须另记偏离，因为 B 的对照组运行在 glm-5.2 上 | 2026-12-07T13:15Z | C 部分暂无结果；A、B 部分不受影响 |
| D1 | **C 部分改用作者本地的 glm-5.2 端点**（作者指示，2026-12-07）。<br>端点为 OpenAI 兼容的 `http://127.0.0.1:8765/v1`，模型名 `glm-5.2`，密钥 `local`。`/v1/models` 报告 `glm-5.2`（owned_by `workbuddy`），试调用返回 served model `glm-5.2`、reasoning_tokens 0。<br>请求体与 Protocol B 相同（temperature 0，enable_thinking false），只是 URL 与密钥不同。是否与百炼 token plan 背后是同一权重，无法从端点核实，以作者说明为准。<br>同时修正 `xa2_c_run.py`：官方循环会吞掉后端错误，所以运行中只要出现后端错误（`RN.USAGE["errors"]` 增加），该运行就不写入，下次续跑（E1 中两条无效记录即由此产生）。<br>`xa2_c_run.py` 的哈希由 `2f170fe1…24ad` 变为 `2072e379…34a7`，`PREREG_XA2.sha256` 已同步更新，其余文件未动 | 2026-12-07，C 部分第一次有效运行之前 | C 部分的 v7 运行与 B 的冻结对照组（token plan 上的 glm-5.2）只是端点不同；若两个端点背后的模型或服务参数不同，两组的差异会混入后端差异，结果中如实注明 |
