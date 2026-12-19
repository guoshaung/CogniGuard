"""把图 4、图 5（从 2026-12-14 稿件按矢量裁出，标注为中文）的文字标注替换为英文，图形本身不动。
用法：python3 translate_fig_labels.py   （读 ../cn/figs/fig{4,5}.pdf，写 ../en/figs/fig{4,5}.pdf）"""
import os, re
import pymupdf as fitz

HERE = os.path.dirname(os.path.abspath(__file__))
REG = '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf'
BOLD = '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'
CJK = re.compile(r'[　-〿一-鿿＀-￯]')

# 原文（同一行相邻片段拼接后） -> (英文, 对齐方式 l/c/r)
MAP5 = {
    '接收者1': ('Recipient 1', 'c'), '接收者2': ('Recipient 2', 'c'), '多智能体宿主': ('Multi-agent host', 'c'),
    '持久账本': ('Persistent ledger', 'c'), '独立审计方': ('Auditor', 'c'),
    '请求与状态读取': ('Request and state read', 'l'), '预留、复核与交付': ('Reserve, re-check and deliver', 'l'),
    '互补请求与拒绝': ('Complementary request and refusal', 'l'), '独立核验': ('Independent verification', 'l'),
    '请求事实f₁': ('Request fact f₁', 'c'), '提交候选o₁': ('Submit candidate o₁', 'c'),
    '查询持有集与版本': ('Query holdings, version', 'c'), '返回当前状态': ('Return current state', 'c'),
    '计量o₁：尚未凑齐重构见证': ('Meter o₁: witness not yet complete', 'l'), '预留f₁': ('Reserve f₁', 'c'),
    '复核授权与策略版本': ('Re-check authorization and version', 'l'), '提交并记入D': ('Commit and record D', 'c'),
    '返回已授权回复': ('Return authorized reply', 'c'), '交付o₁': ('Deliver o₁', 'c'),
    '记录宿主交付事件H': ('Record host delivery event H', 'c'), '请求互补事实f₂': ('Request fact f₂', 'c'),
    '提交候选o₂': ('Submit candidate o₂', 'c'), '查询持有集': ('Query holdings', 'c'), '已持有f₁': ('Already holds f₁', 'c'),
    '交付f₂将补全重构见证': ('f₂ would complete the witness', 'l'), '将拒绝记入D': ('Record refusal in D', 'c'),
    '返回固定拒绝语': ('Return fixed refusal', 'c'), '交付拒绝语': ('Deliver refusal', 'c'),
    '调取审计证据': ('Fetch audit evidence', 'c'), 'D、H与策略版本': ('D, H and policy version', 'c'),
    '与客户端捕获C核对': ('Check against client capture C', 'r'),
}
MAP4 = {
    '冻结场景：累计泄露率': ('Frozen scenarios: leakage', 'l'), '高阶场景：泄露降幅': ('High-order: leakage reduction', 'l'),
    '无攻击：服务率降幅': ('No attack: service loss', 'l'), '8名接收者，3名合谋者（%）': ('8 recipients, 3 colluders (%)', 'l'),
    '全局账本相对二人闸门': ('Global vs two-recipient gate', 'l'), '全局账本相对三人闸门': ('Global vs three-recipient gate', 'l'),
    '逐接收者': ('Per-recipient', 'r'), '二人闸门': ('2-recipient', 'r'), '三人闸门': ('3-recipient', 'r'), '全局账本': ('Global', 'r'),
}


def groups(page):
    spans = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            for sp in l['spans']:
                if sp['text'].strip():
                    spans.append(sp)
    spans.sort(key=lambda s: (round((s['bbox'][1] + s['bbox'][3]) / 2 / 6), s['bbox'][0]))
    out = []
    for sp in spans:
        x0, y0, x1, y1 = sp['bbox']; yc = (y0 + y1) / 2
        g = out[-1] if out else None
        if g and abs(g['yc'] - yc) < 3.5 and x0 - g['x1'] < 2.5 and x0 >= g['x1'] - 1:
            g['spans'].append(sp); g['x1'] = x1; g['y0'] = min(g['y0'], y0); g['y1'] = max(g['y1'], y1)
        else:
            out.append({'spans': [sp], 'x0': x0, 'x1': x1, 'y0': y0, 'y1': y1, 'yc': yc})
    return out


def run(src, dst, mapping):
    doc = fitz.open(src); page = doc[0]
    todo, seen = [], set()
    for g in groups(page):
        key = ''.join(s['text'] for s in g['spans']).replace(' ', '')
        if not CJK.search(key):
            continue
        # 行首的纯数字编号（阶段条 "1 请求与状态读取"、"(a) …"）保留，只替换其后的文字
        sp = g['spans']
        while sp and not CJK.search(sp[0]['text']) and key not in mapping:
            key = key[len(sp[0]['text'].replace(' ', '')):]; sp = sp[1:]
        assert key in mapping, (src, key)
        seen.add(key)
        en, al = mapping[key]
        x0, x1 = sp[0]['bbox'][0], sp[-1]['bbox'][2]
        base = max(s['origin'][1] for s in sp if not CJK.search(s['text'])) if any(not CJK.search(s['text']) for s in sp) else sp[0]['origin'][1] - 0.6
        cj = [s for s in sp if CJK.search(s['text'])][0]
        bold = 'Bol' in cj['font']; size = min(s['size'] for s in sp)
        c = cj['color']; col = ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
        r = fitz.Rect(x0 - 0.3, min(s['bbox'][1] for s in sp) + 1.0, x1 + 0.3, max(s['bbox'][3] for s in sp) - 1.0)
        page.add_redact_annot(r, fill=False)
        todo.append((en, al, x0, x1, base, bold, size, col))
    missing = set(mapping) - seen
    assert not missing, missing
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    page.insert_font(fontname='LSr', fontfile=REG); page.insert_font(fontname='LSb', fontfile=BOLD)
    fr, fb = fitz.Font(fontfile=REG), fitz.Font(fontfile=BOLD)
    off = page.cropbox.tl - page.mediabox.tl if False else fitz.Point(0, 0)
    for en, al, x0, x1, base, bold, size, col in todo:
        w = (fb if bold else fr).text_length(en, fontsize=size)
        x = x0 if al == 'l' else (x1 - w if al == 'r' else (x0 + x1) / 2 - w / 2)
        page.insert_text(fitz.Point(x, base) + off, en, fontname='LSb' if bold else 'LSr', fontsize=size, color=col)
        if x < 0 or x + w > page.rect.width:
            print('  OUT OF PAGE:', en, round(x, 1), round(x + w, 1))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    doc.subset_fonts(); doc.save(dst, garbage=4, deflate=True)
    left = [t for t in fitz.open(dst)[0].get_text().split('\n') if CJK.search(t)]
    print(dst, 'labels replaced:', len(todo), 'CJK left:', left)


run(os.path.join(HERE, '../cn/figs/fig4.pdf'), os.path.join(HERE, '../en/figs/fig4.pdf'), MAP4)
run(os.path.join(HERE, '../cn/figs/fig5.pdf'), os.path.join(HERE, '../en/figs/fig5.pdf'), MAP5)
