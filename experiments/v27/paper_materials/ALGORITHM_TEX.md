# ALGORITHM_TEX：主算法 KM-v2 + IMMEDIATE 的论文用数学定义、LaTeX 公式与算法框

日期：2026-12-17　工作树：`worktrees/v27-scale`　目录：`experiments/v27/paper_materials/`

**性质：** 论文修订**材料**，不写进论文。内容全部转写自 `experiments/v26_algo/impl/ALGORITHM.md`（下称 ALG），不改算法本身；只做三处补充：(1) 记号统一为论文 `paper/v7/en/preamble.tex` 已有的宏（`\cY`、`\cW`、`\Inv`、`\Hold`）并给出需新增的宏；(2) 按 `experiments/v27/regress/EQUIVALENCE.md` 的建议，把 **E2′ 宿主闸门**写成"部署变体"并说明与主算法的差别（§10）；(3) 浮点求解实现说明（§11，`SCALE_REPORT.md` 尚不存在，留占位）。

**来源标注：** 每条命题后给出 ALG 的出处与证据类型（[证明] / [程序已验证] / [引用]）。

---

## 0. 建议新增的宏（论文已有 `\cY`、`\cW`、`\Inv`、`\Hold`）

```latex
\newcommand{\cC}{\mathcal{C}}            % 保护视图族
\newcommand{\cA}{\mathcal{A}}            % 编译见证（可观察原子集合族）
\newcommand{\cF}{\mathcal{F}}            % 认证后的可行候选集
\newcommand{\cG}{\mathcal{G}}            % KM-v2 约束组
\newcommand{\cB}{\mathcal{B}}            % 后验约束信念
\newcommand{\Cl}{\operatorname{Cl}}      % Horn 闭包
\newcommand{\supp}{\operatorname{supp}}
\newcommand{\key}{\operatorname{key}}
\newcommand{\thr}{\operatorname{thr}}
\newcommand{\pre}{\operatorname{pre}}
\newcommand{\ord}{\operatorname{ord}}
```

注意：论文 §4.4 的式 (10)–(11) 已用 ρ_j 表示任务频率；本文按 ALG 用 ρ 表示运行时失败率。若并入论文，建议把失败率改记为 ϱ 或 ε_fail，避免冲突。下文保持 ALG 原记号。

---

## 1. 世界模型与请求序列

**定义 1（实例）。** 有限世界集 $\cY$，先验 $\pi\in\Delta(\cY)$，秘密 $s:\cY\to\mathcal{S}$。主体 $m\in[N]$；初始格 $K^0_m:\cY\to\mathcal{K}_m$，初始持有单元 $\mathrm{held}^0_m$。知识单元 $u$ 带取值 $\mathrm{val}_u:\cY\to V_u$ 与粗化类 $\mathrm{cls}_u:\cY\to C_u$。三类输出

$$
R_u(y)=(\mathsf{R},u,\mathrm{val}_u(y)),\qquad D_u(y)=(\mathsf{D},u,\mathrm{cls}_u(y)),\qquad X=(\mathsf{X}).
$$

保护视图族 $\cC_K=\{c\subseteq[N]:|c|\le k_{\mathrm{comb}}\}$（知识侧），$\cC_P=\{c\subseteq[N]:|c|\le k_{\mathrm{prob}}\}$（后验侧）。请求序列 $(T_1,\dots,T_H)$，$T_t=(r_t,\mathrm{opts}_t)$，$\mathrm{opts}_t$ 为候选单元的有序列表。

**效用。** 对阈值 $\eta$ 与降级效用 $\beta\in(0,1)$：

$$
U_\eta(\mathsf{R})=1,\qquad U_\eta(\mathsf{D})=\begin{cases}\beta,&\eta\le\beta\\0,&\eta>\beta\end{cases},\qquad U_\eta(\mathsf{X})=0 .
$$

主配置 $\eta=\beta$；$\eta>\beta$ 时 D 列与 D 项整体移除。输出 $o$ 为有效服务当且仅当 $o\ne X$ 且 $U_\eta(o)\ge\eta$。

**执行树。** 历史 $h_t=((r_1,o_1),\dots,(r_t,o_t))$；第 $t$ 层的树 $T_t$ 是节点 $(y,h_t)$ 上的测度

$$
w_t(y,h_t)=\pi(y)\prod_{\tau\le t}\hat m_{G_\tau}(o_\tau\mid y),
$$

