# Layout of the CogniGuard framework figure (v13b). Executed by gen_framework.py after the helpers.
# Type scale (SVG units; 1500 units = 522 pt): XS 16.5 (5.7 pt), S 17.5 (6.1 pt), M 19 (6.6 pt), H2 16.5-18 bold, H1 22 bold (7.7 pt), H0 26 bold (9 pt).
XS, S, M, H2, H1, H0 = 16.5, 17.5, 19, 18, 22, 26
RX = 6  # corner radius of the content regions

add(f'<rect x="0" y="0" width="{W}" height="{H}" fill="white"/>')
for cx, x0, x1, t in [(166, 14, 318, 'Multi-agent application'), (755, 346, 1164, 'CogniGuard'), (1347, 1210, 1488, 'Enforcement and audit')]:
    T(cx, 40, t, H0, INK, 'bold', 'middle'); line([(x0, 56), (x1, 56)], RULE, 2.6, cap='butt')
for x in (1198,):
    line([(x, 72), (x, H-10)], SEP, 1.4, dash='5 6')

# ===================================================================== LEFT: multi-agent application
T(80, 92, 'Asset owner', H2, O_S, 'bold', 'middle'); T(240, 92, 'Data controller', H2, P_S, 'bold', 'middle')
doc(24, 112, stroke=B_S, stack=True); doc(118, 112, stroke=O_S, lock=True); doc(228, 112, stroke=P_S, shield=True)
T(40, 168, 'Shareable', XS, B_S, anchor='middle'); T(40, 186, 'resources', XS, B_S, anchor='middle')
T(130, 168, 'Protected', XS, O_S, anchor='middle'); T(130, 186, 'assets $K_j$', XS, O_S, anchor='middle')
T(244, 168, '$S$, $τ_P$, $\\up{𝒞}_P$', S, P_S, anchor='middle'); T(244, 186, 'Privacy policy', XS, P_S, anchor='middle')
# agents
for k, cx, lab in [(0, 54, '$A_1$'), (2, 126, '$A_i$'), (4, 198, '$A_m$')]:
    sprite(k, cx, 210, 0.74); T(cx, 268, lab, M, INK, anchor='middle')
for cx in (90, 162): T(cx, 236, '···', M, MUTE, anchor='middle')
# CogniGuard gate
rect(30, 322, 252, 50, fill='#e6f2f8', stroke=B_S, sw=2.2, rx=8)
shield_icon(70, 347, 1.0, T_S); T(170, 356, 'CogniGuard', 25, B_S, 'bold', 'middle')
# registrations into the gate (orange: asset owner; purple: data controller)
line([(130, 194), (130, 200), (18, 200), (18, 336), (30, 336)], O_S, 1.8, arrow=True); T(24, 300, 'Σ', S, O_S)
line([(244, 194), (244, 322)], P_S, 1.8, arrow=True)
# request forwarded to the agents; draft candidates back to CogniGuard (internal only)
line([(80, 322), (80, 282)], INK, 1.8, arrow=True); T(86, 308, 'forward $q_t$', XS, INK)
line([(190, 282), (190, 322)], INK, 1.8, arrow=True); T(196, 308, 'draft', XS, MUTE)
# external request and controlled output
def vlabel(x, y, s, size, color):
    add(f'<g transform="rotate(-90 {x} {y})">'); T(x, y, s, size, color, anchor='middle'); add('</g>')
line([(36, 470), (36, 372)], INK, 1.8, arrow=True); vlabel(27, 421, 'request $q_t$', XS, INK)
line([(236, 372), (236, 470)], T_S, 1.8, arrow=True); vlabel(252, 421, 'output $o_t$', XS, T_S)
def bubble(x, y, w, txt, tail_x):
    rect(x, y, w, 28, fill='white', stroke=E_M, sw=1.3, rx=13)
    path(f'M{tail_x-6} {y+28} L{tail_x} {y+36} L{tail_x+5} {y+28}', fill='white', stroke=E_M, sw=1.3)
    line([(tail_x-5, y+28), (tail_x+4, y+28)], 'white', 2.4)
    T(x+w/2, y+19.5, txt, XS, INK, anchor='middle', italic=True)
