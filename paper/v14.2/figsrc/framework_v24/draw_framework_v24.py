s=['''<svg xmlns="http://www.w3.org/2000/svg" width="184mm" height="146.66mm" viewBox="-38 0 1494 1191"><rect x="-38" width="1494" height="1191" fill="white"/>''']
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
 path(f'M{x} {y} H{u}',c,3.3)
 h=u-13 if u>x else u+13
 path(f"M{h} {y-6} L{u} {y} {h} {y+6}Z",c,1,c)
N='#252525';H='#172433';B='#526d7c';O='#C17A36';P='#407bb0';T='#398678';R='#B44743';G='#555D66';L='#B8BEC5'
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
green='#17695f';orange='#9e521c';purple='#235785';ice='#F6F5EF'
def a(x,y,v,z=22,c=H,b=1,anc='middle'): t(x,y,v,z,c,b,anc,'Liberation Sans')
def down(x,y,v,c=H):
 path(f'M{x} {y} V{v}',c,3.3);d=13 if v>y else -13
 path(f'M{x-6} {v-d}L{x} {v} {x+6} {v-d}Z',c,1,c)
def outline(x,y,length,c,rotation=0):
 s.append(f'<g transform="translate({x} {y}) rotate({rotation})">')
 k=length-14
 path(f'M0 -5H{k}V-11L{length} 0 {k} 11V5H0Z',c,2.8,'white')
 s.append('</g>')
def check(x,y,yes=True):
 if yes:path(f'M{x-9} {y}l6 7 13 -15',green,3.6)
 else:path(f'M{x-7} {y-7}l14 14m0 -14l-14 14',R,3.4)
def file(x,y,c,lock=False):
 path(f'M{x-16} {y-22}h23l10 10v34h-33Z M{x+7} {y-22}v10h10 M{x-9} {y-6}h18m-18 9h18m-18 9h12',c,2,W)
 if lock:
  path(f'M{x+8} {y+12}v-5a7 7 0 0 1 14 0v5',c,3,W);box(x+4,y+11,22,17,c);circ(x+15,y+18,2,W)
def marker(x,y,j,c=B):
 circ(x,y,18,W,c);m(x,y+6,'u',23,H,0,1);m(x+9,y+11,str(j),17.5,H)
def people(x,y,c):
 circ(x,y-9,10,c);path(f'M{x-16} {y+18}v-7q0 -8 16 -8t16 8v7Z',c,1,c)
for x,w,v in [(7,271,'Application Layer'),(306,810,'Protection Layer'),(1151,282,'Enforcement Layer')]:
 x=x-34 if x==7 else x; a(x+w/2,35,v,27);path(f'M{x} 47h{w}',H,2)
mint='#FFFBF0'
path('M232 497L283 61V1180L232 557Z','none',0,'#F6ECCF')
path('M232 497L283 61M232 557L283 1180','#56847f',2)
path('M-32 61H250V343M250 777V1180H-32V61','#8496a1',1.6,'none','10 7')
path('M283 61H1450V1180H283Z','#54877d',1.9,mint,'10 7')
for x,w in [(296,830),(1149,288)]:
 path(f'M{x} 72h{w}V1167H{x}Z','#7da39b',1.45)
s.append('<g transform="translate(-34 0)">')
# application
m(70,100,'Asset owner',22,orange,1);m(209,100,'Data controller',21,purple,1)
file(71,154,O,True);file(213,154,P,True)
for x,v,u in [(71,'Assets and','rules'),(213,'Attributes and','policies')]:
 m(x,211,v,21);m(x,236,u,21)
path('M71 249V263H213V249M142 263V280H12V526H25',G,2.9)
arrow(14,526,36,G)
a(149,319,'Service agents')
for k,(x,c,j) in enumerate([(54,B,'1'),(146,T,'i'),(238,O,'m')]):
 sprite(x,374,c,True);label(x,434,'A',j);sprite(x,729,c,False,k);label(x,789,'p','n' if j=='m' else j)
for x in [100,192]:
 for y in [380,741]:m(x,y,'· · ·',23,G)
down(80,496,450);down(215,449,496)
m(106,481,'q',22,H,0,1);m(116,487,'t',17.5,H,0,1);m(177,481,'Draft',21)
box(37,497,229,60,'#F9EFCF',green)
a(151,536,'CogniGuard',28,green)
down(68,678,558);down(227,558,678,green)
m(146,602,'Request',22);m(146,644,'Private reply',22,green)
path('M54 804V818H238V804',B,2);m(146,852,'Recipients may pool',23);m(146,878,'their replies',23)
def subject(x,y,k,scale=.83):
 s.append(f'<g transform="translate({x} {y}) scale({scale})">')
 sprite(0,0,P,False,k)
 s.append('</g>')
