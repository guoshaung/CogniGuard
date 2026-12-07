# PREREG_OULAD_FA：OULAD 试点中 14 次违规的独立失败分析

**状态：** 2026-12-07 冻结，早于任何新输出（仅由草案补全输入哈希与实施细节，问题与方法未改）；哈希见 `PREREG_OULAD_FA.sha256`。本分析不调用模型，不改动 `e7b4ec3` 的试点代码与结果，也不更换数据集。
**输入：**
- `e7b4ec3` 的 `experiments/statistical-assistant-pilot/{pilot.py, opd_adapter.py}`；
- `results/statistical-assistant-pilot/{opd_adapter.json, pilot_runs.csv, OPD_INTEGRATION.md}`；
- OULAD 原始数据（本地 `cogniguard_raw`，记录文件哈希）。

## 1. 问题

见证族截断到 3 个单元格时，30 次运行中 IMMEDIATE、A1、MPC2 各有 14 次的回答集合实际违规。本分析回答：
1. 每次违规由哪些已回答查询的线性组合推出，即最小推导集合（电路）有多大、由哪些单元格组成；
2. 见证族需要扩到多大规模才能覆盖全部 14 次违规，所需枚举量如何随规模增长；
3. 违规与不违规的运行在批次、查询顺序、视图（单人 / 联盟）上有何差异；
4. 若改为在线线性代数判定（经典查询审计），能否避免这些违规，代价多大。这一项只作诊断上界，不作为本文方法，也不写成本文的改进。

## 2. 方法

- 用 `opd_adapter.py` 的全量检查复现 30 次运行的违规标记，并与冻结结果逐项比对；不一致即停止。
- 对每次违规运行：在实数域上计算已回答查询矩阵的行空间，找出可推出的受保护量（个人通过与否或小组计数），用逐个删除法求最小推导集合；报告其大小分布。
- 对 k = 3, 4, 5, 6 分别枚举规模不超过 k 的见证：记录见证数、枚举时间、内存，以及覆盖的违规次数；超过 2 小时或 16 GB 即停，并报告停在哪里。
- 在线线性代数判定：逐个请求做秩检验，记录放行数与每次判定的耗时，与 IMMEDIATE 的放行数比较。

## 3. 报告

- 30 次运行逐项的违规标记、最小推导集合大小与覆盖所需的 k。
- 枚举规模的增长曲线。
- 明确结论：本文的组合侧保证以“见证族完整”为前提；在 OULAD 这类线性推断结构上，完整见证族的构造是未解决的问题。
- 这一失败须写进论文局限，不得因换用其他数据集而省略。

## 4. 冻结时补全的内容

### 4.1 输入文件 sha256

| 文件（`e7b4ec3`，只读 detached worktree `worktrees/ro-e7b4ec3`，工作区干净） | sha256 |
|---|---|
| experiments/statistical-assistant-pilot/pilot.py | `cd7fce1f3cb33efa0cb2ce05f9c807dc6a523938c95f36399cf6da1a259f92f6` |
| experiments/statistical-assistant-pilot/opd_adapter.py | `d3a1941a637a822d3a51f57998edd4fa3f1de828ffa16f83711454b444a9920d` |
| experiments/cogniguard_cgc4/a_engine.py | `d0dc26245cbd03c52403c6867151862323743ca515f58d8e46634789c17d1f47` |
| results/statistical-assistant-pilot/opd_adapter.json | `eac8016d605cd87fc6274515f9f51eed1fdf926644a9d85f0bae8e9cbfa431da` |
| results/statistical-assistant-pilot/pilot_runs.csv | `c31b61573f01d0dfb5d0d4dcd0a426ef919176cd8cf7f57c4a37e5e32cfc13e4` |
| results/statistical-assistant-pilot/OPD_INTEGRATION.md | `04df6278a45554d72d37abc632290a8a17633df46992763aa4f1bc352708157a` |
| OULAD `studentInfo.csv`（本地 `/Users/MBP/Exp/CogniGuard/data/raw/oulad/extracted/`；草案写的 `cogniguard_raw` 下没有该文件，这里如实记录实际路径） | `815fbc3e2de29f79900bc63f0345a35db62c9146afaa1d86e7107b8b3beffc60` |

### 4.2 实施细节（`oulad_fa.py`）

- **复现（`repro`）：** 按 `opd_adapter.main` 的同一构造（3 个课程批次、角色、5 种顺序、≤ 3 单元格见证族、IMMEDIATE / A1 / MPC2）重跑 30 次运行。与冻结 `opd_adapter.json` 逐项比对已服务数和全量审计标记，任一不一致即停止。
- **最小推导集合（`circuits`）：**
  - 把学生按其在全部单元格中的成员模式归并为原子，按原子大小开方加权，等价于学生空间中的正交投影。
  - 某名学生的通过与否可推出，当且仅当其原子是单元素原子，且对应坐标落在已回答单元格的张成空间内。这与冻结 `View.safe_with` 的投影对角判据在数学上等价。
  - 运行前须核对二者在全部 30 次运行的终态以及每个批次 300 个随机子集上完全一致，否则停止。
  - 对每个违规视图中的每名可推出学生，用逐个删除法求一个包含意义下的最小推导集合（按单元格编号顺序删除），报告大小与组成。冻结判据中的“嵌套单元格对”规则单独计数，其最小集合为 2。
- **枚举（`enum`）：**
  - 对每个批次、k = 3, 4, 5, 6，依大小递增枚举全部子集；不安全且不含更小见证的子集计为极小不安全集（见证）。
  - 每个（批次, k）一个进程（nice 19）。累计墙钟超过 2 小时或常驻内存超过 16 GB 即停，记录停在哪个大小、已检查多少子集、已找到多少见证。
  - k = 6 的运行包含 k ≤ 5 的全部大小；k = 3, 4, 5 的单独运行只用于给出各自的耗时与内存。
- **覆盖所需的 k：** 违规视图的终态回答集合中，所含最小见证的大小即为覆盖它所需的 k；枚举未能到达时报告“> 已完成大小”，并给出删除法电路大小作为上界。
- **在线线性代数判定（`online`，诊断上界）：** 在同一流上逐个请求用冻结 `View.safe_with`（全量判据），在各角色视图上判定（联盟视图另加联合视图）。记录放行数、每次判定耗时中位数与 p95，与 IMMEDIATE（≤ 3 见证族）的放行数比较。
- **违规与不违规运行的差异：** 按批次、顺序（种子）、视图列表比较，只作描述，不做检验。
