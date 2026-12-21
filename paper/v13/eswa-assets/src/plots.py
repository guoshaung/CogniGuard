"""Generate the bar figures from the supplied aggregate data, not from screenshots."""
from pathlib import Path
import csv
root=Path(__file__).resolve().parents[1]
out=root/'export'
out.mkdir(exist_ok=True)
def read(f):
 with (root/'data'/(f+'.csv')).open() as file:return list(csv.DictReader(file))
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import sys
mpl.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False})
W=180*72/25.4
ink='#20252E';muted='#545B6A';grid='#E3E6EB';axis='#858B93'
slate,cloud='#636986','#C6CADB'
jade,mint='#087369','#7BCBB2'
deep='#076860'
fm=[f.name for f in fontManager.ttflist]
font=next(f for f in ['Inter','Arial','Liberation Sans','DejaVu Sans'] if f in fm)
zhfont=next((f for f in ['Noto Sans CJK SC','Microsoft YaHei','PingFang SC','Noto Sans CJK JP'] if f in fm),None)
zh='--zh' in sys.argv
def L(e,c):return c if zh else e
def init(h):
 global H,fig
 H=h
 fig=plt.figure(figsize=(W/72,H/72),facecolor='white',dpi=144)
def text(x,y,s,sz=8,b=False,col=ink,align='center'):
 s=str(s)
 family=zhfont if zh and not s.isascii() else font
 fig.text(x/W,1-y/H,s,ha=align,va='center',multialignment=align,color=col,linespacing=1.09,fontproperties=FontProperties(family=[family,'DejaVu Sans'],weight='bold' if b else 'normal',size=sz))
def line(x,y,w,c=grid,lw=.38):
 fig.add_artist(Line2D([x/W,(x+w)/W],[1-y/H,1-y/H],lw=lw,c=c,transform=fig.transFigure))
def bar(x,y,w,h,c):
 if h>0:
  fig.add_artist(Rectangle(((x-w/2)/W,1-y/H),w/W,h/H,facecolor=c,edgecolor='none',transform=fig.transFigure,zorder=2.4))
def key(x,y,pair,name,size=7.5):
 if type(pair)==str:bar(x+4,y+2.8,8,5.6,pair);off=11.5
 else:
  for i,c in enumerate(pair):bar(x+2.4+5.8*i,y+2.8,4.9,5.6,c)
  off=13.4
 text(x+off,y,name,size,False,ink,'left')
def ticks(x,y,w,h,vs,fmt=str):
 for v in vs:
  yp=y-h*v/vs[-1]
  line(x,yp,w,grid if v else axis,.36 if v else .51)
  text(x-4,yp,fmt(v),7.1,False,muted,'right')
def write(name):
 if not zh:
  fig.savefig(out/(name+'.pdf'),metadata={'Title':None,'CreationDate':None})
  fig.savefig(out/(name+'.svg'))
 else:
  fig.savefig(out/(name+'_CN.png'),dpi=360)
 if '--preview' in sys.argv:
  (root/'proof').mkdir(exist_ok=True)
  fig.savefig(root/'proof'/(name+('_CN' if zh else '_EN')+'.png'),dpi=171)
 plt.close(fig)
def vline(x,y,h,c=grid,lw=.38):
 fig.add_artist(Line2D([x/W,x/W],[1-y/H,1-(y+h)/H],lw=lw,c=c,transform=fig.transFigure))
def title(i,y,s):
 text(125+260*(i%2),y,'('+('abcd'[i])+')  '+s,8.5,True)
def grouppos(x,n,k):
 return x+23+(k+.5)*220/n
def axis_group(x,y,h,marks):
 ticks(x+23,y,220,h,marks)
def label(x,y,s,hi=False,sz=7.7):
 text(x,y,s,sz,hi,deep if hi else ink)
def two(x,y,h,top,vals,w,dx,col,fmt='{:.2f}',hi=False,sz=7.3):
 for n,v in enumerate(vals):
  xc=x+(2*n-1)*dx; ht=h*v/top
  bar(xc,y,w,ht,col[n])
  text(xc,y-ht-5.7,fmt.format(v),sz,hi,deep if hi else ink)