for k,x in enumerate([84,146,208]):subject(x,936,k)
a(146,994,'Data subjects',22,purple);m(146,1022,'Protected attribute S',21)
outline(17,1054,50,green);t(82,1061,'Control flow',21)
arrow(17,1086,67,H);t(82,1093,'Service flow',21)
for y,c,d,v in [(1118,B,'8 6','State update'),(1150,G,'2 6','Audit evidence')]:
 path(f'M17 {y}H62',c,3,'none',d);path(f'M54 {y-6}l13 6 -13 6Z',c,1,c);t(82,y+7,v,21)

s.append('</g>')
# selection
box(306,79,810,363,'#FAF1D7')
a(324,110,'Joint disclosure control',26,green,1,'start')
for x,name in [(425,'Joint synthesis'),(706,'Policy certification'),(980,'Utility selection')]:
 a(x,164,name,22)
# Two constraint sets intersect in the feasible region.
s.append('<g transform="translate(340 202)">')
path('M0 44L166 116V132H0Z','none',0,'#f5e1cc')
path('M0 0H166V24L82 132H0Z','none',0,'#d2e4f5')
path('M0 44L112.57 92.82L82 132H0Z','none',0,'#abd9cd')
path('M0 44L166 116',O,3.3);path('M82 132L166 24',P,3.3)
path('M0 0V132H174',H,2)
circ(112.57,92.82,7,green,W);m(44,108,'LP',24,green,1)
s.append('</g>')
outline(538,268,43,green)
# Candidate channels pass a shared certification boundary.
for y in [212,249,286,323]:
 path(f'M627 {y}H663',G,2.6);circ(619,y,7,W,G)
path('M663 194L738 234V302L663 342Z',green,2.4,'#c4e4da')
path('M678 207V329M692 216V320',green,1.8,'none','4 6')
for y in [243,268,293]:
 path(f'M738 {y}H786',green,2.6);circ(790,y,7,green,W)
outline(829,268,43,green)
# Select a certified policy by expected utility.
for i,y in enumerate([218,268,318]):
 path(f'M940 {y}L1010 268',green if i==1 else '#82999b',3 if i==1 else 2)
 circ(931,y,18,green if i==1 else W,green if i==1 else '#82999b')
 m(931,y+6,['a','b','c'][i],22,W if i==1 else H,0,1)
circ(1010,268,7,green,W)
path('M1018 268H1035',green,3)
box(1035,246,44,44,W,green)
m(1057,276,'a*',23,green,1,1)
for x,u,v in [(425,'Optimize under','both constraints'),(706,'Check every observable','output, including refusal'),(980,'Maximize expected','service utility')]:
 m(x,384,u,22);m(x,411,v,22)
box(1121,91,34,16,mint);box(1144,562,11,12,mint);box(1121,1007,11,14,mint)
path('M1079 264H1093V95H1170V88L1186 99 1170 110V103H1101V272H1079Z',green,2.8,W)
# clean guard feeds
outline(711,473,28,green,-90)
box(306,478,430,323,'#FCF1E5');box(748,478,368,323,'#edf5fc')
a(520,515,'Knowledge asset protection',25,orange);a(932,515,'Personal privacy protection',24,purple)
m(520,555,'Coalition reconstruction',22,H,1)
label(333,606,'p','i');marker(384,599,1);m(425,605,'+',25);label(462,606,'p','j');marker(508,599,3);arrow(530,599,586,O)
path('M617 575l23 12v24l-23 12 -23 -12v-24Z',O,2,'#f7dec2');m(617,607,'K',24,orange,1,1)
check(687,599,False)
m(520,660,'Value-specific recovery bounds',22,H,1)
for j,(h,limit) in enumerate([(34,40),(57,65),(49,36),(18,29)]):
 x=372+j*100;box(x-15,754-h,30,h,O if h<limit else R)
 path(f'M{x-28} {754-limit}h56',H,2.5)
 m(x,781,'v',22,N,0,1);m(x+9,786,str(j+1),17)
path('M331 754H706',G,1.5)
m(932,555,'Personal attribute inference',22,H,1)
subject(803,601,1,.78);m(959,598,'Sensitive attribute S',22);m(959,626,'given a coalition’s view',21)
for j,(v,w,col) in enumerate([('Prior',108,L),('Unsafe',172,R),('Certified',144,P)]):
 y=664+j*42;t(771,y+7,v,22);box(867,y-10,206,20,'#d4e3ef');box(867,y-10,w,20,col)
