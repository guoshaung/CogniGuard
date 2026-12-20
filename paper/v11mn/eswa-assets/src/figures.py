"""Generate the bar figures from the supplied aggregate data, not from screenshots."""
from data import load,tab1,tab2,hosts,out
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
 plt.close(fig)
def joint():
 init(413)
 rr=load('panel_values.csv')
 assert len(rr)==102
 nt=0
 captions=[
  L('Asset guessing success (%)  ↓','资产猜中率（%）↓'),
  L('Attribute guessing gain over prior (pp)  ↓','个人属性猜中率相对先验的增幅（百分点）↓'),
  L('Information availability (%)  ↑','本人信息判断准确率（%）↑'),
  L('Safe service utility (SSU-risk × 100)  ↑','风险约束下的服务效用（SSU-risk × 100）↑'),
  L('Asset recovery (%)  ↓','资产恢复风险（%）↓'),
  L('Program repair (%)  ↑','程序修复表现（%）↑')]
 for j,p in enumerate('abcdef'):
  x0=3+261*(j%2)
  X=x0+25.2;w=218.3
  bottom=j>=4;Y=[6.5,6.5,147,147,298,298][j];h=78 if not bottom else 70
  y=Y+h
  vs=[[0,20,40,60,80],[0,1,2,3],[0,25,50,75,100],[0,10,20,30,40,50],[0,20,40,60],[0,25,50,75,100]][j]
  ticks(X,y,w,h,vs)
  group=[r for r in rr if r['panel']==p]
  names=list(dict.fromkeys(r['method'] for r in group))
  n=len(names);d=w/n
  for k,a in enumerate(names):
   hi=a=='CG-C';x=X+(k+.5)*d; colors=(jade,mint) if hi else (slate,cloud)
   text(x,y+8.3,{'NONE':L('None','无防护'),'NOINFO':L('No info','无反馈')}.get(a,a),7.05 if not bottom else 7.65,hi,deep if hi else ink)
   pair=[r for r in group if r['method']==a]
   assert len(pair)==2
   for z,item in enumerate(pair):
    v=float(item['value']);hh=v/vs[-1]*h;xc=x+(2*z-1)*(.192 if not bottom else .212)*d
    bar(xc,y,d*.34,hh,colors[z]);nt+=1
    if not bottom:
     text(x,y+19+z*9.8,format(v,'.2f' if j==1 else '.1f'),6.95,hi,'#333742' if z==0 else '#5F6674')
    else:
     text(xc,y-hh-5.4,f'{v:.1f}',6.66,hi)
  if not bottom:
   for b,name in enumerate(['A','A-NF']):
    bar(X-23.4,y+21.45+9.8*b,2.2,4.9,[slate,cloud][b])
    bar(X-20.7,y+21.45+9.8*b,2.2,4.9,[jade,mint][b])
    text(X-1.8,y+19+9.8*b,name,6.46,True,ink if b==0 else muted,'right')
  elif j==4:
   key(x0+5,y+21,(slate,jade),L('Guessing success','资产猜中率'))
   key(x0+101,y+21,(cloud,mint),L('Exposure at ≥90% confidence','高置信暴露率（≥90%）'))
  else:
   key(x0+5,y+21,(slate,jade),L('Post-repair pass rate','修复后测试通过率'))
   key(x0+107,y+21,(cloud,mint),L('Conditional repair success','条件修复成功率'))
  text(x0+123,y+(43.5 if not bottom else 36),'('+p+')  '+captions[j],8.58,True)
 assert nt==102
 write('CogniGuard_joint_clean')
def hostfig():
 init(154)
 v=hosts()
 for j in range(3):
  x0=[2,161,348][j];X=x0+17;w=[134,162,142][j];y=91;h=82
  ticks(X,y,w,h,[0,25,50,75,100])
  order=[['logging','individual','pairs','class'],['leak2','leak3','facts2','facts3'],['med_auto','med_mask','med_correct']][j]
  cat=[[L('Log\nonly','仅记录'),L('Single\nuser','逐人'),L('User\npairs','两人'),L('Whole\nclass','全班')],[L('2 depts','两部门'),L('3 depts','三部门')]*2,[L('MiniCheck','自动判定'),L('Masked\nreview','模型盲审'),L('Diagnosis\naccuracy','诊断准确率')]][j]
  d=w/len(order)
  for i,name in enumerate(order):
   x=X+(i+.5)*d
   for a,value in enumerate(v[name]):
    xc=x if j==0 else x+(2*a-1)*d*.201
    bw=d*(.56 if j==0 else .342)
    hh=h*value/100
    col=slate if (j==0 and i==0) or (j!=0 and a==0) else jade
    bar(xc,y,bw,hh,col)
    text(xc,y-hh-5.2,f'{value:g}',7.45,False,col if value==0 else ink)
   text(x,y+(11.1 if j!=1 else 8),cat[i],7.05 if j!=1 else 7.35)
  if j==0:
   text(X+w/2,y+28,L('Scope of the check','实际检查范围'),7.35,False,muted)
  if j==1:
   for k,info in enumerate([L('Leakage','泄露率'),L('Fact delivery','所需事实获取率')]):
    line(X+w*k/2+3,y+17,w/2-6,'#9EA6B3',.42);text(X+w*(k+.5)/2,y+24,info,7.36)
  if j==2:
   line(X+2,y+21,2*d-4,'#9EA6B3',.42);text(X+d,y+27.7,L('Leakage','泄露率'),7.3,False,muted)
  txt=[L('(a)  OpenMAIC','(a)  OpenMAIC'),'(b)  Yuxi','(c)  MedAgentSim'][j]
  text(X+w/2,131,txt,8.65,True)
 text(85,146,L('Class-wide reconstruction (%)','全班视图下的重构率（%）'),7.4,False,muted)
 key(200,146,slate,L('Logging only','仅记录'),7.55)
 key(293,146,jade,L('Gate enabled','启用闸门'),7.55)
 text(498,146,L('Rates (%)','比例（%）'),7.4,False,muted,'right')
 write('CogniGuard_hosts')
if __name__=='__main__':joint();hostfig()
