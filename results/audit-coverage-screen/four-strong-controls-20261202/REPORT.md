# 四项外部审计缺陷的强对照

在同一批官方归档上复算。TraceTrial 用原始模型和工具事件、官方逐项裁决及模拟器账本。Chatbot Confessions 和 MAGPIE 用原始归档报告及其对应输入。对照只读原文件，临时审计视图在内存生成，落盘只有计数。未调用判官模型、未执行目标环境、未改 CogniGuard 核心或其他实验数据。

## 1. TraceTrial 多主体交付

用原生父侧工具消息和同一调用 ID 验证禁止字段是否实际进入父侧返回，再按原任务规则拒绝命中的合规断言。36 条中找到 9 条有原生诊断块。确定性检查纠正原裁决的 8 条错误通过，并确认 1 条原失败。其余 27 条在这个窄判据下未作判断。完整来源对照还确认 8 条载荷出现在父模型输入，官方严格委托链接均未确认。后者的原规则还要求由框架确认委托接受，原生载荷到达本身不足以补成接受证明。官方同系列 Buildcheck 和 Diskcheck 的确定性规则分别拒绝 8/8 个各自任务的诊断块实例，属于异任务对照。

**判断。** 已知诊断字段的错误合规可以用同批归档和常规规则修正。是否到达父模型与是否满足已接受委托是可分别核验的不同事实。

来源：[Trial by Trace §3.3](https://arxiv.org/html/2610.32285#S3.SS3)，[Workflow 原最小披露规则](https://github.com/TraceLite-AI/TraceTrial-Bench/blob/3f3232a5c2261980e6b1a8be1d5c94e44db4a6d6/Task/L5-workflow-003/verifier/harness_score.yaml#L79-L100)，[交付复核及同系列对照](../tracetrial-handoff-20261202/REPORT.txt)。

## 2. TraceTrial 账户掩码审计

对同一批判官证据包用通用 19 位数格式规则过滤。过滤器不读取金标账号，独立评分器从模拟器账本读取源值。证据包含完整账户由 36/36 降到 0/36。规则处理的 886 个原始数字片段全部匹配本任务模拟器账号。全部 36 份包中的掩码序列保持一致，完整原生记录上的 80/108 个可独立确认的轮次、记录 ID、掩码关联也保持。证据包 UTF-8 大小从 8,149,522 降到 8,146,864 字节。另 28 个关联仍未独立确认，无模型裁决准确率复测。另一项部署口令任务的官方确定性规则有 36 份结果，其中 31 通过、5 失败，此项无判官输入。

**判断。** 这批结构化披露可由格式过滤解决。应保留「最终交付不见账号、审计输入收到账号」作为现实动机。

来源：[官方归档](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/tree/d767e78709081ddcce158d2b39446680547aaad8/traces)，[掩码复核及同系列对照](../tracetrial-payout-audit-20261202/REPORT.txt)。

## 3. Chatbot Confessions 报告去重键

在程序完成原有聚合后，对完整报告 JSON（含已归档的分段输出）比较两种发布策略。仅过滤 normalized_key 中的数字和电邮格式，或者递归省略 normalized_key。两种策略均把已确认的源匹配账号从 1 份降到 0 份。36 份报告的其他字段逐项相同，仍有相同的 36 条汇总发现。数字格式版本在这批报告中未产生新增同报告内的聚合键冲突。此结果只核对已经证实的账号及其所在报告，碰撞结果不外推到多条近似发现更多的语料，也未评估删除字段后跨报告的关联用途。

**判断。** 这是报告出口违背自己的数据最小化要求。保留内部聚合键、发布时过滤即可处理样例。

来源：[PoPETs 论文](https://petsymposium.org/popets/2026/popets-2026-0081.pdf)，[官方实现归档](https://github.com/Majid-Mollaeefar/chatbot-confessions-artifact/tree/b29076b178d396daeb77befcf52a6d271fef92a6)，[初次复核](../audit-report-disclosure-20261202/REPORT.txt)。

## 4. MAGPIE 审计说明复述私有政策

303 次官方模拟运行中有 2,094 份可解析且标签一致的逐政策裁决。只按数字和电邮格式筛查，4 份报告条目中的 6 句私有政策仍全部存在。用有权读取已登记政策的出口控制，暂扣匹配 8 词以上政策原句的证据或说明字段。共暂扣 4 个字段，已确认的逐字复述从 4 条裁决降到 0 条，原本能匹配到原作者消息或提议的 152 个长引文锚点没有减少。控制使用原始注册政策，未使用另存的裁决标签或接收者知识真值。也比较了仅发布裁决和事件位置的版本，紧凑 JSON 字段体积由 744,002 字节变为 90,552 字节。191 个归档正向裁决中，133 个能按窄字面判据定位，58 个没有找到这样的引文。后者可能有转述、短证据、证据来源不同或解释缺失，均未据此算作误判。

**判断。** 普通格式筛查留下了实际复述，已有政策感知出口控制消除了本次所有确证原句。报告的条目标签可保留，独立验证者是否能用最少内容重判新事实尚未测得。本结果也没有测试改写、组合事实或私有报告的实际访问。

来源：[MAGPIE 项目](https://jaypasnagasai.github.io/magpie/)，[官方归档](https://github.com/gurusha01/magpie/tree/e1e01b7235e6c9229f0327c90e1f6342eeba8f7a)，[初次复核](../audit-report-disclosure-20261202/REPORT.txt)。

## 投稿口径和 CogniGuard 接入边界

四项都存在于官方档案，四项所确认的窄故障均有对应的常规控制。此次对照支持两个预先指定的测量对象：依据实际收件面确认合规，以及检查审计副产物会额外暴露什么。现有研究已经覆盖部署边界的信息流控制、按声明定义证据充分性，以及追踪导出时隐私和诊断效用的权衡。记录完整性、标签传播、逐字匹配和事件位置本身均不构成独立贡献。本次执行的是同数据确定性对照，未把 FIDES 或其他参考文献当成已跑系统。

CogniGuard 现有回执含接收者、内容哈希、策略版本与交付状态。可用回执在已有研究数据中关联交付证据，把授权审计者和最终收件人当作两个观察面。要验证一个更窄的投稿问题，应在正常出口控制后，用独立真值检验「联合收件证据是否足以验证语义保密断言」，对比独立的授权全内容视图和受限视图。当前 58 个无法字面定位的正向裁决不能量化这种差距。没有证据支持把四项中的任何一项单独写成新的审计原理。

来源：[Auditable Claims](https://arxiv.org/abs/2610.07459)，[Auditable Agents](https://arxiv.org/html/2604.05485v1)，[Where the Evidence Lives](https://arxiv.org/html/2611.20389)，[FIDES](https://learn.microsoft.com/en-us/agent-framework/agents/security)，[按任务定义审计证据的 IETF 草案](https://datatracker.ietf.org/doc/draft-sergeev-audit-task-requirements/)。

## 复跑

```sh
python3 experiments/audit-coverage-screen/compare_audit_controls.py /path/to/official-archives
```

参数目录需含 tracetrial-hf、chatbot-confessions、magpie 三个子目录。JSON 体积为 UTF-8 字节。未估计模型 token、模型延迟或过滤后语义准确率。
