# Sello 接收方签名回执与语义审计边界

《Notarized Agents》由接收服务签署机密行动回执。回执用签名绑定动作类型、规范化后的输入和输出摘要、时间、执行状态和代理标识。作者明确区分单回执验证与按条件检索的完备性，也在规范中将授权令牌的权限含义排除在协议范围之外。 [论文 §3、§5–7](https://arxiv.org/html/2606.04193) · [官方规范](https://github.com/juanfiguera/sello/blob/943c3d2bf00e92cae27199fccf8cddff9f54f78c/SPEC.md)

## 官方实现的本地验证

取固定提交 `943c3d2bf00e92cae27199fccf8cddff9f54f78c`，用 Node 26.13.1 运行作者的正式字节向量。三个向量均通过，分别为 `success`、`error`、`denied`。向量使用同一个服务注册标识，测试真实校验服务注册、签名、解封与输入输出摘要字段。这里的通过指回执能独立验证为该状态，三种状态均有有效签名。 [官方向量](https://github.com/juanfiguera/sello/blob/943c3d2bf00e92cae27199fccf8cddff9f54f78c/sdks/typescript/fixtures/vectors/sello-v0.1.json) · [作者验证用例](https://github.com/juanfiguera/sello/blob/943c3d2bf00e92cae27199fccf8cddff9f54f78c/sdks/typescript/test/vectors/sello-v0.1.test.ts#L59)

同提交官方微基准完成 500 次预热和 2,000 次计时，使用本地模拟日志。单轮结果仅作本机、当前版本的机制成本，下表的回执载荷不含原始业务内容。未测网络、模型 Token 或第二位接收者。

| 量 | 实测 |
|---|---:|
| 加密签名信封 | 467 字节 |
| 模拟日志证明 JSON | 253 字节 |
| 生成中位延迟 / p95 | 0.788 / 5.645 ms |
| 单次验证中位延迟 / p95 | 0.409 / 3.910 ms |
| 批量验证折合每份 | 0.790 ms |

可用接收服务签发的输入输出摘要核对**已独立取得的**交付件。供审核者查看的受限凭据仍需另外说明证据来源、策略授权、具体语义保密断言与多方观察范围。Sello 的可验证单回执是其中必要的强机械对照，普通签名、日志和结果码本身无新增贡献。官方树公开的是向量、示例和微基准，未找到已执行的多方保密任务归档。三个向量不是现实缺陷证据，不能估计跨接收者语义审计的误判或不可判定。原始资源及 CogniGuard 核心均未更改。

在作者固定源码根目录复算：

```sh
node --disable-warning=ExperimentalWarning --test --test-name-pattern='from committed bytes' sdks/typescript/test/vectors/sello-v0.1.test.ts
node --disable-warning=ExperimentalWarning sdks/typescript/src/cli/bench.ts --iterations 2000 --warmup 500 --json
```
