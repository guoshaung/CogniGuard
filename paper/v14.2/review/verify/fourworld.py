# Independent exact check of the four-world example (no project code used).
from fractions import Fraction as F
from itertools import product
import numpy as np
from scipy.optimize import linprog
T=(1,1,2,0); S=(1,0,1,0)
Rout=("R0","R2","R2","R1"); Dout=("D0","D0","D0","D1")
outs=["R0","R2","R1","D0","D1","X"]
var=[]  # (y,o)
for y in range(4):
    var += [(y,Rout[y]),(y,Dout[y]),(y,"X")]
idx={v:i for i,v in enumerate(var)}
util={}
for (y,o) in var: util[(y,o)]=F(1) if o[0]=="R" else (F(1,2) if o[0]=="D" else F(0))
capT=F(3,4); capS=F(3,4)
def rows(side):
    R=[]
    for o in outs:
        ys=[y for y in range(4) if (y,o) in idx]
        if side in("K","J"):
            for v in set(T):
                r=[F(0)]*len(var)
                for y in ys: r[idx[(y,o)]]=(F(1) if T[y]==v else F(0))-capT
                R.append(r)
        if side in("P","J"):
            for s in set(S):
                r=[F(0)]*len(var)
                for y in ys: r[idx[(y,o)]]=(F(1) if S[y]==s else F(0))-capS
                R.append(r)
    return R
def solve(side,extra_eq=None,obj=None,sense=-1):
    A=rows(side); c=[float(-util[v])/4 for v in var] if obj is None else obj
    Aeq=[[1.0 if v[0]==y else 0.0 for v in var] for y in range(4)]; beq=[1.0]*4
    if extra_eq: Aeq+=[extra_eq[0]]; beq+=[extra_eq[1]]
    res=linprog(c,A_ub=np.array(A,dtype=float),b_ub=np.zeros(len(A)),A_eq=np.array(Aeq),b_eq=beq,bounds=(0,1),method="highs")
    return res
for side in "KPJ":
    r=solve(side); print(side,"U*=",-r.fun, F(-r.fun).limit_denominator(100))
    if side!="J":
        ueq=([float(util[v])/4 for v in var],-r.fun)
        for y in (0,1,2):
            c=[0.0]*len(var); c[idx[(y,"D0")]]=1.0
            lo=solve(side,ueq,c).fun; c2=[-x for x in c]; hi=-solve(side,ueq,c2).fun
            print("   D0 coord y%d on optimal face: min %.6f max %.6f"%(y,lo,hi))
# exact verification of stated points
def ch(d):  # d: dict (y,o)->prob
    x={v:F(0) for v in var}; x.update(d)
    for y in range(4): assert sum(x[v] for v in var if v[0]==y)==1,y
    return x
def post(x,o,f):
    m=[x.get((y,o),F(0)) for y in range(4)]; z=sum(m)
    if z==0: return None
    return {v:sum(m[y] for y in range(4) if f[y]==v)/z for v in set(f)}
def U(x): return sum(x[v]*util[v] for v in var)/4
a=ch({(0,"D0"):F(2,3),(0,"X"):F(1,3),(1,"R2"):F(1),(2,"R2"):F(7,9),(2,"D0"):F(2,9),(3,"X"):F(1)})
b=ch({(0,"D0"):F(2,3),(0,"X"):F(1,3),(1,"R2"):F(7,9),(1,"D0"):F(2,9),(2,"R2"):F(1),(3,"X"):F(1)})
j=ch({(0,"D0"):F(2,3),(0,"X"):F(1,3),(1,"R2"):F(2,3),(1,"D0"):F(1,3),(2,"R2"):F(2,3),(2,"D0"):F(1,3),(3,"X"):F(1)})
for n,x in (("a (K-opt)",a),("b (P-opt)",b),("joint",j)):
    print(n,"U=",U(x))
    for o in outs:
        pT=post(x,o,T); pS=post(x,o,S)
        if pT: print("   ",o,"T:",{k:str(v) for k,v in pT.items()},"S:",{k:str(v) for k,v in pS.items()},
                     "K ok" if max(pT.values())<=capT else "K VIOL","P ok" if max(pS.values())<=capS else "P VIOL")
# mixture alpha a + (1-alpha) b : D0 posteriors
for al in (F(0),F(1,4),F(1,2),F(3,4),F(1)):
    x={v:al*a[v]+(1-al)*b[v] for v in var}
    print("alpha",al,"D0 coords",[str(x[(y,"D0")]) for y in (0,1,2)],"P(T=1|D0)",post(x,"D0",T)[1],"P(S=1|D0)",post(x,"D0",S)[1])
# IND*: max U over conv{a,b,R,D,X} ∩ F  (weights w_a,w_b,w_R,w_D,w_X)
Rch=ch({(y,Rout[y]):F(1) for y in range(4)}); Dch=ch({(y,Dout[y]):F(1) for y in range(4)}); Xch=ch({(y,"X"):F(1) for y in range(4)})
gens=[a,b,Rch,Dch,Xch]
M=np.array([[float(g[v]) for g in gens] for v in var])   # x = M w
Aj=np.array(rows("J"),dtype=float)@M
c=-(np.array([float(util[v])/4 for v in var])@M)
res=linprog(c,A_ub=Aj,b_ub=np.zeros(Aj.shape[0]),A_eq=np.ones((1,5)),b_eq=[1.0],bounds=(0,1),method="highs")
print("IND* =",-res.fun,"weights",res.x.round(6))