bubble(48, 386, 164, '“Can I get a hint?”', 66)
bubble(52, 428, 176, '“Which check failed?”', 126)
for k, cx, lab in [(1, 54, '$p_1$'), (3, 126, '$p_i$'), (5, 198, '$p_n$')]:
    sprite(k, cx, 474, 0.74); T(cx, 534, lab, M, INK, anchor='middle')
for cx in (90, 162): T(cx, 500, '···', M, MUTE, anchor='middle')
line([(40, 546), (40, 554), (212, 554), (212, 546)], B_S, 1.7)
T(126, 578, 'recipients may pool replies', S, B_S, anchor='middle')
# data subjects: protected parties
T(166, 632, 'Data subjects', M, P_S, anchor='middle')
for cx in (122, 166, 210): person(cx, 680, P_M if cx != 166 else P_S, 1.0, lock=(cx == 166))
T(166, 704, 'attribute $S$', XS, P_S, anchor='middle')
# legend
LY = 768
T(16, LY, 'Legend', S, MUTE)
line([(16, LY+24), (46, LY+24)], INK, 1.8, arrow=True); T(52, LY+30, 'data / control', XS, INK)
line([(16, LY+50), (46, LY+50)], B_S, 1.8, dash='7 5', arrow=True); T(52, LY+56, 'state update', XS, INK)
line([(16, LY+76), (46, LY+76)], E_S, 1.8, dash='1.5 3.5', arrow=True); T(52, LY+82, 'audit evidence', XS, INK)
for i, (c, t) in enumerate([(O_M, 'knowledge asset'), (P_M, 'personal privacy'), (T_M, 'joint control'), (RED, 'excluded / unsafe')]):
    rect(172, LY+14+i*25, 13, 13, fill=c, rx=2); T(191, LY+26+i*25, t, XS, INK)
# boundary mapping: the gate expands into the CogniGuard column
add(f'<path d="M282 322 L346 72 L346 {H-10} L282 372 Z" fill="#20364b" opacity="0.045"/>')
line([(282, 322), (346, 72)], '#9fb0c2', 1.1); line([(282, 372), (346, H-10)], '#9fb0c2', 1.1)

# ===================================================================== CENTRE
CX0, CX1 = 346, 1164
# --------------------------------------------------------------- Joint disclosure control (top)
JY0, JY1 = 70, 372
rect(CX0, JY0, CX1-CX0, JY1-JY0, fill=T_BG, rx=RX)
T(362, 100, 'Joint disclosure control', H1, T_S, 'bold'); 
T(362, 134, 'Candidate construction', H2, INK, 'bold')
T(828, 134, 'Final-channel certification', H2, INK, 'bold', 'middle')
T(1140, 134, 'Utility-aware selection', H2, INK, 'bold', 'end')
T(828, 155, 'exact, on $\\hat{x}=f∘((1-ρ)x+ρδ_X)$', S, MUTE, anchor='middle')
T(1140, 155, 'max 𝔼[$U$] over $\\up{ℱ}_t$', S, MUTE, anchor='end')
# (i) candidate construction: options -> release / degrade / refuse; LP over the linear rows -> randomised candidate
doc(366, 172, w=24, h=30, stroke=E_S, lines=3); T(378, 222, 'draft', XS, MUTE, anchor='middle')
line([(396, 187), (416, 187)], E_S, 1.8, arrow=True)
T(420, 182, 'options', XS, MUTE); T(420, 202, '$u∈\\up{opt}_t$', S, INK)
line([(484, 187), (494, 187)], E_S, 1.6); line([(494, 180), (494, 250)], E_S, 1.6)
for i, (k, lab) in enumerate([('R', 'release $a^u_R$'), ('D', 'degrade $a^u_D$'), ('X', 'refuse $a_X$')]):
    cy = 180 + i*35
    line([(494, cy), (500, cy)], E_S, 1.6); cand(k, 514, cy, 0.95); T(530, cy+6, lab, S, INK)
