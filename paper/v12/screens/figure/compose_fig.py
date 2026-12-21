"""Compose the section-6 figure from three unedited console screenshots (crop + scale only; no pixels inside a
screenshot are altered).  Panel letters are drawn outside the screenshots, in the figure margin.
    python3 compose_fig.py <raw_dir> <out.png>
Crops (in 2x device pixels):
  (a) hosts page:      full width, top 0-720 (cards; empty page area below removed)
  (b) OpenMAIC page:   rows 0-1470, x 400-2450 (toolbar, note, agent topology; side menu removed) and rows
                       1640-2110, x 400-2060 (experiment record: decisions and receipts; isolated-session form removed),
                       stacked with a gap
  (c) audit page:      x 400-2200 (side menu removed), rows 0-1960 (independent audit card and CGC stage table)
"""
import sys
from PIL import Image, ImageDraw, ImageFont
raw, out = sys.argv[1], sys.argv[2]
A = Image.open(f"{raw}/a_hosts.png").crop((0, 0, 3200, 720))
Bf = Image.open(f"{raw}/b_openmaic.png")
B1, B2 = Bf.crop((400, 0, 2450, 1470)), Bf.crop((400, 1640, 2060, 2110))
C = Image.open(f"{raw}/c_audit.png").crop((400, 0, 2200, 1960))
GAP, BORDER, W = 36, (201, 206, 214), 3200
font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 46)
def framed(im):
    f = Image.new("RGB", (im.width + 4, im.height + 4), BORDER); f.paste(im, (2, 2)); return f
# (b) stacked
gapb = 16
B = Image.new("RGB", (B1.width, B1.height + gapb + B2.height), (255, 255, 255))
B.paste(B1, (0, 0)); B.paste(B2, (0, B1.height + gapb))
d = ImageDraw.Draw(B); d.line([(0, B1.height + gapb // 2), (B.width, B1.height + gapb // 2)], fill=BORDER, width=2)
# scale
a = A.resize((W, round(A.height * W / A.width)), Image.LANCZOS)
wb = round((W - GAP) * 0.6); wc = W - GAP - wb
b = B.resize((wb, round(B.height * wb / B.width)), Image.LANCZOS)
c = C.resize((wc, round(C.height * wc / C.width)), Image.LANCZOS)
hb = max(b.height, c.height)
LAB = 80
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
