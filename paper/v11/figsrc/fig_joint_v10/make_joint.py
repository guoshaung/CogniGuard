"""Joint protection and service figure (v10). Reads the formal CSV exports of the v29 runs only:
  data/T1_main_table.csv  <- experiments/v29_cgc/results/formal/paper/T1_main_table.csv (commit 4fe92be lineage, main layer A)
  data/X1_main_table.csv, data/X2_crsr.csv <- experiments/v29_cgc/exec/results/exec_formal/paper/ (commit 93bde1a)
Bars = point estimates, whiskers = 95% seed-clustered bootstrap intervals from those files. No other numbers are used.
Run: python3 make_joint.py -> fig_joint_v10.pdf / .svg"""
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
plt.rcParams.update({'font.family':'serif','font.serif':['DejaVu Serif'],'font.size':7.5,'axes.linewidth':0.6,
    'xtick.major.width':0.6,'ytick.major.width':0.6,'pdf.fonttype':42,'svg.fonttype':'none'})
def load(path,key):
    d={}
    for r in csv.DictReader(open(path)):
        d[key(r)]=(float(r['mean' if 'mean' in r else 'est']),float(r['ci_lo']),float(r['ci_hi']))
    return d
T1=load('data/T1_main_table.csv',lambda r:(r['layer'],r['arm'],r['metric']))
X1=load('data/X1_main_table.csv',lambda r:(r['arm'],r['metric']))
X2=load('data/X2_crsr.csv',lambda r:(r['arm'],r['metric']))
ARMS=[('NONE','No protection'),('K2|IMM','Knowledge-only'),('P|IMM','Privacy-only'),('MOD','Modular'),('J2|IMM','Epistemic joint'),('CG-C','CogniGuard')]
EXEC=[('NOINFO','No information'),('NONE','No protection'),('J2|IMM','Epistemic joint'),('CG-A','Absolute cap'),('CG-B','Relative cap'),('CG-C','CogniGuard')]
dark='#1f3b63'; light='#8fb0d9'
def bars(ax,labels,s1,s2,n1,n2,ylabel,title):
    x=np.arange(len(labels)); w=0.38
    for off,s,c,n in ((-w/2,s1,dark,n1),(w/2,s2,light,n2)):
        m=np.array([v[0] for v in s])*100; lo=m-np.array([v[1] for v in s])*100; hi=np.array([v[2] for v in s])*100-m
        ax.bar(x+off,m,w,color=c,edgecolor=c,lw=0.4,label=n,zorder=2)
        ax.errorbar(x+off,m,yerr=[lo,hi],fmt='none',ecolor='#333',elinewidth=0.6,capsize=1.6,capthick=0.6,zorder=3)
        for xi,mi in zip(x+off,m):
            if mi<0.05: ax.text(xi,1.2,'0',ha='center',va='bottom',fontsize=6,color=c if c==dark else '#4a6f9d')
    ax.set_xticks(x); ax.set_xticklabels(labels,rotation=30,ha='right',fontsize=6.8)
    ax.set_ylabel(ylabel); ax.set_title(title,fontsize=7.8,loc='left',pad=24)
    ax.set_ylim(0,100); ax.yaxis.grid(True,lw=0.4,color='#e3e3e3',zorder=0)
    for sp in ('top','right'): ax.spines[sp].set_visible(False)
    ax.tick_params(length=2)
    ax.legend(loc='lower left',bbox_to_anchor=(0.0,1.0),fontsize=6.4,frameon=False,handlelength=1.2,borderaxespad=0.2,ncol=1)
fig,axs=plt.subplots(1,3,figsize=(7.1,2.75),gridspec_kw={'wspace':0.32})
L=[n for _,n in ARMS]
bars(axs[0],L,[T1[('A',a,'ARR_exact')] for a,_ in ARMS],[T1[('A',a,'PVR')] for a,_ in ARMS],
     'Exact asset reconstruction','Privacy violation','Trajectory probability (%)','(a) Joint protection')
bars(axs[1],L,[T1[('A',a,'guess_rate')] for a,_ in ARMS],[T1[('A',a,'rec_0.9')] for a,_ in ARMS],
     'Asset guessing probability','Recovery with posterior $\\geq$ 0.9','Probability (%)','(b) Probabilistic recovery')
LE=[n for _,n in EXEC]
bars(axs[2],LE,[X1[(a,'after_pass')] for a,_ in EXEC],[X2[(a,'CRSR')] for a,_ in EXEC],
     'Post-repair test pass rate','Conditional repair success','Rate (%)','(c) Executable repair task')
fig.savefig('fig_joint_v10.pdf',bbox_inches='tight',pad_inches=0.02)
fig.savefig('fig_joint_v10.svg',bbox_inches='tight',pad_inches=0.02)
fig.savefig('preview.png',dpi=220,bbox_inches='tight',pad_inches=0.02)