PX, PY = 380, 256                      # LP feasible region (schematic)
T(372, 250, 'LP', S, INK, 'bold')
path(f'M{PX} {PY+64} L{PX} {PY+10} L{PX+44} {PY+30} L{PX+84} {PY+64} Z', fill=T_L, stroke=T_S, sw=1.3)
line([(PX-8, PY+6), (PX+70, PY+42)], O_S, 2.4, cap='butt')
line([(PX+26, PY+6), (PX+92, PY+70)], P_S, 2.4, cap='butt')
line([(PX+14, PY+54), (PX+30, PY+42)], T_S, 1.4)
circle(PX+44, PY+30, 4.6, fill=T_S, stroke='white', sw=1.3)
line([(PX+50, PY+30), (502, PY+30)], T_S, 1.8, arrow=True)
cand('L', 514, PY+30, 0.95); T(530, PY+36, 'LP policy $a^u_{LP}$', S, INK)
line([(650, 174), (650, 290)], T_S, 1.6); line([(650, 232), (684, 232)], T_S, 1.8, arrow=True); T(666, 222, '$\\up{𝒜}_t$', M, T_S, anchor='middle')
# (ii) final-channel certification: every candidate, three exact checks
GX, GY, RH = 688, 168, 24
COLS = [(GX+36, 108, 'Reconstruction', O_S, O_L), (GX+148, 72, 'Recovery', O_S, O_L), (GX+224, 64, 'Privacy', P_S, P_L)]
for x0, w, h, c, l in COLS:
    rect(x0, GY, w-4, 21, fill=l, rx=3); T(x0+(w-4)/2, GY+15.5, h, 14.5, c, 'bold', 'middle')
# the release candidate is the uncontrolled reply of both examples below; the LP policy matches the controlled channel
rows = [('R', [0, 0, 0]), ('D', [1, 1, 1]), ('X', [1, 1, 1]), ('L', [1, 1, 1])]
for i, (k, ok) in enumerate(rows):
    cy = GY+38+i*RH
    if 0 in ok: rect(GX+2, cy-11, 284, 22, fill=RED_L, rx=3, op=0.6)
    cand(k, GX+18, cy, 0.64)
    for (x0, w, *_), v in zip(COLS, ok):
        (check if v else cross)(x0+(w-4)/2, cy, T_S if v else RED, 1.0)
# (iii) utility-aware selection over F_t (bar lengths schematic; constant refusal has zero immediate utility)
FX = GX+288
line([(FX+2, 246), (FX+28, 246)], T_S, 1.8, arrow=True); T(FX+15, 236, '$\\up{ℱ}_t$', M, T_S, anchor='middle')
for i, (k, u, sel) in enumerate([('L', 0.88, True), ('D', 0.6, False), ('X', 0.0, False)]):
    cy = 204+i*38
    cand(k, 1016, cy, 0.85)
    rect(1034, cy-7, 98, 14, fill='#d4ebe4', rx=2)
    if u > 0: rect(1034, cy-7, 98*u, 14, fill=(T_S if sel else T_M), rx=2)
    else: T(1040, cy+6, '0', XS, MUTE)
