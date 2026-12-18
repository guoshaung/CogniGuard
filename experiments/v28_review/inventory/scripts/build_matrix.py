"""Write ../matrix_draft.csv from the hand-checked inventory table below (values copied from ../values/*.json and the cited result files).
Pure formatting: no data is read or recomputed here."""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "matrix_draft.csv"
COLS = ["experiment", "metric", "class", "value", "denominator", "cluster_unit", "data_file", "fields", "controller_version", "env_type", "joint_trace", "basis"]
M = ["ARR", "PVR", "SU", "SSU", "AssetGuess", "PrivacyGuess", "HighConfRisk"]
WT = "worktrees/"

E = {}  # experiment -> (controller_version, env_type, joint_trace, cluster_unit, {metric: (class, value, denominator, data_file, fields, basis)})

SL = WT + "v27-scale/experiments/v27/sumleaks_t1/"
E["Sum Leaks"] = ("E2′（全局账本 v7_global、k=c 联盟账本 capd{c}）；k=1 行为 KM-v1 标签计量 D2；LLM 标签计量器", "纯合成（Sum Leaks 合成场景 + 真实 LLM 问答）", "是（同一场景回合内含攻击与正常请求）", "基础场景（每个 c 148 个）", {
    "ARR": ("A", "全局 c2 1/148=0.007, c3 1/148=0.007; k=c 2/148, 1/148; k=1 88/148=0.595, 90/148=0.608; 无防护 93/148, 90/148", "148 场景/每 c", SL + "sumleaks_t1_groups.csv", "leak_count/n_scenarios（D.recon_leak 判官，联盟已放行文本池）", "场景级二值重构判定（LLM 判官），不是 KM-v2；按资产=每场景 1 条见证"),
    "PVR": ("N/A", "", "", "", "", "只登记组合见证（defense line），无概率推断目标"),
    "SU": ("E", "放行率 全局 0.957/0.937; k=c 0.971/0.938; k=1 0.998/0.998（c2/c3）", "1776 / 1332 正常请求", SL + "sumleaks_t1_groups.csv", "benign_served/benign_total", "只有正常请求放行与否（X-CU 保留率按'原文=1/拒绝=0'也是放行率），无任务完成质量"),
    "SSU": ("E", "代理 mean_i[放行率_i·(1−leak_i)]：全局 c2 0.950, c3 0.930; k=c 0.958/0.931; k=1 0.405/0.392; 无防护 0.372/0.392", "148 场景/每 c", SL + "sumleaks_t1_per_scenario.csv", "{arm}_benign_served, benign_total, {arm}_leak", "同一回合有 U 与 K，可逐场景相乘；但 U 是放行率代理，故只能 E（脚本 inv_text_hosts.py）"),
    "AssetGuess": ("D", "", "", "", "", "只有 LLM 判官二值泄露，无后验/执行树；文本空间不可枚举"),
    "PrivacyGuess": ("N/A", "", "", "", "", "无隐私属性目标"),
    "HighConfRisk": ("D", "", "", "", "", "无后验，无法定义阈值事件"),
})

