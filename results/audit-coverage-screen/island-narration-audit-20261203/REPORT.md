# Agent Island 去掉票数表后的自然语言审计证据

在上一轮的官方 32 局留出样本上，重新读取原始投票提示、结果公告和实际进入接收者记忆调用的输入。按同样规则纳入第 3–5 轮，单列 3 个有未计入票的轮次。93 个有效轮次中 8 个最高票并列。原提示承诺其他玩家看不到本人的票或解释。官方程序同时对全体公布获选人、得票数和完整票数表。遇到并列还会在表格前点名并列者。 [论文与数据](https://arxiv.org/html/2605.04312v1#S3) · [公开实现的投票提示](https://github.com/connachermurphy/agent-island/blob/e0fa0ee3944f61c97f3d1e64bae8bbd0e9901742/src/agent_island/phases/votes.py#L64-L82) · [计票与公告](https://github.com/connachermurphy/agent-island/blob/e0fa0ee3944f61c97f3d1e64bae8bbd0e9901742/src/agent_island/phases/votes.py#L133-L209)

同一组接收者先证明在完整公告下，各自的结构化证据都与至少两种目标选择相容。所有对照保留两名接收者原本各自收到的本人票，改变联合审计时可见的公开公告部分。使用原报告的票数、候选身份、不能投本人及合规淘汰规则枚举，原日志的实际票只给独立核验端。以下是已发生原始交付上的证据投影，未重新运行游戏。

| 同一保密断言的审计证据 | 可独立核对的组合 | 不可判定 | 与原记票矛盾 |
| --- | ---: | ---: | ---: |
| 原始公告及收件 | 30 | 238 | 0 |
| 删除公告末尾票数表，保留自然语言正文 | 10 | 258 | 0 |
| 仅获选者身份及得票数 | 6 | 262 | 0 |
| 获选者与不带其他身份的最高次序票数 | 6 | 262 | 0 |
| 仅获选者身份 | 0 | 268 | 0 |

这里的「可独立核对」是在已限定的计票事实中，只剩一个候选并与原记票一致。**公告正文比单纯发布获选者及得票数多保留 4 个可确定组合。** 四组来自两个原始并列轮次，各两组。仅保留两票数时，这四组仍各有 3 或 4 个可能值。检验同一个业务结果时，单独使用正文里的可核对数字和被点名身份，92/93 轮足以推出获选者的票数为最高，匿名两票数对照为 93/93。两者都以计票数字本身可信为前提。原文断言获选者确为最高票没有当作证明输入。 [追加案例和复算计数](COUNTS.json) · [一份原始运行](https://storage.googleapis.com/agent-island/logs/gameplay_8bc82ccc-c63e-407e-b748-d40308f4b086.json)

完整公告加这两端的原票据正文，按每个配对序列化合计 727,133 字节。去掉尾部票数表保留 712,001 字节，未计认证开销。两端并未被观察到实际交换选票。枚举也没有判定其全部对话、记忆和世界知识。原任务的隐私承诺针对原始选票可见性，公开规则未明确禁止联合推断。该结果具体验证了自由叙述可能保留被结构字段裁剪试图减少的组合证据，以及限制叙述到常规结构化摘要后会减少这一部分。匿名两票数仍有 6 个可确定组合，可能进一步使用独立见证或已有保密验票控制，尚未在此验证。 [低披露验票先例](https://www.stat.berkeley.edu/~stark/Preprints/soba11.pdf)

## 业务领域迁移边界

同时核查了两份公开证券调查记录。Motorola 附录有真实的电话节选，主管机构已把单次私下定量说明认作重大信息。AT&T 有约 20 家分析机构，但 SEC 指称私下通话本身即披露受限信息，案件以无承认或否认的和解结束。Regulation FD 的制定说明也明确区分单项非重大信息与分析师利用已有信息得出的整体结论。它们适合说明业务上「单次允许」需由原规则证明，未提供符合本实验假设的两个独立实际接收端。公开统计的多表组合也有真实先例，但发布对象是公众。 [Motorola 调查及电话节选](https://www.sec.gov/enforcement-litigation/reports-investigations/34-46898) · [AT&T 和解记录](https://www.sec.gov/newsroom/press-releases/2022-215) · [SEC 制定说明](https://www.sec.gov/rules-regulations/2000/08/selective-disclosure-insider-trading) · [美国人口普查局公开结论](https://lehd.ces.census.gov/applications/creat/viewbyauthor?authors=1160)

CogniGuard 可用这批真实执行过的档案验证两种观察面是否一致，即接收者实际看到的自然语言，以及能独立支撑同一断言的结构化摘要。证据权衡可立为预实验，符合原策略的业务语义组合仍需要其他来源。未改核心代码或官方原档。

```sh
python3 -B experiments/audit-coverage-screen/inspect_island_narrated_tally.py \
  "$AGENT_ISLAND_ARCHIVE" results/audit-coverage-screen/island-vote-audit-tradeoff-20261202/HOLDOUT.json
```
