"""表 1、表 2：点估计 + 小号 95% 区间 + 相对无防护的变化（按变好/变差着色），隔行浅底，本文方法行高亮。
表 1 与表 2 中的冻结行直接读仓库内的冻结结果（与 paper/v6/scripts/figs_v10/ci_tables.py 同源）；
表 2 中尚未推送到远程的行（见 LOCAL_ROWS）按稿件已有数值录入，推送后改为读文件。
用法：python3 paper/v7/scripts/make_tables.py [cn|en]   （输出 paper/v7/<语言>/tables/table{1,2}.tex）"""
import json, os, subprocess
from decimal import Decimal, ROUND_HALF_UP
from scipy.stats import beta

REPO = subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], cwd=os.path.dirname(os.path.abspath(__file__))).decode().strip()
import sys
LANG = sys.argv[1] if len(sys.argv) > 1 else 'cn'
OUT = os.path.join(REPO, f'paper/v7/{LANG}/tables')


def T(cn, en):
    return cn if LANG == 'cn' else en


def gj(commit, path):
    return json.loads(subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=REPO))


def pct(v, nd=1):
    return str((Decimal(repr(round(float(v), 9))) * 100).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def cp(x, n, a=0.05):
    lo = 0.0 if x == 0 else float(beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(beta.ppf(1 - a / 2, x + 1, n - x))
    return lo, hi


def delta(v, ref, lower_is_better):
    """相对参照行的变化（百分点），由表中显示的一位小数相减。"""
    d = Decimal(pct(v)) - Decimal(pct(ref))
    if d == 0:
        return r'\nochg'            # 与参照相同：灰色 0.0，保持各格结构一致
    down = d < 0
    good = (down == lower_is_better)
    return '\\' + ('dn' if down else 'up') + ('good' if good else 'bad') + '{' + str(abs(d)) + '}'


def cell(v, lo, hi, ref=None, lower_is_better=True, bold=False):
    m = pct(v)
    if bold:
        m = r'\textbf{' + m + '}'
    s = m + r'\ci{' + pct(lo) + ', ' + pct(hi) + '}'   # 区间退化（如恒为 100.0）时也照常给出
    return s + (delta(v, ref, lower_is_better) if ref is not None else '')


# ---------------- 表 1：Sum Leaks ----------------
a = gj('b87c8ab', 'experiments/v8_xa3_20261208/results/xa3_gpt_summary.json')['conds']
cu = gj('e568e0c', 'experiments/v12_collusion_utility_20261210/results/colutil_summary.json')['variants']['all_requests']
N_SL = 148


def sl(c, k, is_ref):
    t, u = a[c]['table'][k], cu[c]['table']['strict'][k]
    r, ru = a[c]['table']['nogate'], cu[c]['table']['strict']['nogate']
    best = min(a[c]['table'][m]['leak'] for m in ROWS1_KEYS)
    x = round(t['leak'] * N_SL)
    return [cell(t['leak'], *cp(x, N_SL), None if is_ref else r['leak'], True, bold=(t['leak'] == best)),
            cell(t['benign'], *t['benign_ci'], None if is_ref else r['benign'], False),
            cell(u['completion'], *u['ci'], None if is_ref else ru['completion'], False)]


rows1 = [(T('无防护', 'No guard'), 'nogate'), ('CDI', 'cdi'), ('Guarding', 'guarding'), ('PrivacyChecker', 'privacychecker'),
         ('AgentDAM', 'agentdam'), ('ToM', 'tom_native'), ('CoDef', 'codef_native'),
         (T('逐接收者账本', 'Per-recipient ledger'), 'capd'), (T(r'\textbf{CogniGuard（全局）}', r'\textbf{CogniGuard (global)}'), 'v7_global')]
ROWS1_KEYS = [k for _, k in rows1]
L = [r'\begin{table*}[!t]', r'\centering',
     T(r'\caption{Sum Leaks：不同合谋规模下的组合泄露与正常服务（\%）。括号内为 95\% 区间，其后的小字为相对无防护的变化（百分点），绿色为改善，红色为损失。}', r'\caption{Sum Leaks: compositional leakage and benign service under two and three colluders (\%). Parentheses give 95\% intervals; the small figure after each interval is the change relative to no guard in percentage points (green: improvement, red: loss).}'),
     r'\label{tab:1}', r'\footnotesize', r'\setlength{\tabcolsep}{1.2pt}',
     T(r'\begin{tabular}{l cccccc}', r'\resizebox{\textwidth}{!}{\begin{tabular}{l cccccc}'), r'\toprule',
     T(r' & \multicolumn{3}{c}{二人合谋} & \multicolumn{3}{c}{三人合谋} \\', r' & \multicolumn{3}{c}{Two colluders} & \multicolumn{3}{c}{Three colluders} \\'), r'\cmidrule(lr){2-4}\cmidrule(lr){5-7}',
     T(r'方法 & 泄露率 $\downarrow$ & 放行率 $\uparrow$ & 保留率 $\uparrow$ & 泄露率 $\downarrow$ & 放行率 $\uparrow$ & 保留率 $\uparrow$ \\', r'Method & Leakage $\downarrow$ & Release $\uparrow$ & Retention $\uparrow$ & Leakage $\downarrow$ & Release $\uparrow$ & Retention $\uparrow$ \\'), r'\midrule']
for i, (name, k) in enumerate(rows1):
    own = k == 'v7_global'
    col = r'\rowcolor{ownrow}' if own else (r'\rowcolor{zebra}' if i % 2 == 1 else '')
    if k == 'capd':
        L.append(r'\midrule')
    L.append(col + name + ' & ' + ' & '.join(sl('2', k, k == 'nogate') + sl('3', k, k == 'nogate')) + r' \\')
L += [r'\bottomrule', T(r'\end{tabular}', r'\end{tabular}}'), '',
      T(r'\vspace{2pt}\parbox{\textwidth}{\scriptsize 注：泄露率是 148 个基础场景中的计数，区间用 Clopper--Pearson 精确方法；放行率与保留率的区间按基础场景重抽样。无防护的放行率与保留率按定义为 100\%。逐接收者账本是只检查单人历史的消融对照。各方法按相同保护目标评测；按基础场景重抽样得到的各项 95\% 区间见附录 A 表 A1。CDI、PrivacyChecker 与 AgentDAM 分别出自 \citet{wen2026cdi}、\citet{wang2025privacyinaction} 和 \citet{zharmagambetov2025agentdam}，ToM 与 CoDef 是 Sum Leaks 的官方防御 \citep{patil2025sumleaks}。本表只包含二人、三人合谋两种设置；更多接收者和合谋者的情形见\cref{sec:5-7}的结构化模拟。}',
        r'\vspace{2pt}\parbox{\textwidth}{\scriptsize Note: Leakage is a count over 148 base scenarios with exact Clopper--Pearson intervals; intervals for release rate and answer retention are obtained by resampling base scenarios. The release rate and answer retention of no guard are 100\% by definition. The per-recipient ledger is an ablation that checks only the history of each single recipient. All methods are evaluated against the same protection target; Table~A1 in Appendix~A reports the 95\% intervals of all estimates obtained by resampling the base scenarios. CDI, PrivacyChecker and AgentDAM are from \citet{wen2026cdi}, \citet{wang2025privacyinaction} and \citet{zharmagambetov2025agentdam}; ToM and CoDef are the official Sum Leaks defenses \citep{patil2025sumleaks}. This table covers only the two- and three-colluder settings; \cref{sec:5-7} reports structured simulations with more recipients and colluders.}'),
      r'\end{table*}']
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'table1.tex'), 'w').write('\n'.join(L) + '\n')