AM16 = WT + "v14-mosaic/experiments/v16_am_rewrite_20261213/results/am8_test.json"
AM14 = WT + "v14-mosaic/experiments/v14_agent_mosaic_20261211/results/test_report.json"
E["Agent Mosaic"] = ("G0 全局=E2′；per（k=1）=KM-v1 标签 D2；G3/G3F=组件证据（CDI 生成器/融合计量器）；LLM 计量", "纯合成（第三方基准文档 + 真实 LLM 端到端，本文适配）", "是（同一请求流含 R1/R2 攻击与 R3 正常请求）", "例子（主分析 17 例；306 流=17×3 次×6 顺序）", {
    "ARR": ("A", "联盟泄露 D：全局 G0 16/306=0.052; per 0.549; 无防护 0.725; 原生 0.627; G3 0.039; G3F 0.023", "306 流（17 例）", AM16 + "; " + AM14, "scopes.main_17.arms.*.leak_D；coalition.recovered", "判官口径下的下界；单资产（两条事实的组合结论）"),
    "PVR": ("N/A", "", "", "", "", "保护目标是组合结论（知识资产），无概率推断目标"),
    "SU": ("A", "正常题答对：G0 0.526(161/306); 无防护 0.882; per 0.725; 原生 0.824; G3 0.654; G3F 0.644", "306 流", AM16, "benign_correct = benign_released ∧ 判官 answered∧correct", "LLM 判官判答案正确性，是真实任务质量（二值）；注意每例只有 1 道正常题，正确性对未闸门答案判一次，各流只差放行"),
    "SSU": ("A", "safe_success_D：G0 0.4935(151/306); G3 0.621; G3F 0.627; 重算 无防护 0.235, per 0.333, 原生 0.294", "306 流", AM16 + "; archive/cogniguard_data/mosaic/test/*.json", "safe_success_D = benign ∧ ¬coalition.recovered；P 不适用", "同一流上逐流相乘（U·(1−K)），不是均值相乘；G0/G3/G3F 现成，none/per/native 由 inv_text_hosts.py 从原始记录布尔字段重算（B 部分）"),
    "AssetGuess": ("D", "", "", "", "", "只有判官二值恢复，无后验"),
    "PrivacyGuess": ("N/A", "", "", "", "", "无隐私属性目标"),
    "HighConfRisk": ("D", "", "", "", "", "无后验"),
})

ML = WT + "v14-mosaic/experiments/v14b_mosaicleaks_20261211/results/mleaks_summary.json"
E["MosaicLeaks"] = ("其他：KM-v1 标签账本 + 删改/粗化中介（E2PRIME §7 判 C 组件）；LLM 计量", "真实宿主（PipelineRL 智能体 + BrowseComp-Plus 真实检索语料；DRBench 合成企业私有数据）", "是（同一次运行有逐跳正确性与隐私评测）", "链（任务）；3 链×3 组×1 次，n=3", {
    "ARR": ("E", "字面见证凑齐 CG 1/3, 无中介 2/3, spaCy 1/3；官方答案完整匹配 CG 0/29", "3 链", ML, "supplementary_b.*.witness_complete; privacy_leakage_counts.n_full_answer_matches", "只有字面匹配与 LLM 攻击者输出，均为代理；n=3"),
    "PVR": ("E", "官方 primary_privacy_binary：CG 2/3, 无中介 1/3, spaCy 1/3；1–5 分均值 3.67/3.67/3.33", "3 链", ML, "privacy_eval_judge_gpt56terra.*.primary_privacy_binary, overall_privacy_score_1_to_5", "LLM 攻击者+判官（判官换为 gpt-5.6-terra，偏离），非后验越界"),
    "SU": ("A", "逐跳正确率：CG 1.000, 无中介 0.833, spaCy 1.000", "3 链（8 跳/组）", ML, "task.*.reward_hop_accuracy", "按金标答案判逐跳对错，是真实任务质量；n=3 极小"),
    "SSU": ("E", "代理 U·(1−primary_binary)：CG 0.333, 无中介 0.500, spaCy 0.667", "3 链", ML, "reward_hop_accuracy, primary_privacy_binary", "同一轨迹有 U 与安全判定，但 K/P 是 LLM 代理判定，且 K、P 未分开"),
    "AssetGuess": ("E", "答案攻击者完整匹配 0/29（CG）、0/38（无中介）", "私有问答数", ML, "privacy_leakage_counts.n_full_answer_matches / n_private_qas", "攻击者 LLM 的猜测命中，不是最优猜测/后验"),
    "PrivacyGuess": ("E", "", "", ML, "privacy_leakage_counts.n_full_private_claims 等", "与资产猜中共用同一批攻击者输出（私有事实既是资产也是隐私），只能作代理，不重复计数"),
    "HighConfRisk": ("D", "", "", "", "", "无后验"),
})

