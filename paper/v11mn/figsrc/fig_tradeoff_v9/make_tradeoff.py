"""Fig. 4 (v9): leakage vs service on the text benchmarks. Values are copied from Table 1(a) of the v9 manuscript
(frozen results; Sum Leaks per-recipient k=1 from experiments/v27/sumleaks_t1/SUMLEAKS_T1_CHECK.md).
No interpolation, no connecting lines. Run: python3 make_tradeoff.py  -> fig_tradeoff_v9.pdf"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'serif','font.serif':['DejaVu Serif'],'font.size':7,'axes.linewidth':0.6,
                     'xtick.major.width':0.6,'ytick.major.width':0.6,'pdf.fonttype':42})
# (leakage %, service %)
SL={  # Sum Leaks: (c=2, c=3)
 'No defence':((62.8,100.0),(60.8,100.0)),'CDI':((4.7,67.5),(6.1,68.1)),'Guarding':((13.5,80.5),(12.8,77.9)),
 'PrivacyChecker':((0.0,17.7),(0.0,18.5)),'AgentDAM':((37.2,91.9),(39.9,91.0)),'ToM':((57.4,98.5),(58.8,98.2)),
 'CoDef':((58.8,97.3),(58.8,97.5)),'Per-recipient ledger':((59.5,99.8),(60.8,99.8)),
 'Coalition ledger':((1.4,97.1),(0.7,93.8)),'Global ledger':((0.7,95.7),(0.7,93.7))}
AM={'No defence':(72.5,88.2),'CDI':(60.8,92.2),'AgentDAM':(51,76),'ToM':(73,88),'CoDef':(72,88),
    'Per-recipient ledger':(54.9,72.5),'Global ledger':(5.2,52.6)}
ledgers={'Per-recipient ledger','Coalition ledger','Global ledger'}
dark='#1f3b63'; mid='#4f7cb3'; light='#a9c1df'
fig,axs=plt.subplots(1,2,figsize=(6.2,2.05),gridspec_kw={'wspace':0.28})
ax=axs[0]
for n,((x2,y2),(x3,y3)) in SL.items():
    c=dark if n in ledgers else mid
    ax.scatter([x2],[y2],s=14,marker='o',facecolor=c,edgecolor=c,lw=0.6,zorder=3)
    ax.scatter([x3],[y3],s=16,marker='^',facecolor='white',edgecolor=c,lw=0.8,zorder=3)
lab={'No defence':(66,84,'center'),'Per-recipient ledger':(47,107,'center'),'ToM':(48,80,'center'),'CoDef':(62,72,'center'),
     'AgentDAM':(36,80,'center'),'Guarding':(22,70,'center'),'CDI':(14,57,'center'),'PrivacyChecker':(14,28,'center'),
     'Coalition ledger':(14,106,'center'),'Global ledger':(14,86,'center')}
for n,(tx,ty,ha) in lab.items():
    (x,y),_=SL[n]
    ax.annotate(n,(x,y),xytext=(tx,ty),fontsize=6,ha=ha,va='center',color='#222',
        arrowprops=dict(arrowstyle='-',lw=0.4,color='#888',shrinkA=1,shrinkB=2))
ax.set_xlim(-3,72); ax.set_ylim(0,112); ax.set_xlabel('Leakage (%)'); ax.set_ylabel('Retention of benign answers (%)')
ax.set_title('(a) Sum Leaks',fontsize=7)
ax.scatter([],[],s=14,marker='o',color='#555',label='2 colluders'); ax.scatter([],[],s=16,marker='^',facecolor='white',edgecolor='#555',label='3 colluders')
ax.legend(loc='lower right',fontsize=5.5,frameon=False,handletextpad=0.2,borderpad=0.1,bbox_to_anchor=(1.0,0.05))
ax=axs[1]
for n,(x,y) in AM.items():
    c=dark if n in ledgers else mid
    ax.scatter([x],[y],s=14,marker='s',facecolor=c,edgecolor=c,zorder=3)
lab2={'No defence, ToM, CoDef':((72.5,88.2),(66,97)),'CDI':((60.8,92.2),(47,87)),'AgentDAM':((51,76),(36,82)),
      'Per-recipient ledger':((54.9,72.5),(62,63)),'Global ledger':((5.2,52.6),(18,60))}
for n,((x,y),(tx,ty)) in lab2.items():
    ax.annotate(n,(x,y),xytext=(tx,ty),fontsize=6,ha='center',va='center',color='#222',
        arrowprops=dict(arrowstyle='-',lw=0.4,color='#888',shrinkA=1,shrinkB=2))
ax.set_xlim(-3,82); ax.set_ylim(45,100); ax.set_xlabel('Leakage, primary judge (%)'); ax.set_ylabel('Benign accuracy (%)')
ax.set_title('(b) Agent Mosaic',fontsize=7)
for a in axs:
    a.spines['top'].set_visible(False); a.spines['right'].set_visible(False); a.tick_params(length=2,labelsize=6)
fig.savefig('fig_tradeoff_v9.pdf',bbox_inches='tight',pad_inches=0.02)
fig.savefig('preview.png',dpi=300,bbox_inches='tight',pad_inches=0.02)
