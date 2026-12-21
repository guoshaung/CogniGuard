"""Build booktabs bodies directly from the comparison tables."""
from data import tab1,tab2,out
def tabbody(cols,body):
 return r'''\begingroup
\fontsize{8.6}{10.6}\selectfont
\setlength{\tabcolsep}{2.5pt}
\renewcommand{\arraystretch}{1.20}
\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}'''+cols+r'''@{}}
\toprule
'''+body+r'''\bottomrule
\end{tabular*}
\endgroup
'''
rowend=' '+chr(92)*2+'\n'
def table1():
 d=tab1()
 s=r''' & \multicolumn{2}{c}{Sum Leaks ($c=2$)} & \multicolumn{2}{c}{Sum Leaks ($c=3$)} & \multicolumn{2}{c}{Agent Mosaic} \\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}
Method & Leak $\downarrow$ & Retain $\uparrow$ & Leak $\downarrow$ & Retain $\uparrow$ & Leak $\downarrow$ & Accuracy $\uparrow$ \\
\midrule
'''
 trans={'None':'No protection','Individual ledger':r'Individual ledger ($k=1$)','Coalition ledger':r'Coalition ledger ($k=c$)'}
 for a,b in d.items():
  if a=='Individual ledger':s+='\\midrule\n'
  s+=' & '.join([trans.get(a,a)]+[x or '---' for x in b])+rowend
 (out/'tab_reconstruction.tex').write_text(tabbody('lcccccc',s))
def table2():
 d=tab2()
 s=r''' & \multicolumn{4}{c}{OULAD} & \multicolumn{4}{c}{UCI Student Performance} \\
\cmidrule(lr){2-5}\cmidrule(lr){6-9}
 & \multicolumn{2}{c}{Course outcome} & \multicolumn{2}{c}{Disability} & \multicolumn{2}{c}{Final grade} & \multicolumn{2}{c}{Weekend drinking} \\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}
Method''' + r' & $\Delta R\downarrow$ & $U\uparrow$'*4 +rowend+'\\midrule\n'
 trans={'NONE':'No protection','STATIC':'Static restriction','E1':'E1: ratio bound','E2':'E2: mutual information','E3':'E3: knowledge policy','P1':'Per-recipient (P1)','P2':r'\textbf{CogniGuard-P (P2)}'}
 for a,b in d.items():
  if a=='P1':s+='\\midrule\n'
  vals=[f'{x:.3f}'+(r'\rlap{$^{\dagger}$}' if i%2 and x<.75 else '') for i,x in enumerate(b)]
  s+=' & '.join([trans[a]]+vals)+rowend
 (out/'tab_privacy.tex').write_text(tabbody('lcccccccc',s))
if __name__=='__main__':table1();table2()
