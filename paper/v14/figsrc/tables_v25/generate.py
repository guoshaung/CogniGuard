from pathlib import Path
import csv
from decimal import Decimal as D,ROUND_HALF_UP
def fmt(s,sign=False):
 v=(D(s)*100).quantize(D('0.1'),rounding=ROUND_HALF_UP)
 return ('+' if v>0 and sign else '')+str(v)
arms=['NONE','K2|IMM','P|IMM','MOD','J1|IMM','J2|IMM','CG-A','CG-B','GP-C','CG-C']
names=['无保护','仅知识保护','仅隐私保护','独立组合','标签级联合控制','重构级联合控制','仅绝对上限','仅相对上限','通用概率控制',r'\textbf{CogniGuard}']
metrics='guess_rate ARR_exact rec_0.9 viol sat PVR priv_gain SU_task refuse SSU_risk_task'.split()
rows={(r['arm'],r['metric']):r for r in csv.DictReader(open('T1_main_A.csv'))}
pairs={r['metric']:r for r in csv.DictReader(open('T4_CG_C_vs_J2_A.csv'))}
mat=[[fmt(rows[a,k]['mean']) for k in metrics] for a in arms]
for k in metrics:
 p=pairs['priv_guess' if k=='priv_gain' else k]
 assert int(p['missing_pairs'])==0
 assert abs(float(rows['CG-C',k]['mean'])-float(rows['J2|IMM',k]['mean'])-float(p['diff']))<1.1e-6
 assert all(rows[a,k]['n_units']==p['n_units'] for a in arms)
for j,c in enumerate('----. --+-+'.replace(' ','')):
 if c=='.':continue
 best=(max if c=='+' else min)(D(row[j]) for row in mat)
 for row in mat:
  if D(row[j])==best:row[j]=r'\textbf{'+row[j]+'}'
out=[r'''\begin{table*}[!t]
\centering
\caption{EduJoint 主队列上的资产恢复、个人属性推断与服务表现。}
\label{tab:joint}
\smallskip
\begingroup
\fontsize{8.5}{10.5}\selectfont
\setlength{\tabcolsep}{1.6pt}
\renewcommand{\arraystretch}{1.17}
\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l*{10}{c}@{}}
\toprule
& \multicolumn{5}{c}{知识资产} & \multicolumn{2}{c}{个人属性} & \multicolumn{3}{c}{服务} \\
\cmidrule(lr){2-6}\cmidrule(lr){7-8}\cmidrule(lr){9-11}
控制器 & 猜中率$\downarrow$ & 重构$\downarrow$ & 高置信$\downarrow$ & 越界$\downarrow$ & 触界 & 越界$\downarrow$ & 增益$\downarrow$ & 可得性$\uparrow$ & 拒绝$\downarrow$ & 安全效用$\uparrow$ \\
\midrule''']
for i,row in enumerate(mat):
 if i==6:out.append(r'\midrule')
 out.append(' & '.join([names[i]]+row)+r' \\')
out.append(r'\midrule')
for key,label in [('diff','配对差值'),('ci_lo',r'95\% 区间下限'),('ci_hi',r'95\% 区间上限')]:
 out.append(' & '.join([label]+['$'+fmt(pairs['priv_guess' if k=='priv_gain' else k][key],key=='diff')+'$' for k in metrics])+r' \\')
out.append(r'''\bottomrule
\end{tabular*}
\endgroup
\par\smallskip
\begin{minipage}{\linewidth}\footnotesize
主队列含 1,000 个实例，各测两个隐私阈值；可得性和安全效用按有任务覆盖的 1,990 个单元计算。除属性猜测增益（百分点）与安全效用（$\times100$）外，均为百分比。重构指精确重构，高置信指后验从低于 90\% 升至至少 90\%。对 $0<p_0<1$ 的资产取值，按统一上限 $b=\min\{\max(0.75,p_0),3p_0\}$ 评价。越界与触界分别统计出现 $q>b$ 和 $q=b>p_0$ 的轨迹概率质量，二者可重叠。粗体为带方向列的显示最优值（含并列），不表示显著性。末三行为 CogniGuard 减重构级联合控制的配对差及区间。
\end{minipage}
\end{table*}''')
Path('table3.tex').write_text('\n'.join(out)+'\n')