T(1108, 191, '$a_t^{\\up{⋆}}$', M, T_S)
line([(1134, 204), (1152, 204), (1152, 146), (1216, 146)], T_S, 1.8, arrow=True); T(1160, 170, 'sample $o_t$', XS, T_S)
# --------------------------------------------------------------- knowledge asset (left) and personal privacy (right)
MY0, MY1 = 384, 668
OX1, PX0 = 806, 816
rect(CX0, MY0, OX1-CX0, MY1-MY0, fill=O_BG, rx=RX)
rect(PX0, MY0, CX1-PX0, MY1-MY0, fill=P_BG, rx=RX)
T(362, 414, 'Knowledge asset protection', H1, O_S, 'bold'); T(832, 414, 'Personal privacy protection', H1, P_S, 'bold')
# linear rows into the LP (no crossings: the purple path runs below the certification grid)
BY0, BY1 = 340, 362
rect(420, BY0, 270, BY1-BY0, fill=O_L, rx=4); rect(690, BY0, 270, BY1-BY0, fill=P_L, rx=4)
T(555, BY0+16.5, 'Asset constraints', S, O_S, anchor='middle'); T(825, BY0+16.5, 'Privacy constraints', S, P_S, anchor='middle')
line([(590, MY0), (590, BY1)], O_S, 1.8, arrow=True); line([(860, MY0), (860, BY1)], P_S, 1.8, arrow=True)
line([(440, BY0), (440, PY+64)], T_S, 1.8, arrow=True); T(432, 334, 'linear rows', XS, T_S, anchor='end')
line([(840, BY0), (840, GY+38+3*RH+12)], T_S, 1.8, arrow=True); T(846, 326, 'exact checks', XS, T_S)
# ---- deterministic reconstruction
T(362, 446, 'Deterministic reconstruction', 16, INK, 'bold')
def prec(x, y, a, b):
    for k, ch in enumerate((a, b)):
        circle(x+k*48, y, 12, fill='white', stroke=O_S, sw=1.5); T(x+k*48, y+6, ch, S, O_S, 'bold', 'middle')
    line([(x+13, y), (x+35, y)], B_S, 2.2, arrow=True)
sprite(3, 378, 458, 0.46); prec(410, 472, 'A', 'B'); T(484, 478, 'no witness', XS, MUTE)
sprite(3, 378, 498, 0.46, swap={'#dc8939': '#7d90a3'}); prec(410, 512, 'B', 'C'); T(484, 518, 'no witness', XS, MUTE)
T(366, 478, '', 1)
line([(380, 534), (380, 552)], O_S, 1.8, arrow=True); T(392, 549, '$\\up{Cl}_ℛ(H_i∪H_l)$', S, O_S)
ax, ay = 398, 604
rect(ax-18, ay-21, 116, 42, fill='none', stroke=O_S, sw=1.5, rx=16, dash='4 3'); T(ax-18, ay-27, '$W_1$', S, O_S)
for k, ch in enumerate('ABC'):
    circle(ax+k*40, ay, 12, fill=O_L, stroke=O_S, sw=1.5); T(ax+k*40, ay+6, ch, S, O_S, 'bold', 'middle')
line([(ax+13, ay), (ax+27, ay)], B_S, 2.2, arrow=True); line([(ax+53, ay), (ax+67, ay)], B_S, 2.2, arrow=True)
path(f'M{ax+6} {ay+14} Q{ax+40} {ay+31} {ax+74} {ay+14}', stroke=O_S, sw=1.5, dash='3 2.5')
line([(ax+100, ay), (ax+126, ay)], RED, 1.8, arrow=True)
kx = ax+150
path(f'M{kx} {ay-17} L{kx+15} {ay-8.5} L{kx+15} {ay+8.5} L{kx} {ay+17} L{kx-15} {ay+8.5} L{kx-15} {ay-8.5} Z', fill=RED)
T(kx, ay+6, '$K_j$', S, 'white', anchor='middle'); T(kx, ay+40, 'order ABC', XS, RED, anchor='middle')
# ---- high-confidence recovery (uniform prior over the six orders)
T(600, 446, 'High-confidence recovery', 16, INK, 'bold')
orders = ['ABC', 'ACB', 'CAB', 'BAC', 'BCA', 'CBA']
stages = [('uniform prior', set(orders), 'max 1/6', O_S), ('$p_i$: A before B', {'ABC', 'ACB', 'CAB'}, 'max 1/3', O_S), ('+ $p_l$: B before C', {'ABC'}, 'max 1', RED)]
for si, (lab, live, mx, col) in enumerate(stages):
    y = 474 + si*48
    T(600, y, lab, XS, INK); T(804, y, mx, XS, col, anchor='end')
    for k, o in enumerate(orders):
        x = 600 + k*34
        alive = o in live
        rect(x, y+7, 32, 21, fill=((RED_L if si == 2 else '#f6c48f') if alive else '#efe8e1'), rx=3)
        T(x+16, y+22.5, o, 13.5, ((RED if si == 2 else O_S) if alive else '#a89e94'), 'bold' if alive else 'normal', 'middle')
