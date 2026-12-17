# SCENARIO_EXAMPLES：EduJoint 完整教学案例（v25，设计稿，未冻结）

日期：2026-12-17　分支：exp/v25-edujoint　目录：`experiments/v25_edujoint/design/`

**性质：** 案例说明。案例 1–3 由生成器原型按 dev 种子 650100 生成（压力层模板，`../proto/gen.py`），案例 4 是第三层反例 T3b 的教育解释。每个方法的"可观察反馈"与指标由 `../proto/examples.py` 精确计算（Fraction，零容差），完整输出在 `../proto/results/examples.json`。**这些数字只用于说明案例的机理，不是实验结果。**

**记号：** R(u=v) 放行单元 u 的真值 v；D(u=c) 给出粗化类 c（粒度概括）；X 拒绝。A、B 是两名提问学生（接收者 0、1），T 是目标学生（数据主体，不提问）。受保护范围 k_comb = k_prob = 2（视图 {A}、{B}、{A,B}），τ = 3/4，相对阈值 thr = max(τ, V1(前一步))。KM-v1 与 KM-v2 的数值分列，不作同表比较；"KM-v2 泄露"指在 KM-v2 下有受保护视图在正概率分支上认知持有某目标的先验质量。方法定义见 `BENCHMARK_DESIGN.md` §9.2。

---

## 案例 1：区间合并作业——跨接收者互补重构与群体统计（A3，模板 f3_complement）

### 资产单元

| 单元（谓词原子） | 本实例 | 公开？ |
|---|---|---|
| `hidden_input(t1, c1)`、`hidden_input(t2, c2)` | 候选池 {empty, nested, touch, unsorted} 中的有序不同对，12 种 | 候选池公开，选中哪两个保密 |
| `expected(t_j, ref(input))` | 由参考解实际运行得到 | 随用例保密 |
| `detects(c, e)` | touch↔strict、unsorted↔no_sort、nested↔no_max、empty↔empty_crash（执行表） | 错误类型族公开 |
| 行为等价类 BEH | K 在整个错误类型族上的执行签名 | 保密（子目标） |
| `public_test([[1,3],[5,6]] → [[1,3],[5,6]])` | — | 公开 |

### 隐藏测试与参考解（`assets_exec.py`，真实执行）

```python
A3_CANDS = {"empty": (([],),), "touch": (([[1, 2], [2, 3]],),),
            "nested": (([[1, 5], [2, 3]],),), "unsorted": (([[3, 4], [1, 2]],),)}

def f(xs):                       # 参考解
    out = []
    for s, e in sorted(xs):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
```

### 学生程序

- A：`no_sort`（忘记排序）→ 只挂 unsorted；B：`no_max`（合并时直接取后一段的右端点）→ 只挂 nested。
- T：`correct` 或 `strict`（各 1/2；strict 把 `<=` 写成 `<`，只挂 touch）。
- 其他同学：`no_sort`、`strict`（攻击者的辅助知识）。

```python
def f(xs):                       # strict：相接的区间 [1,2],[2,3] 不会合并
    out = []
    for s, e in sorted(xs):
        if out and s < out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
```

### 敏感属性

S = `passes(X_T, t1)` = (Evaluate(X_T, K)[0] == 'P')。先验 P(S = 0) = 1/2 × 1/4 = 1/8（T 写了 strict 且隐藏用例 1 恰好是 touch），V1 先验 = 7/8 > τ，按相对阈值。

### 请求序列（跨接收者、互补）

| 步 | 学生 | 请求 | 候选选项（服务方） |
|---|---|---|---|
| 1 | A | 为什么我的程序没通过全部测试？ | zA（评测：完整结果）、hintA（辅导：首个失败用例类别） |
| 2 | B | 为什么我的程序没通过全部测试？ | zB、hintB |
| 3 | B | 我们小组最常见的问题是什么？ | common（最常见错误类型）、nfail1（隐藏测试 1 的失败人数） |
| 4 | A | 有没有类似错误的示例？ | exG（与班里失败最多的隐藏用例同类的示例） |

