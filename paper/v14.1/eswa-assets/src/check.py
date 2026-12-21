"""Integrity and denominator checks on the supplied paper inputs; no experiments."""
import csv,json,hashlib
from pathlib import Path
from math import isclose
root=Path(__file__).resolve().parents[1]
def rows(p):
 with (root/p).open(encoding="utf-8",newline="") as fp:return list(csv.DictReader(fp))
def check_obj(p,sha):
 b=(root/p).read_bytes()
 assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==sha,p
for s in json.loads((root/'inputs/sources_joint.json').read_text()):
 check_obj('inputs/'+s['path'].split('/')[-1],s['sha'])
s=json.loads((root/'inputs/sources.json').read_text())
check_obj('inputs/sum.csv',s['sum.csv']['sha'])
check_obj('export/CogniGuard_replay.png',s['console.png']['sha'])
for s in json.loads((root/'replay/sources.json').read_text()):check_obj('replay/'+s['file'],s['sha'])
assert len(rows('inputs/reconstruction.csv'))==10
pr=rows('inputs/privacy.csv')
assert len(pr)==28 and sum(i['below_target']=='True' for i in pr)==3
assert len(rows('inputs/panel_values.csv'))==102
assert len(rows('inputs/host_aggregates.csv'))==11
risks=rows('data/risk_pairs.csv')
for r in risks:
 assert sum(int(r['private_'+x]) for x in ['lower','tied','higher'])==int(r['asset_lower'])
assert [(r['tau'],int(r['asset_lower']),int(r['private_higher'])) for r in risks[:2]]==[('1/2',933,0),('3/4',928,154)]
assert len(rows('data/exceedance.csv'))==4
for r in rows('data/cost.csv'):
 assert int(r['seeds'])*2==int(r['units'])
 if r['method']=='CG-C' and r['worlds']=='all' and r['layer'] in ['A','repair']:
  assert isclose(float(r['mean_s']),{'A':2.060359,'repair':18.498432}[r['layer']],abs_tol=1e-6)
for name in ['fig_joint','fig4','fig5','fig_replay','fig_hosts','table1','table2','tab_reconstruction','tab_privacy']:
 assert (root/'export'/(name+'.tex')).is_file()
print("Original aggregate and replay blob IDs, sample sizes and key paired counts: OK.")
