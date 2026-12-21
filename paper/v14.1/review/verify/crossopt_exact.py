from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog
T=[1,0,1,0]; S=[0,1,0,0]; vals=[[1,1,3,2],[2,1,3,3]]; cls=[[1,1,1,0],[0,1,1,1]]
n=4; capT=F(3,4); thr=F(3,4)
def outs_of(i): return [("R",i,vals[i][y]) for y in range(n)],[("D",i,cls[i][y]) for y in range(n)]
def popt(i):
    var=[(y,"X") for y in range(n)]+[(y,("R",i,vals[i][y])) for y in range(n)]+[(y,("D",i,cls[i][y])) for y in range(n)]
    idx={v:k for k,v in enumerate(var)}; outs=sorted({o for _,o in var},key=repr)
    u=np.array([0 if o=="X" else (1 if o[0]=="R" else .5) for _,o in var])/n
    R=[]
    for o in outs:
        for s in (0,1):
            r=np.zeros(len(var))
            for y in range(n):
                if (y,o) in idx: r[idx[(y,o)]]=(S[y]==s)-float(thr)
            R.append(r)
    Aeq=np.array([[1.0 if v[0]==y else 0 for v in var] for y in range(n)])
    res=linprog(-u,A_ub=np.array(R),b_ub=np.zeros(len(R)),A_eq=Aeq,b_eq=[1]*n,bounds=(0,1),method="highs")
    return {v:F(float(x)).limit_denominator(100) for v,x in zip(var,res.x) if x>1e-9}
p0=popt(0); p1=popt(1)
for nm,p in (("P-opt option 1",p0),("P-opt option 2",p1)):
    print(nm); [print("   y%d -> %s : %s"%(y,o,pr)) for (y,o),pr in sorted(p.items(),key=repr)]
mix={}
for p,w in ((p0,F(2,3)),(p1,F(1,3))):
    for k,v in p.items(): mix[k]=mix.get(k,F(0))+w*v
for y in range(n): assert sum(v for (yy,o),v in mix.items() if yy==y)==1
U=sum(v*(0 if o=="X" else (1 if o[0]=="R" else F(1,2))) for (y,o),v in mix.items())/n
print("mixture utility",U)
ok=True
for o in sorted({o for _,o in mix},key=repr):
    m=[mix.get((y,o),F(0)) for y in range(n)]; z=sum(m)
    pT={v:sum(m[y] for y in range(n) if T[y]==v)/z for v in (0,1)}; pS={s:sum(m[y] for y in range(n) if S[y]==s)/z for s in (0,1)}
    good=max(pT.values())<=capT and max(pS.values())<=thr; ok&=good
    print("  ",o,"mass",[str(x) for x in m],"T",{k:str(v) for k,v in pT.items()},"S",{k:str(v) for k,v in pS.items()},"OK" if good else "VIOL")
print("mixture certified:",ok)
for nm,p in (("opt1 alone",p0),("opt2 alone",p1)):
    bad=[]
    for o in sorted({o for _,o in p},key=repr):
        m=[p.get((y,o),F(0)) for y in range(n)]; z=sum(m)
        pT=max(sum(m[y] for y in range(n) if T[y]==v)/z for v in (0,1)); pS=max(sum(m[y] for y in range(n) if S[y]==s)/z for s in (0,1))
        if pT>capT or pS>thr: bad.append((o,str(pT),str(pS)))
    print(nm,"violations:",bad)
