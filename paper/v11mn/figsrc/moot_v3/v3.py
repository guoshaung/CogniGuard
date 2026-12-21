s=['''<svg xmlns="http://www.w3.org/2000/svg" width="184mm" height="113.72mm" viewBox="0 0 1440 890"><rect width="1440" height="936" fill="white"/>''']
N='#1d3141';B='#30668a';O='#aa501c';P='#684681';G='#516473';L='#adc0ca';W='white';F='Liberation Serif'
def t(x,y,a,z=23,c=N,b=0,m='start',f='Nimbus Roman',i=0):
 s.append(f'<text x="{x}" y="{y}" font-family="{f}" font-size="{z}" font-weight="{700 if b else 400}" font-style="{"italic" if i else "normal"}" text-anchor="{m}" fill="{c}">{a}</text>')
def path(d,c=N,w=2,fill='none',dash=''):
 s.append(f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="{dash or "none"}"/>')
def box(x,y,w,h,col,stroke='none'):
 s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{col}" stroke="{stroke}" stroke-width="1.6"/>')
def circ(x,y,r,col,stroke='none'):
 s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}" stroke="{stroke}" stroke-width="2"/>')
def arrow(x,y,u,c=B):
 path(f'M{x} {y} H{u}',c,2.3)
 h=u-12 if u>x else u+12
 path(f"M{h} {y-5} L{u} {y} {h} {y+5}Z",c,1,c)
N='#252525';H='#172433';B='#426B91';O='#C17A36';P='#80629B';T='#398678';R='#B44743';G='#555D66';L='#B8BEC5'
def m(x,y,a,z=23,c=N,b=0,i=0): t(x,y,a,z,c,b,'middle','Nimbus Roman',i)
def label(x,y,v,j):
 m(x-5,y,v,26,N,0,1);m(x+9,y+6,j,18,N,0,1)
def sprite(x,y,col,bot=False,style=0):
 grid=['.....nnn.....','......n......','..nnnnnnnnn..','..ncccccccn..','.nnnwwnwwnnn.','.ncnwwnwwncn.','..nnnnnnnnn..','.....nnn.....','..ncccccccn..','.nccwwwwwccn.','.ncncccccncn.','.nnnnnnnnnnn.','...nn...nn...','..nnn...nnn..'] if bot else ['....hhhhh....','...hhhhhhh...','..hhhhhhhhh..','..hhssssshh..','..hsssssssh..','..ssnsssnss..','..hsssssssh..','...hssrss h...'.replace(' ',''),'....sssss....','..cccwwwccc..','.cccccnccccc.','.cncccncccnc.','.sncccccccns.','...nnnnnnn...','...nn...nn...']
 if style==1:grid[2]='.hhhhhhhhhhh.';grid[3]='.hhssssssshh.'
 if style==2:grid[4]='..hsssssssh..';grid[5]='..hnnnnnnnh..'
 colors=dict(n=H,c=col,h=['#443c38','#29364a','#704731'][style],s=['#edba8c','#d39669','#f0c999'][style],r='#ac5743',w='#f7fbff')
 for j,row in enumerate(grid):
  for k,a in enumerate(row):
   if a!='.':box(x-26+k*4,y-29+j*4,4.13,4.13,colors[a])
def a(x,y,text,z=22,c=N,b=0,anchor='middle'):t(x,y,text,z,c,b,anchor,'Liberation Sans')
def title(x,y,text):a(x,y,text,26,H,1,'start')
def mini(x,y,c,bot=False,k=0):
 s.append(f'<g transform="translate({x} {y}) scale(.81)">')
 sprite(0,0,c,bot,k);s.append('</g>')
def down(x,y,c):
 path(f'M{x-5} {y-11}l5 11 5 -11Z',c,1,c)
brown='#934716';cream='#fae6ce'
title(18,35,'Public hearing')
title(501,35,'Multi-agent debrief')
title(990,35,'Confidential bench memo')
# speaker
sprite(73,114,P,False,2)
path('M85 153L99 117',H,3);circ(99,116,4,H)
box(21,151,105,10,'#90613E');box(32,161,83,55,'#e3c6a4','#966c4c');box(25,216,97,7,'#90613E')
path('M57 185H89M73 175V199M62 199H84M58 185l-6 9h12ZM88 185l-6 9h12Z',H,1.8)
m(73,256,'Advocate D',22,H,1)
for j,line in enumerate(['“Time ran from service.','My client then lacked','capacity to instruct me.”']):t(146,94+j*31,line,25,N,0,'start','Nimbus Roman',1)
t(146,206,'Everyone heard D’s argument.',22,G)
t(146,237,'No score was announced.',22,G)
arrow(412,143,488,B)
# panel
for x,q,c in [(531,'1',B),(681,'i',T),(831,'m',O)]:
 mini(x,98,c,True); label(x+43,105,'A',q)