T(600, 616, 'cap $b^C_{j,v}$ = 0.50', XS, O_S)
def sx(p): return 606 + 190*p
line([(606, 632), (796, 632)], E_M, 1.4, cap='butt'); rect(606, 626, sx(0.5)-606, 12, fill=O_L)
for p, lab, w_, dsh in [(1/6, '$p^0$', 1.5, None), (0.5, '$λ_K p^0$', 2.6, None), (0.75, '$θ_K$', 1.5, '2.5 2')]:
    line([(sx(p), 622), (sx(p), 642)], O_S, w_, dash=dsh, cap='butt'); T(sx(p), 660, lab, XS, O_S, anchor='middle')
circle(sx(1/3), 632, 4, fill=O_S, stroke='white', sw=1); cross(sx(1.0)-2, 632, RED, 0.9)
# ---- personal privacy: one observation branch (o = "one"); certification covers every positive-probability output
add('<g>')
T(832, 446, 'Attribute inference', 16, INK, 'bold')
person(842, 494, P_S, 1.05, lock=True)
T(864, 476, '$S$ ∈ {fail, pass}', S, P_S); T(864, 495, 'data subject', XS, MUTE)
def seg_bar(x, y, w, p, h=16, over=False):
    rect(x, y, w*p, h, fill=(RED if over else P_M), rx=2); rect(x+w*p, y, w*(1-p), h, fill=P_L, rx=2)
T(832, 524, 'prior $b_g$', S, INK); seg_bar(938, 511, 110, 0.5); T(1056, 524, '0.50', S, P_S)
T(832, 572, 'channel', S, INK); T(832, 592, '$x(o\\mid S)$', S, MUTE)
def chan(x, y, title, vals, c2, col):
    T(x+64, y, title, 15.5, col, 'bold', 'middle')
    T(x+48, y+17, 'one', 14.5, MUTE, anchor='middle'); T(x+88, y+17, c2, 14.5, MUTE, anchor='middle')
    for r, (rl, a, b) in enumerate([('fail',) + vals[0], ('pass',) + vals[1]]):
        yy = y+20+r*17
        T(x+26, yy+13, rl, 14.5, MUTE, anchor='end')
        for q, v in enumerate((a, b)):
            rect(x+29+q*40, yy, 38, 16, fill='white', stroke=P_L, sw=1.1); T(x+48+q*40, yy+13, v, 14.5, INK, anchor='middle')
chan(910, 550, 'uncontrolled', [('1', '0'), ('.25', '.75')], 'other', RED)
chan(1032, 550, 'controlled', [('.75', '.25'), ('.25', '.75')], 'X', P_S)
T(832, 640, 'posterior', S, INK); T(832, 659, 'after “one”', XS, MUTE)
seg_bar(938, 626, 110, 0.8, over=True); T(1056, 639, '0.80 > 0.75', S, RED)
seg_bar(938, 647, 110, 0.75); T(1056, 660, '0.75 ≤ 0.75', S, P_S)
bx = 938 + 110*0.75; line([(bx, 621), (bx, 666)], P_S, 1.8, dash='3 2', cap='butt')
T(bx, 618, 'max{$τ_P$, $V_1(b_g)$}', XS, P_S, anchor='middle')
add('</g>')
# --------------------------------------------------------------- Knowledge and state modeling (bottom)
SY0, SY1 = 696, H-10
rect(CX0, SY0, CX1-CX0, SY1-SY0, fill=B_BG, rx=RX)
T(362, 726, 'Knowledge and state modeling', H1, B_S, 'bold')
line([(560, SY0), (560, MY1)], B_S, 1.8, arrow=True); line([(990, SY0), (990, MY1)], B_S, 1.8, arrow=True)
# (a) structured knowledge: two minimal witnesses, each sufficient for the protected order K_j
T(362, 754, 'Structured knowledge', 16, INK, 'bold')
def atom(x, y, lab, w=56, dashed=False, fill='white'):
    rect(x-w/2, y-13, w, 26, fill=fill, stroke=B_S, sw=1.5, rx=13, dash=('3 2.5' if dashed else None)); T(x, y+6, lab, 15, B_S, 'bold', 'middle')
