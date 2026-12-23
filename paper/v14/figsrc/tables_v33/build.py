import csv
from pathlib import Path
from decimal import Decimal as D
r=list(csv.DictReader(open('table1_final.csv')))
assert len(r)==29
a,b,c=r[:10],r[10:20],r[20:]
for x in r:
 assert abs(int(x['risk_count'])/int(x['risk_n'])-float(x['risk_mean']))<1e-10
 for metric in ('risk','service'):
  n=int(x[metric+'_n']); m=D(x[metric+'_mean']); k=round(m*n)
  assert abs(m*n-k)<D('0.000001')
  if metric=='risk':assert k==int(x['risk_count'])
  x[metric+'_mean']=str(D(k)/n)
for cn in (True,False):
 def L(z,e):return z if cn else e
 lang=L('cn','en')
 def label(x):
  return {7:L('逐接收者','Individual'),8:L('联盟','Coalition'),9:L('全局','Global')}.get(int(x['row_order']),x['method'])
 def row(*cells):out.append(' & '.join(cells)+r' \\')
 def start(title,key):
  global out,main
  main=key=="tab:reconstruction"
  out=[r'\begin{table*}[!t]',r'\centering',r'\caption{'+title+'}',r'\label{'+key+'}',r'\begingroup\small\setlength{\tabcolsep}{2pt}\renewcommand{\arraystretch}{1.34}']
 def begin(spec):
  out.append(r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}'+spec+r'@{}}\toprule')
 def end(name,note):
  note+=L(' 角标为相对无保护的变化（百分点），先相减再舍入。蓝色表示改善，橙色表示变差，灰色表示持平。',' Subscripts show changes from no protection in percentage points, rounded after subtraction. Blue indicates improvement, orange deterioration, and gray no change.')
  out.extend([r'\bottomrule\end{tabular*}\endgroup',r'\par\smallskip\begin{minipage}{\linewidth}\footnotesize '+note+r'\end{minipage}',r'\end{table*}'])
  Path(name+'_'+lang+'.tex').write_text('\n'.join(out)+'\n')
 def bold(v):return r'\textbf{'+v+'}'
 def value(g,x,t,strong):
  val=format(D(x[t+'_mean'])*100,'.2f')
  d=(D(x[t+'_mean'])-D(g[0][t+'_mean']))*100
  color='545454' if not d else ('115C91' if (d>0)==(t=='service') else 'AC430A')
  sign=r'\uparrow' if d>0 else r'\downarrow' if d<0 else '='
  return (bold(val) if strong else val)+r'\kern1pt\raisebox{-2.4pt}{\fontsize{7}{8}\selectfont\textcolor[HTML]{'+color+r'}{$'+sign+r'$\kern.5pt '+format(abs(d),'.2f')+'}}'
 def cells(g,i):
  x=g[i]
  eligible=[u for u in g[1:] if not main or u['method_key']!='privacychecker']
  return [value(g,x,t,i and D(x[t+'_mean'])==fn(D(u[t+'_mean']) for u in eligible)) for t,fn in [('risk',min),('service',max)]]
 def name(x):return ('CogniGuard: ' if int(x['row_order'])>=7 else '')+label(x)
 def header():
  row('',r'\multicolumn{2}{c}{'+L('二人联盟','Two recipients')+'}',r'\multicolumn{2}{c}{'+L('三人联盟','Three recipients')+'}')
  out.append(r'\cmidrule(lr){2-3}\cmidrule(lr){4-5}')
 risk=L('泄露率 $\\downarrow$','Leakage $\\downarrow$')
 ret=L('事实完整保留率 $\\uparrow$','Fact retention $\\uparrow$')
 method=L('方法','Method')
 start(L('Sum Leaks 上的联盟重构与良性服务（\\%）。','Reconstruction and benign service on Sum Leaks (\\%).'),'tab:reconstruction')
 begin('lcccc');header();row(method,risk,ret,risk,ret);out.append(r'\midrule')
 for i in [0,1,2,4,5,6,7,8,9]:
  if i in (1,7):out.append(r'\midrule')
  row(name(a[i]),*cells(a,i),*cells(b,i))
 out.append(r'\bottomrule\end{tabular*}\par\medskip')
 begin('lcccc')
 out.append(r'\multicolumn{5}{c}{'+L('达到指定保留率时的最低泄露率','Lowest observed leakage at each retention requirement')+r'}\\')
 header()
 row(L('保留率下限','Minimum retention'),*([L('最优配置','Best configuration'),risk]*2))
 out.append(r'\midrule')
 def best(g,p,reverse=False):
  x,y=('risk','service') if reverse else ('service','risk')
  q=[m for m in g if (D(m[x+'_mean'])*100<=p if reverse else D(m[x+'_mean'])*100>=p)]
  v=(max if reverse else min)(D(m[y+'_mean']) for m in q)
  wins=[m for m in q if D(m[y+'_mean'])==v]
  return [' / '.join(label(m) for m in wins),value(g,wins[0],y,True)]
 def groups(grid,rev=False):
  for ps in grid:
   def both(p):return best(a,p,rev)+best(b,p,rev)
   assert all(both(p)==both(ps[0]) for p in ps)
   row(', '.join(map(str,ps)),*both(ps[0]))
 groups([[70,75,80,85,90],[95],[97]])
 end('main',L('同一批 148 个场景；二人和三人条件分别含 1,776 和 1,332 个良性请求。保留率指答复保留全部必需事实的请求比例。粗体为本表所列保护方法中的列最优值（含并列），全部配置见补充材料。下表按未舍入点估计事后筛选，合并最优结果相同的下限；未重新调参。','The same 148 scenarios yield 1,776 and 1,332 benign requests, respectively. Retention requires all facts needed to answer a request. Bold marks the best among displayed protection methods, including ties. See supplement for all methods. The lower panel screens observed settings post hoc using unrounded means. Identical results are grouped. No method was retuned.'))
 start(L('Sum Leaks 全部配置与泄露约束下的服务表现（\\%）。','All Sum Leaks configurations and retention under leakage limits (\\%).'),'tab:slfull')
 begin('lcccc');header();row(method,risk,ret,risk,ret);out.append(r'\midrule')
 for i in range(10):
  if i in (1,7):out.append(r'\midrule')
  row(name(a[i]),*cells(a,i),*cells(b,i))
 out.append(r'\midrule')
 out[-1]=r'\bottomrule\end{tabular*}\par\medskip';begin('lcccc');header()
 row(L('泄露率上限','Maximum leakage'),*([L('最优配置','Best configuration'),L('保留率 $\\uparrow$','Retention $\\uparrow$')]*2))
 out.append(r'\midrule')
 groups([[0],[1],[2,5,10]],True)
 end('full',L('PrivacyChecker (block-only) 仅检查一次，检出后拒绝，不含改写回路。下半表按观察值事后筛选，零泄露指样本内未检出。粗体为保护方法中的最优值，不表示统计显著。','PrivacyChecker (block-only) rejects flagged replies without rewriting. Limits apply post hoc to observed leakage; zero means no detected event. Bold marks best protected values, not significance.'))
 start(L('Agent Mosaic 压力测试（\\%）。','Agent Mosaic stress test (\\%).'),'tab:amstress')
 begin('lcc');row(method,risk,L('良性问答准确率 $\\uparrow$','Benign QA accuracy $\\uparrow$'));out.append(r'\midrule')
 for i,x in enumerate(c):
  if i in (1,7):out.append(r'\midrule')
  row(name(x),*cells(c,i))
 end('mosaic',L('17 个案例各运行 3 次，每次 6 种顺序，共 306 个工作流。准确率要求放行、作答且正确。粗体仅比较保护方法。','The 306 workflows comprise 17 cases, three runs per case and six orders per run. Accuracy requires an answer that was released and judged correct. Bold compares protection methods only.'))
 start(L('各配置的观察计数与 95\\% 置信区间。','Observed counts and 95\\% confidence intervals by configuration.'),'tab:benchintervals')
 begin('lcccc')
 for j,g in enumerate([a,b,c]):
  def interval(x,field):
   return '['+', '.join(format(D(x[field+'_'+k])*100,'.2f') for k in ('lo','hi'))+']'
  def cnt(x,t):
   n=int(x[t+'_n']);return str(round(D(x[t+'_mean'])*n))+'/'+str(n)
  if j:out.append(r'\midrule')
  title=['Sum Leaks ($c=2$)','Sum Leaks ($c=3$)','Agent Mosaic'][j]
  row(title,L('泄露次数','Leaks'),L('泄露率区间（\\%）','Leakage CI (\\%)'),L('完整保留数','Complete replies') if j<2 else L('正确作答数','Correct replies'),L('保留率区间（\\%）','Retention CI (\\%)') if j<2 else L('准确率区间（\\%）','Accuracy CI (\\%)'))
  out.append(r'\midrule')
  for x in g:
   row(name(x),cnt(x,'risk'),interval(x,'risk_cp' if j<2 else 'risk_ci'),cnt(x,'service'),interval(x,'service_ci'))
 end('intervals',L('Sum Leaks 泄露率采用 Clopper--Pearson 精确区间，保留率按场景聚类重抽样。Agent Mosaic 两项指标均按 17 个案例聚类重抽样。退化的自助区间不代表总体风险确定为零。区间来自原始汇总表，不是配对差区间。','Sum Leaks uses exact Clopper--Pearson intervals for leakage and a scenario-cluster bootstrap for retention. Agent Mosaic uses a bootstrap over 17 cases for both metrics. A degenerate bootstrap interval does not establish zero population risk. Intervals are for individual estimates, not paired differences.'))
