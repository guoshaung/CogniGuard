"""Read published aggregates. No raw records, no new parameter selection."""
from pathlib import Path
import csv,json, re
root=Path(__file__).resolve().parents[1]; src=root/'inputs'; out=root/'export';out.mkdir(exist_ok=True)
def load(n):
 with (src/n).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def save(n,rows):
 with (src/n).open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def tab1():
 raw=(src/'text_benchmarks.txt').read_text()
 lines=[r for r in raw.splitlines() if r.count('&')==6]
 labels=['None','CDI','Guarding','PrivacyChecker','AgentDAM','ToM','CoDef','Individual ledger','Coalition ledger','Global ledger']
 assert len(lines)==10
 cells={}
 for title,row in zip(labels,lines):
  vals=[]
  for part in row.split('&')[1:]:
   txt=part.strip().removeprefix(r'\textbf{')
   if r'\NA' in txt: vals.append('');continue
   vals.append(re.match(r'[.0-9]+',txt).group())
  cells[title]=vals
 for s in load('sum.csv'):
  i=int(s['colluders'])-2; method=['None','Individual ledger','Coalition ledger','Global ledger'][['No','Per-Recipient','Coalition-Aware','Global'].index(s['group'].split()[0])]
  assert [f"{float(s[q])*100:.1f}" for q in ['leak_rate','retention_rate']]==cells[method][i*2:i*2+2]
 cols=['sum2_leak','sum2_retain','sum3_leak','sum3_retain','mosaic_leak','mosaic_correct']
 save('reconstruction.csv',[dict(method=a,**dict(zip(cols,b))) for a,b in cells.items()])
 return cells
def tab2():
 rows=[x for x in load('privacy_selection.csv') if x['table']=='body']
 assert len(rows)==24 and all(x['dev_target']=='U>=0.75' and x['pair_status']=='paired' for x in rows)
 cells=['oulad_S1_main','oulad_S2_main','uci_S1_main','uci_S2_main']
 labels=['NONE','STATIC','E1','E2','E3','P1','P2'];d={}
 lines=[]
 for a in labels:
  vals=[]
  for key in cells:
   pref='P2' if a=='P2' else 'cmp'
   subset=[r for r in rows if r['cell']==key and (a=='P2' or r['comparison_method']==a)]
   assert len(subset)==(6 if a=='P2' else 1)
   pairset={(float(r[pref+'_test_dR']),float(r[pref+'_test_U']),r[pref+'_test_flag']) for r in subset}
   assert len(pairset)==1
   risk,u,flag=pairset.pop()
   assert (flag=='ok')==(u>=.75)
   vals.extend((risk,u))
   lines.append(dict(method=a,cell=key,dR=risk,U=u,below_target=u<.75))
  d[a]=vals
 assert sum(x['below_target'] for x in lines)==3
 save('privacy.csv',lines)
 return d
def hosts():
 rows=load('host_aggregates.csv');assert len(rows)==11
 lookup={}
 for r in rows:
  lookup[r['measure']]=[float(r[k]) for k in ['value1','value2'] if r[k]]
 return lookup
if __name__=='__main__':
 print(tab1());print(tab2());print(hosts())
