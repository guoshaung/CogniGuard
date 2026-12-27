# V48 真实教育应用实例接口（预留，不在 V47 构造）

等待另一 Claude 独立构造真实商业教育平台案例（专家诊断与个性化辅导）。实例 JSON 语义与 V47 `INSTANCE_INTERFACE_V47.md` 一致，V48 适配层需要提供：

- `worlds`/`prior`（Fraction 字符串）、`knowledge_assets`（目标原子/见证/诊断—干预条目）、`privacy_attribute`（未公开历史考试表现/掌握状态）；
- `roles`、`private_units`、`authorized_shared_history`（内部交接；`attacker_visible=false`）、`attacker_visible` 外部观察（可含多用户合并与跨轮前缀）；
- 固定 `candidates`（真实回答 R/降级 D/替代/拒绝 X）、`utility`、`task_success`、`protocol`（固定请求序列、每轮一个真实回答）；
- `candidate_priors`（有限多先验）与审计用 `out_of_set_prior`（可选）。

接口约定：
1. 适配为 V41 `Instance` 后直接调用 V47 `make_v47_engine` / V41 精确认证；
2. 内部授权历史不进入外部攻击者视图；若协议没有公共广播，不得把内部/接收者私有消息当作公共历史；
3. 多角色跨选项请求不得直接使用世界级 V42 并集 LP 冒充角色局部策略；如支持同一轮多消息联合输出，需在协议层显式声明并扩展；
4. 当前 V47 的局部约束是在每个请求者信息集 G 内按发送者角色等价类恒定，跨 G 的严格发送者局部一致性尚未强制（见 V47 审计），V48 真实案例需明确该权限或扩展全局局部策略接口。
