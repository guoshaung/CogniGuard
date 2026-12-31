"""The four endpoint checks (returned model, token limit, repeat at temperature 0, own answers when interleaved)."""
import json
from concurrent.futures import ThreadPoolExecutor as T

import common_v57 as C
import eval_v57 as E

cl = object.__new__(E.Client)
cl.k = E.key_env()


def call(p, n):
    st, raw = cl.post({"model": E.MODEL, "messages": [{"role": "user", "content": p}], "temperature": 0, "max_tokens": n, "thinking": {"type": "disabled"}})
    if st != 200:
        raise SystemExit(f"status {st}: {raw[:300]!r}")
    d = json.loads(raw)
    c, u = d["choices"][0], d["usage"]
    return d["model"], c["finish_reason"], c["message"].get("content"), u


a = call("从1数到200，用空格分隔", 20)
print(a)
b = [call("用一句话解释哈希表", 200) for _ in range(2)]
print(b[0][2], b[0][3])
with T(8) as e:
    r = list(e.map(lambda i: call(f"只输出数字：{i}*7=", 50), range(8)))
own = sum((x[2] or "").strip() == str(i * 7) for i, x in enumerate(r))
f = C.HERE / "results/endpoint_check_v57.json"
old = json.loads(f.read_text())
hist = old if isinstance(old, list) else [old]
hist.append({"date": "2026-12-30", "provider": "OpenCode Go plan (approved by the author 2026-12-30)", "requested_model": E.MODEL, "returned_model": a[0],
             "token_limit_honoured": a[1] == "length" and a[3]["completion_tokens"] <= 20, "own_answers_when_interleaved": f"{own}/8",
             "temperature0_repeat_identical": b[0][2] == b[1][2], "thinking": "disabled",
             "reasoning_tokens": [(x[3].get("completion_tokens_details") or {}).get("reasoning_tokens") for x in [a] + b]})
f.write_text(json.dumps(hist, ensure_ascii=False, indent=1))
print(json.dumps(hist[-1], ensure_ascii=False))
