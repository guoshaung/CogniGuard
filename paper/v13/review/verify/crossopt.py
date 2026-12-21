# Independent float-LP check of the cross-option instance reported in the v32 theory note (no project code).
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog
def inst(T,S,vals,cls,tau):
    n=len(T); m=len(vals)
    pri=F(1,n)
    capT={v:min(max(F(3,4),pri*T.count(v)),3*pri*T.count(v)) for v in set(T)}
    v1=max(pri*S.count(s) for s in set(S)); thr=max(tau,v1)
    return n,m,capT,thr
def build(T,S,vals,cls,tau,opts):
    n,m,capT,thr=inst(T,S,vals,cls,tau)
    var=[(y,"X") for y in range(n)]
    for i in opts:
        for y in range(n): var+=[(y,("R",i,vals[i][y])),(y,("D",i,cls[i][y]))]
    idx={v:k for k,v in enumerate(var)}
    outs=sorted({o for _,o in var},key=repr)
    u=np.array([0.0 if o=="X" else (1.0 if o[0]=="R" else 0.5) for _,o in var])/n
    def rows(side):
        R=[]
        for o in outs:
            ys=[y for y in range(n) if (y,o) in idx]
            if side in "KJ":
                for v in set(T):
                    if not (0<T.count(v)<n): continue
                    r=np.zeros(len(var))
                    for y in ys: r[idx[(y,o)]]=(1.0 if T[y]==v else 0.0)-float(capT[v])
                    R.append(r)
            if side in "PJ":
                for s in set(S):
                    r=np.zeros(len(var))
                    for y in ys: r[idx[(y,o)]]=(1.0 if S[y]==s else 0.0)-float(thr)
                    R.append(r)
        return np.array(R)
    Aeq=np.array([[1.0 if v[0]==y else 0.0 for v in var] for y in range(n)])
    return var,idx,u,rows,Aeq
def lp(c,Aub,Aeq,beq,extra=None,lb=0,ub=1):
    if extra is not None:
        Aeq=np.vstack([Aeq,extra[0]]); beq=list(beq)+[extra[1]]
    return linprog(c,A_ub=Aub,b_ub=np.zeros(Aub.shape[0]),A_eq=Aeq,b_eq=beq,bounds=(lb,ub),method="highs")
def study(T,S,vals,cls,tau):
    n=len(T); m=len(vals)
    # per-option joint LP (B5 randomized candidate) and single-side optima
    best=0; sides={}
    for i in range(m):
        var,idx,u,rows,Aeq=build(T,S,vals,cls,tau,[i])
        rj=lp(-u,rows("J"),Aeq,[1]*n); best=max(best,-rj.fun)
        for sd in "KP":
            r=lp(-u,rows(sd),Aeq,[1]*n)
            # uniqueness probe: min/max each coordinate on optimal face
            uniq=True
            for k in range(len(var)):
                c=np.zeros(len(var)); c[k]=1
                lo=lp(c,rows(sd),Aeq,[1]*n,(u,-r.fun)).fun; hi=-lp(-c,rows(sd),Aeq,[1]*n,(u,-r.fun)).fun
                if hi-lo>1e-7: uniq=False
            sides[(i,sd)]=(var,r.x,-r.fun,uniq)
        print("option",i,"joint LP",F(-rj.fun).limit_denominator(1000),"K-opt",F(sides[(i,'K')][2]).limit_denominator(1000),"unique",sides[(i,'K')][3],
              "P-opt",F(sides[(i,'P')][2]).limit_denominator(1000),"unique",sides[(i,'P')][3])
    print("per-option joint best (LP candidates only):",F(best).limit_denominator(1000))
    # FULL cross-option LP
    var,idx,u,rows,Aeq=build(T,S,vals,cls,tau,list(range(m)))
    rf=lp(-u,rows("J"),Aeq,[1]*n); print("cross-option joint LP:",F(-rf.fun).limit_denominator(1000))
    # cross-option mixture of the single-side optima (when unique) + deterministic + X
    gens=[]
    for (i,sd),(v_i,x,_,uq) in sides.items():
        g=np.zeros(len(var))
        for k,vv in enumerate(v_i): g[idx[vv]]=x[k]
        gens.append(g)
    for i in range(m):
        for kind,tab in (("R",vals),("D",cls)):
            g=np.zeros(len(var))
            for y in range(n): g[idx[(y,(kind,i,tab[i][y]))]]=1
            gens.append(g)
    g=np.zeros(len(var))
    for y in range(n): g[idx[(y,"X")]]=1
    gens.append(g)
    M=np.array(gens).T
    r=linprog(-(u@M),A_ub=rows("J")@M,b_ub=np.zeros(rows("J").shape[0]),A_eq=np.ones((1,M.shape[1])),b_eq=[1],bounds=(0,1),method="highs")
    print("cross-option mixture of single-side optima + det + X:",F(-r.fun).limit_denominator(1000),"weights",r.x.round(4))
print("== instance A (4 worlds, 2 options)")
study([1,0,1,0],[0,1,0,0],[[1,1,3,2],[2,1,3,3]],[[1,1,1,0],[0,1,1,1]],F(1,2))
print("== instance B (3 worlds, 2 options)")
study([0,1,1],[0,1,1],[[0,2,0],[0,0,1]],[[0,0,0],[0,0,1]],F(1,2))