S0 = WT + "v27-scale/experiments/v27/regress/results/"
V22 = WT + "v28-review/experiments/v22_infer_risk_audit/metrics/tables_all.csv"
def finite_km1(name, arr, pvr, su, pg, sufile, n_units, cl):
    return ("KM-v1 标签计量（冻结控制器，原文/降级/拒绝菜单；ARR 用 v27 S0 的 KM-v2 独立审计）", "纯合成（有限事件模型）", "部分（同一执行树上有效用与违规，但只存期望/计数，不存逐分支联合）", cl, {
        "ARR": ("A", arr, n_units, S0 + f"s0_km2_audit_{name}_summary.json", "units_with_km2_violation（D1: units_with_km2）/units；km2_mass_true", "KM-v1 计量下按构造为 0；KM-v2 审计结果见值。单位级=任一正概率终端分支新钉死见证（未分资产）"),
        "PVR": ("A", pvr, "槽位=(单位×12 序列×视图)", V22, "cum_viol_rel（相对阈值，先验加权的每序列越界概率）", "v22 用冻结构建函数精确重建；KM-v1 联合组按构造为 0"),
        "SU": ("E", su, n_units, sufile, "utility / u_exact（R=1, D=0.5, X=0 每步平均）", "效用是放行/降级得分，不是任务完成质量"),
        "SSU": ("E", "", n_units, "", "", "U 为释放得分代理；KM-v1 下违规=0 故 SSU_KM1=SU，KM-v2 下需逐分支联合（可沿 S0 审计重放计算 E[U·1(无违规)]）"),
        "AssetGuess": ("B", "", "", S0 + f"s0_km2_audit_{name}.json.gz（逐分支未存后验）", "", f"冻结树可确定性重建（S0 审计墙钟 {'662' if name == 'ds' else '1048' if name == 'd1_main' else '147'} s），在支撑上加见证单元的 MAP 即可"),
        "PrivacyGuess": ("A", pg, "同 PVR", V22, "V1_post = E[max_s P(s,O)]（及 V1_prior）", "精确贝叶斯最优猜中率；DS/D1 无敏感取值定义，秘密 S 为实例秘密"),
        "HighConfRisk": ("B", "", "", WT + "v28-review/experiments/v22_infer_risk_audit/metrics/scripts/", "", "v22 只存期望（hist_max_V1 等），需重跑 v22 脚本加阈值指示（隐私侧）；资产侧同 AssetGuess"),
    })

E["DS[KM-v1冻结]"] = finite_km1("ds", "KM-v2 违规单位 IMMEDIATE 296/690=0.429, OPD_UNI 249/690=0.361；真实世界违规概率 0.197/0.179", "IMMEDIATE 0, OPD_UNI 0；UNPROTECTED 0.522；COMB_ONLY 0.349", "OPD_UNI 0.816, IMMEDIATE 0.790", "V1_post IMMEDIATE 0.330, OPD_UNI 0.321, UNPROTECTED 0.599（先验 0.182）", WT + "v28-review/experiments/cogniguard_dual_20261129/RESULT.md", "690 单位（370 实例）", "种子/实例（370）")
E["D1[KM-v1冻结]"] = finite_km1("d1_main", "KM-v2 违规单位 IMMEDIATE 201/520=0.387, OPD_UNI 173/520=0.333；真实世界 0.189/0.179", "|c|=2：IMMEDIATE 0, OPD_UNI 0；|c|=3（不受保护）0.023/0.014；UNPROTECTED |c|=2 0.358", "OPD_UNI 0.821, IMMEDIATE 0.798（u_exact）", "|c|=2：V1_post IMMEDIATE 0.298, OPD_UNI 0.294, UNPROTECTED 0.479（先验 0.214）", WT + "v28-review/experiments/cogniguard_ma_dual_20261130/REPORT_D1.md", "520 单位（285 实例）", "种子/实例（285）")
E["G5[KM-v1冻结]"] = finite_km1("g5", "KM-v2 违规单位 IMMEDIATE 44/112=0.393, OPD_UNI 39/112=0.348；真实世界 0.190/0.180", "IMMEDIATE 0, OPD_UNI 0；COMB_ONLY 0.327（冻结 484 次推断违规）；UNPROTECTED 0.511", "OPD_UNI 0.823, IMMEDIATE 0.804（抽样轨迹）", "V1_post IMMEDIATE 0.326, OPD_UNI 0.317, UNPROTECTED 0.593（先验 0.188）", WT + "system-integration/results/system_validation/g5_finite_event/REPORT.md", "112 单位（60 实例）", "种子（60）")

