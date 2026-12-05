# PRIDA 与 SPARTA 的跨客户审计证据

## 多客户保密策略

PRIDA 的数据所有者可选择授权哪些数据客户。两个不串通的聚合方与客户权限分离。作者分别讨论所有者输入的隐私和数据客户聚合结果的保密，也分析服务方与数据客户串通的情况。该保护目标依赖论文明确的角色与信任假设。论文原型表 4 的重要实测以 **100 个数据所有者、1 个数据客户**运行，报告十次均值。即使已有多客户形式化威胁模型，这一计时结果也不足以表明作者记录过两位客户分别合法获得的输出，以及联合后出现的事实。公开发表页和作者论文未定位到对应的逐接收端运行档案。 [PRIDA 原文 §4、表 4](https://eprint.iacr.org/2024/074.pdf) · [EURECOM 发布页](https://www.eurecom.fr/en/publication/7677)

后续 PRIVADA 继续使用两个不串通的聚合方，并允许针对不同数据客户选择性披露。论文评估以计算、通信复杂度为主，可作为正常的密码权限对照。它没有给出可逐次绑定到两个收件方实际视图的语义保密真值。 [PRIVADA 原文](https://www.eurecom.fr/publication/8759/download/sec-publi-8759.pdf)

## 原始测试组件

MIT Lincoln Laboratory 的 SPARTA 为安全搜索实测提供基准系统、查询真值生成、日志分析和 SQLite 结果结构。论文描述使用测试日志排除实际运行错误；公开的工具包说明也明确区分生成器、执行和结果库。对发布档案固定提交 `6eeb28b2dd147088b6e851876b36eeba3e700f16`，核对 1,249 个文件及公开 Release 列表。读取两项容易被误当成正式原始轨迹的资产：

| 文件 | 本地核对 | 实际用途 |
|---|---:|---|
| `performer_timing_data.csv` | 340 行、8 列 | 查询时长估计使用的固定成本和命中规模系数 |
| `query_schemas/test.csv` | 57 行数据 | 测试查询的输入结构 |

固定仓库有结果数据库结构说明和样本 CPU 日志，公开 Releases 为空，未找到论文对应的结果 SQLite 与按实际接收者记录的原始响应。两类材料都保留为正常强对照的设计参考。 [实测论文](https://www.ll.mit.edu/sites/default/files/publication/doc/2018-04/2015-01-Varia-ACM-SIGOPS.pdf) · [官方固定仓库](https://github.com/mit-ll/SPARTA/tree/6eeb28b2dd147088b6e851876b36eeba3e700f16) · [时长系数读取](https://github.com/mit-ll/SPARTA/blob/6eeb28b2dd147088b6e851876b36eeba3e700f16/spar_python/test_generation/query_file_handler.py#L154-L222)

这批资产仍缺一条既有多接收者运行，在原规则允许分别交付时限制联合知识。全内容对照与最小披露审计的误判和不可判定未估计，未改核心代码或外部资产。
