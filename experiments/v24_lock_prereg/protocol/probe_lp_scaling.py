"""Probe: H=3 non-anticipative joint LP (KM-v1, opt_core) on larger DEV units (dry seeds 300000-300011), timing vs size.
Run: PYTHONPATH=. python experiments/v24_lock_prereg/protocol/probe_lp_scaling.py > probe_lp_scaling.jsonl"""
import time,json,sys,resource
from experiments.v23_core_question.optimal import opt_core as O
out=[]
for seed,tau,H in [(300000,0.34,3),(300010,0.34,3),(300010,0.5,3),(300003,0.34,3),(300011,0.34,3),(300002,0.34,3)]:
    M=O.Model(seed,tau); c=time.process_time(); w=time.perf_counter()
    tr=O.Tree(M,H=H); nb=tr.nvar; t1=time.process_time()-c
    res=tr.solve(); t2=time.process_time()-c
    cert=tr.certify(); t3=time.process_time()-c
    r=dict(seed=seed,tau=tau,H=H,nvar=nb,build=round(t1,2),solve=round(t2,2),solve_plus_certify=round(t3,2),wall=round(time.perf_counter()-w,2),rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20)
    print(json.dumps(r),flush=True); out.append(r)