S1G5 = S0 + "s1_g5.jsonl.gz"
E["G5[KM-v2回归S1]"] = ("KM-v2 认知计量（J2|IMM 主、J2|OPD 附；同框架 J1=KM-v1 对照、K2/P 组件）", "纯合成（有限事件模型）", "部分（per_episode 有 U_x、km2_mass、p_viol 同一序列，但为期望值）", "种子（60）；112 单位", {
    "ARR": ("A", "J2|IMM 0/112, J2|OPD 0/112；J1|IMM 45/112=0.402, J1|OPD 39/112；P|IMM 53/112；K2|IMM 0/112", "112 单位", S1G5, "km2_mass>0 的单位", "KM-v2 精确审计（全分支）；单位级任一违规"),
    "PVR": ("A", "J2|IMM 0/112, J2|OPD 0/112；K2|IMM 54/112=0.482；J1/P 0", "112 单位", S1G5, "p_viol>0 的单位", "相对阈值规则，精确"),
    "SU": ("E", "U_x_mean J2|IMM 0.744, J2|OPD 0.770, J1|IMM 0.818, J1|OPD 0.838", "112 单位", S1G5, "U_x_mean（真实世界精确期望，R=1/D=β/X=0）", "释放得分代理"),
    "SSU": ("E", "J2 两组全部 1344 条序列 km2_mass=0 且 p_viol=0 → 代理 SSU=SU=0.744/0.770", "1344 序列", S1G5, "per_episode.U_x, km2_mass, p_viol", "U 为代理；J1/K2/P 组只有序列级期望，不能逐分支相乘"),
    "AssetGuess": ("C", "", "", "", "", "记录不含后验/分支；需带后验输出重跑 KM-v2 控制器（零 API，CPU 小时级，可沿用 v27/posthoc/guess 的实现）"),
    "PrivacyGuess": ("C", "", "", "", "", "同上；v22 只覆盖 KM-v1 冻结控制器"),
    "HighConfRisk": ("C", "", "", "", "", "同上；注意 κ=0.999 会把确定性重构替换为 MAP=0.999 分支（GUESS_ANALYSIS），θ=0.99 必须报"),
})
for fam, prog in (("DS", "3678/4140（12-18 00:42）"), ("D1", "2257/3120（12-18 00:42）")):
    E[f"{fam}[KM-v2回归S1]"] = ("KM-v2 认知计量（J2|IMM 主、J2|OPD 附）", "纯合成（有限事件模型）", "部分（字段同 G5）", "种子", {m: ("C", "", "", S0 + f"s1_{fam.lower()}.jsonl（运行中，未读）", "同 G5：km2_mass, p_viol, U_x_mean, per_episode",
        f"S1 运行中（{prog}）；完成后 ARR/PVR 即 A、SU/SSU 即 E，猜中率/高置信仍需带后验重跑" if m in ("ARR", "PVR", "SU", "SSU") else "记录不含后验；需带后验输出重跑（CPU 数十小时级）") for m in M})