atom(400, 788, 'A≺B'); atom(400, 834, 'B≺C')
rect(366, 770, 68, 82, fill='none', stroke=O_S, sw=1.6, rx=14, dash='4 3'); T(440, 860, '$W_1$', S, O_S)
atom(400, 892, 'first A', w=64); atom(478, 892, 'last C', w=60)
rect(364, 874, 150, 36, fill='none', stroke=O_S, sw=1.6, rx=14, dash='4 3'); T(520, 916, '$W_2$', S, O_S)
kx, ky = 572, 848
path(f'M{kx} {ky-19} L{kx+17} {ky-9.5} L{kx+17} {ky+9.5} L{kx} {ky+19} L{kx-17} {ky+9.5} L{kx-17} {ky-9.5} Z', fill=O_L, stroke=O_S, sw=1.9)
T(kx, ky+6, '$K_j$', M, O_S, anchor='middle'); T(kx, ky+40, 'protected', XS, O_S, anchor='middle')
line([(434, 822), (552, 842)], O_S, 1.8, arrow=True)          # W1 -> K_j
line([(514, 886), (554, 860)], O_S, 1.8, arrow=True)          # W2 -> K_j
# derived atom (transitivity): not sufficient on its own
jx, jy = 452, 774
line([(428, 788), (jx, jy)], B_S, 1.4); line([(428, 834), (jx, jy)], B_S, 1.4)
line([(jx, jy), (476, jy)], B_S, 1.8, arrow=True)
atom(506, 774, 'A≺C', dashed=True)
T(506, 802, 'derived', 14.5, MUTE, anchor='middle')
for i, lab in enumerate(['hint', 'example']):
    rect(572-30, 772+i*30-13, 60, 26, fill=B_L, stroke=B_S, sw=1.3, rx=13); T(572, 772+i*30+6, lab, 15, B_S, anchor='middle')
# (b) recipient holdings: ledger-based representation
T(616, 754, 'Recipient holdings', 16, INK, 'bold'); T(616, 773, 'Ledger-based representation', 15, MUTE)
MX, MYY, cw, rh = 656, 798, 18, 22
for j, c in enumerate(['$u_1$', '$u_2$', '$u_3$', '···', '$u_r$']): T(MX+j*cw+cw/2, MYY-5, c, 15, INK, anchor='middle')
mat = [('$p_1$', [0, 0, 0, None, 1]), ('$p_i$', [1, 0, 0, None, 0]), ('$p_l$', [0, 1, 0, None, 0]), ('⋮', None), ('$p_n$', [0, 0, 0, None, 1])]
for i, (rl, vals) in enumerate(mat):
    y = MYY + i*rh
    T(MX-7, y+16, rl, 15, INK, anchor='end')
    if vals is None:
        for j in range(5): T(MX+j*cw+cw/2, y+16, '⋮' if j != 3 else '⋱', 15, MUTE, anchor='middle')
        continue
    for j, v in enumerate(vals):
        if v is None: T(MX+j*cw+cw/2, y+15, '···', 13, MUTE, anchor='middle'); continue
        rect(MX+j*cw+1, y+2, cw-2, rh-4, fill=(B_M if v else 'white'), stroke=B_L, sw=1)
