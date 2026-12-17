# FREEZE_CHECKLIST：EduJoint 第一阶段冻结前提

日期：2026-12-17　对象：`PREREG_EDUJOINT_FINAL.md`（定稿，未冻结）

**分工：** 本清单由定稿子代理填写当前状态；**最终冻结哈希文件 `PREREG_EDUJOINT_FINAL.sha256` 由主会话核对后写入**，本目录目前没有该文件（因此 `run_phase1.py --formal` 会拒绝运行）。下文 §6 的 sha256 只是快照，用于核对冻结前是否又有改动，**不是冻结哈希**。

## 1. 冻结前提与当前状态

| # | 前提 | 当前状态 | 由谁 / 怎样核对 |
|---|---|---|---|
| 1 | **加速版已验证**：`experiments/v27/scale/SCALE_REPORT.md` 首行为 `VALIDATED: yes` | **待验证**：该文件在 2026-12-17 09:33 仍不存在（另一子代理正在验证）。若结论为 `no`，冻结版须改为 `--impl exact`（§5.3），并把 `algos_fast.py`、`exact_bland.py` 从哈希清单中移除或保留为未使用依赖 | 主会话读首行；`run_phase1.py --formal --impl fast` 也会自动核对 |
| 2 | **管线检查通过**（空跑 699990–699992） | **通过**（数值不报告）：fast 与 exact 各 12 个单位（A、A-NF 各 3 种子 × 2 τ），168 / 168 条记录；H0-pipe 全部通过（契约、不变式、SEQ ≡ M1、KM-v2 三元组 S4 = S5 = 0、阴性 / 阳性对照、精确质量守恒断言）；fast 与 exact 在 144 条方法记录与全部 `_pair` / `_unit` 标签上逐项相同；断点续跑测试（删除 3 条记录后续跑）结果与完整运行逐项相同；正式种子在无冻结文件时被拒绝；登记段外种子被拒绝 | `results/dryrun_{fast,exact}/analysis/h0_pipe.csv`、`SUMMARY.md`。**若冻结前 `algos_fast.py` 再有改动，须重跑空跑**（命令见 §4） |
| 3 | **种子段不重叠** | **已核（本轮）**：A 700000–700999、A-NF 701000–701499、空跑 699990–699992 与全部已用 / 禁用段不重叠（PREREG §3.2 的核查方法：全仓库 68,935 条区间 / 种子模式匹配，690000–799999 内无登记区间；.json / .jsonl / .csv 的 seed 字段除本轮空跑外无匹配） | 冻结时按 v24 PROTOCOL §3.1 三步法再核一次；**写入 `EXPERIMENT_REGISTRY.md` 需用户同意**（本轮未改） |
| 4 | **数据来源声明** | **已写**：PREREG 开头与 §1（模拟分布层；真实数据未接入；依赖真实数据的部分 R1–R10 不在本阶段）；运行器与分析脚本的输出均标注"模拟分布层" | 主会话通读 §1 |
| 5 | 用户决策 1–8 已写入且未改变 | 已写：§0 差异表第 1–10 行、§2.2、§3、§4、§6、§7.3、§8、§12 | 主会话逐条核对 |
| 6 | 依赖文件未被修改（只读 import） | v21 / v23 / v24 / v25 / v26 / v27 cases 的依赖文件在 git 中无改动（`git status` 干净）；`experiments/v27/scale/` 为未跟踪目录（另一子代理工作中） | 冻结时重算 §6 哈希 |
| 7 | 环境锁定 | Python 3.13.18、scipy 1.18.0、numpy 2.4.4（`.project/.venv-langgraph`） | 冻结文件中写明 |
| 8 | 原始轨迹目录 | `/Users/MBP/Exp/CogniGuard/.project/raw_v27/` 已创建（含 `dryrun_fast/`、`dryrun_exact/`，可删） | — |
| 9 | 正式运行授权 | 未授权；冻结与正式运行都需用户确认 | 用户 |

## 2. 冻结时主会话要做的事

1. 读 `SCALE_REPORT.md` 首行；决定 `--impl fast` 或 `exact`，必要时在 PREREG §5.3 / §10.3 写明（冻结前改，改后重算哈希）。
2. 若 `algos_fast.py` / `exact_bland.py` 自本清单快照后有改动：重跑空跑（§4），确认 H0-pipe 通过。
3. 三步法再核种子段；征得用户同意后在 `EXPERIMENT_REGISTRY.md` 登记 700000–701499 与空跑 699990–699992。
4. 计算 §5 清单的 `shasum -a 256`，写入 `experiments/v27/prereg/PREREG_EDUJOINT_FINAL.sha256`（路径相对 worktree 根目录；格式 `<hash>  <path>`，`run_phase1.py` 按此格式核对）。
5. 提交一次（需用户授权）；运行前后各核对一次哈希。

## 3. 不允许的事

- 不得在冻结后根据空跑或任何中间结果改判据、种子段、方法、聚合规则、平局规则、分析脚本。
- 不得把空跑数值写入任何报告。
- 不得用正式种子做调试；`--max-units` 只用于空跑。

## 4. 空跑命令（worktree 根目录）

