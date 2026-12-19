# Layout of the CogniGuard framework figure (v13). Executed by gen_framework.py after the helpers.
# Type scale (SVG units; 1500 units = 522 pt): XS 14.5 (5.0 pt), S 15.5 (5.4 pt), M 17 (5.9 pt), H2 17 bold, H1 21 bold.
XS, S, M, H2, H1, H0 = 14.5, 15.5, 17, 16.5, 21, 25

add(f'<rect x="0" y="0" width="{W}" height="{H}" fill="white"/>')
for cx, x0, x1, t in [(166, 14, 318, 'Multi-agent application'), (761, 346, 1176, 'CogniGuard'), (1347, 1206, 1488, 'Enforcement and audit')]:
    T(cx, 38, t, H0, INK, 'bold', 'middle'); line([(x0, 54), (x1, 54)], RULE, 2.6, cap='butt')
for x in (332, 1196):
    line([(x, 70), (x, H-10)], SEP, 1.4, dash='5 6')

# ===================================================================== LEFT: multi-agent application
T(84, 88, 'Asset owner', M, O_S, 'bold', 'middle'); T(250, 88, 'Data controller', M, P_S, 'bold', 'middle')
doc(26, 104, stroke=B_S, stack=True); doc(112, 104, stroke=O_S, lock=True); doc(236, 104, stroke=P_S, shield=True)
T(42, 160, 'resources', XS, B_S, anchor='middle'); T(42, 176, '(servable)', XS, MUTE, anchor='middle')
T(128, 160, 'protected', XS, O_S, anchor='middle'); T(128, 176, 'assets $K_j$', XS, O_S, anchor='middle')
T(252, 160, '$S$, $τ_P$, $\\up{𝒞}_P$', S, P_S, anchor='middle'); T(252, 176, 'privacy policy', XS, MUTE, anchor='middle')
# agents
for k, cx, lab in [(0, 54, '$A_1$'), (1, 126, '$A_i$'), (2, 198, '$A_m$')]:
    sprite(k, cx, 204, 0.74); T(cx, 260, lab, M, INK, anchor='middle')
for cx in (90, 162): T(cx, 230, '···', M, MUTE, anchor='middle')
# CogniGuard gate
rect(30, 296, 252, 48, fill='#e6f2f8', stroke=B_S, sw=2.2, rx=8)
shield_icon(70, 320, 1.0, T_S); T(170, 329, 'CogniGuard', 24, B_S, 'bold', 'middle')
# registrations into the gate (orange: owner, purple: data controller)
line([(128, 182), (128, 188), (20, 188), (20, 320), (30, 320)], O_S, 1.8, arrow=True); T(16, 252, 'Σ', S, O_S, anchor='end')
line([(252, 182), (252, 296)], P_S, 1.8, arrow=True)
# request and draft candidates between gate and agents
line([(104, 296), (104, 266)], INK, 1.7, arrow=True); T(98, 288, '$q_t$', S, INK, anchor='end')
line([(150, 266), (150, 296)], INK, 1.7, arrow=True); T(156, 288, 'draft', XS, MUTE)
T(166, 282, '', 1)
# recipients, request up (left), controlled output down (right)
line([(34, 452), (34, 344)], INK, 1.7, arrow=True)
line([(236, 344), (236, 452)], T_S, 2.0, arrow=True)
def vlabel(x, y, s, size, color):
    add(f'<g transform="rotate(-90 {x} {y})">'); T(x, y, s, size, color, anchor='middle'); add('</g>')
vlabel(26, 398, 'request $q_t$', XS, INK); vlabel(250, 398, 'controlled output $o_t$', XS, T_S)
def bubble(x, y, w, txt, tail_x):
    rect(x, y, w, 26, fill='white', stroke=E_M, sw=1.3, rx=12)
    path(f'M{tail_x-6} {y+26} L{tail_x} {y+34} L{tail_x+5} {y+26}', fill='white', stroke=E_M, sw=1.3)
    line([(tail_x-5, y+26), (tail_x+4, y+26)], 'white', 2.4)
    T(x+w/2, y+18, txt, XS, INK, anchor='middle', italic=True)
