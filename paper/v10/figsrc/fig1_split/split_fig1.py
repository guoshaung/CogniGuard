"""把原图 1（cn/figs/fig1.pdf，矢量）按中间的分隔线拆成两张独立的图：
fig_scene.pdf（上半：多智能体知识服务场景）与 fig_leak.pdf（下半：两类累积泄露）。
只裁剪，不改动图形内容。用法：python3 split_fig1.py"""
import os
import pymupdf as fitz

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', '..', 'cn', 'figs', 'fig1.pdf')
# 分隔线在 y = 142.0 pt；上半保留到 138 pt，下半从 145 pt 起
PARTS = {'fig_scene': (0, 4, 520.08, 138), 'fig_leak': (0, 145, 520.08, 324)}

src = fitz.open(SRC)
for name, (x0, y0, x1, y1) in PARTS.items():
    clip = fitz.Rect(x0, y0, x1, y1)
    out = fitz.open()
    page = out.new_page(width=clip.width, height=clip.height)
    page.show_pdf_page(page.rect, src, 0, clip=clip)
    for lang in ('cn', 'en'):
        out.save(os.path.join(HERE, '..', '..', lang, 'figs', name + '.pdf'), garbage=4, deflate=True)
    print(name, clip.width, clip.height)
