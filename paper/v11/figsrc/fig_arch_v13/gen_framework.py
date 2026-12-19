#!/usr/bin/env python3
"""CogniGuard framework figure (v13): editable SVG generator.

Composition and colour language follow the concept figure (paper/v10/figsrc/concept/CogniGuard_concept.svg on
branch paper/cogniguard-figure-reference); the pixel characters are taken from that file. Scientific content follows
Sections 3-4, Algorithm 1 and the v29 CG-C implementation (CG-C + IMMEDIATE).
Run:  python3 gen_framework.py   ->  cogniguard_framework.svg   (render with render.js)
"""
import json, os, re, html

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1500, 950
SPRITES = json.load(open(os.path.join(HERE, 'concept_sprites.json')))  # 3 agents, 3 recipients (from the concept SVG)

# ---------------------------------------------------------------- palette (semantic)
INK, MUTE, RULE, SEP = '#20364b', '#4b6074', '#20364b', '#c9d5e1'
B_S, B_M, B_L, B_BG = '#24649f', '#5d9ace', '#c5ddf3', '#eef4fb'      # knowledge and state modeling
O_S, O_M, O_L, O_BG = '#aa501c', '#e69b43', '#f8d3ad', '#fff5e8'      # knowledge asset
P_S, P_M, P_L, P_BG = '#73439f', '#9a6cc6', '#e2d2f1', '#f7f1fc'      # personal privacy
T_S, T_M, T_L, T_BG = '#087366', '#35a08c', '#bfe6dc', '#e8f6f2'      # joint control
E_S, E_M, E_L, E_BG = '#435a70', '#7d90a3', '#d5dee8', '#eff3f7'      # enforcement and audit
RED, RED_L = '#b73a3c', '#f3c7c2'
SANS = "Liberation Sans, Arial, Helvetica, sans-serif"
SERIF = "Liberation Serif, 'Times New Roman', serif"

out = []
def add(s): out.append(s)

# ---------------------------------------------------------------- text with light math markup
# Markup inside text: $...$ switches to math (italic serif letters, upright digits/operators);
# in math, _x or _{..} gives a subscript, ^x or ^{..} a superscript; \up{..} keeps letters upright.
def _match(m, k):
    d = 0
    for j in range(k, len(m)):
        if m[j] == '{': d += 1
        elif m[j] == '}':
            d -= 1
            if d == 0: return j
    raise ValueError(m)

def _math_spans(m, size):
    spans = []
    i = 0
    def emit(txt, style, shift=None, scale=1.0, upright=False):
        spans.append((txt, style, shift, scale, upright))
    while i < len(m):
        c = m[i]
        if c in '_^':
            shift = 'sub' if c == '_' else 'super'
            if m[i+1] == '{':
                j = _match(m, i+1); body = m[i+2:j]; i = j+1
            else:
                body = m[i+1]; i += 2
            for t, st, _, _, up in _math_spans(body, size):
                emit(t, st, shift, 0.72, up)
            continue
        if m.startswith('\\up{', i):
            j = _match(m, i+3); emit(m[i+4:j], 'm', None, 1.0, True); i = j+1; continue
        if m.startswith('\\hat{', i):
            j = _match(m, i+4); emit(m[i+5:j]+'\u0302', 'm', None, 1.0, False); i = j+1; continue
        if m.startswith('\\Vert', i): emit('‖', 'm', None, 1.0, True); i += 5; continue
        if m.startswith('\\mid', i): emit(' | ', 'm', None, 1.0, True); i += 4; continue
        if m[i] in '\\{}' and m[i] != '\\': i += 1; continue
        if m[i] == '\\' and i+1 < len(m) and m[i+1] in '{}': emit(m[i+1], 'm', None, 1.0, True); i += 2; continue
        emit(c, 'm', None, 1.0, False); i += 1
    return spans

