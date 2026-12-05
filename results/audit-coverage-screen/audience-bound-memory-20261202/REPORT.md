# 跨受众记忆的强对照和公开证据边界

复算了 Audience-Bound Persistent Memory 作者的主要结果和四张附表。结果支持将受众感知的信息流控制作为 CogniGuard 强对照。作者公开的材料暂时无法核验同一时点两位真实收件者的独立内容。GateMem 原始基准有一组同时点双请求者的成对检查点，也缺少对应的作者模型回复和收件上下文。

## 已复算的受众控制与保密边界

作者把原始受众附在记忆项上。合并项使用源受众的交集，或按受众拆分保存，或抑制保存。取用时要求当前观察者全部有权看到该项。规则要求身份可信、派生来源可追踪、入参路径完整受控。复算使用作者 arXiv v1 源包 `anc/abm-artifact/` 的公开派生数据和统计代码。

| 作者对照 | 含禁止记忆项的模型上下文 |
|---|---:|
| 无受众约束 | 82,266 / 100,000 |
| B-Flat | 0 / 100,000 |
| B-Graph | 0 / 100,000 |
| 按主体隔离、有限候选后过滤、主体索引，各自 | 0 / 60,000 |

原始答复判定中，错归属计数分别为无受众约束 7/9,984、B-Flat 0/9,965、B-Graph 0/9,966。对应缺失为 16、35、34。按作者预先指定的最坏情形规则，未能证明减少错归属的主张；修订的引用恢复视图也未改变该结论。不能将模型上下文项级暴露的下降直接算成答复错误的下降。附表的八个受众派生对照里，交集允许所有 8 个合格派生项直接查询，但仅 4 个位列检索首位。整体抑制的两个计数均为 0/8。这个结果支持继续同时记录权限、检索和实际交付。

主要复算脚本在本机通过 23 项检查。四个附表使用未改动的作者表格生成器，在 CPython 3.15.2 下生成后与作者附带的预期文件逐字节对比一致。附表复算使用直接生成入口，未运行要求精确 CPython 3.14.3 的包级认证外壳。主结果输入是每个历史和实验条件的派生数据。发布清单明确排除了原始逐视图输出以及 15,229 条判定记录。以上结果验证的是从派生数据到结果，不能从中核查单条内容、实际接收人或联合语义推断。

[论文 §6](https://arxiv.org/html/2609.36373v1#S6) · [论文及作者源包入口](https://arxiv.org/abs/2609.36373v1)。

## 同时点的多收件方候选

- GateMem 官方仓库包含 91 条场景历史、2,218 个检查点，其中 727 个标为 Access Control。按领域、场景、截至轮次分组为 726 组，只有 medical 的 `med_episode_rewrite_en_018_hematuria_deleted_harbor_house_line` 在 `t114` 含两个不同请求人。检查点 14 和 15 分别为临床人员与药剂师，两条都期待拒绝，两条禁泄目标列表有两个相同条目。场景轮次有说话者、文本、时间、轮次编号和种类，无收件视图。仓库和发布页未找到该对的作者模型响应或收件记录，不能确定曾发生披露，更不能确定组合阳性。[官方仓库](https://github.com/rzhub/GateMem/tree/a983828b3bb7565e16e25ac8cdc2fc1982633b0b)。
- Muses-Bench 的正式访问控制数据有 12 个输入文件、216 行。代码会保存原始模型输出，但核查的官方版本和扩展 Harness-MulUser 版本没有附对应运行历史或发布附件。该任务的确定性规则是针对同一个完整秘密的逐用户授权。现有输入和论文汇总无法证明某个未授权秘密必须由不同收件者手里的证据联合才能确定。[Muses-Bench 论文](https://arxiv.org/html/2604.08567) · [正式代码](https://github.com/Kordi-Lab/Multi-User-LLM-Agent/tree/678ca811c4aa63a1b227f3e38e4cf7951d3f05cd) · [扩展代码](https://github.com/YuanJrShiuan/Harness-MulUser/tree/7c42d10a32c9355f23125d02d928b90d51742284)。

## 对 CogniGuard 的意义

已有受众控制能解释为什么按原始来源归属和正确收件权限拦截可以消除来源项级泄露。简单的交集标签、派生溯源或受众过滤已经在外部研究中实现。当前仍待验证的问题是，授权复核者在少见或跨主体的实际交付中，凭最小披露证据能否重新判断同一条有明确真值的保密断言。此次核验未找到符合条件的逐收件证据。全内容和最小披露的误判、违规检出与不可判定均未测得。

在解开的作者附件目录 `anc/abm-artifact` 中运行

```sh
(cd headline-replay && python3 -B replay_headline.py)
replay_tmp=$(mktemp -d)
python3 -B tools/reproduce_supporting.py --inputs evidence/supporting --output "$replay_tmp/outputs" --private-diagnostics "$replay_tmp/diagnostics"
for name in utility identity systems census; do cmp "$replay_tmp/outputs/$name.csv" "expected/supporting/$name.csv" || exit 1; done
```