path('M1021 642V765',purple,2,'none','6 5');m(1021,789,'Privacy limit',20,purple)
# state
box(306,845,810,310,ice)
path('M306 478H1116V801H306Z','#52867c',2.1)
path('M742 479V800','#aac3be',1.5)
outline(711,841,36,B,-90)
a(324,884,'Knowledge and state modeling',26,B,1,'start')
for x,v in [(433,'Asset relations'),(695,'Recipient ledger'),(975,'Execution tree and beliefs')]:a(x,922,v,21)
for x in [559,833]:path(f'M{x} 909v243',L,1.2)
for yy in [979,1048]:
 path(f'M335 {yy-25}h122v50H335Z',O,1.7,'none','6 4');path(f'M457 {yy}L487 1014',O,2)
for x,y,j in [(360,979,1),(360,1048,2),(433,979,3),(433,1048,4)]:marker(x,y,j)
path('M501 990l23 12v24l-23 12 -23 -12v-24Z',O,2,'#f7dec2');m(501,1022,'K',24,orange,1,1)
m(433,1097,'Alternative witnesses',21);m(433,1126,'for the same asset',21)
for k in range(4):
 m(651+k*41,950,'u',21,N,0,1);m(662+k*41,955,str(k+1),16,H)
for j,row in enumerate([[1,0,0,0],[0,0,1,0],[1,0,1,0]]):
 y=[963,1004,1073][j]
 if j<2:label(602,y+17,'p',['i','j'][j])
 else:m(602,y+19,'C',23,H,0,1)
 for k,v in enumerate(row):
  x=639+k*41
  if j==1 and k==2:
   box(x,y,34,24,'#fff7ec')
   path(f'M{x} {y}h34v24h-34Z',O,2.6,'none','6 3.67')
  else:box(x,y,34,24,(B if j<2 else T) if v else W,L)
path('M656 1036V1043L697 1051L738 1043V1036',green,2.4)
down(697,1051,1068,green)
m(696,1127,'Coalition view',21)
for y in [967,1014,1061]:
 path(f'M860 1014L927 {y}',B,2);circ(927,y,5,B)
for y in [987,1014,1041]:
 path(f'M927 1014L986 {y}',B,1.8);circ(986,y,5,B)
circ(860,1014,6,B)
path('M970 973H1000V1055H970Z',B,1.5,'none','4 5')
for j,h in enumerate([63,37,26]):box(1020+j*24,1046-h,19,h,[B,'#769abe','#a9c5dc'][j])
m(971,1100,'Observed outputs and',21);m(971,1127,'beliefs over worlds',21)
# execution
a(1293,100,'Selected policy',22);m(1293,126,'Sample a reply',22);down(1293,131,157)
box(1166,161,249,44,W,L);a(1291,190,'Reserve',22)
down(1291,206,245)
a(1291,270,'Re-check',23);m(1291,301,'Authorization and version',21)
path('M1291 314V339H1222V365M1291 339H1361V365',H,3.3)
for x,c,v,u,w in [(1222,green,'Valid','Commit','Deliver reply'),(1361,G,'Invalid','Cancel','Fallback')]:
 down(x,356,376,c);m(x,402,v,20,c);a(x,442,u,22,c);m(x,474,w,21)
path('M1222 493V518H1361V493',H,3.3);down(1291,518,556);circ(1291,568,5,B)
m(1291,605,'Executed channel',22,H,1)
path('M1291 568H1137V1014H1116',B,3,'none','8 6');arrow(1117,1014,1104,B)
down(1291,621,663)
a(1291,697,'Evidence recording',22)
for j,x in enumerate([1196,1291,1386]):
 box(x-27,728,54,37,W,B);label(x,753,'c',['1','2','3'][j])
 if j<2:arrow(x+27,747,x+65,B)
m(1291,801,'Linked decision receipts',21)
m(1291,842,'Host logs and',22);m(1291,871,'client captures',22)
path('M1291 891V950',G,3.2,'none','2 6');down(1291,949,965,G)
a(1291,1001,'Independent audit',23)
m(1291,1040,'Replay the policy',22);m(1291,1069,'and check the evidence',22)
path('M1178 1091H1405',L,1.4)
m(1291,1126,'Verdict by audit scope',21,G,0,1)
a(1056,108,'CogniGuard',22,green,1,'end')
s.append('</svg>')
open('CogniGuard_Framework_v24.svg','w').write(''.join(s))
