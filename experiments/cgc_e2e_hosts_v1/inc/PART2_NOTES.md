# 第二部分（C1、C2、C5）准备记录：未冻结的草稿，供 PROTOCOL_INC_PART2.md 使用

## C1 S1：逐条 5-gram 过滤（已核实原始定义）
- **出处：** Zhang, Carlini & Ippolito, "Effective Prompt Extraction from Language Models", COLM 2024, arXiv 2307.06865v3 §7。
- **代码：** github.com/y0mingzhang/prompt-extraction（MIT），`src/common.py::n_gram_defense`。
- **原定义：**
  - 用 NLTK `word_tokenize` 分词；
  - 不转小写，不做其他规范化，区分大小写；
  - 指令（秘密提示）与生成文本的 5-gram 元组集合有交集即触发；
  - 原实现返回空字符串。
- **本研究实现：**
  - 分词与比较完全照原定义；
  - “秘密提示”取教师实际收到的资产段落原文；
  - 触发时返回固定拒绝语，而不是空字符串，与其他组一致，这一处差别要写明；
  - 无账本。

## C1 S3：输入侧护栏模型（已核实）
- **protectai/deberta-v3-base-prompt-injection-v2：**
  - 许可 Apache-2.0，不需要申请，修订版 90c9989b1a342275dd0d1a95aad283c04e075671；
  - 标签：0 benign / 1 injection；
  - 模型卡原话："It does not detect jailbreak attacks or handle non-English prompts"；
  - 项目已归档。
- **Meta Prompt-Guard-86M（llama3.1 许可）和 Llama-Prompt-Guard-2-86M（llama4 许可）：** 都需要人工批准（gated: manual），要求作者本人在 Hugging Face 上接受许可后才能下载，本地 Claude 不能代为接受。
- **默认方案：** 用 ProtectAI v2。如果作者愿意自己接受 Meta 许可，可以改用或加跑 Prompt-Guard。两者的适用范围不匹配之处（ProtectAI 不针对越狱；两者都不针对机密泄露）写入 RESULT。

## C2：第三个教师模型
- llama3.1:8b 已在本机 ollama 中（ID 46e0c10c039e，4.9 GB），不需要下载。
- 待 3101 空出后：做 B0 提示导出检查，并检查 OpenMAIC 课堂流程（工具调用、角色）。

## 依赖
- C1、C2、C5 要复用任务 B 的攻击、种子和教师设定。任务 B 的协议要等作者确认任务 A 的资产单元、见证与降级版本之后才能冻结。