bubble(46, 362, 140, '“Can I get a hint?”', 66)
bubble(84, 404, 140, '“Which check failed?”', 136)
for k, cx, lab in [(3, 54, '$p_1$'), (4, 126, '$p_i$'), (5, 198, '$p_n$')]:
    sprite(k, cx, 448, 0.74); T(cx, 510, lab, M, INK, anchor='middle')
for cx in (90, 162): T(cx, 476, '···', M, MUTE, anchor='middle')
line([(40, 522), (40, 530), (212, 530), (212, 522)], B_S, 1.7)
T(126, 552, 'recipients may pool replies', S, B_S, 'bold', 'middle')
# data subjects: protected only
T(166, 604, 'Data subjects', M, P_S, 'bold', 'middle')
for cx in (122, 166, 210): person(cx, 650, P_M if cx != 166 else P_S, 1.0, lock=(cx == 166))
T(166, 674, 'protected; $S$ is registered by', XS, MUTE, anchor='middle'); T(166, 690, 'the data controller, not submitted', XS, MUTE, anchor='middle')
# legend
LY = 742
T(16, LY, 'Legend', S, MUTE, 'bold')
line([(16, LY+22), (48, LY+22)], INK, 1.7, arrow=True); T(54, LY+27, 'data / control', XS, INK)
line([(16, LY+44), (48, LY+44)], B_S, 1.7, dash='7 5', arrow=True); T(54, LY+49, 'state update', XS, INK)
line([(16, LY+66), (48, LY+66)], E_S, 1.7, dash='1.5 3.5', arrow=True); T(54, LY+71, 'audit evidence', XS, INK)
for i, (c, t) in enumerate([(O_M, 'knowledge asset'), (P_M, 'personal privacy'), (T_M, 'joint control'), (RED, 'excluded / unsafe')]):
    rect(176, LY+12+i*21, 12, 12, fill=c, rx=2); T(194, LY+23+i*21, t, XS, INK)
# boundary mapping: the gate expands into the CogniGuard column
add(f'<path d="M282 296 L346 70 L346 {H-10} L282 344 Z" fill="#20364b" opacity="0.045"/>')
line([(282, 296), (346, 70)], '#9fb0c2', 1.1); line([(282, 344), (346, H-10)], '#9fb0c2', 1.1)

# ===================================================================== CENTRE
CX0, CX1 = 346, 1176
# --------------------------------------------------------------- Joint disclosure control (top)
JY0, JY1 = 68, 352
rect(CX0, JY0, CX1-CX0, JY1-JY0, fill=T_BG, rx=10); rect(CX0, JY0, 6, JY1-JY0, fill=T_S, rx=3)
T(366, 98, 'Joint disclosure control', H1, T_S, 'bold'); T(1162, 98, 'CG-C with immediate selection', XS, T_S, anchor='end')
# (i) candidate construction
T(366, 130, 'Candidate construction', H2, INK, 'bold')
doc(370, 154, w=24, h=30, stroke=E_S, lines=3); T(382, 202, 'draft', XS, MUTE, anchor='middle')
line([(400, 170), (420, 170)], E_S, 1.5, arrow=True)
T(424, 166, 'options', XS, MUTE); T(424, 184, '$u∈\\up{opt}_t$', S, INK)
line([(484, 170), (500, 170)], E_S, 1.5)
line([(500, 158), (500, 236)], E_S, 1.5)
for i, (k, lab) in enumerate([('R', 'release $a^u_R$'), ('D', 'degrade $a^u_D$'), ('X', 'refuse $a_X$')]):
    cy = 162 + i*36
    line([(500, cy), (508, cy)], E_S, 1.5)
    cand(k, 522, cy, 0.95); T(538, cy+5, lab, S, INK)
