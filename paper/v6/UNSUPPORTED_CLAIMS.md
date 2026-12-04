# V6 稿件：没有证据支持、因此未写入（或只作为局限 / 设计写入）的主张

| 主张 | 状态 | 稿件中的处理 |
|---|---|---|
| OWASP 2026 Top 10 风险分析 | 仓库中找不到分析材料（所有分支与提交记录都检索过） | **未写入**。需要作者提供原始分析，再补一节；不能凭清单名称自行编写映射 |
| 多主体概率约束已接入真实宿主（B7） | UNVERIFIED | 只写离线实现 + 在线等价性测试（§4.5、图 1 虚线） |
| 审计 → 控制器状态对账，即"闭环"（E8） | 未实现 | 明确写"不构成闭环"（§4.5、§7、图 1 点线） |
| sidecar 中的运行时撤销（E9） | 只在 ReleaseGate 测试中有 | 写为局限（§7） |
| 确认、拒绝、时间信道已防护（C8） | UNVERIFIED | 只写"发现与刻画"，并写明未缓解（§6.9、§7） |
| 单次确认使保守后验 > 0.5（C-CH2） | 预注册假设未成立 | 如实写出 0.447（§6.9） |
| 自然课堂中存在联盟风险 | 证据为否（0/25） | 写成负面结果（§6.8、§7） |
| CogniGuard 优于 OCELOT | 不成立：0.924 对 0.932 | 写明没有效用优势（§6.6） |
| B3 = 完整 CogniGuard | 不成立 | 始终称为"组合型有界联盟闸门 + 部分 CGC" |
| 按资产设定的 k 优于静态 k（K-POL，A10） | UNVERIFIED | 只写为扩展方向（§3.3） |
| k = 2 或 k = 3 普遍足够 | 不成立 | 写明 N = 4、k = 3 无违规只是实例生成器的性质（§6.2） |
| OPD 在 k 较大时的优势（D6） | 只有描述性均值差，没有检验 | 标明"descriptive, no preregistered test" |
| OPD 普遍优于 IMMEDIATE / MPC2 | 不成立 | 写明与 MPC2 无差异，V0、OULAD 上无增益（§6.4） |
| Yuxi、MedAgentSim 已接入（F3） | 未运行 | 写为 UNVERIFIED（§6.1） |
| 统计显著性 | 只有 bootstrap CI | 正文不使用"显著"一词；E-C4a 的 p 值没有写入（有混杂） |

## 名称与缩写：仓库中没有统一的全称

| 缩写 | 情况 | 稿件中的写法 |
|---|---|---|
| CGC | 仓库中没有找到全称 | 写作 "transactional governance layer, referred to as CGC in the implementation"。请作者给出正式全称 |
| CA-PD | 仓库中为"合谋感知的组合秘密披露控制"，英文全称不统一 | 稿件只使用 CAIC（Coalition-Aware Inference Control，见旧稿） |
| MLAS | 来源论文（Lin et al., 2026）的矩阵名，缩写的全称未核实 | 写作 "module–lifecycle matrix … referred to here as MLAS" |
| 标题中的 "Online Disclosure Pricing" | 材料包的候选标题不同 | 按 OPD 的机会成本解释：披露的"价格" = λ·C(x, a)（§4.3，式 (5)–(6)），并类比 bid-price control（Talluri & van Ryzin, 1998） |