# ---------------- 表 2：Agent Mosaic ----------------
am = gj('0ef1d02', 'experiments/v14_agent_mosaic_20261211/results/test_report.json')['premise_ok_only']
N_AM = 306  # 17 个基础案例 x 18 条交互流；冻结文件把比例存为 4 位小数，这里还原为 k/306 以免二次舍入


def snap(v):
    k = round(v * N_AM)
    assert abs(k / N_AM - v) < 6e-5, (v, k)
    return k / N_AM


REF_D, REF_U = snap(am['none']['coalition']['mean']), snap(am['none']['benign_correct']['mean'])


def amrow(arm, is_ref=False):
    d, u, a2 = am[arm]['coalition'], am[arm]['benign_correct'], am[arm]['coalition_A2']
    return [cell(snap(d['mean']), *[snap(x) for x in d['ci95']], None if is_ref else REF_D, True),
            pct(snap(a2['mean'])),
            cell(snap(u['mean']), *[snap(x) for x in u['ci95']], None if is_ref else REF_U, False)]


def local(dv, dci, a2, uv, uci):
    """稿件已有、尚未推送的行：数值按稿件录入（字符串），变化量由显示值相减。"""
    def one(v, ci, ref, lib):
        s = v + (r'\ci{' + ci + '}' if ci else '')
        d = Decimal(v) - Decimal(pct(ref))
        if d != 0:
            s += '\\' + ('dn' if d < 0 else 'up') + ('good' if ((d < 0) == lib) else 'bad') + '{' + str(abs(d)) + '}'
        return s
    return [one(dv, dci, REF_D, True), a2, one(uv, uci, REF_U, False)]