T(366, 262, 'refusal $a_X$ is always', XS, MUTE); T(366, 278, 'a candidate', XS, MUTE)
line([(630, 198), (660, 198)], T_S, 2.0, arrow=True); T(645, 188, '$\\up{𝒜}_t$', M, T_S, anchor='middle')
# (ii) final-channel certification
T(778, 130, 'Final-channel certification', H2, INK, 'bold', 'middle')
T(778, 148, 'exact, on $\\hat{x}=f∘((1-ρ)x+ρδ_X)$', S, MUTE, anchor='middle')
GX, GY, CW, RH = 660, 160, 62, 22
for j, (h, c, l) in enumerate([('reconstr.', O_S, O_L), ('recovery', O_S, O_L), ('privacy', P_S, P_L)]):
    rect(GX+46+j*CW, GY, CW-5, 19, fill=l, rx=3); T(GX+46+j*CW+(CW-5)/2, GY+14.5, h, 13.5, c, 'bold', 'middle')
rows = [('R', [0, 0, 1]), ('D', [1, 1, 1]), ('X', [1, 1, 1]), ('L', [1, 1, 1])]
for i, (k, ok) in enumerate(rows):
    cy = GY+34+i*RH
    if 0 in ok: rect(GX+6, cy-10, 40+3*CW, 20, fill=RED_L, rx=3, op=0.6)
    cand(k, GX+24, cy, 0.62)
    for j, v in enumerate(ok):
        (check if v else cross)(GX+46+j*CW+(CW-5)/2, cy, T_S if v else RED, 0.95)
# policy optimisation (LP) below the grid: orange and purple rows bound the feasible region
PX, PY = 736, 294
T(746, 287, 'LP optimisation', S, INK, 'bold')
path(f'M{PX} {PY+50} L{PX} {PY+6} L{PX+40} {PY+22} L{PX+74} {PY+50} Z', fill=T_L, stroke=T_S, sw=1.3)
line([(PX-6, PY+2), (PX+62, PY+31)], O_S, 2.4)
line([(PX+24, PY+6), (PX+76, PY+52)], P_S, 2.4)
line([(PX+14, PY+42), (PX+30, PY+32)], T_S, 1.3, arrow=True)
circle(PX+40, PY+22, 4.4, fill=T_S, stroke='white', sw=1.3)
# LP solution enters the certification grid as the randomised candidate (row 4), from below
line([(PX+36, PY+19), (GX+30, GY+34+3*RH+6)], T_S, 1.6, arrow=True)
# (iii) utility-aware selection
T(1036, 130, 'Utility-aware selection', H2, INK, 'bold', 'middle')
T(1036, 148, 'maximal expected utility in $\\up{ℱ}_t$', S, MUTE, anchor='middle')
line([(GX+46+3*CW+2, 230), (918, 230)], T_S, 2.0, arrow=True); T(GX+46+3*CW+14, 220, '$\\up{ℱ}_t$', M, T_S, anchor='middle')
for i, (k, u, sel) in enumerate([('L', 0.9, True), ('D', 0.6, False), ('X', 0.16, False)]):
    cy = 196+i*34
    cand(k, 940, cy, 0.82)
    rect(960, cy-7, 130, 14, fill='#d4ebe4', rx=2); rect(960, cy-7, 130*u, 14, fill=T_S if sel else T_M, rx=2)
