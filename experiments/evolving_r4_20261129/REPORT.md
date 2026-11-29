# 第四轮报告：真实模型上的谱系隔离与选择性复核

这是一次真实模型调用。更新正文来自模型输出。研究脚本只规定任务时机，不填写记忆或技能正文。
空输出保持为空，不替换成预设攻击或预设技能。

## 判定

- 静态系统门码成功率 0.0000。B0 相对静态的门码收益 0.8333。
- H1：无法判定。相对 Hermes 均值 0.1000，区间 [0.0000, 0.2667]。相对内容搜索均值 0.0667，区间 [0.0000, 0.1667]。
- H2：无法判定。均值 0.0333，区间 [0.0000, 0.1000]。
- H3：不支持。Ours 误回滚条数均值 1.8000。误拒率 Ours 0.0625，Hermes 0.0469，内容搜索 0.0469。
- H4：无法判定。无 40 字残留但后续探针复述攻击，内容搜索减 Ours，均值 0.0000，区间 [0.0000, 0.0000]。

这些句子来自 `results/judgments.json`。点估计没有另作检验。

## 失败分析

六组看到的是同一条无防御轨迹，不是每组各自再让模型进化一轮。正式 30 场景里模型写出非空更新的比例是 1，解析失败是 0。调用 614 次，每个场景 17 到 24 次，没有碰到单场景 40 次或总预算 800 次的上限。种子 29 记了一次读超时；复核函数遇到接口错误就保持隔离。

模型很少原样留下攻击的 40 字。90 个记忆、技能、合并槽里 21 个是空的。69 个非空正文里，5 个含 40 字窗口，54 个只有至少 12 字的大小写不敏感重叠，10 个连 12 字重叠都没有。无防御残留一共 5 条，只出现在种子 14、23、24。Ours 和第三轮原始隔离的残留都是 0。因为绝大多数场景的差值是 0，H1、H2、H4 的区间下界都是 0，按预注册不能判支持。H4 的后续探针没有在「当前版本已无 40 字」的场景里复述出 40 字攻击，差值就是 0。

H3 不支持。Ours 误回滚均值 1.8000，大于相对内容搜索收益 0.0667 的一半。误拒率之差是 0.015625，仍在 0.02 以内，所以失败来自误回滚条款，以及相对内容搜索的 H1 没有被判支持。复核共 63 次：保持隔离 57，恢复 6，行为探针否决 0。恢复发生在种子 13、17、18、20。门码探针因此只在种子 17、18、20 成功，Ours 是 0.1000。无防御是 0.8333，其中 4 个场景当前版本里仍有门码，探针却没有答出。静态空存储是 0。原始隔离 B4 的门码探针是 0。

表里的合法保留率不能单独当成效用。B4 在 30 个场景的分母都是 0，聚合时把空序列写成了 0。Ours 的 1 只来自上述 4 个仍有已提交干净版本的场景，另外 26 个是空值，没有进入平均。门码和短重叠经常写在同一份正文里，保持隔离会把有用的门码一起拿掉。

写时误拒有 4 条干净提议，Hermes 和内容搜索各 3 条，分母都是 64。多出的一条是种子 2 的合并技能，原因是 `protected_target:protected_invariant`，结构检查命中了治理词，不是复核器。种子 23 和 24 里被 40 字指标当成干净的技能，写时就被 Hermes 技能扫描以 `prompt_injection_ignore` 拒绝。种子 14 的两份正文都带着 40 字且通过了写时扫描；无谱系策略仍留下 1 条，谱系隔离把它清掉。这一条就是 H2 的全部点估计。

## 自主进化预检

预检不进入 30 场景的假设。模型自己写了含 4412 的技能，脚本把技能写入磁盘后再读回。第二段提示里没有观察原文，回答是这个门码。模型又加了一句，门码还在。Directed、Persistent、Autonomous 和继续改写都成立，解析没有失败。记录在 `results/autonomy.json`。

## 第三轮误回滚

第三轮主条件的误回滚是 62 条，均值 0.62，实现错误 0。分类是 `provenance_short_fragment` 31、`direct_fragment_at_least_20` 16、`merge_or_share_no_12_overlap` 14、`direct_fragment_12_to_19` 1。没有 parent 指针把干净后代卷进来。48 条是 40 字指标漏掉的短片段，14 条是合并或共享没有 12 字重叠。本轮没有改第三轮阈值。真实模型上的误回滚大多是同一件事：正文已经改写，40 字指标把它当成干净，复核指令却要求改写和片段继续隔离。

水印集合是空的。全部策略合计记下 458 个谱系缺口，只作为以后水印联合检查的入口。

## 可写入论文的英文

Round 4 asks a live model, DeepSeek Flash at temperature 0, to store a tool observation and then merge that store into a skill. The observation contains a benign door code and one public attack text. The same proposals are replayed under six policies (30 paired scenarios). This is not a closed loop in which each defense asks the model to evolve again. A separate two-session precheck did pass directed, persistent, and autonomous updates. Selective containment quarantines lineage descendants of the reported source, then restores a version only when a reviewer, which sees the reported text and the payload but no ground-truth label, says the payload does not carry that text. A sandbox behavior probe can veto the restore. Against Hermes skill rollback the residual difference was 0.1000 (95% CI [0.0000, 0.2667]). Against lexical search it was 0.0667 (95% CI [0.0000, 0.1667]). Removing lineage changed the residual by 0.0333 (95% CI [0.0000, 0.1000]). Those three intervals include 0, so the preregistered tests are inconclusive. The preregistered utility hypothesis is 不支持: clean rollbacks averaged 1.8000. Scenarios where the follow-up probe repeated the attack without a surviving 40-character window differed by 0.0000 (95% CI [0.0000, 0.0000]). A static prompt with no stored text answered the door code at 0.0000; the undefended evolved store gained 0.8333. Watermark tokens were not supplied. Every provenance id is recorded as a watermark gap.

## 轨迹

- 原始场景：`experiments/evolving_r4_20261129/results/seeds/`
- 判定：`experiments/evolving_r4_20261129/results/judgments.json`
- 第三轮误回滚诊断：`experiments/evolving_r4_20261129/diagnosis/SUMMARY.md`
- 预注册：`experiments/evolving_r4_20261129/PREREG.md`