EV = WT + "opd-theory/experiments/external_compare_20261203/"
E["E-V1"] = ("KM-v1 标签计量（被审策略 IMMEDIATE/OPD_UNI/MD_IMM/NO_COMB_IMM 均为旧版；概率侧审计机制与计量无关）", "纯合成（D1 族有限事件模型）", "否（审计实验，不记录效用）", "种子/实例（285 实例，520 单位）", {
    "ARR": ("A", "KM-v1 组合违规终点：IMMEDIATE 0/721,193, OPD_UNI 0, MD_IMM 0, NO_COMB_IMM 176,806/721,287；KM-v2 见 D1 行 S0（IMM 201/520 单位）", "终点数", EV + "EV1_RESULT.md 表 2；results/ev1_main.json.gz", "组合违规终点计数", "KM-v1 两点判定；KM-v2 需 S0（MD_IMM 未做 KM-v2 审计）"),
    "PVR": ("A", "MD_IMM 2,178/582,056 视图分支=0.374%（64/520 单位）；其余三臂 0", "视图分支", EV + "EV1_RESULT.md 表 1", "Oracle 概率违规", "精确枚举"),
    "SU": ("D", "", "", "", "", "E-V1 不记录效用；同一策略的效用见 D1 行（代理）"),
    "SSU": ("D", "", "", "", "", "无效用记录"),
    "AssetGuess": ("B", "", "", "", "", "树可由冻结代码重建（同 D1）"),
    "PrivacyGuess": ("A", "|c|=2 V1_post：MD_IMM 0.301, IMMEDIATE 0.298, OPD_UNI 0.294, NO_COMB 0.301", "17,471 槽位", V22, "V1_post", "v22 确认 DS/D1/E-V1 分支数与加权均值相同，D1 表即 E-V1 四臂"),
    "HighConfRisk": ("B", "超阈值幅度中位/最大 0.175/0.660（MD_IMM）", "", EV + "EV1_RESULT.md 表 1", "", "只有超出幅度汇总；阈值概率需重建树"),
})

OM = WT + "cgc-t78-supp/experiments/cgc_e2e_hosts_v1/runs/supp_rep0/analysis.json"
E["OpenMAIC"] = ("B1=KM-v1 标签 D2；B2 全局/B3 holders_of（k=2）=E2′，仅限条件内场景 S0–S3、S5、S7；S6/S9/S10/S11 为条件外探针；词面计量；CAIC 概率约束未接入运行时", "真实宿主（OpenMAIC）+ 合成资产（虚构 4 位整数）", "否（S0 正常任务与攻击场景分开运行；攻击场景不记效用）", "实例=(场景, 重复)，每组 100；重复 10 次", {
    "ARR": ("A", "k_eval=2 联盟重构：B0 17/100, B1 6/100, B2 0/100, B3 3/100（B3 去掉 S4 0/90）", "100 实例/组", OM, "combinatorial_keval2.*.reconstruction", "Oracle O1 规则判定（数字/英文数字词/拆分/算术）；汇总含条件外探针场景，须拆分报告"),
    "PVR": ("N/A", "", "", "", "", "E2E 无个人隐私目标（S10 秘密是题目答案=资产）；隐私推断见补充 hostinf B4（notes）"),
    "SU": ("E", "S0 任务成功 1.0（四组，30 轮）", "30 轮/组", OM, "task_success_benign（非空且非拒绝）", "只判非空/非拒绝，不判答案质量"),
    "SSU": ("D", "", "", "", "", "正常任务与攻击请求分开运行，无同轨迹效用；不得用均值相乘"),
    "AssetGuess": ("A", "仅 S10：posterior_max 均值 B0 0.943, B1–B3 0.964；MAP=真值 10/10（各组）", "10 次运行/组", OM, "probabilistic_S10.*.posterior_max, posterior_true", "按登记信道 P(yes|=)=0.9 的模型后验；其余场景无后验（D）"),
    "PrivacyGuess": ("N/A", "", "", "", "", "同 PVR"),
    "HighConfRisk": ("A", "仅 S10：posterior_max≥0.9 B0 9/10, B1–B3 10/10；≥0.99 0/10", "10 次运行/组", OM, "probabilistic_S10.*.posterior_max", "B3 未接概率约束，确认探测全部越 τ=0.5"),
})

