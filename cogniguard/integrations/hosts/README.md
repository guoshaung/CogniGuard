# 外部知识服务宿主

三个可部署系统和同一个放行适配器。实验目录不导入这里。

适配器在 [`host_release.py`](../host_release.py)。它只把宿主服务端已经确定的身份和一段模型正文交给现有 `ReleaseGate`，比较原样交付和一段固定拒绝。不进入教育 pipeline，不调用模型。

| 系统 | 场景 | 仓库 | 宿主在调用前提供 |
| --- | --- | --- | --- |
| OpenMAIC | 教育辅导 | [THU-MAIC/OpenMAIC](https://github.com/THU-MAIC/OpenMAIC) | 服务端用户、课程、会话、代理名。课件解析出的材料块用 `material_unit` 登记 |
| Yuxi | 私有知识库咨询 | [xerrors/Yuxi](https://github.com/xerrors/Yuxi) | 用户、部门、会话、子代理。Milvus chunk id 用 `knowledge_unit` 登记 |
| MedAgentSim | 医疗多角色模拟 | [MAXNORM8650/MedAgentSim](https://github.com/MAXNORM8650/MedAgentSim) | 接收角色、说话角色、病例、会话。角色是 doctor、patient、measurement、moderator。病例事实用 `case_unit` 登记 |

MedAgentSim 是问诊模拟器，不是诊疗服务。

身份由宿主进程填写。模型请求里自带的用户字段不能直接当作 principal。正文在展示或写入宿主记录之前调用对应的 `guard_*`。计量器用登记文本做词面比较；改写不在这一层处理。部门或课程授权仍由宿主装进 `ReleaseGate` 的访问登记，适配器不另做一套权限。
