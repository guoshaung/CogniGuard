"""Tighter variant of compose_fig.py for print legibility (crop + scale only; no pixels inside a screenshot are altered).
    python3 compose_fig_tight.py <raw_dir> <out.png>
Differences from compose_fig.py: panel (b) keeps only the four nodes involved in the replayed run (teacher, one student,
two recipients) and the experiment record; panel (c) keeps the independent-audit card and drops the static
"CGC stages (explanation)" table; panels (b) and (c) share the row 55 : 45.
Crops (in 2x device pixels):
  (a) hosts page:    (0, 0)-(3200, 720)
  (b) OpenMAIC page: topology (1220, 150)-(2380, 790); experiment record (400, 1640)-(2060, 2110)
  (c) audit page:    (420, 110)-(2180, 1300)
"""
import sys
from PIL import Image, ImageDraw, ImageFont
raw, out = sys.argv[1], sys.argv[2]
A = Image.open(f"{raw}/a_hosts.png").crop((0, 0, 3200, 720))
Bf = Image.open(f"{raw}/b_openmaic.png")
B1, B2 = Bf.crop((1220, 150, 2380, 790)), Bf.crop((400, 1640, 2060, 2110))
C = Image.open(f"{raw}/c_audit.png").crop((420, 110, 2180, 1300))
GAP, BORDER, W, LAB = 36, (201, 206, 214), 3200, 80
for cand in ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/System/Library/Fonts/Helvetica.ttc"):
    try:
        font = ImageFont.truetype(cand, 46); break
    except OSError:
        continue
def framed(im):
    f = Image.new("RGB", (im.width + 4, im.height + 4), BORDER); f.paste(im, (2, 2)); return f
def fit(im, w):
    return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
wb = round((W - GAP) * 0.55); wc = W - GAP - wb
b1, b2, c = fit(B1, wb), fit(B2, wb), fit(C, wc)
gapb = 16
b = Image.new("RGB", (wb, b1.height + gapb + b2.height), (255, 255, 255))
b.paste(b1, (0, 0)); b.paste(b2, (0, b1.height + gapb))
ImageDraw.Draw(b).line([(0, b1.height + gapb // 2), (wb, b1.height + gapb // 2)], fill=BORDER, width=2)
a = fit(A, W)
hb = max(b.height, c.height)
H = a.height + LAB + GAP + hb + LAB
fig = Image.new("RGB", (W + 8, H + 8), (255, 255, 255))
fig.paste(framed(a), (0, 0))
d = ImageDraw.Draw(fig)
def label(text, x, y, w):
    tw = d.textlength(text, font=font); d.text((x + (w - tw) / 2, y + 14), text, fill=(29, 36, 48), font=font)
label("(a) System integration", 0, a.height + 4, W)
y = a.height + LAB + GAP
fig.paste(framed(b), (0, y)); fig.paste(framed(c), (wb + GAP, y))
label("(b) Runtime enforcement", 0, y + hb + 4, wb)
label("(c) Independent auditing", wb + GAP, y + hb + 4, wc)
fig = fig.crop((0, 0, W + 8, y + hb + LAB))
fig.save(out); print(fig.size)