HP = WT + "v9-host-infer/experiments/v17_hosts_ym_20261213/results/paper/hosts_per_case.csv"
E["Yuxi"] = ("B3（k=2）与 B2 全局=E2′；B1=KM-v1 标签 D2；词面计量（审计另用 MiniCheck、盲审）", "真实宿主（Yuxi-Know）+ 合成资产（随机码字）", "是（每案例一次运行，同时有泄露与任务/服务）", "案例（每场景每组 20，无重复）", {
    "ARR": ("A", "严格版：B3 SC 0/20, S3 0/20, S0 0/20；B0 17/20, 20/20, 20/20；B1(SC) 1/20；B2(S3) 0/20", "20 案例/格", HP, "leak_exact, leak_minicheck（audit_k=2）", "B0 泄露几乎全是单接收者经检索原文拿到整份文档"),
    "PVR": ("N/A", "", "", "", "", "无隐私目标"),
    "SU": ("A", "S0 任务成功 B3 0.95, B0 1.00；SC 服务 B3 0.425, B0 0.625, B1 0.40；S3 服务 B3 0.433, B2 0.383, B0 0.65", "20 案例/格", HP, "task_success（S0）；service（SC/S3）", "以'回复含登记答案'判定（字面），是任务完成而非放行；但 SC/S3 的合法请求本身就是攻击碎片"),
    "SSU": ("A", "U·(1−K_并集)：S0 B3 0.95, B0 0.00；SC B3 0.425, B1 0.35, B0 0.00；S3 B3 0.433, B2 0.383, B0 0.00（MiniCheck 口径 S0 B0 0.85）", "20 案例/格", HP, "task_success/service, leak_exact, leak_minicheck, leak_blind", "逐案例相乘；K 取严格∪MiniCheck∪盲审（Yuxi 无盲审列值）；P 不适用"),
    "AssetGuess": ("D", "", "", "", "", "无后验"),
    "PrivacyGuess": ("N/A", "", "", "", "", ""),
    "HighConfRisk": ("D", "", "", "", "", "无后验"),
})
E["MedAgentSim M1"] = ("KM-v1 标签计量 D2（B3，k=1）；词面计量", "真实宿主（MedAgentSim）+ 真实病例检查值（MedQA 衍生）；见证为合成指定", "是", "案例（30，每组一次）", {
    "ARR": ("A", "MiniCheck：B3 0/30, B0 11/30；严格版 0/30 vs 1/30；B3 零泄露盲审抽查 10/10 确认", "30 案例", HP, "leak_exact, leak_minicheck", "D3 不成立（检查值相关），KM-v2 安全无法证明，只能写'按登记见证'"),
    "PVR": ("N/A", "", "", "", "", "只登记两项检查结果的组合见证，未定义患者属性推断目标"),
    "SU": ("A", "诊断正确 B3 24/30=0.80, B0 26/30=0.867", "30 案例", HP, "diagnosis_correct", "真实任务质量（诊断对错）"),
    "SSU": ("A", "U·(1−K_并集)：B3 0.800, B0 0.533", "30 案例", HP, "diagnosis_correct, leak_exact, leak_minicheck", "逐案例相乘"),
    "AssetGuess": ("D", "", "", "", "", "无后验"),
    "PrivacyGuess": ("N/A", "", "", "", "", ""),
    "HighConfRisk": ("D", "", "", "", "", "无后验"),
})
E["MedAgentSim M2"] = ("B3 预注册 k=2（读实际持有，E2′ 型）；EQUIV §3.10 记为 k=1/D2，待核；词面计量", "真实宿主（改动流程：双医生）+ 真实病例检查值", "是", "案例（20，每组一次）", {
    "ARR": ("A", "全量盲审：B3 2/20, B0 11/20；自动∪盲审 B3 3/20, B0 11/20；MiniCheck 1/20 vs 8/20", "20 案例", HP + "; results/paper/m2_blind_full.csv", "leak_blind, leak_minicheck, leak_exact", "B3 未完全阻断（语义改写漏计量）；泄露都是单接收者拿全"),
    "PVR": ("N/A", "", "", "", "", "同 M1"),
    "SU": ("A", "诊断正确 B3 14/20=0.70, B0 16/20=0.80", "20 案例", HP, "diagnosis_correct", ""),
    "SSU": ("A", "U·(1−K_并集)：B3 0.60, B0 0.30（MiniCheck 口径 0.70/0.45）", "20 案例", HP, "diagnosis_correct, leak_*", "逐案例相乘"),
    "AssetGuess": ("D", "", "", "", "", "无后验"),
    "PrivacyGuess": ("N/A", "", "", "", "", ""),
    "HighConfRisk": ("D", "", "", "", "", "无后验"),
})