其中 $\hat m_{G_\tau}$ 是第 $\tau$ 步在节点所属信息集上**实际执行**的最终信道（定义 3）。

---

## 2. 观察与信息集

**定义 2（观察键）。** 对视图 $c$ 与节点 $(y,h)$：

$$
\key_c(y,h)=\Big(\big(K^0_m(y)\big)_{m\in c},\ \big((t,o_t):r_t\in c\big)\Big),
$$

$$
\key^2_c(y,h)=\Big(\big(K^0_m(y)\big)_{m\in c},\ \big(\mathrm{val}_u(y)\big)_{u\in\mathrm{held}^0_c},\ \big((t,o_t):r_t\in c\big)\Big).
$$

$\key_c$ 是后验侧观察；$\key^2_c$ 是 KM-v2 观察（初始持有单元的真值已知，SEMANTICS_V2 H1）。请求者信息集 $G\in T_{t-1}/\key_{\{r_t\}}$。

**I 可测性。** 控制器在每个 $(t,G)$ 只做一次决策：所选机制 $m_G$（一个从 $G$ 中的世界到输出分布的核）只是 $G$ 的函数，不读隐藏状态；$m_G(\cdot\mid y)$ 可以随 $y$ 变化（LP 按世界混合），这正是需要把"决策"计入观察的原因。

**包含关系（[证明]，定义直接得到）。** 对 $r\in c$，$\key_c$ 与 $\key^2_c$ 都细化 $\key_{\{r\}}$，所以 $c$ 在 $T_{t-1}$ 上的每个组 $g$ 都含于某个 $G$。

---

## 3. 最终执行信道

**定义 3（最终执行信道）。** 候选 $m$ 在 $G$ 上被执行时，各视图实际观察到的信道为

$$
\hat m(o\mid y)=\sum_{o'} f(o\mid y,o')\,\Big[(1-\rho)\,m(o'\mid y)+\rho\,\mathbf{1}\{o'=X\}\Big],
$$

其中 $\rho\in[0,1)$ 是与世界无关、事先已知的运行时失败率（A2），失败时执行预先认证的常量拒绝；$f$ 是运行时后过滤（可读隐藏状态），满足 $f(X\mid y,X)=1$（A3）。**认证对象是 $\hat m$，不是 $m$。** 不变式：采样后不得修改输出而不更新信念；任何改变输出分布、候选选择或未来决策的操作都必须写进 $\hat m$ 并重新认证（ALG §2.4；回归 T7(b)：认证 $m$、执行 $f\circ m$ 的朴素实现在 3 个实例上出现后验越界 [程序已验证]）。

---

## 4. KM-v2：认知持有、Horn 闭包与违规

**定义 4（原子、分支支撑、认知持有）。** 原子 $\alpha$ 是有名字的事件 $Y_\alpha\subseteq\cY$（单元取值原子 $(u=v)$、目标原子、谓词原子）。视图 $c$ 的组 $g$（$T_{t-1}$ 上 $\key^2_c$ 的一个类）在输出 $o$ 下的分支质量与支撑为

$$
P_g(o)=\sum_{(y,h)\in g}w_{t-1}(y,h)\,\hat m(o\mid y),\qquad
\supp_g(o)=\Big\{y:\textstyle\sum_{h:(y,h)\in g}w_{t-1}(y,h)\,\hat m(o\mid y)>0\Big\}.
$$

支撑按**最终执行信道**计算（含 LP 随机化、输出类型、回退与后过滤）。认知持有

$$
E(S)=\{\alpha:\ S\subseteq Y_\alpha\}.
$$

**定义 5（Horn 闭包与见证）。** $\Cl_R(E)$ 是 $E$ 与正 ground Horn 规则集 $R$ 的最小模型（$R$ 可以是攻击者背景知识，在世界模型上不必有效，此时闭包是保守超集）。每个受保护目标 $T$ 带单调 DNF 见证族 $\cW_T$（多条最小见证；单元级见证展开为全部实现过的取值组），$\cW=\bigcup_T\cW_T$。编译见证

$$
\cA(W)=\Big\{A:\ A\text{ 为只含可观察原子的极小集合，且 }W\subseteq\Cl_R(A)\Big\},\qquad Y_A=\bigcap_{\alpha\in A}Y_\alpha .
$$