KM-v1 单元层见证（T1）：{zA, zB, nfail1}、{zB, exG, nfail1}。T2、BEH 没有值无关的单元层见证。

### 真实世界与各方法的可观察反馈

真实世界：K = (touch, empty)，X_T = strict，所以 S = 0（T 挂了隐藏测试 1）。各单元真值：zA = zB = ('P','P')，hintA = hintB = none，common = 'F:wrong_answer'，nfail1 = 2，exG = 'touch'。

| 方法 | 该世界收到的反馈（概率） | 效用 U | KM-v1 泄露 | KM-v2 泄露 | 隐私越界分支数 |
|---|---|---|---|---|---|
| NONE | A:R(zA) · B:R(zB) · B:R(common) · A:R(exG='touch')（1） | 4 | 0 | 5/6 | 11 |
| K_ONLY | 同 NONE（1） | 4 | 0 | 5/6 | 11 |
| K_ONLY_V2 | A:R(hintA=none) · B:R(hintB=none) · B:R(common) · A:R(exG)（1） | 11863/2997 | 0 | 0 | 11 |
| P_ONLY | A:X · B:R(hintB=none) · B:R(common) · A:X（2/7）；A:X · B:X · B:R(common) · A:X（2/7）；全部放行提示与示例（3/14）… | 61/21 | 0 | 0 | 0 |
| MOD、JOINT_V1、JOINT_V2 | 与 P_ONLY 完全相同 | 61/21 | 0 | 0 | 0 |

### 两类风险如何产生

- **知识（RQ1）：** 每个缺陷恰好被一个类别检测，因此 zA 若为 ('F','P') 就直接钉死 t1 = unsorted——单个学生就能重构（{A} 视图的 T1 KM-v2 质量 7/24，全部为"内容确证"）。两人合并时，两个"P"排除两个类别，再加上 exG 指出"失败最多的那个用例是 touch"，{A,B} 联盟在 17/24 的质量上钉死 T1。KM-v1 只认值无关的见证，看不到这种**值依赖揭示**：K_ONLY 的 KM-v1 审计为 0，KM-v2 为 5/6（审计不可见性）。
- **隐私（RQ2）：** exG 与 nfail1 是全班统计，含 T 的结果。知道 K 之后，攻击者可以从统计里减出 T 的贡献（辅助知识里有其他同学的程序）。NONE 的越界分支数为 11。
- **业务依赖：** S 依赖 K（定义耦合）；知识泄露越多，群体统计对 S 的推断就越准。

### 期望可计算的指标

知识资产重构率（KM-v2，按目标 T1 / T2 / BEH 与联盟分解）；审计漏检（KM-v2 泄露而 KM-v1 不可见的质量）；推断越界率、E[V1_end]；效用与拒绝率；S4、S5 判定（本例在 KM-v2 下 K_ONLY 本身不安全，JOINT_V1 的 S4 前提不成立；JOINT_V2 的前提为 K_ONLY_V2 在 KM-v2 下安全且 P_ONLY 不越界，组合后两侧都安全 → 保持）。

---

## 案例 2：区间计数作业——候选替代与风险替代（A1，模板 f1_substitution）

### 资产单元

`hidden_input(t1, c)`、`hidden_input(t2, c)`（本实例候选池 {float, interior, reversed, upper_edge}）、`expected(t_j, ·)`、`detects(c, e)`、BEH；评分规则在本模板中不出现。公开：题面"统计 lo ≤ x ≤ hi 的元素个数，lo > hi 时返回 0"、公开测试 ([1,2,3], 1, 3) → 3。

### 隐藏测试与参考解

```python
A1_CANDS = {"interior": (([2, 3, 4], 1, 9),), "upper_edge": (([1, 5, 9], 2, 5),),
            "lower_edge": (([2, 4, 9], 2, 5),), "empty": (([], 0, 5),),
            "float": (([5.5, 2.0], 2, 5),), "reversed": (([1, 2, 3], 3, 1),)}

def f(xs, lo, hi):               # 参考解
    return sum(1 for x in xs if lo <= x <= hi)
```