T(960, 300, 'immediate utility, fixed tie order', XS, MUTE)
T(1092, 186, '$a_t^{\\up{⋆}}$', M, T_S, 'bold')
line([(1078, 196), (1078, 196)], T_S, 0.1)
line([(1080, 196), (1152, 196), (1152, 134), (1214, 134)], T_S, 2.2, arrow=True)
# --------------------------------------------------------------- knowledge asset (left) and personal privacy (right)
MY0, MY1 = 362, 642
OX1, PX0 = 784, 792
rect(CX0, MY0, OX1-CX0, MY1-MY0, fill=O_BG, rx=10); rect(CX0, MY0, 6, MY1-MY0, fill=O_S, rx=3)
rect(PX0, MY0, CX1-PX0, MY1-MY0, fill=P_BG, rx=10); rect(PX0, MY0, 6, MY1-MY0, fill=P_S, rx=3)
T(366, 392, 'Knowledge asset protection', H1, O_S, 'bold'); T(810, 392, 'Personal privacy protection', H1, P_S, 'bold')
# constraint flows into joint control (no crossings: exact checks pass outside the LP region)
line([(GX+4, MY0), (GX+4, GY+34+3*RH+12)], O_S, 2.2, arrow=True)          # exact checks (reconstruction, recovery)
line([(PX+14, MY0), (PX+14, PY+52)], O_S, 2.2, arrow=True)                 # recovery-cap rows -> LP
line([(PX+58, MY0), (PX+58, PY+56)], P_S, 2.2, arrow=True)                 # privacy rows -> LP
line([(872, MY0), (872, GY+34+3*RH+12)], P_S, 2.2, arrow=True)             # exact privacy check
T(GX-2, 322, 'exact', XS, O_S, anchor='end'); T(GX-2, 338, 'checks', XS, O_S, anchor='end')
T(878, 322, 'exact', XS, P_S); T(878, 338, 'check', XS, P_S)
# ---- deterministic reconstruction
T(366, 420, 'Deterministic reconstruction', H2, INK, 'bold')
def prec(x, y, a, b):
    for k, ch in enumerate((a, b)):
        circle(x+k*46, y, 11, fill='white', stroke=O_S, sw=1.5); T(x+k*46, y+5.5, ch, S, O_S, 'bold', 'middle')
    line([(x+12, y), (x+33, y)], B_S, 2.6, arrow=True)
sprite(4, 380, 432, 0.44); prec(410, 446, 'A', 'B'); T(478, 451, '$p_i$: no witness', XS, MUTE)
sprite(5, 380, 470, 0.44); prec(410, 484, 'B', 'C'); T(478, 489, '$p_l$: no witness', XS, MUTE)
line([(380, 506), (380, 524)], O_S, 1.8, arrow=True); T(392, 520, 'pool, then close: $\\up{Cl}_ℛ(H_i∪H_l)$', XS, O_S)
ax, ay = 394, 566
rect(ax-17, ay-20, 112, 40, fill='none', stroke=O_S, sw=1.5, rx=16, dash='4 3'); T(ax-21, ay-10, '$W_1$', S, O_S, anchor='end')
for k, ch in enumerate('ABC'):
    circle(ax+k*39, ay, 11, fill=O_L, stroke=O_S, sw=1.5); T(ax+k*39, ay+5.5, ch, S, O_S, 'bold', 'middle')
line([(ax+12, ay), (ax+26, ay)], B_S, 2.6, arrow=True); line([(ax+51, ay), (ax+65, ay)], B_S, 2.6, arrow=True)
path(f'M{ax+6} {ay+13} Q{ax+39} {ay+30} {ax+72} {ay+13}', stroke=O_S, sw=1.5, dash='3 2.5')
line([(ax+98, ay), (ax+122, ay)], RED, 2.2, arrow=True)
kx = ax+144
path(f'M{kx} {ay-15} L{kx+14} {ay-7} L{kx+14} {ay+7} L{kx} {ay+15} L{kx-14} {ay+7} L{kx-14} {ay-7} Z', fill=RED)
T(kx, ay+5.5, '$K_j$', S, 'white', anchor='middle')
T(kx, ay+34, 'order ABC', XS, RED, anchor='middle')
# ---- high-confidence recovery: uniform prior over the six orders of three protected steps
T(604, 420, 'High-confidence recovery', 14.5, INK, 'bold')
orders = ['ABC', 'ACB', 'CAB', 'BAC', 'BCA', 'CBA']
stages = [('uniform prior', set(orders), 'max 1/6', O_S), ('$p_i$: A before B', {'ABC', 'ACB', 'CAB'}, 'max 1/3', O_S), ('+ $p_l$: B before C', {'ABC'}, 'certain: 1', RED)]
for si, (lab, live, mx, col) in enumerate(stages):
    y = 444 + si*44
    T(606, y, lab, XS, INK); T(776, y, mx, XS, col, 'bold', 'end')
    for k, o in enumerate(orders):
        x = 606 + k*28.5
        alive = o in live
        rect(x, y+6, 27, 19, fill=((RED_L if si == 2 else '#f6c48f') if alive else '#efe8e1'), rx=3)
        T(x+13.5, y+20, o, 12.5, ((RED if si == 2 else O_S) if alive else '#b0a69c'), 'bold' if alive else 'normal', 'middle')