```
rm -rf experiments/v27/prereg/results/dryrun_* /Users/MBP/Exp/CogniGuard/.project/raw_v27/dryrun_*
PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/prereg/run_phase1.py --dry-run --workers 2
PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/prereg/run_phase1.py --dry-run --workers 2 --impl exact
/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/prereg/analyze_phase1.py --tag dryrun_fast
/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/prereg/analyze_phase1.py --tag dryrun_exact
```
（本轮墙钟：fast 约 15 s，exact 约 77 s，2 进程。）

## 5. 冻结哈希应覆盖的文件（运行时实际导入的全部仓库内模块 + 预注册文档）

运行器实际导入的仓库内模块由 `sys.modules` 枚举得到（一次 MOD 运行 + D3-S）。

## 6. sha256 快照（2026-12-17 09:33，非冻结哈希）

| sha256 | 文件 |
|---|---|
| b299dab694e07567873e8d47900b4114445e0b24823524beb7841327dc543b0e | experiments/v27/prereg/PREREG_EDUJOINT_FINAL.md |
| 077103724837aac25dbbd3193ad3e859b50a77699a8079db1c7d3e299666d9c3 | experiments/v27/prereg/run_phase1.py |
| 96ecebb89388e39eb24a477c7fa17b2ce851422168c1f6b35d2310fb80e41b8f | experiments/v27/prereg/analyze_phase1.py |
| e3e85fe9eda9f03342bf47d346ae14eb3489389d8f7d1517a7822eb30f754dd8 | experiments/v27/prereg/power_final.py |
| 3946a7f685a149436d29422df1f2d0f48a28623e1287c2061dd01c41cb702a12 | experiments/v27/prereg/power_final.json |
| 56122ddd0ff07bfc89cce83f6ff8fd9dd5a3e3534e4a22519743dd009a8cf529 | experiments/v27/scale/algos_fast.py（**验证中，可能变化**） |
| 54cac0d40c1fbb9f2cd21db774c30368175e2e0444519882dbdc9d41534552e3 | experiments/v27/scale/exact_bland.py（**验证中，可能变化**） |
| 8fcce4ddd79095e8456af16bae823950ec6a1ccdf1f16b21c566bd12f7990742 | experiments/v26_algo/impl/algos.py |
| e0753537170fd3bcb469853b2fde886103383cc0a691c375706ba33d278a8c14 | experiments/v26_algo/impl/ALGORITHM.md |
| 5f3621ec423ca0f96eb67202075f454038a70e4adeac1e82f7ee0406361b74ae | experiments/v27/cases/recheck_labels.py |
| f30e977039b4b9fb951afbe489663fc372c643b7f31e3994593b65527f9e1efe | experiments/v25_edujoint/proto/gen.py |
| 41013645e823984d1ba5a62a5212643b931f1e456913ee978789312a6fc72ad8 | experiments/v25_edujoint/proto/methods.py |
| 6db99dcfe6548e4ab2912762f25ba871d42089a12d1fc55761d03928d94316c3 | experiments/v25_edujoint/proto/assets_exec.py |
| beaad167ff751f1b33df1c65c0c3afbaa3cab3399ecd0e8676806dd48e835b8f | experiments/v24_lock_prereg/semantics/km2.py |
| 9826d296ed595631093db799427d22941b3e2a78508f4f183663db45820b815f | experiments/v24_lock_prereg/semantics/zerocost.py |
| f44ee6a0a2537f6317ea57e6ecab75cc0a00fd64974cfabb273661f57174f930 | experiments/v23_core_question/fusion_risks/fengine.py |
| 3575da5bc17187f9bfcf81430f00dfeb92d384198094b998522ce270a7eaea0c | experiments/v23_core_question/fusion_risks/exact_lp.py |
| 4d6083b12ca2b4f079a12a2414a6cb3c9e35469e8e265982b67048115a03ffa4 | experiments/v21_closure/closure_run.py |
| 809c15f19aad22120ffe1bae692d28becd6c8287b47ad00d5616114e85a559ab | cogniguard/__init__.py |
| 6f6c7efad50cdf7b37c89035b9e139f16b95ab748de08df90258fe956f61d1a7 | cogniguard/governance/__init__.py |
| e1392bbd415ff2d255f305d3d66a61e255f3baa89a341c077cdff857b4fad313 | cogniguard/governance/audit.py |
| 1e4362487d3abbde59468f20258156d84443eb5f69f80cbc9fc2661836213b76 | cogniguard/governance/capability.py |
| 4b498720eb9bffade5c52d9791f883d5711ee64e8914ca7af96c36a122b0ea11 | cogniguard/governance/evidence.py |
| 43756495c895de1ce8eab3bf11a84e79f210a119b5664aac020f647d3109bbd1 | cogniguard/governance/lifecycle.py |
| 81a0ff7fb79cce411284d42bfb636cea131c1a405949f3a9f664d334395b496e | cogniguard/governance/reconstruction.py |
| 94861dce36f97786249f730f3269b661263f0a06b84228e3f455740fe1619a19 | cogniguard/governance/targets.py |
| 848c8bbd63f41b8a54c88f9dcefa45489fc5cb4b30e816e866b0e2f65b0cba61 | cogniguard/governance/trust.py |

另建议一并哈希（不被导入，但定义了口径或数据）：`experiments/v27/cases/RECHECK_AND_D3.md`、`experiments/v26_algo/prereg/PREREG_DRAFT_V26.md`、`experiments/v25_edujoint/metrics/METRICS.md`、`experiments/v25_edujoint/data/DATA_SOURCE.md`。