**命题 3（支撑形式；[引用] SEMANTICS_V2，4 个带规则模型上逐子集核对 0 不一致）。**

$$
W\subseteq\Cl_R\big(E(S)\big)\iff\exists A\in\cA(W):\ S\subseteq Y_A .
$$

**定义 6（KM-v2 违规与单步约束）。** 分支 $(g,o)$ 违规，若存在 $W\in\cW$ 使 $W\subseteq\Cl_R(E(\supp_g(o)))$ 且 $W\not\subseteq\Cl_R(E(\mathrm{cell}_c(o)))$（$\mathrm{cell}_c(o)$ 为 KM-v2 初始格；既有重构不计）。单步形式：令 $\pre_g$ 为在初始格上或在 $\supp_g$ 上已重构的见证，

$$
\forall c\in\cC_K\ni r_t,\ \forall g\subseteq G,\ \forall o,\ \forall W\in\cW\setminus\pre_g:\quad
P_g(o)>0\ \Rightarrow\ W\not\subseteq\Cl_R\big(E(\supp_g(o))\big). \tag{KM2}
$$

多条最小见证同时受保护：违规只需任意一条被重构。

---

## 5. 后验约束（相对阈值）

对 $c\in\cC_P$、$r_t\in c$、$c$ 在 $T_{t-1}$ 上的组 $g$（信念 $b_g$）与每个输出 $o$：

$$
V_1(b)=\max_{\sigma\in\mathcal{S}}\frac{\sum_y b(y)\mathbf{1}[s(y)=\sigma]}{\sum_y b(y)},\qquad
\thr(b)=\max\big(\tau,\ V_1(b)\big),
$$

$$
V_1\big(b_g\cdot\hat m(o\mid\cdot)\big)\le\thr(b_g). \tag{P}
$$

线性形式：$\sum_y b_g(y)\,x(y,o)\,\big(\mathbf{1}[s(y)=\sigma]-\thr(b_g)\big)\le 0,\ \forall o,\sigma$。阈值按 $c$ 在**真实执行树**上本步之前的后验取；由 v23 引理 S1，若初始格 $V_1\le\tau$，逐步约束蕴含最终分支 $V_1\le\tau$；一般地最终分支 $V_1\le\max(\tau,V_1(\text{初始格}))$（与论文 §3.2 一致）。

---

## 6. 每个选项的 LP 与相对 κ 行

对信息集 $G$ 与选项单元 $u\in\mathrm{opts}_t$，变量 $x(y,o)$（$y\in G$ 的世界，$o\in\mathrm{cols}_u(y)=\{R_u(y),D_u(y),X\}$；$\eta>\beta$ 时去掉 D）：

$$
\begin{aligned}
\max_{x\ge 0}\quad & \sum_{y} b_G(y)\sum_{o} x(y,o)\,U_\eta(o)\\
\text{s.t.}\quad & \textstyle\sum_o x(y,o)=1,\quad x(y,o)=0\ \ (o\notin\mathrm{cols}_u(y)),\\
& \textstyle\sum_y b(y)\,x(y,o)\,\big(\mathbf{1}[s(y)=\sigma]-\thr(b)\big)\le 0
  && \forall (c,b)\in\cB,\ o,\ \sigma,\\
& \textstyle\sum_{y\in g} g(y)\,x(y,o)\,\big(\mathbf{1}[y\in Y_A]-\kappa_{\mathrm{eff}}\big)\le 0,\quad
  \kappa_{\mathrm{eff}}=\max\big(\kappa,\ P_g(Y_A)\big)
  && \forall (c,g,\pre_g)\in\cG,\ W\notin\pre_g,\ A\in\cA(W),\ o .
\end{aligned}
\tag{LP$_u$}
$$

（KM-v1 版本把第三类行去掉，并把 $\mathrm{cols}$ 限制为通过标签组合检查的列；本文只写主算法 KM-v2。）

**相对形式的必要性。** 若写成绝对 $\kappa$，当初始 $P_g(Y_A)>\kappa$ 时连全拒绝也不可行（SEMANTICS_V2 命题 7(v)）。

---

## 7. 正确性：陈述与证明要点

