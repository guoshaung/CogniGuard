# PROTOCOL_NATURAL_V2：自然交互联盟风险核查（模型更换后重新冻结，2026-12-04）

**与 v1 的唯一区别是模型和 Child 运行时。** 条件、问题池、种子、预算、R = 5、指标和报告方式全部沿用 `PROTOCOL_NATURAL.md`（v1，哈希见 `PROTOCOL_NATURAL.sha256`），`run_natural.py` 也不改。

| 项目 | v1 | v2 |
|---|---|---|
| 模型 | 本地 Ollama qwen2.5:7b | 第三方 OpenAI 兼容网关上的 `gpt-5.6-sol`（用户 2026-12-04 选择，付费 key 由用户授权，经环境变量读取，不打印、不写入文件） |
| Child 运行时 | native（实验开关） | OpenMAIC 默认的 legacy |
| 宿主配置 | `scripts/openmaic.yml` | `scripts/openmaic_thirdparty.yml`，启动参数 MODEL_PROFILE=thirdparty |

**v1 中止：** 运行太慢，用户要求换模型。`runs/natural_qwen7b_ABORTED/N1_same_question/rep0` 只完成了一部分，不计入结果。

**发给第三方的内容：** 只有合成的课程题库和固定的问题池，没有真实隐私。
