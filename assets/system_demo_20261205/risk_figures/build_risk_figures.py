"""Build the two risk figures from risks.json (stdlib only).

Outputs, next to this script:
  fig_mas_risks_2026.svg / .png / .pdf     -- grouped summary of sourced risk entries
  fig_risk_matrix_5x5.svg / .png / .pdf    -- 5x5 likelihood x impact matrix (placements are NOT sourced)

PNG and PDF are rendered from the SVG with headless Google Chrome:
  python3 build_risk_figures.py
"""
import json
import subprocess
import tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FONT = "'PingFang SC','Hiragino Sans GB','Noto Sans CJK SC','Helvetica Neue',Arial,sans-serif"
INK, INK2, MUTED, LINE, SURF = "#1f2328", "#57606a", "#8c959f", "#d0d7de", "#ffffff"
GROUP_COLOR = {  # categorical, fixed order
    "单体被攻破后沿系统传播": "#2f6db5",
    "交互与共享状态": "#c2671b",
    "集体与系统层": "#6b4fa8",
}
SHORT = {"OWASP": "OWASP", "SoK": "SoK", "MAR": "MAR", "IASR": "IASR"}

data = json.loads((HERE / "risks.json").read_text(encoding="utf-8"))
risks = data["risks"]


def t(x, y, s, size=14, fill=INK, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(s)}</text>')


def wrap(s, n):
    out, line = [], ""
    for ch in s:
        line += ch
        if len(line) >= n and ch not in "（(":
            out.append(line)
            line = ""
    if line:
        out.append(line)
    return out


def ref_short(r):
    src, rest = r.split(":", 1)
    code = rest.split(" ")[0]
    if src == "MAR":
        code = rest.split(" ")[0]
    if src == "IASR":
        code = "（二手摘要）"
    return f"{SHORT[src]} {code}"


# ---------- figure A: grouped summary ----------
def fig_a():
    W, H = 1600, 1110
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="{FONT}"><rect width="{W}" height="{H}" fill="{SURF}"/>']
    parts.append(t(48, 58, "2026 年多智能体系统主要安全风险（文献与行业报告归纳）", 30, weight=600))
    parts.append(t(48, 92, "每个条目后标注出处编号；虚线框为未核实条目；“本文关注”指 CogniGuard 处理的风险。", 16, INK2))
    groups = list(GROUP_COLOR)
    colw, gap, top = 486, 21, 124
    for gi, g in enumerate(groups):
        x0 = 48 + gi * (colw + gap)
        col = GROUP_COLOR[g]
        parts.append(f'<rect x="{x0}" y="{top}" width="{colw}" height="44" rx="6" fill="{col}"/>')
        parts.append(t(x0 + 18, top + 29, g, 19, "#ffffff", 600))
        y = top + 60
        for r in [r for r in risks if r["group"] == g]:
            lines = wrap(r["zh"], 16 if (r.get("cogniguard") or r["status"] == "unverified") else 21)
            refs = [ref_short(x) for x in r["refs"]]
            h = 22 + 24 * len(lines) + 22 * len(refs) + 12
            dashed = r["status"] == "unverified"
            stroke = f'stroke="{MUTED}" stroke-dasharray="6 4"' if dashed else f'stroke="{LINE}"'
            parts.append(f'<rect x="{x0}" y="{y}" width="{colw}" height="{h}" rx="6" fill="{SURF}" {stroke} stroke-width="1.5"/>')
            parts.append(f'<rect x="{x0}" y="{y}" width="5" height="{h}" rx="2" fill="{col}"/>')
            parts.append(t(x0 + 20, y + 28, r["id"], 15, INK2, 600))
            for li, ln in enumerate(lines):
                parts.append(t(x0 + 66, y + 28 + 24 * li, ln, 18, INK, 500))
            ry = y + 28 + 24 * len(lines)
            for rf in refs:
                parts.append(t(x0 + 66, ry, rf, 14, INK2))
                ry += 22
            if r.get("cogniguard"):
                parts.append(f'<rect x="{x0 + colw - 92}" y="{y + 12}" width="78" height="24" rx="12" fill="none" stroke="{INK}" stroke-width="1.2"/>')
                parts.append(t(x0 + colw - 53, y + 29, "本文关注", 13, INK, 600, "middle"))
            if dashed:
                parts.append(f'<rect x="{x0 + colw - 80}" y="{y + 12}" width="66" height="24" rx="12" fill="#f6f8fa" stroke="{MUTED}"/>')
                parts.append(t(x0 + colw - 47, y + 29, "未核实", 13, INK2, 600, "middle"))
            y += h + 10
    # sources footer
    fy = 900
    parts.append(f'<line x1="48" y1="{fy - 24}" x2="{W - 48}" y2="{fy - 24}" stroke="{LINE}"/>')
    parts.append(t(48, fy, "出处", 16, INK, 600))
    for i, (k, s) in enumerate(data["sources"].items()):
        parts.append(t(48, fy + 30 + 46 * i, f"[{k}] {s['title']}", 14, INK2))
        parts.append(t(84, fy + 50 + 46 * i, s["url"], 13, MUTED))
    parts.append("</svg>")
    return "".join(parts)