def risk():
 init(303)
 r=read('risk_pairs');ss=read('exceedance')
 # (a) Same percentage-point scale on both sides of zero.
 y=96;h=84; x=3
 left=49.;scale=10.35;zero=left+12*scale
 for val in [-12,-9,-6,-3,0,3,6]:
  xx=zero+val*scale
  vline(xx,7,y-7,grid if val else axis,.4 if val else .65)
  text(xx,y+7.8,str(val).replace('-','−') if val<=0 else '+'+str(val),7.35,False,muted)
 line(left,y,scale*18,axis,.5)
 for k,d in enumerate(r):
  yc=21+28.4*k
  text(left-6,yc,['τ = 0.50','τ = 0.75',L('Pooled','合并')][k],7.65,k==2,ink,'right')
  a=float(d['delta_asset_pp']); p=float(d['delta_privacy_pp'])
  bar(zero+a*scale/2,yc+6.6,abs(a)*scale,13.2,jade)
  text(zero+a*scale+4,yc,('−%.2f'%(-a)),7.75,True,'white','left')
  if p:bar(zero+p*scale/2,yc+6.6,p*scale,13.2,slate)
  text(zero+p*scale+4,yc,f'{p:+.2f}' if p else '0.00',7.75,True,ink,'left')
 key(29,120,jade,L('Asset guessing','资产猜中率'))
 key(zh and 122 or 132,120,slate,L('Attribute guessing gain','个人属性猜中增益'))
 title(0,137,L('Change in guessing: CG-C − J2 (pp)','猜中概率变化：CG-C − J2（百分点）'))
 # (b) Condition on improvements, separately for each tau.
 x=263
 axis_group(x,y,h,[0,25,50,75,100])
 for k,cat in enumerate(['lower','tied','higher']):
  xx=grouppos(x,3,k)
  vals=[100*int(rr['private_'+cat])/int(rr['asset_lower']) for rr in r[:2]]
  two(xx,y,h,100,vals,19.3,11.3,[cloud,slate],'{:.1f}',sz=7.55)
  label(xx,y+8.3,[L('Lower','下降'),L('Unchanged','不变'),L('Higher','上升')][k])
 key(x+24,120,cloud,'τ = 0.50  (n = '+r[0]['asset_lower']+')')
 key(x+141,120,slate,'τ = 0.75  (n = '+r[1]['asset_lower']+')')
 title(1,137,L('Attribute gain when asset guessing falls (%)','资产猜中率下降时，属性猜中增益的变化（%）'))
 # (c) Same executions, two different observation rules.
 x=3;y=252;h=90
 axis_group(x,y,h,[0,0.5,1,1.5,2,2.5])
 for k,(i,ch) in enumerate([(1,'type'),(1,'full'),(2,'type'),(2,'full')]):
  xx=grouppos(x,4,k)
  vals=[float(r[i][u+'_'+ch+'_pp']) for u in ('J2','CG-C')]
  two(xx,y,h,2.5,vals,16.8,10.15,[slate,jade],sz=7.1)
  label(xx,y+8.4,L('Type + unit','类型与单元') if ch=='type' else L('Full output','完整输出'),sz=7.55)
 for k,t in enumerate(['τ = 0.75',L('Pooled','合并')]):
  xg=x+23+110*k
  line(xg+6,y+15.3,98,'#ABB0BA',.45)
  text(xg+55,y+22,t,7.6,True)
 key(x+157,171,slate,'J2');key(x+193,171,jade,'CG-C')
 title(2,293,L('Attribute guessing gain by observation (pp)','不同可见信息下的个人属性猜中增益（百分点）'))
 # (d) Separate ablation. Nested events, not an additive histogram.
 x=263
 axis_group(x,y,h,[0,20,40,60,80])
 for k,o in enumerate(ss):
  xx=grouppos(x,4,k);vals=[float(o[a+'_pct']) for a in ('NONE','K2')]
  two(xx,y,h,80,vals,17,10.45,[cloud,slate],'{:.1f}',sz=7.35)
  label(xx,y+8.4,'> '+o['margin_pp']+L(' pp',' 个百分点'),sz=7.2)
  delta=float(o['delta_pp'])
  text(xx,y+22,f'{delta:+.2f}'.replace('-','−'),7.7,True)
 text(x+34,y+22,L('Δ (pp)','Δ（百分点）'),6.7,True,muted,'right')
 key(x+146,172.5,cloud,L('No protection','无防护'))
 key(x+146,193,slate,L('K2 (asset only)','K2（仅资产保护）'))
 title(3,293,L('Probability of exceeding the privacy limit (%)','隐私越界幅度超过指定值的轨迹概率（%）'))
 write('CogniGuard_Fig4')