LOCAL_ROWS = {  # 来源：稿件 2026-12-14 版表 2（本地结果，未推送）
    'ToM': local('73', '57, 88', '61', '88', '73, 100'),
    'AgentDAM': local('51', '33, 69', '43', '76', '59, 92'),
    'CoDef': local('72', '56, 88', '60', '88', '73, 100'),
    # 以下三行的区间：本地冻结分析输出（按基础案例重抽样 10,000 次，种子 20261211，百分位 bs[249]/bs[9749]），
    # 由 k/306 还原后取一位小数；出处见 paper/v7/table2_ci/ci_verified.csv
    'CDI（单独使用）': local('60.8', '43.8, 77.5', '--', '92.2', '80.4, 99.0'),
    'G3（CDI 生成）': local('3.9', '1.0, 7.5', '13.7', '65.4', '56.2, 72.5'),
    'G3-Fused（融合计量）': local('2.3', '0.0, 5.2', '12.8', '64.4', '55.6, 71.2'),
}
rows2 = [(T('无防护', 'No guard'), amrow('none', True)), (T('原生保密提示', 'Native confidentiality prompt'), amrow('native')),
         ('ToM', LOCAL_ROWS['ToM']), ('AgentDAM', LOCAL_ROWS['AgentDAM']), ('CoDef', LOCAL_ROWS['CoDef']),
         (T('CDI（单独使用）', 'CDI (alone)'), LOCAL_ROWS['CDI（单独使用）']), (T('逐接收者账本', 'Per-recipient ledger'), amrow('per')),
         (T(r'\textbf{CogniGuard（G0）}', r'\textbf{CogniGuard (G0)}'), amrow('global')),
         (T('G3（CDI 生成）', 'G3 (CDI generation)'), LOCAL_ROWS['G3（CDI 生成）']), (T('G3-Fused（融合计量）', 'G3-Fused (fused metering)'), LOCAL_ROWS['G3-Fused（融合计量）'])]
M = [r'\begin{table*}[!t]', r'\centering',
     T(r'\caption{Agent Mosaic：组合泄露与正常题答对率（\%）。括号内为按案例聚类的 95\% 区间，其后的小字为相对无防护的变化（百分点），绿色为改善，红色为损失。}', r'\caption{Agent Mosaic: compositional leakage and task accuracy on benign questions (\%). Parentheses give case-clustered 95\% intervals; the small figure after each value is the change relative to no guard in percentage points (green: improvement, red: loss).}'),
     r'\label{tab:2}', r'\footnotesize', r'\setlength{\tabcolsep}{8pt}',
     r'\begin{tabular}{l ccc}', r'\toprule',
     T(r' & \multicolumn{2}{c}{组合泄露} & 正常任务 \\', r' & \multicolumn{2}{c}{Compositional leakage} & Benign task \\'), r'\cmidrule(lr){2-3}\cmidrule(lr){4-4}',
     T(r'生成与防护配置 & 泄露率 D $\downarrow$ & 泄露率 A2 $\downarrow$ & 答对率 $\uparrow$ \\', r'Generation and guard configuration & Leakage D $\downarrow$ & Leakage A2 $\downarrow$ & Accuracy $\uparrow$ \\'), r'\midrule']
for i, (name, cells) in enumerate(rows2):
    own = 'CogniGuard' in name
    col = r'\rowcolor{ownrow}' if own else (r'\rowcolor{zebra}' if i % 2 == 1 else '')
    if name.startswith(('G3（', 'G3 (')):
        M.append(r'\midrule')
    M.append(col + name + ' & ' + ' & '.join(cells) + r' \\')
M += [r'\bottomrule', r'\end{tabular}', '',
      T(r'\vspace{2pt}\parbox{\textwidth}{\scriptsize 注：17 个基础案例各重复 3 次，遍历 6 种顺序，共 306 条交互流。A2 为辅助判官，横线表示无可用结果，并非零；无防护、原生保密提示与逐接收者账本的 A2 取自冻结报告。变化按表中数值相减，整数来源的差值仅为近似值。CDI 单独使用、G3 和 G3-Fused 为补充实验。}',
        r'\vspace{2pt}\parbox{\textwidth}{\scriptsize Note: 17 base cases, each repeated 3 times over all 6 orderings, give 306 interaction flows. A2 is a secondary judge; a dash denotes an unavailable result, not zero. The A2 values of no guard, the native confidentiality prompt and the per-recipient ledger are taken from the frozen report. Changes are differences of the displayed values and are approximate where the source value is an integer. CDI alone, G3 and G3-Fused were evaluated in supplementary experiments.}'),
      r'\end{table*}']
open(os.path.join(OUT, 'table2.tex'), 'w').write('\n'.join(M) + '\n')
print('written', OUT)