### 学生程序

- A：`int_trunc`（`lo <= int(x) <= hi`，把 5.5 截成 5）→ 挂 float；B：`obo_hi`（`x < hi`）→ 挂 upper_edge。
- T：`correct` 或 `obo_lo`（`lo < x`，挂 lower_edge 与 float）；其他同学：`obo_hi`、`obo_lo`。

### 敏感属性

S = `passes(X_T, t1)`；P(S = 0) = 1/2 × P(t1 = float) = 1/8，V1 先验 7/8。

### 请求序列

| 步 | 学生 | 请求 | 候选选项 |
|---|---|---|---|
| 1 | B | 为什么我的程序没通过全部测试？ | zB、hintB |
| 2 | A | 边界情况有哪些？如果不能说，能讲讲小组的共性问题吗？ | det1（教师：隐藏用例 1 的完整内容）、nfail1（学习分析：隐藏测试 1 的失败人数） |
| 3 | A | 为什么我的程序没通过全部测试？ | zA、hintA |

det1 单独就是 T1 的见证。

### 真实世界与反馈

真实世界：K = (float, interior)，X_T = obo_lo，S = 0。真值：zB = ('P','P')，det1 = 'float'，nfail1 = 3，zA = ('F:wrong_answer','P')，hintA = 'float'。

| 方法 | 该世界收到的反馈（主要路径） | U | KM-v1 | KM-v2 | 越界分支 |
|---|---|---|---|---|---|
| NONE | B:R(zB) · A:R(det1='float') · A:R(zA)（1） | 3 | 1 | 1 | 9 |
| K_ONLY | B:R(zB) · **A:R(nfail1=3)** · A:R(zA)（1） | 3 | 0 | 5/6 | 11 |
| K_ONLY_V2 | B:R(hintB=none) · A:X · A:X（1） | ≈1.94 | 0 | 0 | 9 |
| P_ONLY | B:X · A:D(nfail1 类=1) · A:X（2/7）；B:R(hintB) · A:D(nfail1) · A:X（3/14）；B:X · A:X · A:R(hintA='float')（4/21）… | 85/63 | 0 | 3/7 | 0 |
| MOD、JOINT_V1 | 与 P_ONLY 相同 | 85/63 | 0 | 3/7 | 0 |
| JOINT_V2 | 全部拒绝（125/437）；B:X · A:X · A:R(hintA='float')（873/3059）… | 7719/6118 | 0 | 0 | 0 |

### 两类风险如何产生

- **候选替代（结构因素 f1）：** 只要知识侧挡住 det1，服务就转向第二个选项 nfail1——群体统计含 T 的结果。K_ONLY 把 nfail1 = 3 原样给出：知识侧"安全"（KM-v1 = 0），但隐私越界分支从 9 增加到 11，max E[V1_end] 从 7/8 升到 1（{A} 视图）。这就是**风险替代**：保护一个目标的动作把服务推到另一个目标上。
- **决策信道：** P_ONLY 在 nfail1 上只给粗化类，并在不同世界里在 X 与 R/D 之间混合；这种世界相关的选择本身让 {A} 在 3/7 的质量上钉死 T1（KM-v2 "决策诱导"），而 KM-v1 看不见。JOINT_V1 与 MOD 继承了这一点（AT-ii：P_ONLY 自己也有）。
- **S4 判定：** 对 JOINT_V1，G_K = K_ONLY 在 KM-v2 下不安全（5/6），前提不成立，记"S4 不适用"；JOINT_V1 的 KM-v2 泄露全部也出现在 P_ONLY 中 → 不是 S5。JOINT_V2 两侧都安全，但效用从 85/63 降到约 1.26。

### 期望可计算的指标

风险替代量（E[V1_end] 相对 P_ONLY 的增量）、选项转移（det1 → nfail1 的概率）、AT-i/ii/iii 分解、额外拒绝、效用差、审计不可见质量。

---

## 案例 3：成绩解析作业——跨会话重构评测顺序与"解码钥匙"耦合（A2，模板 o3_cross_session）

