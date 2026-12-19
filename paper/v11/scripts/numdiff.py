"""比较两份 PDF 正文中的数字多重集：python3 numdiff.py old.pdf new.pdf
用于确认重排后的稿件没有改动、遗漏或新增数字。输出只在一边出现的数字及其次数。"""
import re, subprocess, sys
from collections import Counter


def nums(pdf):
    t = subprocess.check_output(['pdftotext', pdf, '-']).decode()
    t = t.replace('−', '-').replace('–', '-').replace(',', ',')
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)          # 1,009 -> 1009
    return Counter(re.findall(r'\d+(?:\.\d+)?', t))


a, b = nums(sys.argv[1]), nums(sys.argv[2])
only_a = {k: v - b.get(k, 0) for k, v in a.items() if v > b.get(k, 0)}
only_b = {k: v - a.get(k, 0) for k, v in b.items() if v > a.get(k, 0)}
key = lambda kv: (-len(kv[0]), kv[0])
print('旧稿多出：', sorted(only_a.items(), key=key))
print('新稿多出：', sorted(only_b.items(), key=key))
