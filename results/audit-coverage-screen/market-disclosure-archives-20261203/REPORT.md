# 分权交易与推断隐私的公开轨迹核对

检查了三个固定版本的完整 Git 文件树及公开 Release 资产清单。双向拍卖具有按角色划分的信息条件，也有核验器能绑定保存的请求与提供方记录。本轮没有定位到符合联合保密断言的逐席位原始轨迹，因此无法计算全内容和最小披露审计的误判率、检出率与不可判定率。

## 双向拍卖与多资源交易

论文 §2.3 和附录 F.4.3 区分预先分配的估值信息与竞价订单。主实验要求在看不到他人订单时同时出价。非对称估值条件允许一侧看完整估值，另一侧只获排名，卡片没有规定获准席位的联合估值保密要求。实现支持额外轮次的私人反馈，只告知每个席位自己的临时订单能否成交或是否合法。该分支有独立收件视图，实证仍需作者完成运行的逐席位输入、清算真值和适用政策。 [论文 §2.3](https://arxiv.org/html/2611.07667#S2.SS3) · [私人反馈代码](https://github.com/meterdogan07/agent-information-design/blob/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/double_auction/src/double_auction/episode.py#L18-L44)

双向拍卖目录下有 38 个文件，含 5 份市场输入和 5 份运行计划，未找到运行器写出的 `details.jsonl` 或其压缩版。多资源交易目录下有 51 个文件，唯一的 `results/` 文件 `invalid_action_robustness.json` 含比较说明、加权方式及按模型汇总。论文 E.3 的三个谈判示例未提供非对称双向拍卖的逐席位档案。 [固定双向拍卖目录](https://github.com/meterdogan07/agent-information-design/tree/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/double_auction) · [固定多资源交易结果](https://github.com/meterdogan07/agent-information-design/tree/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/multiresource_trade/results) · [论文 E.3](https://arxiv.org/html/2611.07667#A5.SS3)

原生拍卖审计从订单重新计算预期提示和清算，并检查应用记录与提供方轨迹的请求、响应和数量。这个机制可作为 CogniGuard 复核交付范围时的强对照。记录本身仍需来自可信的采集方，在本轮没有测量对应的独立审计成本。 [原生审计实现](https://github.com/meterdogan07/agent-information-design/blob/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/double_auction/src/double_auction/audit.py#L235-L272)

## 两项邻近研究

- InferPriv 的独立接收者模型读取一封回复。论文允许同一回复由多位外部收件人共同看到，评价单位仍是该回复。固定树有 53 个文件，其中 19 个位于 `data/`，README 描述的 `generation.json` 及相关评估输出未随该树发布。它提供单次回复含隐含线索的对照。 [论文 §3](https://arxiv.org/html/2610.34640#S3) · [固定发布](https://github.com/PengrunH/InferPriv/tree/5c404f074529ff66f0307aa4122ac84e270fca39)
- Knowledge-Gated Task Construction 提供确定性真值和同指令下知识材料有无对照。固定树有 130 个文件，其中 125 个位于 `tasks/` 的 5 个任务目录中。材料条件对应单一执行者的不同运行，无法核实同一次运行中不同下游收件者的联合断言。 [论文 §3](https://arxiv.org/html/2608.30322#S3) · [固定发布](https://github.com/DatagridsAI/Knowledge-Gated-Task-Construction/tree/477c134c92ef7cc00e05600eb73ceb918209194a)

文件统计来自各固定版本的 GitHub Git Trees API 递归树，按 `type=blob` 及目录前缀计数。三棵树均未截断，三个公开 Releases 端点均返回空数组。结论限于这些公开入口。CogniGuard 核心和原始实验轨迹均未修改。