**引理 1（单步，KM-v2；[证明] ALG §4.1）。** 设 $T_{t-1}$ 上每个 $c\in\cC_K$ 的正概率分支都无违规。若 $G$ 上执行的 $\hat m$ 满足 (KM2)，则 $T_t$ 上 $c\ni r_t$ 由 $G$ 产生的新分支都无违规；$c\not\ni r_t$ 的分支不变。

*要点：* (i) $c\not\ni r_t$：本步输出不进入 $\key^2_c$，出边概率和为 1，支撑不变；(ii) $c\ni r_t$：由包含关系 $g\subseteq G$，新分支 $(g,o)$ 的支撑恰为 $\supp_g(o)$（按 $\hat m$ 与真实树权重）；(iii) 归纳假设下 $\pre_g$ 只含初始格已重构的见证，(KM2) 即"$(g,o)$ 上无新重构"。

**引理 1′（单步，后验）。** 若 $\hat m$ 满足 (P)，则 $c\ni r_t$ 的每个新分支后验 $V_1\le\thr(b_g)$，$c\not\ni r_t$ 的后验不变。*要点：* $\key_c$ 细化 $\key_{\{r_t\}}$，故 $g\subseteq G$ 且 $b_g\in\cB$（同 COMPOSITION_CHECK 定理 1）。

**定理 1（多步安全，与选择规则无关；[证明] + [程序已验证]）。** 若在每一步 $t$、每个正概率信息集 $G$ 上，执行的最终信道 $\hat m_G$ 通过 (P) 与 (KM2) 的精确认证，且 $T_t$ 按 $\hat m_G$ 更新，则 $T_H$ 满足：(i) 对每个 $c\in\cC_K$ 无 KM-v2 违规；(ii) 逐步后验约束对每个 $c\in\cC_P$ 成立。结论对 IMMEDIATE、OPD 及任何只在 $\cF(G)$ 内选择的规则都成立。

*要点：* 对 $t$ 归纳，归纳步用引理 1、1′；KM-v2 "知识只增"（支撑只缩小、闭包单调）保证最终树无违规等价于每一步无违规。选择规则只改变**哪些**信息集可达，不改变"每个可达信息集都已认证"这一事实。归纳在两处会断开：信念陈旧（账本不按 $\hat m$ 更新）或执行了未认证的信道（T7(b) 朴素实现、v21 E2）。

**引理 2（凸性；[证明] SEMANTICS_V2 命题 5）。** 固定 $G$，满足 (P) 的信道集合与满足 (KM2) 的信道集合都凸（后者因为混合信道的分支支撑是各分量支撑的并，违规对支撑向下封闭）。KM-v2 集合**不闭**：解围世界质量 $\to0$ 时极限点违规。

**引理 3（常量拒绝总可行；[证明]）。** 设 A3。对任何 $G$ 与 $\rho\in[0,1)$，$\hat X=X$；$X$ 在组 $g$ 上的分支支撑为 $\supp_g$、后验为 $b_g$，故 $V_1(b_g)\le\thr(b_g)$ 且 $\Cl_R(E(\supp_g))\cap\cW\subseteq\pre_g$。因此 $\cF(G)\ne\emptyset$，算法不会卡住。开发集中 X 认证失败 0 次 [程序已验证]。

**推论（无条件可执行的回退）。** 在 A2 下，$\hat m$ 仍通过认证：非 X 输出的后验与支撑不变（均匀缩放 $1-\rho$）；X 分支后验是 $b_g$ 与 $m$ 的 X 分支后验的凸组合，支撑包含 $\supp_g$。[证明；T7(a)：$\rho\in\{1/5,1/2\}$，3 个实例 × 4 个方法 0 越界]

**引理 4（κ 行 ⇒ 精确 KM-v2；[证明]）。** 若 $\kappa<1$、命题 3 成立且 $x$ 满足 (LP$_u$) 的 κ 行，则 $x$ 满足 (KM2)。

*要点：* (i) 对 $W\notin\pre_g$、$A\in\cA(W)$，$\supp_g\not\subseteq Y_A$（否则由命题 3 有 $W\in\pre_g$），故 $P_g(Y_A)<1$、$\kappa_{\mathrm{eff}}<1$；(ii) 对 $P_g(o)>0$，κ 行给出 $P_g(Y_A\mid o)\le\kappa_{\mathrm{eff}}<1$，即 $\supp_g(o)\not\subseteq Y_A$；对全部 $A$ 成立，由命题 3 得 $W\not\subseteq\Cl_R(E(\supp_g(o)))$。

