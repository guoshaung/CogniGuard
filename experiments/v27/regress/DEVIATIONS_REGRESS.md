# DEVIATIONS_REGRESS：REGRESS_PROTOCOL 的偏离记录

协议 sha256：3e6c85930f2c111ed7cc17f8cb8f437c48d7c4ca9ae08d2960c1c08e2c260bc9（冻结于 2026-12-17 09:07 PST）

| 编号 | 时间 | 阶段 | 内容 | 理由 | 改动前是否已看到正式结果 | 影响 |
|---|---|---|---|---|---|---|
| D0 | 冻结时 | S1–S4 | 加速版（`experiments/v27/scale/`）与 DS / D1 → v26 适配器尚未完成，哈希待 S1 启动时补登 | 并行开发 | 否 | S0 不受影响 |
| D1 | 2026-12-17 09:07 | S0 | S0 三个审计（G5、DS、D1）在冻结后立即启动；脚本哈希与 REGRESS_PROTOCOL.sha256 一致 | 按协议 §6 | 否 | 无 |
| D2 | 2026-12-17 09:30 | S1 准备 | 新增运行器 `s1_runner.py`（sha256 0b2d7e18e7b0b31c4a4c21bcb76d59f73f95f0c6618337b7c2b5419abfd2ee40）与启动器 `run_regress.sh`（sha256 d8a1b7826d1f65c1612bb22bb3dd576bb65081629e7b321baa7a595d698d16db），冻结后编写。实现协议 §3.3 的适配器：粗化类按请求者当前信息集支撑重算（`DynCls`，进程内包装 algos.menu / algos.best_single / algos_fast.menu，不改任何文件）；D 输出标签改为"类内取值元组"（自描述），审计时按成员关系比较；q 有理化为 limit_denominator(10^9) 后精确归一化；M2 主口径 U_x 由运行器按真实世界条件化计算。方法组 6 个 + G5 上 κ 敏感性 2 个；工作进程上限 4；断点续跑键 (family, seed, tau, method) | 协议冻结时适配器未写（D0）；用户追加要求 ≤ 4 进程与断点续跑 | 否（只看了 dev 种子） | 无 |
| D3 | 2026-12-17 09:30 | S1 dev | 适配器 dev 核对（冻结空跑种子 300007–300009，≤ 24 个世界，5 个单位；输出未写入 results，只作管线检查）：框架内 J1\|IMM / J1\|OPD 的 U_x 与冻结 IMMEDIATE / OPD_UNI 的精确期望效用在 4/5 个单位上相同，300009/τ=0.34 不同（精确版 0.0745、加速版 0.0681、冻结 0.100），属协议 §3.3 第 5 条预期的 LP 顶点差异；J2\|IMM 精确版与加速版在 300007/τ=0.5 上效用不同（0.8 对 1.0），两者均 KM-v2 违规 0、后验越界 0。已报告主会话，供加速版验证参考 | 管线检查 | 否 | J7 锚定一致率将低于 100%；加速版与精确版效用可能有顶点差异 |
| D4 | 2026-12-17 09:30 | S2–S4 | 加速版 `experiments/v27/scale/algos_fast.py` 当前 sha256 56122ddd0ff07bfc89cce83f6ff8fd9dd5a3e3534e4a22519743dd009a8cf529（仍在验证中）。正式启动时须在此补登启动时的哈希；若与此不同，以启动时为准 | D0 的后续 | 否 | — |
| D5 | 2026-12-17 09:35 | S1 启动 | 补登加速版哈希（D0）：algos_fast.py 56122ddd0ff07bfc89cce83f6ff8fd9dd5a3e3534e4a22519743dd009a8cf529；exact_bland.py 54cac0d40c1fbb9f2cd21db774c30368175e2e0444519882dbdc9d41534552e3；s1_runner.py 0b2d7e18e7b0b31c4a4c21bcb76d59f73f95f0c6618337b7c2b5419abfd2ee40。加速版默认 tie=bland，SCALE_REPORT 判定 VALIDATED: yes（265 开发 + 80 计时实例与 v26 精确版逐树相同、零违规）；启动前在空跑单位 300007/τ=0.5 上核对 fast 与 exact 一致（J2 4/5、J1 5/12） | 协议 D0 约定 | 否 | 无 |