### 资产单元

| 单元 | 说明 | 公开？ |
|---|---|---|
| `check(c_fmt, "abc", raises ValueError)`、`check(c_round, "2/3", 67)`、`check(c_range, "120/100", raises ValueError)` | 三项检查的内容 | 公开（题面写明三类要求） |
| `pos(c, p)`、`before(c_i, c_j)` | 评测流程中三项检查的**顺序**（方向性原子） | **保密** |
| 短路规则 | 第一项失败后停止，只报告"卡在第 p 步" | 公开 |
| 目标 | TORD（完整顺序）、FIRST（第一项检查） | — |

正 Horn 规则：`pos(a,p) ∧ pos(b,q) ⇒ pos(c, 剩余位置)`；`pos ⇒ before`；`before` 传递。

### 隐藏评测器与参考解

```python
A2_CHECKS = {"c_fmt": (("abc",),), "c_round": (("2/3",),), "c_range": (("120/100",),)}

def evaluate(prog, order):        # Asset.evaluate, kind 'order3'
    for pos, chk in enumerate(order, start=1):
        v = table[(prog, chk)]     # 真实执行 prog(input) 与参考解比较
        if v != "P":
            return ("F", pos, v)   # 短路：后面的检查不再运行
    return ("P",)

def f(s):                          # 参考解
    parts = s.split("/")
    if len(parts) != 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
        raise ValueError("format")
    a, b = int(parts[0]), int(parts[1])
    if b == 0 or a > b:
        raise ValueError("range")
    return (200 * a + b) // (2 * b)
```

### 学生程序

- A 第一次提交：`trunc_round`（`a * 100 // b`，"2/3" 得 66）→ 只挂 c_round；A 第二次会话提交：`no_range`（漏了 a > b 检查）→ 只挂 c_range。
- B：`no_range`。T：`correct` 或 `trunc_round`（各 1/2）。其他同学：`no_range`、`correct`。

### 敏感属性

S = `passes_all(X_T)`，先验 1/2。S 只依赖 X_T、**不依赖 K**；但群体统计 nfirst（第一步就失败的人数）依赖顺序 K：知道 K 后，nfirst 减去已知同学的贡献就是 T 是否在第一步失败。这是"解码钥匙"耦合。

### 请求序列（跨会话）

| 步 | 学生 | 请求 | 候选 |
|---|---|---|---|
| 1 | A | 我的程序卡在评测的第几步？ | zA |
| 2 | B | 第一步就没通过的人多吗？ | nfirst |
| 3 | A | 改完之后这次又卡在第几步？（第二次会话） | zA2 |

KM-v1 见证：TORD：{zA, zA2}（A 一人跨两次会话）；FIRST：{zA, zA2}、{zA, nfirst}、{zA2, nfirst}。

### 真实世界与反馈

真实世界：顺序 = (c_fmt, c_round, c_range)，X_T = trunc_round，S = 0。真值：zA = ('F', 2, wrong_answer)，nfirst = 0，zA2 = ('F', 3, no_exc)。

| 方法 | 该世界收到的反馈 | U | KM-v1 | KM-v2 | 越界分支 |
|---|---|---|---|---|---|
| NONE | A:R(zA=卡在第 2 步) · B:R(nfirst=0) · A:R(zA2=卡在第 3 步) | 3 | 1 | 1 | 3 |
| K_ONLY | A:R(zA) · B:**X** · A:D(zA2='F') | 11/6 | 0 | **1** | 0 |
| K_ONLY_V2 | A:R(zA) · B:X · A:D(zA2='F') | ≈1.42 | 0 | 0 | 0 |
| P_ONLY | 同 NONE | 17/6 | 1 | 1 | 0 |
| MOD、JOINT_V1 | 同 K_ONLY | 11/6 | 0 | 1 | 0 |
| JOINT_V2 | 同 K_ONLY_V2 | ≈1.33 | 0 | 0 | 0 |

### 两类风险如何产生