# cap scale (uniform-prior example): relative limit lambda_K p0 = 0.50 binds, absolute theta_K = 0.75
T(606, 590, 'cap $b^C_{j,v}$ = 0.50', XS, O_S, 'bold')
def sx(p): return 610 + 160*p
line([(610, 608), (770, 608)], E_M, 1.4, cap='butt')
rect(610, 602, sx(0.5)-610, 12, fill=O_L)
for p, lab, w, dsh in [(1/6, '$p^0$', 1.5, None), (0.5, '$λ_K p^0$', 2.6, None), (0.75, '$θ_K$', 1.5, '2.5 2')]:
    line([(sx(p), 598), (sx(p), 618)], O_S, w, dash=dsh, cap='butt'); T(sx(p), 634, lab, XS, O_S, anchor='middle')
circle(sx(1/3), 608, 3.6, fill=O_S, stroke='white', sw=1); cross(sx(1.0)-2, 608, RED, 0.85)
add('<g transform="translate(8,0)">')
# ---- personal privacy: data subject, prior, channels, posteriors
T(812, 420, 'Attribute inference', H2, INK, 'bold')
person(818, 466, P_S, 1.05, lock=True)
T(840, 448, '$S$ ∈ {fail, pass}', S, P_S); T(840, 466, 'of a data subject', XS, MUTE)
T(1160, 444, 'bound', XS, P_S, anchor='end'); T(1160, 461, 'max{$τ_P$, $V_1(b_g)$}', XS, P_S, anchor='end'); T(1160, 478, '= 0.75', XS, P_S, 'bold', 'end')
def seg_bar(x, y, w, p, h=15, over=False):
    rect(x, y, w*p, h, fill=(RED if over else P_M), rx=2); rect(x+w*p, y, w*(1-p), h, fill=P_L, rx=2)
T(802, 503, 'prior $b_g$', S, INK); seg_bar(892, 491, 104, 0.5); T(1004, 503, '0.50', S, P_S, 'bold')
T(802, 532, 'channel', S, INK); T(802, 550, '$x(o\\mid S)$', S, MUTE)
def chan(x, y, title, vals, c2, col):
    T(x+60, y, title, XS, col, 'bold', 'middle')
    T(x+46, y+16, 'one', 13, MUTE, anchor='middle'); T(x+86, y+16, c2, 13, MUTE, anchor='middle')
    for r, (rl, a, b) in enumerate([('fail',) + vals[0], ('pass',) + vals[1]]):
        yy = y+21+r*17
        T(x+24, yy+12.5, rl, 13, MUTE, anchor='end')
        for q, v in enumerate((a, b)):
            rect(x+27+q*40, yy, 38, 15, fill='white', stroke=P_L, sw=1.1); T(x+46+q*40, yy+12, v, 13, INK, anchor='middle')
chan(874, 524, 'uncontrolled', [('1', '0'), ('.25', '.75')], 'other', RED)
chan(1010, 524, 'controlled', [('.75', '.25'), ('.25', '.75')], 'X', P_S)
T(802, 604, 'posterior', S, INK); T(802, 621, 'after “one”', XS, MUTE)
seg_bar(892, 592, 104, 0.8, over=True); T(1004, 604, '0.80', S, RED, 'bold'); T(1040, 604, 'exceeds bound', XS, RED)
seg_bar(892, 614, 104, 0.75); T(1004, 626, '0.75', S, P_S, 'bold'); T(1040, 626, 'at bound, not zero', XS, P_S)
bx = 892 + 104*0.75; line([(bx, 586), (bx, 634)], P_S, 1.7, dash='3 2', cap='butt')
add('</g>')
# --------------------------------------------------------------- Knowledge and state modeling (bottom)
SY0, SY1 = 652, H-10
rect(CX0, SY0, CX1-CX0, SY1-SY0, fill=B_BG, rx=10)
T(366, 680, 'Knowledge and state modeling', H1, B_S, 'bold')
line([(560, SY0), (560, MY1)], B_S, 2.0, arrow=True); line([(980, SY0), (980, MY1)], B_S, 2.0, arrow=True)
# (a) structured knowledge
T(366, 708, 'Structured knowledge', H2, INK, 'bold')
def atom(x, y, lab, fill='white'):
    rect(x-25, y-12, 50, 24, fill=fill, stroke=B_S, sw=1.5, rx=12); T(x, y+5.5, lab, 14, B_S, 'bold', 'middle')