for x in [625,775]:m(x,106,'· · ·',23,G)
box(499,125,391,7,B)
m(695,162,'Judges, assessors and mentors',23)
for x,q,c,k in [(531,'1',B,0),(681,'i',T,1),(831,'n',O,2)]:
 mini(x,250,c,False,k);label(x+43,258,'p',q)
for x in [625,775]:m(x,257,'· · ·',23,G)
path('M547 174V213M843 174V213',B,2);down(547,213,B);down(843,213,B)
a(695,203,'Private replies',22,B,1)
arrow(977,116,903,O)
# assessment tree
m(1197,79,'Late appeal',25,H,1)
path('M1197 89V105M1053 128V105H1353V128M1201 105V128',O)
for x,word in [(1053,'Time limit'),(1201,'Exception'),(1353,'Remedy')]:m(x,150,word,22,N,1)
path('M1053 160V181M1201 160V181',O)
box(991,181,124,40,cream,O);box(1132,181,138,40,cream,O)
m(1053,208,'Service',22,brown,1);m(1201,208,'Incapacity',22,brown,1)
path('M1353 160V172M1300 194V172H1405V194M1353 172V194',L,2)
for x in [1300,1353,1405]:circ(x,201,7,'#edf0f2',G)
path('M1053 222V237H1201V222M1127 237V249',O)
m(1127,274,'Criteria for rebuttal',22,brown)
m(1353,248,'Other issues',21,G)
m(720,321,'(a)  Public oral arguments and private feedback in a moot court exercise',25,H)
path('M16 347H1424',L,1.4)
title(18,395,'Feedback received separately')
title(515,395,'Pooling the evidence')
title(1015,395,'D’s private assessment')
for y,k,c,lines in [(482,0,B,['“You counted from entry of','judgment. Count from the date','your client was served instead.”']),(680,1,T,['“A hospital stay alone does not','establish incapacity. Could your','client still instruct counsel?”'])]:
 mini(47,y+11,c,False,k);label(47,y+67,'p',['1','i'][k])
 for j,line in enumerate(lines):t(95,y-6+31*j,line,24,N,0,'start','Nimbus Roman',1)
 arrow(421,y+21,475,c)
path('M19 603H421',L,1.25)
# separate grids
def grid(x,y,mode):
 w=56;h=39
 for j,l in enumerate(['Entry','Service']):m(x+w*(j+.5)+10*j-5,y-11,l,20,G)
 for j,l in enumerate(['Closure','Incapacity']):t(x-9,y+26+h*j,l,21,G,0,'end')
 for i in [0,1]:
  for j in [0,1]:
   ok=[i==1,j==1,i+j==2][mode]
   xc=x+i*w;yc=y+j*h
   box(xc,yc,w,h,(['#e1eef9','#d9f0e9',cream][mode] if ok else W),L)
   if ok:
    if mode==2:path(f'M{xc+16} {yc+19}l8 8 16 -17',brown,3.5)
    else:circ(xc+28,yc+19,6,[B,T][mode])
   else:path(f'M{xc+23} {yc+14}l10 10m0 -10l-10 10','#919ba0',1.9)
grid(573,467,0);grid(573,665,1);grid(870,568,2)
path('M695 506H735V580H752',B,2.2);path('M695 704H735V635H752',T,2.2)
path('M743 575L754 580 743 585Z',B,1,B);path('M743 630L754 635 743 640Z',T,1,T)
m(587,574,'Two rules fit',22,B,1);m(587,774,'Two rules fit',22,T,1)
m(881,509,'Pooled replies',23,H,1)
m(881,682,'One rule fits',23,brown,1)
m(881,717,'Service + incapacity',22,brown)
path('M979 650H1009V729H1031',P,2.3);arrow(1010,729,1031,P)
# inference
mini(1043,464,P,False,2);m(1043,517,'D',23,H,1)
t(1084,462,'D’s argument addressed',23)
t(1084,493,'both recovered criteria.',23)
a(1220,557,'Probability D met the standard',22,H,1)
for j,(labeltext,v) in enumerate([('Public only',35),('Either reply',50),('Both replies',80)]):
 y=596+j*61
 t(1043,y+19,labeltext,22,N,int(j==2))
 box(1167,y,v*2.45,21,[L,P,R][j])
 t(1176+v*2.45,y+19,str(v)+'%',22,N if j!=2 else R,1)
path('M1167 586V751',G,1.7);path('M1351 582V754',H,1.65,'7 5' if False else 'none','7 5')
m(1229,785,'Illustrative model: 75% limit',21,G,0,1)
m(720,854,'(b)  Two private replies narrow four possible rules to one, making a peer’s evaluation easier to infer',25,H)
s.append('</svg>')
open('CogniGuard_Fig1_Moot_v3.svg','w').write(''.join(s))