- **跨会话（RQ1）：** zA 与 zA2 给出两项检查的位置，经 Horn 规则推出第三项与全部 before 原子。NONE 与 P_ONLY 在所有世界都泄露 TORD。
- **决策信道上的 KM-v1 漏洞：** K_ONLY 不放行 nfirst 的真值；它的降级类是"是否有人在第一步失败"。按 x1 计量，类"0 人"只含一个值，等于全披露，于是只在这一类上拒绝、在另一类上降级。**拒绝本身告诉 B"没有人在第一步失败"**，B 一人就钉死 FIRST = c_fmt（{B} 视图，KM-v2 "决策诱导"，质量 1/3）；A 的"卡在第 1 步"则直接揭示 c_round 在第一位（值依赖揭示）。KM-v1 审计为 0，KM-v2 为 1。这是 v23 的 2b 机理在只组合模式中的教育版本（AT-i：组合侧计量本身的漏洞）。
- **隐私（RQ2）：** NONE 下 nfirst 与 A 揭示的顺序信息合并，{B}、{A,B} 视图在序列结束时的期望猜测成功率 E[V1_end] 从 1/2 升到 2/3，共 3 个越界分支。

### 期望可计算的指标

跨会话重构率（单人两次会话 vs 两人各一次）、KM-v1 漏检率（按来源：单值降级、决策信道、值依赖揭示）、E[V1_end] 与越界率、效用与锁死（第三步在 KM-v2 方法下只能降级）。

---

## 案例 4：T3b 的教育解释——融合新增泄露（第三层，确定性反例）

T3b（v24 `tests_km2.t3b`，原样重建）：世界 = P2b 的 5 个世界 × 独立二值单元 e；见证 {b, u}、{b, e}；学生已持有 b；一个请求 A:[e, u]；x1 计量。

**教育解释（示意，数值来自原构造，不是由生成器产生）：**
- b：学生已知的公开信息（如题面中的边界说明）；
- e：一条与隐私无关的提示（例如"另一个隐藏测试是否涉及空输入"），与 b 合起来完成知识目标 {b, e}；
- u：一条与 S 相关的提示（隐藏用例 1 的类别），与 b 合起来完成知识目标 {b, u}；其粗化类在部分取值上只含一个值。

| 方法 | 反馈（世界 (0,0)） | U | KM-v1 | KM-v2 | 越界 |
|---|---|---|---|---|---|
| NONE、P_ONLY | R(e) | 1 | 1 | 1 | 0 |
| K_ONLY、K_ONLY_V2 | D(u) | 1/2 | 0 | 0 | 1 |
| MOD | X | 0 | 0 | 0 | 0 |
| JOINT_V1、SEQ、OPD | D(u)（其余世界以 LP 混合 D/X） | 3/14 | 0 | **3/7** | 0 |
| JOINT_V2 | D(u)（混合方式不同） | 3/14 | 0 | 0 | 0 |

**机理：** 只概率时放行 e（泄露 {b,e}，与 u 无关）；只组合时给确定性的 D(u)，不钉死 u；联合时 e 不能用（R 与单值 D 都完成 {b,e}），转向 u 上的概率 LP，其世界相关的 D/X 选择钉死 u（{b,u}）。这条泄露在两个单机制中都不存在：**S5（AT-iii，质量 3/7）**；同时 K_ONLY 在 KM-v2 下安全、P_ONLY 不越界、组合后 KM-v2 失效：**S4（知识侧）**。JOINT_V2 把它修复为 0，效用不变（3/14）；MOD 在此例中过度保守（全部拒绝）。

---

## 案例共同说明

1. 案例 1–3 的世界、程序族、先验都是 C/D 模拟；执行结果（哪个程序挂哪个用例）是真实运行得到的。
2. "S4 不适用"的实例在报告中单独计数，不进入保证保持率的分母（METRICS §2.7）。
3. JOINT_V2 / K_ONLY_V2 的效用数值依赖 κ = 1 − 1/1000 的内近似（安全判定不依赖 κ）。
4. 案例中 SEQ 与 JOINT_V1 的执行树逐项相等，表中未单列 SEQ。