def cost():
 init(303)
 data=read('cost')
 def V(l,n,a='CG-C',what='mean'):
  r,=[r for r in data if r['layer']==l and r['worlds']==str(n) and r['method']==a]
  return float(r[what+'_s'])
 def lrcolors(hi):return (mint,jade) if hi else (cloud,slate)
 x=3;y=96;h=88
 axis_group(x,y,h,[0,0.5,1,1.5,2,2.5,3])
 for k,a in enumerate(['J2','GP-C','CG-A','CG-B','CG-C']):
  xx=grouppos(x,5,k);hi=a=='CG-C'
  two(xx,y,h,3,[V('A',n,a) for n in [12,24]],14,9.15,lrcolors(hi),hi=hi,sz=7)
  label(xx,y+8.5,a,hi)
 key(44,120,(cloud,mint),L('12 worlds','12 个世界'));key(149,120,(slate,jade),L('24 worlds','24 个世界'))
 title(0,137,L('Mean CPU time in the main cohort (s)','主实验 A 层：各方法平均 CPU 时间（秒）'))
 x=263
 axis_group(x,y,h,[0,1,2,3,4,5,6])
 for k,(l,n) in enumerate([('A',12),('ANF',12),('A',24),('ANF',24)]):
  xx=grouppos(x,4,k)
  two(xx,y,h,6,[V(l,n,what=c) for c in ['median','p95']],17.4,10.5,[mint,jade])
  label(xx,y+8.5,('A' if l=='A' else 'A-NF')+' · '+str(n))
 key(x+45,120,mint,L('Median','中位数'))
 key(x+139,120,jade,L('95th percentile','第 95 百分位'))
 title(1,137,L('CG-C by cohort and world count (CPU s)','CG-C：各分层与世界数下的 CPU 时间（秒）'))
 x=3;y=252
 axis_group(x,y,h,[0,10,20,30,40])
 for k,a in enumerate(['J2','CG-A','CG-B','CG-C']):
  xx=grouppos(x,4,k);hi=a=='CG-C'
  colors=['#A6E0CF','#41A68F',jade] if hi else [cloud,'#979EBA',slate]
  for j,n in enumerate([48,72,96]):
   xc=xx+(j-1)*17.45;v=V('repair',n,a);ht=h*v/40
   bar(xc,y,14.3,ht,colors[j])
   text(xc,y-ht-5.4,f'{v:.1f}',6.98,hi,deep if hi else ink)
  label(xx,y+8.5,a,hi)
 for k,(n,cs) in enumerate([(48,(cloud,'#A6E0CF')),(72,('#979EBA','#41A68F')),(96,(slate,jade))]):
  key(x+25+78*k,276,cs,str(n)+L(' worlds',' 个世界')+('†' if n==96 else ''))
 title(2,293,L('Mean CPU time in simulated repair (s)','程序修复模拟：各方法平均 CPU 时间（秒）'))
 x=263
 axis_group(x,y,h,[0,10,20,30,40,50,60])
 for k,n in enumerate([48,72,96]):
  xx=grouppos(x,3,k)
  two(xx,y,h,60,[V('repair',n,what=c) for c in ['median','p95']],21,12.6,[mint,jade],'{:.1f}',sz=7.6)
  label(xx,y+8.5, str(n)+L(' worlds',' 个世界')+('†' if n==96 else ''))
 key(x+45,276,mint,L('Median','中位数'))
 key(x+139,276,jade,L('95th percentile','第 95 百分位'))
 title(3,293,L('CG-C in simulated repair (CPU s)','程序修复模拟：CG-C 的 CPU 时间（秒）'))
 write('CogniGuard_Fig5')
risk()
cost()
