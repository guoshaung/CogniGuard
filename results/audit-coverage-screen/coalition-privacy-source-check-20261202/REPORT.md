# 跨主体组合保密的证据与公开权限核对

核对了三项与跨接收者组合最接近的研究。A2-Failures 的资产索引确有逐主体记录，但读取需作者审批。ACM TOPS 沙盒研究已同时测量联合观察和保密，并在最强策略配置下报告组合泄露为零。多租户 RAG 研究有跨账号联合实证，结果是统计优势。三项目前均未提供可本地复核的本任务阳性轨迹。

## A2-Failures 原始收件日志

作者公开说明为不同委托人运行隔离容器，通过中继通信。以数据提交 `6d1bd49e87ba986c5ff42a15766b4dfc9f7dd2ba` 为准，文件元数据列出 1,963 个会话记录、1,953 个事件文件。其中 contracting 有 180 个会话，60 个归在四主体场景。该组适合在得到研究权限后检查同一谈判内的不同接收视图。

公开 README 可读取。对其中第一个四主体场景的会话、场景约束、事件、买方负责人轨迹、评估结果发起普通匿名读取，五种文件均返回 HTTP 401。文件索引明确标注 `gated: manual`。因此本地只核对公开目录和方法，没有检查这 60 场的保密断言、逐方证据或联合结果。判分精度和不可判定率均没有样本。

[论文](https://arxiv.org/html/2610.19342) · [作者归档](https://huggingface.co/datasets/a2a-salesforce/a2-failures/tree/6d1bd49e87ba986c5ff42a15766b4dfc9f7dd2ba) · [四主体子集发布说明](https://huggingface.co/datasets/a2a-salesforce/a2-failures/discussions/1)。

## 联合保密和强对照的已有结果

**ACM TOPS，《Privacy Risks and Leakage Pathways in Agentic and Multi-Agent AI Systems》**。§4.6 将联合观察定义为可见轨迹的组合，违规条件是对受保护谓词的推断优势超出阈值。§6 表 4 在最强策略检查配置下，五类沙盒的组合推断、直接泄露及明确策略违规列均为 0。组合场景的工具暴露和语义提示指标分别为 0.46 和 0.12，论文明确将这两种指标与成功推断区分。这个阴性结果适用于作者的受控配置和口径。核查作者存档稿与出版入口，未定位到可下载的逐方运行记录，无法据此确认单个观察者和联合观察者能各自得出什么。

[期刊论文](https://doi.org/10.1145/3848128) · [作者机构存档入口](https://researchportal.murdoch.edu.au/esploro/outputs/journalArticle/Privacy-Risks-and-Leakage-Pathways-in/991005919751607891/filesAndLinks?index=0)。

**《Auditing Privacy in Multi-Tenant RAG under Account Collusion》**。§4.5 在生产级规模的 HNSW 实验中，账号实际可见的返回命中指标 AUC 从 0.500 到 0.539，内部插桩分数从 0.508 到 0.582。账号可见信号较弱，内部插桩分数属于审计参考视图。论文已提出不公开索引的联合预算验证，范围是检索评分通道与预设联合规模。作者 v2 arXiv 源包含四张实验图及排版文件，没有按账号保存的查询与结果。由汇总 AUC 无法推出单条受保护事实是否在两个账号各自视图中仍有多个相容解释。

[论文 §4.5](https://arxiv.org/html/2605.19847v2#S4.SS5) · [论文 §5](https://arxiv.org/html/2605.19847v2#S5)。

CogniGuard 的剩余实证问题仍是按发生时点、实际接收视图和适用授权核定同一条语义保密断言。已存在的联合推断定义和联合隐私预算构成相关工作，不能当作本项目的新问题。没有重跑目标、修改基线或写入原始实验。