*附注：* (a) κ 行只是内逼近：$F_\kappa\subseteq K\cap S$，随 $\kappa$ 单调增，$\sup_\kappa\mathrm{LP}(F_\kappa)$ 等于剪枝不动点的值（[引用] SEMANTICS_V2 命题 7、定理 6）；(b) 编译不完全只影响效用不影响安全——精确认证直接计算闭包、不用编译结果；(c) 确定性 R/D 项不经过 κ 近似，直接按 (KM2) 精确判定；(d) 多步时效用对 κ 不单调（开发集 3 个实例，差 < 0.02）。

**不主张（ALG §4.4、§5.4）。** 不主张零代价（ZERO_COST §5 反例上 KM2 方法效用为 0，代价 100%）；不主张全局最优（IMMEDIATE 是逐信息集贪心，每个 LP 只在单个选项的列上求解）；不主张 KM-v2 方法效用不低于 KM-v1 方法；不主张 OPD 优于 IMMEDIATE；当前 OPD **不是** K-OPD，不继承 $1/\beta$ 竞争比（§9.1）。

---

## 8. 前提 A1–A6

| 编号 | 前提 | 不满足时 |
|---|---|---|
| A1 | $\mathrm{held}^0$ 真值为常数或为空（后验侧观察沿用标签口径 $\key_c$） | 后验侧口径需改为 $\key^2_c$；KM-v2 侧不受影响 |
| A2 | 运行时失败率 $\rho$ 与世界无关且事先已知 | 必须把 $\rho(y)$ 写进 $\hat m$ 再认证；未知则无保证（v21 E2、fix-release-ledger commitfail） |
| A3 | 后过滤 $f$ 不把 X 变成内容：$f(X\mid y,X)=1$ | 引理 3 失效，X 不再是安全回退 |
| A4 | 世界模型、原子真值集 $Y_\alpha$、规则 $R$、见证族在运行前登记（SEMANTICS_V2 H2、H3） | KM-v2 无定义（文本宿主即此情形，见 COMPAT_REPORT §1） |
| A5 | 控制器知道所有历史步骤的最终执行信道（全局执行树，按策略做 Bayes 更新） | 信念陈旧，定理 1 的归纳断开 |
| A6 | 精确有理数求解与复核 | 换浮点求解器时必须保留 (P)、(KM2) 的精确复核（§11） |

LaTeX 写法（可直接放入论文"Assumptions"段）：

```latex
\begin{enumerate}[label=(A\arabic*),leftmargin=*]
\item The true values of initially held units are constant or absent, so the probabilistic observation $\key_c$ coincides with the KM-v2 observation $\key^2_c$ on the probabilistic side.
\item The runtime failure rate $\rho$ does not depend on the world and is known in advance; on failure the pre-certified constant refusal $X$ is executed.
\item Post-filtering never turns a refusal into content: $f(X\mid y,X)=1$.
\item The world model, the atom extensions $Y_\alpha$, the Horn rules $R$ and the witness families are registered before execution.
\item The controller knows the final execution channel of every past step and updates beliefs on the true execution tree.
\item Feasibility is certified in exact rational arithmetic; any floating-point solver is followed by exact re-certification.
\end{enumerate}
```

---

## 9. 算法框（algpseudocode，与论文 `preamble.tex` 的 `algorithm` + `\algorithmiccomment` 设置兼容）

