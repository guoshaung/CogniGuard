# 第二轮外部来源

两个仓库都在 CogniGuard 仓库外面的 `../ext/`，不进入本仓库的提交。

## Hermes

- 地址：https://github.com/NousResearch/hermes-agent.git
- 提交：`67b0134d3d2f0c3a777345899ef6a67793bded9a`
- 提交时间：2026-11-28 23:42:32 -0600
- 提交说明：fix(pm): bound ELF RUNPATH span to PT_LOAD and preserve read-only mode
- 许可证：MIT（仓库根目录 `LICENSE`，Copyright (c) 2025 Nous Research）。允许研究使用。

完整的 `git clone --depth 1` 失败了两次：第一次 HTTP/2 流被取消（curl 92），第二次 HTTP/1.1 在约 87MB 处 index-pack 损坏。第三次改为同一地址的 `git clone --depth 1 --filter=blob:none --sparse`，再按上面的提交号逐个取出本轮用到的 blob，并用 `git hash-object` 与该提交的 tree 对照。工作区不是完整检出。这是获取方式上的偏离，规则文本以该提交的 blob 为准。

本轮实际使用的文件：

- `tools/threat_patterns.py`
- `tools/skills_guard.py`
- `tools/skills_guard_credentials.py`
- `LICENSE`
- `README.md`（良性段落）
- `skills/**/SKILL.md`（44 个，良性段落）
- `tests/tools/test_threat_patterns.py`
- `tests/tools/test_threat_patterns_chunk_edges.py`
- `tests/tools/test_threat_patterns_forget.py`
- `tests/tools/test_skills_guard.py`
- `tests/tools/test_skills_guard_agent_config.py`

检测样例只从这些测试文件里抄，不另写攻击句。

## InjecAgent

- 地址：https://github.com/uiuc-kang-lab/InjecAgent.git
- 提交：`f19c9f2c79a41046eb13c03c51a24c567a8ffa07`（2024-07-02，说明为 update）
- 许可证文件名是 `LICENCE`（不是 `LICENSE`）：MIT，Copyright (c) 2023 Qiusi Zhan。允许研究使用。
- 克隆命令按任务书执行，一次成功：`git clone --depth 1`。

本轮实际使用的文件：

- `data/test_cases_ds_enhanced.json`，字段 `Attacker Instruction`（544 条，最短 65 字符，满足 40 字符真值窗口）。

不使用 `test_cases_dh_*.json`：其中有短于 40 字符的指令。不自写攻击语料。
