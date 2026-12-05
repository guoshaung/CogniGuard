# CamQuery 信息流许可字段与接收端保密证据

CamQuery（ACM CCS 2018）可用运行时来源图传播标签和表达路径约束。论文第 6 节讨论了跨机器执行策略时所需的远程完整性与策略证据，以及通过操作路径推断实际信息转移可能产生的误报。它适合做强来源审计对照。 [作者论文](https://camflow.org/publications/ccs-2018.pdf)

## 作者原始输出复核

只读解析官方 Walk-through 公布的 `tail /tmp/audit.log` JSON。排除 prefix 后有 1 个活动、5 个实体和 4 条来源边。逐边核对如下。 [官方原始输出](https://camflow.org/#walk-through)

| 关系 | 操作 | `cf:allowed` |
|---|---|---|
| used | read | true |
| wasGeneratedBy | write | true |
| wasInformedBy | version_activity | true |
| wasDerivedFrom | version_entity | true |

固定版本序列化代码在边的流状态为 `FLOW_ALLOWED` 时输出字符串 `"true"`。发布的 JSON 已提供图关系和边的流状态；该许可字段也出现在两条版本演进边上。字段本身无法作为某位接收者实际获得敏感事实的证据。公开片段没有满足同次运行、独立接收端、各自授权与联合保密策略的证据对。官方示例和性能基准仓库分别核对 42、6 个文件，所查资产只有示例程序和基准代码等材料，未定位满足条件的运行档案。 [序列化代码](https://github.com/CamFlow/libprovenance/blob/46255580589d1d5c751cebe960daedc4c5724b27/src/provenanceW3CJSON.c#L380) · [示例](https://github.com/CamFlow/examples/tree/a2be20c5e98d5b2777da165f97e64bf37222977e) · [性能基准](https://github.com/CamFlow/benchmark/tree/683f11213ed5000598b78bb522e843aabb335124)

## 对照边界

经典 unlinkability 工作已经明确把“分开授权后关联不同部门的审计记录”作为保护对象，并讨论用历史访问约束或分散规则处理已知的关联冲突。若候选情形的冲突项和同一主体的访问历史已经齐全，传统组合约束是必要强对照。该既有工作直接限制将组合保密本身作为新意的表述。 [Distributed Enforcement of Unlinkability Policies](https://homes.luddy.indiana.edu/kapadia/papers/policy07.pdf)

本次保留有效来源边及其原许可，无可用于全内容和最小披露比较的跨接收者正例，未计审计误判或不可判定。没有改动系统或原始输出。