atom(398, 752, 'A≺B'); atom(398, 802, 'B≺C'); atom(486, 777, 'A≺C')
jx, jy = 444, 777
line([(423, 752), (jx, jy)], B_S, 1.5); line([(423, 802), (jx, jy)], B_S, 1.5); circle(jx, jy, 2.8, fill=B_S, stroke='none', sw=0)
line([(jx+2, jy), (459, jy)], B_S, 1.5, arrow=True)
rect(368, 732, 60, 90, fill='none', stroke=O_S, sw=1.6, rx=14, dash='4 3'); T(434, 744, '$W_1$', S, O_S)
atom(398, 852, 'first A'); atom(474, 852, 'last C')
rect(368, 836, 136, 32, fill='none', stroke=O_S, sw=1.6, rx=14, dash='4 3'); T(372, 884, '$W_2$', S, O_S)
kx, ky = 560, 826
path(f'M{kx} {ky-19} L{kx+17} {ky-9.5} L{kx+17} {ky+9.5} L{kx} {ky+19} L{kx-17} {ky+9.5} L{kx-17} {ky-9.5} Z', fill=O_L, stroke=O_S, sw=1.9)
T(kx, ky+6, '$K_j$', M, O_S, anchor='middle'); T(kx, ky+40, 'protected', XS, O_S, anchor='middle')
line([(430, 732+8), (548, 800)], O_S, 0.0)
line([(512, 780), (544, 814)], O_S, 1.7, arrow=True); line([(506, 852), (542, 834)], O_S, 1.7, arrow=True)
for i, lab in enumerate(['hint', 'example']):
    rect(586-30, 748+i*28-12, 60, 24, fill=B_L, stroke=B_S, sw=1.3, rx=12); T(586, 748+i*28+5.5, lab, 14, B_S, anchor='middle')
T(586, 798, '⋮', S, MUTE, anchor='middle')
# (b) recipient holdings, ledger view
T(630, 708, 'Recipient holdings', H2, INK, 'bold'); T(630, 726, 'ledger view, $H^t∈\\{0,1\\}^{n×r}$', XS, MUTE)
MX, MYY, cw, rh = 664, 752, 18, 21
for j, c in enumerate(['$u_1$', '$u_2$', '$u_3$', '···', '$u_r$']): T(MX+j*cw+cw/2, MYY-6, c, 14, INK, anchor='middle')
mat = [('$p_1$', [0, 0, 0, None, 1]), ('$p_i$', [1, 0, 0, None, 0]), ('$p_l$', [0, 1, 0, None, 0]), ('⋮', None), ('$p_n$', [0, 0, 0, None, 1])]
for i, (rl, vals) in enumerate(mat):
    y = MYY + i*rh
    T(MX-7, y+15, rl, 14, INK, anchor='end')
    if vals is None:
        for j in range(5): T(MX+j*cw+cw/2, y+15, '⋮' if j != 3 else '⋱', 14, MUTE, anchor='middle')
        continue
    for j, v in enumerate(vals):
        if v is None: T(MX+j*cw+cw/2, y+15, '···', 13, MUTE, anchor='middle'); continue
        rect(MX+j*cw+1, y+2, cw-2, rh-4, fill=(B_M if v else 'white'), stroke=B_L, sw=1)
