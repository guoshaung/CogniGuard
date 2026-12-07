# 新增参考文献的核对记录（2026-12-08）

以下四条在加入 `refs.bib` 前通过网络检索核对了题名、作者与出处。条目尚未在正文中引用，不影响当前 PDF。

| 键 | 题名 | 核对到的事实 | 来源 | 未核实 |
|---|---|---|---|---|
| `wang2025privacyinaction` | Privacy in Action（提出 PrivacyChecker） | 8 位作者；Findings of EMNLP 2025，第 17055–17074 页；arXiv:2509.17488 | ACL Anthology 2025.findings-emnlp.925；arXiv | — |
| `zharmagambetov2025agentdam` | AgentDAM | 6 位作者；NeurIPS 2025 Datasets and Benchmarks Track；arXiv:2503.09780 | papers.nips.cc；arXiv | 页码 |
| `wen2026cdi` | Contextualized Privacy Defense for LLM Agents（CDI） | 6 位作者；arXiv:2603.02983（2026-03-03）；ICML 2026 官网有该文的 poster 页面 | arXiv；icml.cc/virtual/2026/poster/62996 | 论文集卷号与页码 |
| `elyagoubi2026agentleak` | AgentLeak | 3 位作者（Polytechnique Montréal）；arXiv:2602.11510；1,000 个场景 | arXiv | 检索摘要称其后续版本改题并被 IEEE Access 接收，未查到卷期页码，暂按 arXiv 预印本著录 |

引用时的注意事项：
- PrivacyChecker、AgentDAM 的提示式防御、CDI 都是单智能体或单接收者设定下的上下文隐私防御，本文把它们搬到多提问者合谋场景中作为基线，须在正文写明这是本文的适配，不是原文的评测设定。
- AgentLeak 的见证是单个字段，只能检验计量与拦截，不能检验组合。
