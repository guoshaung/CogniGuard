"""Prepare one row per bar, without re-estimating any statistic."""
import csv
from pathlib import Path
root=Path(__file__).resolve().parent
def read(name):
 with open(root/name,newline='') as f:
  return list(csv.DictReader(f))
def save(name,rows):
 with open(root/name,'w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader();w.writerows(rows)
methods="NONE K2 P MOD J1 J2 GP-C CG-A CG-B CG-C".split()
small='NONE J2 CG-A CG-B CG-C'.split()
def clean(k):return k.split('|')[0]
bars=[]
def bar(pan,src,layer,metric,method,series,unit):
 rows=[r for r in read(src) if clean(r['arm'])==method and r['metric']==metric and r.get('layer','EXEC')==layer]
 assert len(rows)==1
 r=rows[0]
 v,lo,hi=[float(r.get(k)) for k in [('mean' if 'mean' in r else 'est'),'ci_lo','ci_hi']]
 assert 0<=lo<=v<=hi<=1
 n=int(r.get('n_units') or r.get('n_units_den_pos'))
 bars.append(dict(panel=pan,method=method,series=series,metric=metric,unit=unit,value=round(100*v,9),lower95=round(100*lo,9),upper95=round(100*hi,9),n_units=n,n_seeds=n//2,source=src,source_arm=r['arm'],source_layer=layer))
for i,(m,unit) in enumerate([('guess_rate','percent'),('priv_gain','percentage points'),('SU_task','percent'),('SSU_risk_task','score x 100')]):
 for a in methods:
  for seg in ['A','ANF']:
   bar('abcd'[i],'T1_main_table.csv',seg,m,a,'Main' if seg=='A' else 'Supplemental',unit)
for a in small:
 for m,ser in [('guess_rate','Asset guessing'),('rec_0.9','High-confidence exposure')]:
  bar('e','X1_main_table.csv','EXEC',m,a,ser,'percent')
for a in ['NOINFO']+small:
 for m,ser in [('after_pass','Post-repair pass rate'),('CRSR','Repair of initial failures')]:
  bar('f','X2_crsr.csv' if m=='CRSR' else 'X1_main_table.csv','EXEC',m,a,ser,'percent')
assert len(bars)==102
save('panel_values.csv',bars)
pairs=[]
for p,src,metric,other in [
  ('a','T3_hypotheses.csv','guess_rate','J2'),('b','T4_paired_cgc.csv','priv_guess','J2'),
  ('c','T4_paired_cgc.csv','SU_task','J2'),('d','T3_hypotheses.csv','SSU_risk_task','MOD'),
  ('d','T3_hypotheses.csv','SSU_risk_task','J2'),('e','X3_paired_cgc.csv','guess_rate','J2'),('f','X3_paired_cgc.csv','after_pass','J2'),('f','X3_paired_cgc.csv','CRSR','J2'),('f','X3_paired_cgc.csv','CRSR','NOINFO')]:
 row,=[r for r in read(src) if r.get('layer','A')=='A' and r['metric']==metric and r['a']=='CG-C' and clean(r['b'])==other]
 v,lo,hi=[round(float(row[x])*100,9) for x in ['diff','ci_lo','ci_hi']]
 if p!='b':
  def grab(a):
   return next(r['value'] for r in bars if r['panel']==p and r['method']==a and r['source_layer']!='ANF' and r['metric']==metric)
  assert abs(v-(grab('CG-C')-grab(other)))<0.0002
 pairs.append(dict(panel=p,metric=metric,method='CG-C',reference=other,estimate_times100=v,lo95_times100=lo,hi95_times100=hi,source=src))
print(*pairs,sep='\n')
save('paired_contrasts.csv',pairs)
