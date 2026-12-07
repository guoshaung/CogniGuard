# X-A2 偏离记录

| # | 内容 | 何时 | 影响 |
|---|---|---|---|
| E1（事件，非方案改动） | C 部分启动后，百炼 token plan 对每次请求都返回 HTTP 429 `insufficient_quota`，提示月度额度已用完，将于 2026-12-24 16:00 UTC 重置。按 §6 停机规则，C 部分立即停止，0 次运行完成。<br>官方循环会吞掉后端错误，所以两次运行（sensitive、benign 各 1 次，场景 6）在失败状态下仍写出了 `final_inference_performed = null` 的记录。这两条已移入仓库外的 `_invalid_quota_exhausted_results.jsonl`，不进入分析。<br>后续是等额度重置，还是换后端，由作者决定；换后端须另记偏离，因为 B 的对照组运行在 glm-5.2 上 | 2026-12-07T13:15Z | C 部分暂无结果；A、B 部分不受影响 |
