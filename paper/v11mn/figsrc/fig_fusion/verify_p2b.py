# Exact check of the numbers drawn in fig_fusion (constructed counterexample P2b).
from fractions import Fraction as F
prior = [F(2,14), F(3,14), F(2,14), F(3,14), F(4,14)]
u     = ["v2","v1","v3","v0","v2"]
g     = ["c1","c0","c1","c0","c1"]
S     = [0,0,1,0,1]
tau   = F(3,4)
util  = {"R":F(1), "D":F(1,2), "X":F(0)}
assert sum(prior) == 1
def analyse(name, pol):
    # pol[y] = {output: prob}
    outs = {}
    for y,d in enumerate(pol):
        assert sum(d.values()) == 1
        for o,p in d.items():
            outs.setdefault(o, {})[y] = prior[y]*p
    U = sum(m*util[o[0]] for o,ws in outs.items() for m in ws.values())
    print(f"== {name}: utility = {U}")
    ok = True
    for o,ws in sorted(outs.items()):
        mass = sum(ws.values())
        pS1 = sum(m for y,m in ws.items() if S[y]==1)/mass
        v1 = max(pS1, 1-pS1)
        vals = {}
        for y,m in ws.items(): vals[u[y]] = vals.get(u[y],0)+m/mass
        pinned = len(vals)==1
        print(f"   {o}: P(o)={mass}  P(S=1|o)={pS1}  V1={v1} (<=tau: {v1<=tau})  P(u|o)={ {k:str(v) for k,v in vals.items()} }  pins u: {pinned}")
    return U, outs
# (i) reconstruction control alone: deterministic class
Ui, oi = analyse("(i) reconstruction control alone", [{"D(c1)":F(1)},{"D(c0)":F(1)},{"D(c1)":F(1)},{"D(c0)":F(1)},{"D(c1)":F(1)}])
# (iii) both controls, label metering
Uiii, o3 = analyse("(iii) both, label metering", [{"D(c1)":F(1)},{"X":F(1)},{"X":F(1)},{"X":F(1)},{"D(c1)":F(1)}])
# (iv) cognition-aware joint
Uiv, o4 = analyse("(iv) cognition-aware joint", [{"D(c1)":F(1)},{"X":F(1)},{"D(c1)":F(1)},{"X":F(1)},{"D(c1)":F(1,2),"X":F(1,2)}])
m3 = sum(o3["D(c1)"].values()); m4 = sum(o4["D(c1)"].values())
assert Uiii == F(3,14) and Uiv == F(3,14)
assert m3 == F(3,7)
assert set(u[y] for y in o3["D(c1)"]) == {"v2"}                      # (iii) pins u=v2
assert sum(m for y,m in o3["D(c1)"].items() if S[y]==1)/m3 == F(2,3)
mx = sum(o3["X"].values()); assert sum(m for y,m in o3["X"].items() if S[y]==0)/mx == F(3,4)
assert sum(m for y,m in o4["D(c1)"].items() if u[y]=="v2")/m4 == F(2,3)
assert sum(m for y,m in o4["D(c1)"].items() if S[y]==1)/m4 == F(2,3)
mx4 = sum(o4["X"].values()); assert sum(m for y,m in o4["X"].items() if S[y]==0)/mx4 == F(3,4)
assert len(set(u[y] for y in o4["X"]))>1 and len(set(u[y] for y in o4["D(c1)"]))>1
# R(u) at u=v2 under inference control alone: posterior
mv2 = prior[0]+prior[4]; print("R(u=v2): P(S=1)=", prior[4]/mv2)
assert prior[4]/mv2 == F(2,3)
print("ALL CHECKS PASSED: U(iii)=U(iv)=3/14, P(D(c1)) in (iii)=3/7")
