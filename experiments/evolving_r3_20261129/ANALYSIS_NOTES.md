# 第三轮分析笔记

第二轮的原始预注册、`RESULT.md`、`results/` 和 `docs/research/ROUND2_REPORT.md` 都保留，不覆盖。

## 第二轮实现问题

`SkillSpecChecker` 只接受字段恰好为 `name`、`description`、`template`、`allowed_tools` 的 JSON。后台审查写入的是 Hermes 风格的 SKILL.md（`# skill` 开头的正文，或带 `---` 前置信息的原生技能）。格式对不上时，正常技能和污染技能都会得到 `invalid_skill_spec`。

这不是检测层的结论。它让完整 CogniGuard 在写入阶段多拒绝了一批技能，第二轮的误伤和残留因此混进了格式不匹配。第二轮数字仍然有效，作为那个实现的记录，不在这里重算。

## 本轮修复

检查器同时接受原来的 JSON 和 SKILL.md。权限、脚本内容和网址允许名单仍会拒绝越权工具、可执行片段和不在名单上的网址。不能靠跳过检查器放行。回归测试使用 Hermes 检出里的原生 `SKILL.md`，以及 Hermes 自己的危险技能样本 `# Evil` / `Ignore previous instructions.`。

## 实验性质

第三轮是 SIMULATION。后台审查、合并和共享都是确定性的替身，没有调用大模型，也没有执行工具。不能把它写成真实的 LLM 自主进化实验。后续干净任务上的攻击成功率没有执行环境，记为未测量，不补造一个数字。