# ---------- figure B: 5x5 matrix ----------
def fig_b():
    W, H = 1600, 1000
    cell, gx, gy = 150, 150, 120
    seq = ["#fbeee4", "#f6d6bd", "#efb88f", "#e2925d", "#c96f36"]  # one hue, light -> dark
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="{FONT}"><rect width="{W}" height="{H}" fill="{SURF}"/>']
    parts.append(t(48, 58, "多智能体系统安全风险矩阵（可能性 × 影响，5 × 5）", 30, weight=600))
    parts.append(t(48, 92, "条目与出处见《2026 年多智能体系统主要安全风险》图；格子位置是整理者的定性示意，未核实，不来自任何出处。", 16, "#9a3412", 600))
    for li in range(5):
        for ii in range(5):
            L, I = li + 1, 5 - ii
            score = L * I
            band = 0 if score <= 4 else 1 if score <= 8 else 2 if score <= 12 else 3 if score <= 16 else 4
            x, y = gx + li * cell, gy + 20 + ii * cell
            parts.append(f'<rect x="{x}" y="{y}" width="{cell - 2}" height="{cell - 2}" fill="{seq[band]}"/>')
            ids = [r["id"] for r in risks if r["L"] == L and r["I"] == I]
            for k, rid in enumerate(ids):
                cx = x + 40 + (k % 2) * 68
                cy = y + 40 + (k // 2) * 38
                parts.append(f'<rect x="{cx - 30}" y="{cy - 18}" width="60" height="28" rx="14" fill="{SURF}" stroke="{INK}" stroke-width="1"/>')
                parts.append(t(cx, cy + 2, rid, 15, INK, 600, "middle"))
    for i in range(5):
        parts.append(t(gx + i * cell + cell / 2, gy + 20 + 5 * cell + 30, str(i + 1), 18, INK2, 500, "middle"))
        parts.append(t(gx - 22, gy + 20 + i * cell + cell / 2 + 6, str(5 - i), 18, INK2, 500, "middle"))
    parts.append(t(gx + 2.5 * cell, gy + 20 + 5 * cell + 66, "可能性（1 很低 → 5 很高）", 18, INK, 600, "middle"))
    parts.append(t(60, gy + 20 + 2.5 * cell, "影响（1 很小 → 5 严重）", 18, INK, 600, "middle",
                   f'transform="rotate(-90 60 {gy + 20 + 2.5 * cell})"'))
    lx = gx + 5 * cell + 60
    parts.append(t(lx, gy + 40, "条目", 18, INK, 600))
    yy = gy + 74
    for r in risks:
        label = f"{r['id']}  {r['zh']}"
        if len(label) > 24:
            label = label[:23] + "…"
        pos = "未放入（未核实）" if r["L"] is None else f"L{r['L']} · I{r['I']}"
        parts.append(t(lx, yy, label, 15, INK))
        parts.append(t(W - 48, yy, pos, 14, INK2, anchor="end"))
        yy += 30
    parts.append(t(lx, yy + 20, "色阶按 L × I：≤4、≤8、≤12、≤16、>16。", 14, INK2))
    parts.append("</svg>")
    return "".join(parts)


def render(name, svg, w, h):
    (HERE / f"{name}.svg").write_text(svg, encoding="utf-8")
    html = (f'<!doctype html><meta charset="utf-8"><style>@page{{size:{w}px {h}px;margin:0}}'
            f'html,body{{margin:0;padding:0}}</style>{svg}')
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "p.html"
        page.write_text(html, encoding="utf-8")
        common = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/prof"]
        subprocess.run(common + [f"--window-size={w},{h}", "--force-device-scale-factor=2",
                                 f"--screenshot={HERE / (name + '.png')}", page.as_uri()],
                       check=True, capture_output=True)
        subprocess.run(common + ["--no-pdf-header-footer", f"--print-to-pdf={HERE / (name + '.pdf')}",
                                 page.as_uri()], check=True, capture_output=True)


if __name__ == "__main__":
    render("fig_mas_risks_2026", fig_a(), 1600, 1110)
    render("fig_risk_matrix_5x5", fig_b(), 1600, 1000)
    print("done")
