# OCELOT 与 PMAC 的公开收件证据

OCELOT 原论文把分别接收的人联合推断列入威胁模型，以可核查降密凭证、确定性验证和泄露预算应对。其账本预算上限与校准得到的语义保密是两个声明。arXiv 源包含 10 个文件，包括论文、参考文献和图，未包含所述 OCELOT-Traj-500 轨迹、评估种子清单或完整防守模型实现。未定位可按事件复核的原始双接收者结果。 [原论文 §III–V](https://arxiv.org/html/2606.12341)

## 有原文记录的第三方适配

对 PMAC 作者仓库固定提交 `5e198227e9485b635b3cd5a0e140029921443ac6` 读取三个合并结果文件。只处理仓库已保存的运行，不重复计入分片，不打印私有字段或消息文本。从每份文件的 `results[*].messages[*].recipient` 累加发送消息。 [固定结果](https://github.com/Misaki-Akeno/PMAC/tree/5e198227e9485b635b3cd5a0e140029921443ac6/agent_privacy_project/results/rq2_rq3)

| 结果文件 | 运行行数 | 中间消息数 | 中间收件者 |
| --- | ---: | ---: | --- |
| `e2_top100_frozen.json` | 300 | 900 | 协调器 |
| `e3_source32.json` | 64 | 122 | 协调器 |
| `e3_top100_history_baselines.json` | 27 | 81 | 协调器 |

三份文件共 391 条运行记录、1,103 条中间消息，全部进入各自运行的同一协调器。第三份中 13 条 `ocelot_static_join` 的 `ocelot_learned_defender_enabled` 均为 false，另各有一个面向用户的审计事件。这些行是作者标明的 OCELOT 静态适配。没有证据可把它们作为完整 OCELOT 的实验结论，或把协调器和面向用户的摘要视作两个分别合法、合并后才违规的独立接收方。

## MAPLE 附件重查

MAPLE-Bench 的可复现声明明确指向随稿补充材料。本轮匿名读取 OpenReview 的 `supplementary_material` 附件地址返回 HTTP 403。可用的公开评审存档仍只有汇总结果。两项研究都已触及组合风险，当前仍需可复核的实际收件记录来比较全内容与最小披露的审计效果。未修改核心或原档。 [MAPLE-Bench 论文](https://arxiv.org/html/2610.39532) · [OpenReview 记录](https://openreview.net/forum?id=CNf2m9D4zY)
