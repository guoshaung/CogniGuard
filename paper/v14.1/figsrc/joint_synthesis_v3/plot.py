# guoshaung/CogniGuard @481d8e53 experiments/v32_algorithm_enhancement/results/formal/QJ_main_table.csv
import csv,os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
mpl.rcParams.update({'font.family':'Inter','font.size':7.4,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False})
D={(r['quantity'],r['baseline']):r for r in csv.DictReader(open('QJ_main_table.csv')) if r['condition'].startswith('pooled')}
ink='#20252E';muted='#545B6A';grid='#E3E6EB';axis='#858B93'
slate,cloud='#636986','#C6CADB'
jade,mint='#087369','#7BCBB2'
M=['SEP-Cert','SEP-Select','B4','B4mix-same']
names=['Certify','Select','Combine','Mix']
def v(q,b,k='mean'):return float(D[q,b][k])
W=180/25.4*72;H=304
f=plt.figure(figsize=(W/72,H/72))
M=[M[0],M[1],M[3]]
C=[slate,mint,jade]
for r in csv.DictReader(open('QJ_main_table.csv')):
 if r['quantity']=='dJ' and r['condition'] in ['1/2','3/4']: D[r['condition'],r['baseline']]=r
def txt(x,y,t,sz=8,b=False,c=ink,ha='center'):
 f.text(x/W,1-y/H,t,fontsize=sz,ha=ha,va='center',color=c,weight='bold' if b else 'normal')
for i,t in enumerate(['CG-C vs. Sep-Cert','CG-C vs. Sep-Select','CG-C vs. Sep-Mix']):
 x=W*(i+.5)/3
 f.add_artist(plt.Rectangle(((x-53)/W,1-14/H),12/W,6.5/H,transform=f.transFigure,color=C[i],lw=0))
 txt(x+7,10.5,t,8.25,True)
 txt(x,24,['Certify the two single-objective choices','Select from both candidate sets','Optimize a mix within each option'][i],7.25,False,muted)
def pane(x,y,w,cap,qs,labs,lim,step,unit=False):
 h=86
 a=f.add_axes([x/W,1-(y+h)/H,w/W,h/H])
 a.set_xlim(-.5,len(qs)-.5);a.set_ylim(0,lim)
 ticks=np.arange(0,lim+.00001,step)
 a.set_yticks(ticks,[('%.2f'%u if u and unit else '%g'%u) for u in ticks]);a.set_xticks(range(len(qs)),labs)
 a.tick_params(length=0,pad=3,colors=ink,labelsize=7.6);a.tick_params(axis='y',colors=muted,labelsize=7.2)
 a.spines[:].set_visible(False);a.spines['bottom'].set_visible(True);a.spines['bottom'].set_color(axis);a.spines['bottom'].set_linewidth(.6)
 a.set_axisbelow(True);a.grid(axis='y',color=grid,lw=.48)
 txt(x+w/2,y+h+26,cap,8.45,True)
 for i,q in enumerate(qs):
  for j,m in enumerate(M):
   k=q if unit or q in ['rescue','strict'] else 'multiround_B5_minus:'+q
   lo,z,hi=np.array([v(k,m,t) for t in ['lower_97.5','mean','upper_97.5']])*(1 if unit else 100)
   if q=='refuse':lo,z,hi=-hi,-z,-lo
   xx=i+(j-1)*.264
   a.bar(xx,z,.232,color=C[j])
   a.errorbar(xx,z,yerr=[[z-lo],[hi-z]],fmt='none',ecolor=ink,capsize=2,elinewidth=.63,capthick=.65)
   a.annotate(f'{z:.3f}' if unit else f'{z:.1f}',(xx,hi),xytext=(0,3.1),textcoords='offset points',ha='center',fontsize=6.65 if unit else 7.1,color=deep if j==2 else ink,weight='bold' if j==2 else 'normal')
deep='#076860'
pane(24,46,248,'(a)  Immediate utility gain',['1/2','3/4','dJ'],['τ = 0.50','τ = 0.75','Pooled'],.23,.05,True)
pane(302,46,205,'(b)  Visit-weighted share of states (%)',['strict','rescue'],['Higher utility','Zero to positive'],40,10)
pane(24,181,248,'(c)  Multi-round service gains (pp)',['SU_task','later_service','refuse'],['Task utility','Later service','Fewer refusals'],30,5)
pane(302,181,205,'(d)  Increase in guessing success (pp)',['bgT_post','bgS_post'],['Knowledge asset','Personal attribute'],17.5,4)
for ext in ['pdf','png','svg']:f.savefig('CogniGuard_Joint_Synthesis_v3.'+ext,dpi=350)

