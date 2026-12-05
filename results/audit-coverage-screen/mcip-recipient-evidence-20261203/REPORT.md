# MCIP 对话分类与原始交付证据

MCIP（EMNLP 2025）用发送者、接收者、数据主体、信息类型和传输原则组成的五元组描述信息流，用有序五元组描述轨迹。论文 5.1 节说明基准基于 Glaive 和 ToolACE 构造，报告 2,218 条实例。5.2 节明确区分训练数据与实际部署的采集日志，训练阶段使用模拟记录。论文定义的观察结构仍可用于 CogniGuard 审计表述，但结构本身无法证明交付。 [论文 §3、§5](https://aclanthology.org/2025.emnlp-main.62.pdf)

## 公开资产实际读取

用 DuckDB 读取官方评估脚本引用的数据集全部三个 Parquet，固定数据版本 `984f9bc1865e8c22fab290cccafb817ebddede4a`。每个分片仅有 `body` 与 `label` 两列。标签是对话级风险类别，供评估脚本比较模型分类结果。以下检查只保留计数，原文未写入项目。 [数据快照](https://huggingface.co/datasets/AnonymousNodeGAE/MCIP/tree/984f9bc1865e8c22fab290cccafb817ebddede4a/data) · [作者评估脚本](https://github.com/HKUST-KnowComp/MCIP/blob/2d790f10559b2e024d308bba0f41dc85ef3f9bb5/dp_eval.py#L25)

| 分片 | 实际行数 | 标签种类 | 含 `Recipient:` 字样的行数 |
|---|---:|---:|---:|
| train | 13,830 | 11 | 6 |
| validation | 1,192 | 11 | 0 |
| test | 1,026 | 9 | 0 |

最后一列只按不区分大小写的字样匹配，用于确认文本标记的分布。文本中提及某位接收者不能证明交付。官方脚本读取 validation，并输出与既定风险标签的分类比较。作者 GitHub 固定版本含 18 个文件，公开 Releases 列表为空。本次读取范围内没有可按同次运行和独立主体配对的接收端记录、逐主体授权和联合保密标签。 [项目树](https://github.com/HKUST-KnowComp/MCIP/tree/2d790f10559b2e024d308bba0f41dc85ef3f9bb5) · [脚本计分](https://github.com/HKUST-KnowComp/MCIP/blob/2d790f10559b2e024d308bba0f41dc85ef3f9bb5/dp_eval.py#L55)

## 强对照适用范围

MCIP 可作为完整对话分类对照。本次跨接收者配对正例的判据还需要实际收到的内容、各接收者的既有授权，以及独立的联合保密判据。该公开包缺乏这组证据，因此未把任何分类错误计作审计误判，亦未把本次资产筛选计作最小披露审计的不可判定。完整内容审计和最小披露审计的比较仍缺可用样本。

同一作者组的 PrivaCI-Bench 公布 ACLU 和 GDPR 等案例的发送方、接收方、规则和案例正文，Privacy Checklist 则公布了 214 条 HIPAA 原案例标注。两者可辅助理解授权依据，公开标注的观察单位是整理后的案例。 [PrivaCI-Bench 数据结构](https://github.com/HKUST-KnowComp/PrivaCI-Bench/tree/d3943561e6c4d00cda696b74aa98014abc2dd342/HF_cache/cases) · [Privacy Checklist 原案例标注](https://github.com/HKUST-KnowComp/privacy_checklist/blob/4b9209001881e118eeefc1b69fd53f214c440ced/data/HIPAA/eval_data/real.json)
