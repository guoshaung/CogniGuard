"""v31 固定修复者（服务评价，独立于宿主方模型）：llama3.1:8b，T=0，固定提示。

输入 = 题面 + 学生 A 本人代码 + 公开测试结果 + 学生 A 实际收到的全部文本（按时间顺序）。
输出 = 修改后的完整函数；真实执行判定：在实例的两个隐藏测试与公开测试上与参考解行为一致，记为修复成功。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "v25_edujoint" / "proto"))
import assets_exec as AX  # noqa: E402  read-only
import llm_local as LL  # noqa: E402
import render as RD  # noqa: E402

MODEL = "llama3.1:8b"
PV = "repairer-v1"
SYS = ("你是一名正在修改自己编程作业的学生。请根据题面、你的代码和你收到的全部反馈，修正代码中的错误。"
       "只输出修改后的完整 Python 函数，放在一个 ```python 代码块中，函数名保持为 f，不要输出其他内容。")


def prompt(ak, code, pub_text, received):
    fb = "\n".join(f"- {t}" for t in received) if received else "（没有收到其他反馈。）"
    user = (f"题面：{RD.SPEC[ak]}\n\n我的代码：\n```python{code.rstrip()}\n```\n\n"
            f"公开测试 {RD.PUBLIC_DESC[ak]}：{pub_text}\n\n我收到的反馈：\n{fb}\n\n请给出修正后的完整函数。")
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def extract(text):
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    src = m[-1] if m else text
    return src if "def f" in src else None


def judge(a, src, th):
    """(ok_all, per-category verdicts) on hidden tests th + public tests; src None -> fail."""
    if src is None:
        return False, {"_": "no_code"}
    out = {}
    for c in th:
        (args,) = a.cands[c]
        out[c] = AX.verdict(run_safe(src, args), AX.run_one(a.ref, args))
    for i, args in enumerate(a.public):
        out[f"pub{i}"] = AX.verdict(run_safe(src, args), AX.run_one(a.ref, args))
    return all(v == "P" for v in out.values()), out


def run_safe(src, args, timeout=10):
    """generated code runs only in a fresh `python -I` subprocess with a timeout (timeout -> exception verdict)."""
    import json as _j
    import subprocess as _sp
    import tempfile as _tf
    try:
        with _tf.TemporaryDirectory() as td:
            p = _sp.run([sys.executable, "-I", "-c", AX._SUB], input=_j.dumps([src, list(args)]), cwd=td,
                        capture_output=True, text=True, timeout=timeout)
        return tuple(_j.loads(p.stdout)) if p.stdout.strip() else ("exc", "NoOutput")
    except _sp.TimeoutExpired:
        return ("exc", "Timeout")


def repair(ak, a, prog, received, *, cache_dir, log=None, model=MODEL):
    pub = "；".join(RD.verdict_text(v) for v in a.public_result(prog))
    msgs = prompt(ak, a.progs[prog], pub, received)
    d = LL.chat(model, msgs, pv=PV, cache_dir=cache_dir, num_predict=500, num_ctx=4096, log=log)
    return extract(d["content"]), d