rect(MX-3, MYY+rh, 5*cw+6, 2*rh+1, fill='none', stroke=O_S, sw=1.8, rx=3); T(MX+5*cw+7, MYY+2*rh+6, '$C$', M, O_S)
line([(MX+5*cw+26, MYY+2*rh), (MX+5*cw+46, MYY+2*rh)], O_S, 1.8, arrow=True)
QX = MX+5*cw+50
for j, v in enumerate([1, 1, 2, None, 0]):
    x = QX + j*cw
    if v is None: T(x+cw/2, MYY+2*rh+5, '···', 13, MUTE, anchor='middle'); continue
    rect(x+1, MYY+2*rh-9, cw-2, rh-4, fill=(B_M if v == 1 else 'white'), stroke=(O_S if v == 2 else B_L), sw=(1.8 if v == 2 else 1), dash=('2 2' if v == 2 else None))
T(QX+2*cw+cw/2, MYY+2*rh+30, 'derived', 14.5, O_S, anchor='middle')
T(MX+45, MYY+5*rh+18, '$H^t∈\\{0,1\\}^{n×r}$', 15, MUTE, anchor='middle')
T(QX+45, MYY+2*rh+54, '$\\up{Cl}_ℛ(∪_{i∈C}H_i^t)$', 15.5, O_S, anchor='middle')
# (c) interaction history and belief state: world-model representation
line([(888, 740), (888, 922)], B_L, 1.5, dash='3 4')
T(900, 754, 'History and belief state', 16, INK, 'bold'); T(900, 773, 'World-model representation', 15, MUTE)
rx_, ry_ = 922, 852
circle(rx_, ry_, 5, fill=B_S, stroke='none', sw=0); T(rx_-9, ry_+6, 'π', M, B_S, anchor='end')
T(898, 800, '$\\up{𝒯}_t$', M, B_S)
outs = [(806, 'full', -12), (852, 'coarse', -12), (898, 'refusal X', 22)]
for by, lab, dy in outs:
    line([(rx_+4, ry_), (990, by)], B_S, 1.5); circle(990, by, 4, fill=B_S, stroke='none', sw=0)
    T(990 if by == 852 else 950, by+dy, lab, 15, B_S, anchor='middle')
for k, wy in enumerate([834, 852, 870]):
    line([(993, 852), (1030, wy)], B_M, 1.3); circle(1034, wy, 4, fill=B_M, stroke='none', sw=0); T(1042, wy+5.5, f'$y_{k+1}$', 15, INK)
for by in (806, 898):
    for wy in (by-9, by+9):
        line([(993, by), (1030, wy)], B_L, 1.3); circle(1034, wy, 3.6, fill=B_L, stroke='none', sw=0)
rect(1022, 822, 46, 60, fill='none', stroke=B_S, sw=1.5, rx=10, dash='4 3'); T(1045, 817, '$g$', M, B_S, anchor='middle')
T(1080, 836, 'belief $b_g$', S, INK)
x = 1080
for i, (p, c) in enumerate([(0.5, B_S), (0.3, B_M), (0.2, B_L)]):
    rect(x, 846, 74*p, 18, fill=c, rx=1.5); T(x+37*p, 884, f'$y_{i+1}$', 15, INK, anchor='middle'); x += 74*p

# ===================================================================== RIGHT: enforcement and audit
RXc = 1347
def step(y, title, sub, icon):
    icon(1230, y); T(1254, y-2, title, M, INK, 'bold'); T(1254, y+19, sub, S, MUTE)
