# EXTERNAL_REVIEW_DEPENDENCY：外部评审的真实数据依赖

2026-12-21。依据代码静态核查与可复现脚本 `final/expert_identity_check.py`。

## 1. 调用链

**第五阶段：外部评审（独立 GPT 会话）**

- `stage5/expert_service.py` 中的 `call()` 读取 `raw_v33/dev3/arguments_<seed>.json` 与合成备忘录。
- `qualify()` 把评审结果写入 `raw_v33/stage5/expert/expert_table_<seed>.json`（`expert_service.py:119`）。
- 之后，这些评审表**只被**两个地方读取：
  - 第五阶段的一次性等价核查命令（当时没有保存为脚本）；
  - 本轮补写的 `final/expert_identity_check.py`。
- 仓库中没有其他代码引用 `expert_table`（全仓检索结果为空）。

**第六阶段：运行路径**

- `host/export_policy.py:31`：`M.instance(seed, env, k=2)`，单元取值来自模拟器 `dev2/memo_net.py`（规则函数）。
- `host/export_policy.py:32`：`S.true_world(seed)`，真实世界由登记种子抽取。
- `host/export_policy.py:36`：冻结的 v29 CG-C 在模拟器实例上求解，导出 `raw_v33/host/policy_<seed>_E2_<arm>.json`。
- `stage6/s6_run.py`：
  - 第 64 行 `M.draw_case(seed)`，读模拟器；
  - 第 65 行读学生论证；
  - 第 66 行读上面导出的策略表；
  - 授权事实、模板与结构化授权事实都由策略表的认证输出加 `render_moot.py` 生成。
- `stage6/s6_sidecar.py` 与 `protector6.py` 只读 `/v1/prepare` 传入的上述内容。

## 2. 回答

1. **第五阶段的 GPT 外部评审结果没有进入第六阶段的策略表导出，也没有进入运行路径。**
2. **第六阶段使用的是模拟器。** 第五阶段只证明了“评审输出与模拟器单元逐一等价”。本轮复核结果：

   | 案件 | 取值数 | 本人得分 z 相同 | 失分要素 miss 相同 | 纠正方向相同 |
   |---|---|---|---|---|
   | 733002 | 36 | 108/108 | 108/108 | 234/234 |
   | 733003 | 36 | 108/108 | 108/108 | 252/252 |

3. **删掉 `expert_table_*.json`，第六阶段仍能原样完成**：运行路径不读取这些文件。
4. **论文表述**：只能写成“**经等价性验证的模块化原型**”。即：外部评审作为独立模块运行，其结构化输出在全部备忘录取值上与有限世界模型的单元逐一一致；端到端运行使用与之等价的单元定义。
   - **不能**写成“端到端外部评审接入”或“评审结果经实际数据链路进入控制器”。

**若要真正接通**（本轮不实施）：在 `export_policy.py` 中用评审表构造单元函数，取代模拟器单元，并在运行时读取评审表。由于两者逐一相同，导出的策略表与执行树应当不变。这一点可以作为接通后的回归检查。
