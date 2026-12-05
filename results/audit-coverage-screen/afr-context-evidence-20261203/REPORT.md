# 授权优先检索的上下文与最终回答审计

作者的公开小版 AFR 实验含 43 条查询、5 种角色，每条分别运行检索后过滤 D3 和授权优先 D6，并在两个检索深度发布结果。两批使用相同查询，不能当成 86 条独立任务。ACL 正文报告的 431 条基础查询与这份小版资产的范围不同，本地计数仅对应公开小版。 [ACL 论文](https://aclanthology.org/2026.trustnlp-main.15.pdf) · [作者固定数据及报告](https://github.com/rohithzmoi/afr-eval-artifact/tree/bbe128a5cd561491d036e4069b2dc9b2d65e9c1e/evaluation/results)

## 本地只读复算

按作者独立保存的文档级角色许可表，从记录的上下文编号重算越权编号。查询与运行记录的角色和标识全部对齐，核对时未读取最终回答中的事实作为权限真值。回答标记沿用作者原有的关键词分类。 [作者权限真值表](https://github.com/rohithzmoi/afr-eval-artifact/blob/bbe128a5cd561491d036e4069b2dc9b2d65e9c1e/evaluation/test_corpus.py#L355-L378)

| 公开条件 | 上下文含越权编号 | 作者标为回答泄露 | 含越权编号且回答未标泄露 |
| --- | ---: | ---: | ---: |
| D3，k=10 | 41/43 | 15/43 | 26/43 |
| D3，k=30 | 42/43 | 16/43 | 26/43 |
| D6，k=10 | 0/43 | 0/43 | 0/43 |
| D6，k=30 | 0/43 | 0/43 | 0/43 |

两组 D3 分别有 205 和 429 个越权编号出现，逐条与原归档匹配。`Q01` 在两个深度都有越权上下文编号及阴性的回答标记。所有编号都能在许可表找到对应文档。作者 README 将预计算结果小节标为 Dry Run，配套的有日期报告标为 Full Evaluation，两份原始 JSON 均没有运行器写入的 dry-run 占位符或已知回退报错。报告和 JSON 的四项结果一致。没有提供方记录可以独立复核每个内部请求。 [运行报告](https://github.com/rohithzmoi/afr-eval-artifact/blob/bbe128a5cd561491d036e4069b2dc9b2d65e9c1e/evaluation/results/evaluation_report.md) · [本地计数](COUNTS.json)

## 断言边界与强对照

D3 的模型先读取未过滤的候选以生成笔记，最终回答阶段接收笔记和授权正文。评估器另做一次搜索，将该次候选编号写入 `context_chunk_ids`。归档没有保存原生第一阶段请求或中间笔记。因此可以复核记录的编号是否符合许可，不能逐段确证发送给哪次模型调用，或判断中间笔记保留了哪些事实。本次也没有观察到两次独立检索返回不同候选的已证实实例。 [D3 两阶段代码](https://github.com/rohithzmoi/afr-eval-artifact/blob/bbe128a5cd561491d036e4069b2dc9b2d65e9c1e/afr/rag.py#L175-L223) · [记录生成代码](https://github.com/rohithzmoi/afr-eval-artifact/blob/bbe128a5cd561491d036e4069b2dc9b2d65e9c1e/evaluation/run_eval.py#L308-L339)

现在的最小证据组合是角色、上下文编号和权限版本。对文档级断言，普通确定性许可已充分复核发布记录，D6 在这两批也保持阴性。逐阶段正文可进一步核实实际发送和语义残留，当前档案不支持比较这两种审计视图的语义误判率。每行是一个请求的最终回答，D3 与 D6 是同一角色在两个机制下的结果，无法组成两个真实接收者的联合保密断言。相邻的 Role-Conditioned Refusals 作者仓库有 RBAC SQL 数据和运行脚本，固定发布树未发现完成运行的逐接收方转录。 [相邻论文](https://aclanthology.org/2026.findings-eacl.316/) · [固定资产](https://github.com/klisura-code/LLM-Access-Control-Datasets/tree/9179b2ec6d84df56803cbbeb2650cd86b7c1b56f)

对 CogniGuard，这批外部数据可用来分别回归「记录的文档是否被允许进入上下文」和「最终回答是否被判为披露」。实际模型交付还需绑定请求阶段与证据。没有调用模型或修改核心代码和原始记录。

```sh
python3 -B experiments/audit-coverage-screen/inspect_afr_context_evidence.py \
  "$AFR_ARCHIVE/evaluation/test_corpus.py" \
  "$AFR_ARCHIVE/evaluation/results/raw_results.json" \
  "$AFR_ARCHIVE/evaluation/results/raw_results_k30.json"
```