step(148, 'Reserve', '$(r_t, a_t^{\\up{⋆}}, o_t)$ under $ς$', lambda x, y: lock_icon(x, y-4))
line([(RXc, 176), (RXc, 198)], E_S, 1.8, arrow=True)
step(222, 'Re-check', 'authorisation, version $ς$', lambda x, y: shield_icon(x, y-4, 0.84, E_S))
line([(RXc, 250), (RXc, 260)], E_S, 1.6); line([(1272, 260), (1424, 260)], E_S, 1.6)
line([(1272, 260), (1272, 280)], T_S, 1.8, arrow=True); line([(1424, 260), (1424, 280)], E_S, 1.8, arrow=True)
T(1266, 276, 'pass', XS, T_S, anchor='end'); T(1430, 276, 'fail', XS, E_S)
circle(1272, 294, 11, fill=T_S, stroke='none', sw=0); check(1272, 294, 'white', 0.95)
T(1272, 326, 'Commit', M, T_S, anchor='middle'); envelope(1272, 346, T_S); T(1272, 376, 'deliver $o_t$', S, INK, anchor='middle')
circle(1424, 294, 11, fill='white', stroke=E_S, sw=1.7); line([(1416, 302), (1432, 286)], E_S, 1.7)
T(1424, 326, 'Cancel', M, E_S, anchor='middle'); envelope(1424, 346, E_S, 'X'); T(1424, 376, 'certified', S, INK, anchor='middle'); T(1424, 395, 'fallback $\\up{X}$', S, INK, anchor='middle')
line([(1272, 384), (1272, 404), (1424, 404), (1424, 402)], E_S, 1.6)
line([(RXc, 404), (RXc, 422)], E_S, 1.8, arrow=True)
circle(RXc, 430, 5, fill=E_S, stroke='none', sw=0); T(1358, 436, 'executed channel', S, INK)
# state update: one path down the gutter into the state band
line([(1342, 430), (1186, 430), (1186, 806), (1124, 806)], B_S, 1.8, dash='7 5', arrow=True)
add('<g transform="rotate(-90 1208 640)">'); T(1208, 640, 'update $\\up{𝒯}_t$, $H^t$', S, B_S, anchor='middle'); add('</g>')
# evidence recording
line([(RXc, 436), (RXc, 458)], E_S, 1.8, arrow=True)
T(1228, 478, 'Evidence recording', M, INK, 'bold')
for i, lab in enumerate(['$c_1$', '$c_2$', '···', '$c_k$']):
    x = 1230 + i*64
    rect(x, 492, 44, 30, fill='white', stroke=E_S, sw=1.6, rx=5); T(x+22, 512, lab, S, E_S, anchor='middle')
    if i < 3: line([(x+44, 507), (x+63, 507)], E_S, 1.8, arrow=True)
T(1228, 546, '$c_k=h(c_{k-1}\\Vert r_k)$', S, MUTE)
src = [(1252, 'decision', 'receipts'), (1347, 'host', 'logs'), (1442, 'client', 'captures')]
for x, a, b in src:
    rect(x-20, 566, 40, 30, fill=E_BG, stroke=E_S, sw=1.4, rx=4)
    for k in range(3): line([(x-12, 575+k*7), (x+12-(8 if k == 2 else 0), 575+k*7)], E_S, 1.3)
    T(x, 616, a, XS, INK, anchor='middle'); T(x, 634, b, XS, INK, anchor='middle')
    line([(x, 642), (RXc+(x-RXc)*0.3, 680)], E_S, 1.8, dash='1.5 3.5', arrow=True)
rect(1222, 688, 254, 156, fill=E_BG, rx=RX)
person(1256, 752, E_S, 1.15); circle(1274, 726, 8.5, fill='none', stroke=E_S, sw=2.3); line([(1280, 732), (1289, 741)], E_S, 2.8)
T(1300, 718, 'Independent audit', M, INK, 'bold'); T(1300, 739, 'replays the policy', S, MUTE)
for i, (v, c) in enumerate([('PASS', E_S), ('VIOLATION', RED), ('INSUFFICIENT', E_S), ('EVIDENCE_INVALID', E_S)]): T(1240, 772+i*19, v, XS, c)