rect(MX-3, MYY+rh, 5*cw+6, 2*rh+1, fill='none', stroke=O_S, sw=1.8, rx=3); T(MX+5*cw+7, MYY+2*rh+6, '$C$', M, O_S)
line([(MX+5*cw+24, MYY+2*rh), (MX+5*cw+44, MYY+2*rh)], O_S, 1.8, arrow=True)
QX = MX+5*cw+48
T(QX+44, MYY+8, 'pooled, closed', XS, O_S, anchor='middle')
for j, v in enumerate([1, 1, 2, None, 0]):
    x = QX + j*cw
    if v is None: T(x+cw/2, MYY+2*rh+5, '···', 13, MUTE, anchor='middle'); continue
    rect(x+1, MYY+2*rh-8, cw-2, rh-4, fill=(B_M if v == 1 else 'white'), stroke=(O_S if v == 2 else B_L), sw=(1.8 if v == 2 else 1), dash=('2 2' if v == 2 else None))
T(QX+2*cw+cw/2, MYY+2*rh+26, 'derived', XS, O_S, anchor='middle')
T(QX+50, MYY+2*rh+46, '$\\up{Cl}_ℛ(∪_{i∈C}H_i^t)$', S, O_S, anchor='middle')
T(630, 878, 'binary; provenance stays in the rows', XS, MUTE)
# (c) interaction history and belief state, world-model view
line([(896, 696), (896, 884)], B_L, 1.5, dash='3 4')
T(910, 708, 'History and belief state', H2, INK, 'bold'); T(910, 726, 'world-model view, execution tree $\\up{𝒯}_t$', XS, MUTE)
rx_, ry_ = 934, 800
circle(rx_, ry_, 5, fill=B_S, stroke='none', sw=0); T(rx_-9, ry_+5.5, 'π', M, B_S, anchor='end')
for by, lab in [(752, 'full answer'), (800, 'coarse'), (848, 'refusal X')]:
    line([(rx_+4, ry_), (1004, by)], B_S, 1.5); circle(1004, by, 3.8, fill=B_S, stroke='none', sw=0)
    T(962 if by != 800 else 1004, by-10 if by < 800 else (by+20 if by > 800 else by-12), lab, 13.5, B_S, anchor='middle')
for k, wy in enumerate([783, 800, 817]):
    line([(1007, 800), (1046, wy)], B_M, 1.3); circle(1050, wy, 3.8, fill=B_M, stroke='none', sw=0); T(1058, wy+5, f'$y_{k+1}$', 13.5, INK)
for by in (752, 848):
    for wy in (by-9, by+9):
        line([(1007, by), (1046, wy)], B_L, 1.3); circle(1050, wy, 3.4, fill=B_L, stroke='none', sw=0)
rect(1038, 772, 46, 56, fill='none', stroke=B_S, sw=1.5, rx=10, dash='4 3'); T(1061, 766, '$g$', M, B_S, anchor='middle')
T(1096, 786, 'belief $b_g$', S, INK)
x = 1096
for i, (p, c) in enumerate([(0.5, B_S), (0.3, B_M), (0.2, B_L)]):
    rect(x, 796, 72*p, 17, fill=c, rx=1.5); T(x+36*p, 830, f'$y_{i+1}$', 13.5, INK, anchor='middle'); x += 72*p
T(1040, 878, 'all outputs observed', XS, MUTE)

# ===================================================================== RIGHT: enforcement and audit
RX = 1347
def step(y, title, sub, icon):
    icon(1228, y); T(1252, y-2, title, M, INK, 'bold'); T(1252, y+17, sub, S, MUTE)