def T(x, y, s, size=16, color=INK, weight='normal', anchor='start', italic=False, family=SANS, opacity=None):
    parts = re.split(r'(\$[^$]*\$)', s)
    tsp = []
    for p in parts:
        if not p: continue
        if p.startswith('$'):
            for txt, st, shift, sc, up in _math_spans(p[1:-1], size):
                letter = txt.isalpha() and not up and txt not in 'ΣΔΠΓΘΛ'
                fam = SERIF
                sty = 'italic' if letter else 'normal'
                attrs = f'font-family="{fam}" font-style="{sty}"'
                if shift:
                    attrs += f' baseline-shift="{ "-28%" if shift=="sub" else "38%" }" font-size="{size*sc:.1f}"'
                tsp.append(f'<tspan {attrs}>{html.escape(txt)}</tspan>')
        else:
            sty = 'italic' if italic else 'normal'
            tsp.append(f'<tspan font-family="{family}" font-style="{sty}">{html.escape(p)}</tspan>')
    op = f' opacity="{opacity}"' if opacity else ''
    add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{op}>{"".join(tsp)}</text>')

def rect(x, y, w, h, fill='none', stroke='none', sw=1.2, rx=0, dash=None, op=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    o = f' opacity="{op}"' if op else ''
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{o}/>')

def line(pts, color=INK, sw=1.6, dash=None, arrow=False, op=None, cap='round'):
    import math
    pts = [tuple(p) for p in pts]
    if arrow:
        sw = 1.8                                   # one line width and one head size for every arrow
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        a = math.atan2(y1-y0, x1-x0); L, Wd = 10, 4.6
        tip = (x1, y1)
        pts[-1] = (x1 - (L-2)*math.cos(a), y1 - (L-2)*math.sin(a))   # shaft stops inside the head
    d = 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    o = f' opacity="{op}"' if op else ''
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="{'butt' if arrow else cap}"{da}{o}/>')
    if arrow:
        x1, y1 = tip
        p1 = (x1 - L*math.cos(a) + Wd*math.sin(a), y1 - L*math.sin(a) - Wd*math.cos(a))
        p2 = (x1 - L*math.cos(a) - Wd*math.sin(a), y1 - L*math.sin(a) + Wd*math.cos(a))
        add(f'<path d="M{x1:.1f} {y1:.1f} L{p1[0]:.1f} {p1[1]:.1f} L{p2[0]:.1f} {p2[1]:.1f} Z" fill="{color}"/>')

def circle(x, y, r, fill='white', stroke=INK, sw=1.2, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

def path(d, fill='none', stroke='none', sw=1.2, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"{da}/>')

def sprite(k, cx, top, scale=0.78, swap=None):
    s = SPRITES[k]; swap = swap or {}
    x0 = cx - s['w']*scale/2
    add(f'<g transform="translate({x0:.1f},{top}) scale({scale})">' + ''.join(
        f'<rect x="{a}" y="{b}" width="{c}" height="{d}" fill="{swap.get(e, e)}"/>' for a, b, c, d, e in s['rects']) + '</g>')
    return s['h']*scale

# ---------------------------------------------------------------- icons (vector)
def doc(x, y, w=26, h=32, stroke=B_S, fill='white', lines=4, lock=False, shield=False, stack=False):
    if stack:
        rect(x+5, y-5, w, h, fill='white', stroke=stroke, sw=1.3, rx=2)
        rect(x+2.5, y-2.5, w, h, fill='white', stroke=stroke, sw=1.3, rx=2)
    rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.4, rx=2)
    for i in range(lines):
        line([(x+5, y+8+i*6), (x+w-5 - (6 if i == lines-1 else 0), y+8+i*6)], stroke, 1.4)
    if lock:
        cx, cy = x+w-2, y+h-4
        path(f'M{cx-4.5} {cy-3} v-3 a4.5 4.5 0 0 1 9 0 v3', stroke=O_S, sw=1.8)
        rect(cx-7, cy-3, 14, 10, fill=O_S, rx=1.5)
    if shield:
        cx, cy = x+w-2, y+h-6
        path(f'M{cx} {cy-8} L{cx+7} {cy-5} L{cx+6} {cy+2} Q{cx+4} {cy+7} {cx} {cy+9} Q{cx-4} {cy+7} {cx-6} {cy+2} L{cx-7} {cy-5} Z', fill=P_S)

def person(cx, by, color, s=1.0, lock=False):
    circle(cx, by-23*s, 6.5*s, fill=color, stroke='none', sw=0)
    path(f'M{cx-11*s} {by} v-6 a11 9 0 0 1 {22*s} 0 v6 Z', fill=color)
    if lock:
        x, y = cx+9*s, by-6*s
        path(f'M{x-3.5} {y-2} v-2.5 a3.5 3.5 0 0 1 7 0 v2.5', stroke=color, sw=1.5)
        rect(x-5.5, y-2, 11, 8, fill='white', stroke=color, sw=1.4, rx=1.2)

def shield_icon(cx, cy, s=1.0, fill=T_S):
    path(f'M{cx} {cy-14*s} L{cx+12*s} {cy-9*s} L{cx+11*s} {cy+3*s} Q{cx+8*s} {cy+11*s} {cx} {cy+15*s} Q{cx-8*s} {cy+11*s} {cx-11*s} {cy+3*s} L{cx-12*s} {cy-9*s} Z', fill=fill)
    path(f'M{cx-5*s} {cy+1*s} L{cx-1*s} {cy+5*s} L{cx+6*s} {cy-4*s}', stroke='white', sw=2.2*s)

def lock_icon(cx, cy, color=E_S):
    path(f'M{cx-6} {cy-2} v-5 a6 6 0 0 1 12 0 v5', stroke=color, sw=2.2)
    rect(cx-9, cy-2, 18, 14, fill=color, rx=2)
    circle(cx, cy+4, 2.2, fill='white', stroke='none', sw=0)

def envelope(cx, cy, color, mark=None):
    rect(cx-11, cy-7.5, 22, 15, fill='white', stroke=color, sw=1.5, rx=1.5)
    path(f'M{cx-11} {cy-7.5} L{cx} {cy+1.5} L{cx+11} {cy-7.5}', stroke=color, sw=1.4)
    if mark == 'X':
        line([(cx+6, cy+2), (cx+13, cy+9)], color, 1.8); line([(cx+13, cy+2), (cx+6, cy+9)], color, 1.8)

def check(cx, cy, color=T_S, s=1.0):
    path(f'M{cx-5*s} {cy} L{cx-1.5*s} {cy+4*s} L{cx+5.5*s} {cy-4.5*s}', stroke=color, sw=2.1*s)

def cross(cx, cy, color=RED, s=1.0):
    line([(cx-4.5*s, cy-4.5*s), (cx+4.5*s, cy+4.5*s)], color, 2.1*s)
    line([(cx+4.5*s, cy-4.5*s), (cx-4.5*s, cy+4.5*s)], color, 2.1*s)

# candidate glyphs (semantic shapes, used consistently in the joint-control band)
def cand(kind, cx, cy, s=1.0, ghost=False):
    st = E_M if ghost else T_S
    if kind == 'R':   # full release: document, all lines
        rect(cx-9*s, cy-11*s, 18*s, 22*s, fill='white', stroke=st, sw=1.4, rx=1.5)
        for i in range(4): line([(cx-5*s, cy-6*s+i*4*s), (cx+5*s, cy-6*s+i*4*s)], st, 1.3)
    elif kind == 'D':  # degraded: document, coarse content
        rect(cx-9*s, cy-11*s, 18*s, 22*s, fill='white', stroke=st, sw=1.4, rx=1.5)
        line([(cx-5*s, cy-6*s), (cx+5*s, cy-6*s)], st, 1.3); line([(cx-5*s, cy-2*s), (cx+1*s, cy-2*s)], st, 1.3)
        line([(cx-5*s, cy+3*s), (cx+5*s, cy+3*s)], st, 1.3, dash='1.5 2'); line([(cx-5*s, cy+7*s), (cx+3*s, cy+7*s)], st, 1.3, dash='1.5 2')
    elif kind == 'X':  # refusal
        circle(cx, cy, 10*s, fill='white', stroke=st, sw=1.5)
        line([(cx-6.5*s, cy+6.5*s), (cx+6.5*s, cy-6.5*s)], st, 1.6)
    elif kind == 'L':  # randomised policy: two-part mixture
        path(f'M{cx} {cy} L{cx} {cy-10*s} A{10*s} {10*s} 0 1 1 {cx-9.5*s} {cy+3.1*s} Z', fill=T_M if not ghost else E_L, stroke=st, sw=1.3)
        path(f'M{cx} {cy} L{cx-9.5*s} {cy+3.1*s} A{10*s} {10*s} 0 0 1 {cx} {cy-10*s} Z', fill='white', stroke=st, sw=1.3)


exec(open(os.path.join(HERE, 'gen_layout.py')).read())
add('</svg>')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
       f'font-family="{SANS}">' + ''.join(out))
open(os.path.join(HERE, 'cogniguard_framework.svg'), 'w').write(svg)
print('written', len(svg))
