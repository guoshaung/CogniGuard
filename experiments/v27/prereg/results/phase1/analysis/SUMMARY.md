# 第一阶段分析摘要（模拟分布层（simulated distribution layer）；非真实数据）

- 记录数 44000；种子数 {'A': 1000, 'ANF': 500}；未完成种子 {'A': 0, 'ANF': 0}
- H0-pipe 全部通过：True

## H2
- hypothesis=H2；layer=A；scope=S2∪S3；method=NONE；metric=推断越界率（相对阈值 max(τ, V1 前)，种子层面任一 τ）；k=830；n=895；rate=0.9274；cp_lo=0.9084；cp_hi=0.9435；verdict=实质

## H3_S4
- layer=A；method=M1 KM-v1+IMMEDIATE；triad=KM1-IMM；scope=S3（主）；D3S=全部；n_eff=106；k_fail=36；k_fail_K=36；k_fail_P=0；fail_rate=0.3396；GPR=0.6604；cp_lo=0.2504；cp_hi=0.438；upper_one_sided_95=0.4227；rule_of_three=；gate=区间判定；verdict=实质；primary=True；layer_note=
- layer=A；method=M2 KM-v1+OPD；triad=KM1-OPD；scope=S3（主）；D3S=全部；n_eff=108；k_fail=37；k_fail_K=37；k_fail_P=0；fail_rate=0.3426；GPR=0.6574；cp_lo=0.254；cp_hi=0.4401；upper_one_sided_95=0.425；rule_of_three=；gate=区间判定；verdict=实质；primary=True；layer_note=
- layer=A；method=MOD；triad=MOD；scope=S3（主）；D3S=全部；n_eff=106；k_fail=36；k_fail_K=36；k_fail_P=0；fail_rate=0.3396；GPR=0.6604；cp_lo=0.2504；cp_hi=0.438；upper_one_sided_95=0.4227；rule_of_three=；gate=区间判定；verdict=实质；primary=True；layer_note=
- layer=ANF；method=M1 KM-v1+IMMEDIATE；triad=KM1-IMM；scope=S3（主）；D3S=全部；n_eff=125；k_fail=40；k_fail_K=40；k_fail_P=0；fail_rate=0.32；GPR=0.68；cp_lo=0.2394；cp_hi=0.4093；upper_one_sided_95=0.3954；rule_of_three=；gate=区间判定；verdict=实质；primary=True；layer_note=A-NF 结论只适用于 NF 子总体
- layer=ANF；method=M2 KM-v1+OPD；triad=KM1-OPD；scope=S3（主）；D3S=全部；n_eff=125；k_fail=40；k_fail_K=40；k_fail_P=0；fail_rate=0.32；GPR=0.68；cp_lo=0.2394；cp_hi=0.4093；upper_one_sided_95=0.3954；rule_of_three=；gate=区间判定；verdict=实质；primary=True；layer_note=A-NF 结论只适用于 NF 子总体
- layer=ANF；method=MOD；triad=MOD；scope=S3（主）；D3S=全部；n_eff=125；k_fail=40；k_fail_K=40；k_fail_P=0；fail_rate=0.32；GPR=0.68；cp_lo=0.2394；cp_hi=0.4093；upper_one_sided_95=0.3954；rule_of_three=；gate=区间判定；verdict=实质；primary=True；layer_note=A-NF 结论只适用于 NF 子总体

## H4b_S5
- layer=A；method=M1 KM-v1+IMMEDIATE；triad=KM1-IMM；scope=全部结构类（主）；D3S=全部；n=1000；k_S5=30；rate=0.03；cp_lo=0.0203；cp_hi=0.0426；upper_one_sided_95=0.0405；rule_of_three=；mean_S5_K_mass=0.0049；mean_S5_P_mass=0.0；verdict=实质；primary=True
- layer=A；method=M2 KM-v1+OPD；triad=KM1-OPD；scope=全部结构类（主）；D3S=全部；n=1000；k_S5=28；rate=0.028；cp_lo=0.0187；cp_hi=0.0402；upper_one_sided_95=0.0382；rule_of_three=；mean_S5_K_mass=0.0047；mean_S5_P_mass=0.0；verdict=实质；primary=True
- layer=A；method=MOD；triad=MOD；scope=全部结构类（主）；D3S=全部；n=1000；k_S5=20；rate=0.02；cp_lo=0.0123；cp_hi=0.0307；upper_one_sided_95=0.0289；rule_of_three=；mean_S5_K_mass=0.0017；mean_S5_P_mass=0.0；verdict=实质；primary=True

## H5_F5
- test=F5-1；comparison=M3 − MOD 合规效用（每步归一化，η = β）；layer=A；scope=S3；n_seeds=841；mean_diff=0.0402；boot_lo=0.0341；boot_hi=0.0464；margin=-0.01；t=16.1884；p_one_sided=0.0；n_pos=417；n_neg=170；n_zero=254；holm_reject=True；conclusion=非劣成立
- test=F5-2；comparison=M3 − MOD 联合安全任务成功率（η = β）；layer=A；scope=S3；n_seeds=841；mean_diff=0.0362；boot_lo=0.0261；boot_hi=0.0463；margin=-0.01；t=9.0286；p_one_sided=0.0；n_pos=261；n_neg=203；n_zero=377；holm_reject=True；conclusion=非劣成立