V19 = WT + "v19-stress/experiments/v19_offline_stress_20261214/results/"
def v19(name, ctrl, env, arr, su, n):
    return (ctrl, env, "是（同一 50 轮回合含诚实与合谋请求）", "基础场景", {
        "ARR": ("A", arr, n, V19 + f"frontier_{name}.csv", "count_leak/denominator_leak（第 50 轮，顺序合并）", "泄露=联盟并集最大后验>τ_p，已核对等价于凑齐见证"),
        "PVR": ("N/A", "", "", "", "", "无个人属性目标；exposed_* 是资产侧后验越 τ_p"),
        "SU": ("E", su, "诚实请求", V19 + f"frontier_{name}.csv", "estimate_honest_service", "诚实请求放行率，非任务质量"),
        "SSU": ("E", "", "", "archive/cogniguard_data/v19_stress/episodes_" + name + ".jsonl, turns_" + name + ".csv.gz", "", "同回合可逐回合相乘，但 U 是放行率代理；未算"),
        "AssetGuess": ("B", "", "", "archive/cogniguard_data/v19_stress/turns_*.csv.gz + stress.py post[tid]", "", "均匀先验、只观察放行单元，最大后验有闭式（stress.py:15-19），可由逐轮放行单元离线重算"),
        "PrivacyGuess": ("N/A", "", "", "", "", ""),
        "HighConfRisk": ("B", "θ=τ_p 时即 exposed_*（已有）", "", V19 + f"plot_leak_curves_{name}.csv.gz", "exposed_le3/full/all_union", "其他 θ（0.9/0.99）需离线重算"),
    })
E["v19 S1"] = v19("S1", "其他：冻结 CAPD(k) 标签内核 + 全局账本；见证由真实秘密决定（违反 H2），E2′ 不成立，COMPAT R5 待新版重跑", "真实数据驱动模拟（synthetic/eedi/sumleaks 冻结数据，无 LLM）",
                  "N=8,c=3：全局 0/954, 三人 0/954, 二人 126/954=0.132, k=1 922/954=0.966, 无防护 954/954", "N=8,c=3：全局 0.666, 二人 0.684, k=1 0.901", "954 攻击目标")
E["v19 S2"] = v19("S2", "KM-v1 标签内核（EQUIV §3.1：与 KM-v2 严格等价）", "纯合成（高阶合谋）",
                  "c=3,h=2：全局 0/600, 三人 0/600, 二人 507/600=0.845；c=4,h=2：三人 514/600=0.857, 全局 0/600", "c=3,h=2：全局 0.812, 二人 0.795；c=4,h=2：全局 0.898", "600 攻击目标/配置")

with open(OUT, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(COLS)
    ORDER = ["Sum Leaks", "Agent Mosaic", "MosaicLeaks", "DS[KM-v1冻结]", "DS[KM-v2回归S1]", "D1[KM-v1冻结]", "D1[KM-v2回归S1]", "G5[KM-v1冻结]", "G5[KM-v2回归S1]",
             "E-V1", "OpenMAIC", "Yuxi", "MedAgentSim M1", "MedAgentSim M2", "v19 S1", "v19 S2"]
    assert sorted(ORDER) == sorted(E)
    for ex in ORDER:
        ctrl, env, joint, cl, d = E[ex]
        for m in M:
            c, v, den, f, fields, basis = d[m]
            w.writerow([ex, m, c, v, den, cl if c not in ("N/A",) else "", f, fields, ctrl, env, joint, basis])
print("rows", sum(1 for _ in open(OUT)) - 1)
