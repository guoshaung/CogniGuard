"""Original pixel-art characters for CogniGuard figures (drawn for this paper; no third-party artwork).
Run: python3 make_sprites.py -> teacher.png, student_a/b/c.png, robot.png, auditor.png (transparent, 16x20 grid upscaled x16)."""
from PIL import Image
PAL={'.':None,'k':(34,40,49),'s':(246,205,170),'S':(222,170,135),'w':(255,255,255),'e':(34,40,49),
     'h':(92,64,51),'H':(40,40,48),'y':(226,180,60),'r':(196,82,70),'b':(79,124,179),'B':(31,59,99),
     'g':(124,160,98),'G':(78,112,64),'p':(140,110,170),'l':(169,193,223),'m':(150,160,172),'M':(102,112,124),
     'o':(232,138,64),'t':(176,58,46),'c':(240,240,240),'n':(60,70,85),'q':(200,210,220)}
def make(rows,name,subs=None):
    subs=subs or {}
    H=len(rows); W=max(len(r) for r in rows)
    im=Image.new('RGBA',(W,H),(0,0,0,0))
    for y,r in enumerate(rows):
        for x,ch in enumerate(r):
            ch=subs.get(ch,ch); c=PAL.get(ch)
            if c: im.putpixel((x,y),c+(255,))
    im.resize((W*16,H*16),Image.NEAREST).save(name)
STUDENT=[
"....kkkkkkkk....",
"...khhhhhhhhk...",
"..khhhhhhhhhhk..",
"..khhssssssshk..",
"..khsssssssshk..",
"..kssessssessk..",
"..ksssssssssssk..",
"..kssssrrsssk...",
"...kkssssskk....",
"....kSSSSSk.....",
"...kbbbccbbbk...",
"..kbbbbccbbbbk..",
"..kbbbbbbbbbbk..",
".ksbbbbbbbbbbsk.",
".ksbbbbbbbbbbsk.",
"..kbbbbbbbbbbk..",
"...knnnkknnnk...",
"...knnnkknnnk...",
"...kkkk..kkkk...",
"................"]
TEACHER=[
"....kkkkkkkk....",
"...kHHHHHHHHk...",
"..kHHHHHHHHHHk..",
"..kHHssssssHHk..",
"..kHsssssssHHk..",
"..kssssssssssk..",
"..ksseSsSsesk...",
"..ksssssssssk...",
"...kssrrssk.....",
"....kSSSSSk.....",
"...kBBBcttBBBk..",
"..kBBBBcttBBBBk.",
"..kBBBBBttBBBBk.",
".ksBBBBBBBBBBBsk",
".ksBBBBBBBBBBBsk",
"..kBBBBBBBBBBBk.",
"...knnnkkknnnk..",
"...knnnk.knnnk..",
"...kkkkk.kkkkk..",
"................"]
ROBOT=[
".......kk.......",
".......ky.......",
"....kkkkkkkk....",
"...kqqqqqqqqk...",
"..kqqqqqqqqqqk..",
"..kqkkkkkkkkqk..",
"..kqkbbqqbbkqk..",
"..kqkbbqqbbkqk..",
"..kqkkkkkkkkqk..",
"..kqqqmmmmqqqk..",
"...kkkkkkkkkk...",
"..kMMllllllMMk..",
".kMklloolllkMk..",
".kMkllllllllkMk.",
".kMkllllllllkMk.",
"..kkllllllllkk..",
"...kmmmkkmmmk...",
"...kmmmkkmmmk...",
"...kkkkk.kkkk...",
"................"]
make(STUDENT,'student_a.png')
make(STUDENT,'student_b.png',{'h':'y','b':'g'})
make(STUDENT,'student_c.png',{'h':'H','b':'p','s':'S','S':'h'})
make(TEACHER,'teacher.png')
make(ROBOT,'robot.png')
make(TEACHER,'auditor.png',{'B':'n','H':'h','t':'b'})
# preview strip
ims=[Image.open(n) for n in ['teacher.png','student_a.png','student_b.png','student_c.png','robot.png','auditor.png']]
W=sum(i.size[0] for i in ims)+20*len(ims); Hh=max(i.size[1] for i in ims)
P=Image.new('RGBA',(W,Hh),(255,255,255,255)); x=0
for i in ims: P.paste(i,(x,0),i); x+=i.size[0]+20
P.save('preview.png')