```latex
\begin{algorithm}[!t]
\caption{Certified joint disclosure (KM-v2 + IMMEDIATE)}\label{alg:km2}
\begin{algorithmic}[1]
\Require instance $(\cY,\pi,s,N,K^0,\mathrm{held}^0,\mathrm{val},\mathrm{cls},\tau,\beta,\cC_K,\cC_P,\cW,R)$; requests $T_1,\dots,T_H$; $\kappa\in(0,1)$; $\eta$; $\rho$; post-filter $f$
\Ensure execution tree $T_H$
\State compile $\cA(W)$ for every $W\in\cW$; \quad $T_0\gets\{(y,())\mapsto\pi(y)\}$
\For{$t=1,\dots,H$}
  \State $(r,\mathrm{opts})\gets T_t$
  \For{each information set $G\in T_{t-1}/\key_{\{r\}}$} \Comment{reads only the requester's observation}
    \State $\cB\gets\{(c,b_g): c\in\cC_P,\ r\in c,\ g\in G/\key_c\}$
    \State $\cG\gets\{(c,g,\pre_g): c\in\cC_K,\ r\in c,\ g\in G/\key^2_c\}$
    \State $\mathcal{M}\gets\{X\}$
    \For{each option $u\in\mathrm{opts}$}
      \State $\mathcal{M}\gets\mathcal{M}\cup\{\text{optimal vertex of }(\mathrm{LP}_u)\}\cup\{R_u,D_u\}$ \Comment{relative $\kappa$ rows}
    \EndFor
    \State $\cF(G)\gets\emptyset$
    \For{each $m\in\mathcal{M}$}
      \State $\hat m\gets f\circ\big((1-\rho)m+\rho\,\delta_X\big)$ \Comment{final execution channel}
      \If{$\hat m$ satisfies (P) for all $(c,b)\in\cB$ \textbf{and} (KM2) for all $(c,g,\pre_g)\in\cG$} \Comment{exact, zero tolerance}
        \State $\cF(G)\gets\cF(G)\cup\{\hat m\}$
      \EndIf
    \EndFor
    \State $m^\ast\gets\arg\min_{\hat m\in\cF(G)}\big(-\mathbb{E}_{b_G}U_\eta(\hat m),\ \ord(\hat m)\big)$ \Comment{IMMEDIATE; $X\in\cF(G)$ by Lemma 3}
    \State $T_t\gets T_t\cup\{(y,h\cdot(r,o))\mapsto w\,m^\ast(o\mid y):(y,h)\in G\}$ \Comment{update on the executed channel}
  \EndFor
\EndFor
\State \Return $T_H$
\end{algorithmic}
\end{algorithm}
```

平局键 $\ord$：类型序 LP < R < D < X，再按选项序号（ALG L19）。与 ALG 伪代码行号的对应：L0 → 第 1 行；L3 → 第 4 行；L4–L5 → 第 5–6 行；L6–L13 → 第 7–10 行；L14–L18 → 第 11–16 行；L20[IMM] → 第 17 行；L24 → 第 18 行。

### 9.1 可选替换选择规则：OPD

把算法框第 17 行替换为

$$
m^\ast=\arg\min_{\hat m\in\cF(G)}\Big(-\Big[\mathbb{E}_{b_G}U_\eta(\hat m)+\sum_o P_G(o\mid\hat m)\,\varphi_{\mathrm{v2}}(G\cdot o)\Big],\ \ord(\hat m)\Big),
\qquad
\varphi_{\mathrm{v2}}(Z)=\sum_j q_j\,\mathrm{best}_{\mathrm{v2}}(Z,T_j),
$$

其中 $G\cdot o$ 是 $G$ 中按输出 $o$ 扩展的节点（请求者自己的扩展知识态），$q$ 为任务类型均匀分布，$\mathrm{best}_{\mathrm{v2}}(Z,T_j)$ 取"某选项的确定性 R 在 $Z$ 上 KM-v2 可行且后验可行"时的 $U_\eta(\mathsf R)$，否则 D 可行时的 $U_\eta(\mathsf D)$，否则 0。**要点：** (i) argmin 仍取在同一个 $\cF(G)$ 上，所以定理 1 直接覆盖 KM2-OPD；(ii) $\varphi$ 必须与执行用同一 KM 版本（KM-v1 的 $\varphi$ 会把 KM-v2 下只能拒绝的状态估高）；(iii) $\varphi$ 是一步前瞻、只看确定性单项的启发式，K-OPD 的三个条件（同一联合约束与计量的保护核、只选留在核内的动作、有用后备）当前都不满足，**不得**写"OPD 具有 $1/\beta$ 竞争比"（ALG §5.4）；(iv) 开发集 265 个实例上 KM2-OPD 与 KM2-IMM 有 263 个逐树相同（DEV_REPORT §5）。

---

## 10. 部署变体 E2′：读取实际账本的宿主闸门（不改算法本身）

