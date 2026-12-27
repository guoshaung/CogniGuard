# V47 标准业务实例接口（预留，不在本轮构造教育案例）

另一个 Claude 独立构造的商业教育诊断/个性化辅导案例，可直接输出 JSON 并转换为 V41 `Instance`：

必需字段：
- `worlds`: 有限世界列表；每个世界含 `prior`（Fraction/字符串分数）、`knowledge_state`（答案键/专家解析/误解映射条目）、`privacy_state`（未公开历史考试表现/掌握状态）、角色私有变量。
- `roles`: 角色列表（测评/辅导/教研/协调器等）；每个角色 `private_units`（仅该角色可读）。
- `authorized_shared_history`: 每个时间步的授权交接消息类型、发送角色、可见角色矩阵；内部交接必须显式标记 `attacker_visible=false`。
- `attacker_visible`: 外部攻击者可见的最终输出/公开成绩/课堂输出；可包含多用户/跨轮观察的联盟视图。
- `candidates`: 固定候选菜单（真实回答 R、降级/替代 D、拒绝 X），每世界真实性与输出内容；所有方法共用。
- `utility`: 与候选/世界相关的效用函数；另给 `task_success` 客观业务成功条件（如最终报告交付、学习干预完成）。
- `knowledge_assets`: 目标原子/见证及版本；至少支持 `('tgt', asset_id, value)` 与结构规则 `rules`；诊断—干预映射条目应作为受保护资产或其等价见证结构。
- `privacy_attribute`: 未公开个人属性映射；`tau`、`theta`、`lambda`、`kappa`、候选先验集合 `candidate_priors`。
- `protocol`: `fixed_request_sequence`、每轮输出数量（当前为 1 个真实回答）、允许的公共历史范围、角色局部可测性键定义。

V47 适配器要求：
1. `Instance` 可构造后，V41 `certify` 与 V47 `LocalPlanningEngine`/`RobustLocalEngine` 直接消费；
2. 多角色跨选项请求默认不启用世界级并集 LP，除非协议声明所有选项属于同一发送角色（或显式多消息联合输出扩展）；
3. 内部授权历史只进入发送者局部键/认证，不自动进入外部攻击者视图；攻击者视图必须由 `attacker_visible` 单独声明并纳入后验；
4. 严禁把真实数据中不存在的公共广播伪装成公共历史；若无公共历史，`Sequential Local Greedy == Independent Local` 是预期结果而非缺陷。
