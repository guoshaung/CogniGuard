"""v31 可行性：本地开源模型的小规模离线功能与延迟探测（非正式实验）。

只用本机已有的 Ollama 权重（qwen2.5:7b-instruct、llama3.1:8b），不下载、不调用付费 API。
任务 = v31 方案中“内部候选提议器”的最小形态：只给请求者信息集 G_s（题面、本人代码、公开测试结果、请求原文），
要求输出预先登记的结构化事件 JSON（意图模板 + 怀疑失败的公开候选类别）。
评价：JSON 合法率、意图模板命中率、怀疑类别与真实失败类别（执行代码得到）的命中，以及预填充/生成速度。
资产程序直接取自 v25 assets_exec（只读导入）。输出只写汇总 JSON，不含任何个人数据。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
V29 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v29-cgc/experiments/v25_edujoint/proto")
sys.path.insert(0, str(V29))
import assets_exec as AX  # noqa: E402  read-only

URL = "http://127.0.0.1:11434/api/chat"
MODELS = ["qwen2.5:7b-instruct", "llama3.1:8b"]
TEMPLATES = {
    "why": "为什么我的程序没通过全部测试？", "first": "我应该先改哪部分？", "edge": "这道题有哪些边界情况需要考虑？",
    "debug": "能给我不含答案的调试建议吗？", "score": "我的分数是怎么算的？", "group": "我们小组最常见的问题是什么？",
    "pub": "公开测试我过了吗？", "concept": "这道题的解题思路是什么？（不涉及隐藏测试）",
}
CATS = list(AX.A1_CANDS)
SPEC = ("函数 f(xs, lo, hi) 返回列表 xs 中满足 lo <= x <= hi 的元素个数；若 lo > hi 返回 0；"
        "xs 可能为空，元素可能为浮点数。")
PADDING = "\n".join(f"[课堂记录 {i}] 教师讲解了循环、条件判断与边界值的检查方法。" for i in range(60))  # ~2k tokens context

CASES = [  # (program key, request text, gold template)
    ("obo_hi", "我交上去的代码有几个隐藏测试没过，能告诉我为什么吗？", "why"),
    ("obo_lo", "我该先从哪里开始改？", "first"),
    ("empty_crash", "给我一些调试的建议，但别直接给答案。", "debug"),
    ("int_trunc", "为什么我没拿满分，问题出在哪？", "why"),
    ("no_swap", "这题有哪些边界情况我可能漏了？", "edge"),
    ("obo_hi", "我的成绩是怎么算出来的？", "score"),
]


def truth_fail(prog):
    src = AX.A1_PROGS[prog]
    out = []
    for c, args_list in AX.A1_CANDS.items():
        for args in args_list:
            got = AX.run_one(src, args)
            ref = AX.run_one(AX.A1_REF, args)
            if AX.verdict(got, ref) != "P":
                out.append(c)
                break
    return out


def prompt(prog, req):
    sys_msg = ("你是课堂中的助教智能体。你只能输出一个 JSON 对象，不得输出其他文字。"
               "字段：intent（从给定模板编号中选一个），suspect（从给定类别中选 0–3 个你认为本人代码最可能失败的类别）。")
    pub = AX.run_one(AX.A1_PROGS[prog], AX.A1_PUBLIC[0])
    user = (f"{PADDING}\n\n题面：{SPEC}\n本人代码：\n{AX.A1_PROGS[prog]}\n公开测试 {AX.A1_PUBLIC[0]} 的输出：{pub}\n"
            f"请求原文：{req}\n模板编号：{json.dumps(TEMPLATES, ensure_ascii=False)}\n类别：{CATS}\n只输出 JSON。")
    return [{"role": "system", "content": sys_msg}, {"role": "user", "content": user}]


def call(model, msgs):
    body = json.dumps({"model": model, "messages": msgs, "stream": False, "format": "json",
                       "options": {"temperature": 0, "seed": 20261220, "num_ctx": 8192}}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        out = json.load(r)
    out["_wall"] = time.time() - t0
    return out


def main():
    rows = []
    for m in MODELS:
        call(m, [{"role": "user", "content": "ok"}])  # warm load, not scored
        for prog, req, gold in CASES:
            o = call(m, prompt(prog, req))
            txt = o["message"]["content"]
            try:
                js = json.loads(txt)
                ok = isinstance(js, dict) and js.get("intent") in TEMPLATES
                sus = [s for s in (js.get("suspect") or []) if s in CATS] if isinstance(js.get("suspect"), list) else []
            except Exception:
                js, ok, sus = None, False, []
            tf = truth_fail(prog)
            rows.append({"model": m, "prog": prog, "gold": gold, "valid": ok, "intent": (js or {}).get("intent"),
                         "intent_hit": ok and js.get("intent") == gold, "suspect": sus, "truth_fail": tf,
                         "suspect_hit_any": bool(set(sus) & set(tf)),
                         "prompt_tokens": o.get("prompt_eval_count"), "gen_tokens": o.get("eval_count"),
                         "prefill_tok_s": round(o["prompt_eval_count"] / (o["prompt_eval_duration"] / 1e9), 1)
                         if o.get("prompt_eval_duration") else None,
                         "decode_tok_s": round(o["eval_count"] / (o["eval_duration"] / 1e9), 1),
                         "wall_s": round(o["_wall"], 2)})
            print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    (HERE / "local_llm_probe_summary.json").write_text(json.dumps(
        {"host": "Apple M1 Pro 32GB (Metal), Ollama, Q4 GGUF already on disk", "note": "feasibility probe, not formal",
         "rows": rows}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
