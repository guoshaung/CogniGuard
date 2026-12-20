"""Rebuild editable Figure 3 from the archived SVG, checking the right panel against the manuscript table.
Run: python rebuild.py . Requires Inkscape on PATH for the PDF export.
The source SVG fixes all point positions; if the inputs change, this script will stop, not silently move data.
"""
from pathlib import Path
import subprocess,csv,re,xml.etree.ElementTree as ET
base=Path(__file__).resolve().parent
src=base/'source'
s=(src/'Fig3_original.svg').read_text(encoding='utf-8')
with (src/'table2.csv').open(encoding='utf-8-sig') as f: rows=list(csv.reader(f))[1:]
with (src/'table1.csv').open(encoding='utf-8-sig') as f: left=list(csv.reader(f))[1:]
assert len(left)==9 and len(rows)==10
names=['No protection','Native','ToM','AgentDAM','CoDef','CDI','Per-recipient','G0','G3','G3-Fused']
data=[(float(r[1].split()[0]),float(r[4].split()[0]),n) for r,n in zip(rows,names)]
front=sorted((x,y,n) for x,y,n in data if not any(i<=x and j>=y and (i<x or j>y) for i,j,_ in data))
print('Observed nondominated configurations (D, accuracy, method):',front)
assert [p[2] for p in front]==['G3-Fused','G3','AgentDAM','CDI']
def xy(x,y):return 625+x*467/80,300-(y-45)*4.32
right=[el for el in ET.fromstring(s) if el.tag.endswith('circle') and float(el.get('cx'))>625]
assert len(right)==7
for dot,(x,y,_) in zip(right,data[:7]):
 assert max(abs(a-b) for a,b in zip(xy(x,y),[float(dot.get('cx')),float(dot.get('cy'))]))<0.00001
# Check diamond centres as well as the left panel's 18 source symbols.
def marker(el):
 if el.get('cx') is not None:
  return float(el.get('cx')),float(el.get('cy')),'circle'
 m=re.fullmatch(r'M([0-9.]+) ([0-9.]+)(l8 -8 8 8 -8 8Z|l6 11h-12Z)',el.get('d',''))
 if m:
  a,b=map(float,m.group(1,2))
  if 'l8' in m[3]:
   return a+8,b,'open' if el.get('fill')=='white' else 'filled'
  return a,b+6,'triangle'
marks=[marker(el) for el in ET.fromstring(s) if marker(el)]
for (x,y,_),shape in zip(data[7:],('filled','filled','open')):
 a,b=xy(x,y)
 assert any(abs(a-i)+abs(b-j)<0.00001 and k==shape for i,j,k in marks)
for ri,r in enumerate(left):
 for j in range(2):
  a=65+float(r[1+j*3])*467/70
  b=300-float(r[3+j*3])*2.16
  shape=(('filled','open') if ri==8 else ('circle','triangle'))[j]
  assert any(abs(a-i)+abs(b-h)<0.00001 and k==shape for i,h,k in marks),(ri,j)
print('Verified 18 left and 10 right marker positions.')
ds=[i.get('d') for i in ET.fromstring(s) if i.get('stroke-dasharray')=='6 5']
assert len(ds)==3
for old,(x,y,_),(i,j,_) in zip(ds,front,front[1:]):
 a,b=xy(x,y);c,d=xy(i,j)
 s=s.replace('d="'+old+'"',f'd="M{a:.6f} {b:.6f} L{c:.6f} {d:.6f}"')
s=s.replace('Coalition leakage','Compositional leakage')
assert s.count('Compositional leakage')==2 and 'Coalition leakage' not in s
s=s.replace('x="910" y="168"','x="910" y="161"').replace('x="683" y="243"', 'x="683" y="249"').replace('x="1084" y="70"', 'x="1084" y="61"')
out=base/'Fig3_tradeoff.svg' 
out.write_text(s,encoding='utf-8')
subprocess.run(['inkscape',str(out),'--export-area-page','--export-type=pdf','--export-filename='+str(out.with_suffix('.pdf'))],check=True)