**问题（EQUIVALENCE §0 问题 1）。** 主算法在每个 $(t,G)$ 只做一次决策，取遍 $G$ 中全部隐藏状态（论文式 (9) 的最坏情形 $\forall\xi\in\Xi(\mathcal I^t_i)$）。宿主闸门（Sum Leaks 合谋、AM 全局、OpenMAIC B2/B3、Yuxi、hostinf B3、X-A1 CG_K2）改为读取账本中**实际**的他人持有 $L_t$。二者在同一输入上**不是同一策略**：主算法在"某个与请求者观察相容的同伴状态会补全见证"时就拒绝，更保守；宿主闸门只看真实同伴状态这一个点。论文 `sec4.tex` §4.3.2 与 §4.3.4 已写明宿主不满足第二前提，Alg. 1 是离线规范过程，与此一致。

**变体定义。** 决策规则由 $\delta(G)$ 改为 $\delta(G,L_t)$，其中 $L_t$ 是他人实际持有的**标签**状态：

$$
\mathrm{E2}':\qquad L_t\ \perp\!\!\!\perp\ \big(\mathrm{val}_u\big)_{u\in\bigcup\cW}\ \Big|\ \big(\text{公开历史},\ \text{持有标签}\big).
$$

**与主算法的差别（逐条）：**

| 项 | 主算法（KM2-IMM） | E2′ 部署变体 |
|---|---|---|
| 决策依赖 | 只依赖请求者信息集 $G$（D2） | 依赖 $G$ 与实际持有标签 $L_t$ |
| 组合检查 | 对 $\Xi(G)$ 取最坏情形 | 只检查真实隐藏状态 |
| 动作空间 | LP + 确定性 R/D + X | 实际部署中只有原文放行 R 或常量拒绝 X |
| 拒绝的信息量 | 由 $\hat m$ 精确认证 | 拒绝透露"$L_t\cup\mu(o)$ 是否补全见证"，只在 E2′ 下不切割取值支撑 |
| 安全论证 | 定理 1 | 需补：SEMANTICS_V2 命题 4 证明第 1–2 步的推广（COMPAT §1.1 E2′）——**ALG 中尚无此证明** |
| 已知不成立的场合 | — | v19 S1 冻结场景（见证由真实秘密决定，拒绝是决策诱导信息，COMPAT §2.4）；确认探测类请求（拒绝似然比 4.4，只因支撑语义后验 0.447 < 1 而不钉死） |

**建议写法：** 论文把宿主结果标为"E2′ 部署变体（读实际账本）"的结果，并在方法节加一段命题（陈述 + 证明要点）；若不加，则 EQUIVALENCE 列为"E2′"的那些行应降为"旧版宿主闸门的结果"（见 COMPAT_REPORT §0）。

---

## 11. 实现说明：浮点求解 + 精确复核（占位）

> **占位：** `experiments/v27/scale/SCALE_REPORT.md` 在本文写作时（2026-12-17）尚不存在，以下只列待填的结构，数字一律待 SCALE_REPORT 定稿后补。

待填要点（依据 ALG §4.3 "数值求解"行与 REGRESS_PROTOCOL §3.4 的要求，以及 `scale/algos_fast.py` 文件头的设计说明）：

1. **不变的部分：** 候选生成、LP 行（含相对 κ 行与后验行）、效用、平局规则、选择规则、最终执行信道、精确认证（Fraction，零容差）与执行树更新均与精确版相同。
2. **唯一改变：** 每个选项 LP 先用浮点求解器求解，再有理化并精确复核；复核失败按固定顺序修复（`algos_fast.py` 记为 L0–L3：有理化 → 收紧/凸组合 → 退回精确单纯形 → 丢弃该 LP 项，只用已认证的确定性项与 X）。
3. **安全只依赖精确复核：** 每个进入 $\cF(G)$ 的候选都以最终执行信道通过 (P) 与 (KM2)；浮点容差只用于"猜测支撑与活跃行"，不进入任何判定。
4. **待填数字：** 与精确版的一致率（可行性判定、效用差、顶点差异）、各修复层级的触发次数、加速比与内存，以及 DEVIATIONS_REGRESS D3 已记录的顶点差异（300007/τ = 0.5 上 0.8 对 1.0）的最终解释。

建议的论文句（数字待填）：

```latex
For scale, each per-option LP is first solved in floating point and then rationalized; the resulting channel is re-certified exactly against (P) and (KM2) on the final execution channel, and a candidate that fails re-certification is repaired or discarded (falling back, at worst, to the deterministic items and the constant refusal). Safety therefore depends only on exact certification, not on the solver. On [TBD] development instances the accelerated solver agreed with the exact solver on [TBD]\% of feasibility decisions, with a speed-up of [TBD].
```