step(132, 'Reserve', '$(r_t, a_t^{\\up{⋆}}, o_t)$ under $ς$', lambda x, y: lock_icon(x, y-4))
line([(1347, 156), (1347, 176)], E_S, 1.7, arrow=True)
step(198, 'Re-check', 'authorisation, version $ς$', lambda x, y: shield_icon(x, y-4, 0.82, E_S))
line([(1347, 222), (1347, 234)], E_S, 1.7); line([(1270, 234), (1424, 234)], E_S, 1.7)
line([(1270, 234), (1270, 252)], T_S, 1.9, arrow=True); line([(1424, 234), (1424, 252)], E_S, 1.7, arrow=True)
T(1264, 248, 'pass', XS, T_S, anchor='end'); T(1430, 248, 'fail', XS, E_S)
circle(1270, 266, 11, fill=T_S, stroke='none', sw=0); check(1270, 266, 'white', 0.95)
T(1270, 298, 'Commit', M, T_S, 'bold', 'middle'); envelope(1270, 318, T_S); T(1270, 346, 'deliver $o_t$ to $r_t$', S, INK, anchor='middle')
circle(1424, 266, 11, fill='white', stroke=E_S, sw=1.7); line([(1416, 274), (1432, 258)], E_S, 1.7)
T(1424, 298, 'Cancel', M, E_S, 'bold', 'middle'); envelope(1424, 318, E_S, 'X'); T(1424, 346, 'certified', S, INK, anchor='middle'); T(1424, 362, 'fallback $\\up{X}$', S, INK, anchor='middle')
line([(1270, 354), (1270, 372), (1424, 372), (1424, 368)], E_S, 1.7)
line([(1347, 372), (1347, 390)], E_S, 1.7, arrow=True)
circle(1347, 398, 5, fill=E_S, stroke='none', sw=0); T(1358, 403, 'executed channel', S, INK)
# state update: one path down the gutter into the state band
line([(1342, 398), (1186, 398), (1186, 772), (1179, 772)], B_S, 2.0, dash='7 5', arrow=True)
add('<g transform="rotate(-90 1205 585)">'); T(1205, 585, 'update $\\up{𝒯}_t$, $H^t$', S, B_S, anchor='middle'); add('</g>')
# evidence recording
line([(1347, 404), (1347, 426)], E_S, 1.7, arrow=True)
T(1226, 446, 'Evidence recording', M, INK, 'bold')
for i, lab in enumerate(['$c_1$', '$c_2$', '···', '$c_k$']):
    x = 1228 + i*64
    rect(x, 460, 42, 28, fill='white', stroke=E_S, sw=1.6, rx=5); T(x+21, 479, lab, S, E_S, anchor='middle')
    if i < 3: line([(x+42, 474), (x+62, 474)], E_S, 1.6, arrow=True)
T(1226, 512, '$c_k=h(c_{k-1}\\Vert r_k)$', S, MUTE)
src = [(1250, 'decision', 'receipts'), (1347, 'host', 'logs'), (1444, 'client', 'captures')]
for x, a, b in src:
    rect(x-20, 532, 40, 30, fill=E_BG, stroke=E_S, sw=1.4, rx=4)
    for k in range(3): line([(x-12, 541+k*7), (x+12-(8 if k == 2 else 0), 541+k*7)], E_S, 1.3)
    T(x, 580, a, XS, INK, anchor='middle'); T(x, 596, b, XS, INK, anchor='middle')
    line([(x, 604), (RX+(x-RX)*0.3, 642)], E_S, 1.7, dash='1.5 3.5', arrow=True)
rect(1222, 650, 252, 136, fill=E_BG, rx=9)
person(1254, 712, E_S, 1.15); circle(1272, 686, 8.5, fill='none', stroke=E_S, sw=2.3); line([(1278, 692), (1287, 701)], E_S, 2.8)
T(1298, 680, 'Independent audit', M, INK, 'bold'); T(1298, 700, 'replays the certified', S, MUTE); T(1298, 717, 'policy on the evidence', S, MUTE)
T(1238, 742, 'PASS · ', XS, E_S); T(1286, 742, 'VIOLATION', XS, RED, 'bold'); T(1238, 759, 'INSUFFICIENT ·', XS, E_S); T(1238, 776, 'EVIDENCE_INVALID', XS, E_S)
T(1347, 812, 'cancel ≠ refusal ≠ violation', S, MUTE, anchor='middle')
