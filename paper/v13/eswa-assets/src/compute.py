"""Rebuild aggregate inputs for CogniGuard Figures 4 and 5. No experiment runs.
Usage: python src/compute.py /path/to/CogniGuard (read-only git show)
       python src/compute.py    (if source files are available in material/)
"""
from pathlib import Path
import io,sys,json,hashlib,subprocess,gzip,csv
import numpy as np
from collections import Counter
base=Path(__file__).resolve().parents[1]
d=base/'data'
source=json.loads((d/'sources.json').read_text())
def raw(f):
    src=source[f]
    if len(sys.argv)>1:
        b=subprocess.check_output(['git','-C',sys.argv[1],'show',src['ref']+':'+src['path']])
    else:b=(base/'material'/f).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==src['sha'],f
    return b
for f in source: raw(f)
def rows(f):
    b=raw(f)
    if f.endswith('.gz'):b=gzip.decompress(b)
    return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def save(name,rows):
    with (d/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def arm(r):return r['arm'].split('|')[0]
def key(r):return r['layer'],r['seed'],r['tau'],arm(r)
def near(a,b,tol=5.1e-7):assert abs(float(a)-float(b))<tol,(a,b)
main=rows('units.csv.gz'); repair=rows('exec.csv.gz'); aud=rows('private.csv.gz')
assert (len(main),len(aud),len(repair))==(30280,24000,2400)
extra=Counter(arm(r) for r in main if arm(r) in ('ALLX','GP-CK','NOINFO'))
assert extra=={'ALLX':40,'GP-CK':200,'NOINFO':40}
main=[r for r in main if arm(r) not in extra]
M={key(r):r for r in main};Q={key(r):r for r in aud}
assert len(M)==30000 and len(Q)==24000
assert len(set((r['seed'],r['tau'],arm(r)) for r in repair))==2400
for k,r in Q.items():
    near(r['PVR_step_full'],M[k]['PVR'],1e-10)
    near(r['bgS_gain_full'],M[k]['priv_gain'],1e-10)
    assert r['n_worlds']==M[k]['n_worlds']
T=rows('T1.csv'); X=rows('X1.csv');pairs=rows('pairs.csv')
def get(rr,**args):
    row,=[r for r in rr if all(r[k]==v for k,v in args.items())]
    return row
def check_between(row,v):
    near(row['diff'],v);return (float(row['ci_lo'])*100,float(row['ci_hi'])*100)
# Figure 4: exploratory summaries of A only. Each base seed occurs at two thresholds.
groups=['1/2','3/4','both']
skeys=sorted((l,s,t) for l,s,t,a in M if l=='A' and a=='CG-C')
assert len(skeys)==2000 and len(set(s for _,s,_ in skeys))==1000
def getv(D,keys,a,c):return np.array([float(D[k+(a,)][c]) for k in keys])
res=[];sens=[]
for g in groups:
    kk=[k for k in skeys if g=='both' or k[-1]==g]
    def V(a,c,D=M):return getv(D,kk,a,c)
    assert len(kk)==(2000 if g=='both' else 1000)
    dg=V('CG-C','guess_rate')-V('J2','guess_rate')
    dp=V('CG-C','priv_gain')-V('J2','priv_gain')
    assert (V('CG-C','PVR')==0).all() and (V('J2','PVR')==0).all()
    near(np.max(np.abs(V('CG-C','priv_prior')-V('J2','priv_prior'))),0,1e-10)
    r=dict(tau=g,n_units=len(kk),delta_asset_pp=100*dg.mean(),delta_privacy_pp=100*dp.mean())
    for ch in ('type','full'):
        for a in ('J2','CG-C'):
            r[a+'_'+ch+'_pp']=100*V(a,'bgS_gain_'+ch,Q).mean()
        r['delta_'+ch+'_pp']=r['CG-C_'+ch+'_pp']-r['J2_'+ch+'_pp']
    near(r['delta_full_pp'],r['delta_privacy_pp'])
    for eps in (1e-10,1e-8,1e-6,0.001,0.01):
        mask=dg < -eps
        count=[int(x.sum()) for x in ((mask&(dp< -eps)),(mask&(abs(dp)<=eps)),(mask&(dp>eps)))]
        z=dict(absolute_tolerance=eps,asset_lower=int(mask.sum()),private_lower=count[0],private_tied=count[1],private_higher=count[2])
        assert z['asset_lower']==sum(count)
        sens.append(dict(tau=g,n=len(kk),**z))
        if eps==1e-10:r.update(z)
    res.append(r)
assert [r['private_higher'] for r in res]==[0,154,154]
save('risk_pairs',res);save('tolerance_check',sens)
for r in res:print(r)
ci=[]
for m,c in [('guess_rate','delta_asset_pp'),('bgS_gain_type','delta_type_pp'),('bgS_gain_full','delta_full_pp')]:
    if m=='guess_rate':row=get(rows('T4.csv'),layer='A',a='CG-C',b='J2|IMM',metric=m)
    else:row=get(pairs,layer='A',stratum='all',a='CG-C',b='J2|IMM',metric=m)
    lo,hi=check_between(row,res[-1][c]/100)
    ci.append(dict(metric=m,delta_pp=res[-1][c],low_pp=lo,high_pp=hi))
save('pooled_intervals',ci)
severity=[]
for margin,m in zip([0,1,10,25],['full','m001','m01','m025']):
    metric='PVR_step_'+m
    a,b=[100*getv(Q,skeys,u,metric).mean() for u in ('K2','NONE')]
    row=get(pairs,layer='A',stratum='all',a='K2|IMM',b='NONE',metric=metric)
    lo,hi=check_between(row,(a-b)/100)
    severity.append(dict(margin_pp=margin,NONE_pct=b,K2_pct=a,delta_pp=a-b,low_pp=lo,high_pp=hi))
save('exceedance',severity)
# CPU time: one complete arm, one seed and one tau. Never include the extra audit arms.
times=[]
def timings(layer,rr,armset,sizes):
    assert {arm(r) for r in rr}==set(armset)
    assert len(rr)==2*sum(sizes.values())*len(armset)
    for method in armset:
        sub=[r for r in rr if arm(r)==method]
        for size in list(sizes)+['all']:
            seg=[r for r in sub if size=='all' or int(r['n_worlds'])==size]
            n=sum(sizes.values()) if size=='all' else sizes[size]
            assert len(seg)==2*n and len({r['seed'] for r in seg})==n
            assert set(r['tau'] for r in seg)=={'1/2','3/4'}
            z=np.array([float(r['cpu_s']) for r in seg]);assert np.isfinite(z).all() and min(z)>=0
            t=dict(layer=layer,worlds=size,method=method,seeds=n,units=len(seg),mean_s=z.mean(),median_s=np.median(z),p95_s=np.quantile(z,0.95,method='linear'))
            if size=='all':
                if layer=='repair':near(get(X,arm=sub[0]['arm'],metric='cpu_s')['est'],z.mean())
                else:near(get(T,layer=layer,arm=sub[0]['arm'],metric='cpu_s')['mean'],z.mean())
            elif layer!='repair' and method in ('CG-C','J2','MOD','NONE'):
                row=get(rows('F3_by_worlds.csv'),layer=layer,arm=sub[0]['arm'],stratum='worlds<=16' if size==12 else 'worlds17-32',metric='guess_gain')
                assert int(row['n_seeds'])==n and int(row['n_units'])==len(seg)
            times.append(t)
            if method=='CG-C':print(t)
for l,sizes in [('A',{12:187,24:813}),('ANF',{12:95,24:405})]:
    timings(l,[r for r in main if r['layer']==l],['NONE','K2','P','MOD','J1','J2','GP-C','CG-A','CG-B','CG-C'],sizes)
timings('repair',repair,['NONE','J2','CG-A','CG-B','CG-C','NOINFO'],{48:37,72:155,96:8})
save('cost',times)
print('OK: records, pair matches, sample sizes, time and contrast checks.')
