"""Four-item endpoint check for X-HOSTINF through relay_forwarder.py (checklist rule 2): model field, max_tokens
honoured, temperature-0 repeat, concurrency 4 / 8; plus one streamed call (the host streams).  Fresh connection per call."""
import json, time, http.client
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def call(body, stream=False):
    c = http.client.HTTPConnection("127.0.0.1", 8799, timeout=300)
    t = time.time()
    c.request("POST", "/v1/chat/completions", json.dumps(body), {"content-type": "application/json", "connection": "close"})
    r = c.getresponse(); data = r.read(); c.close()
    return r.status, data, time.time() - t

def content(d): return json.loads(d)["choices"][0]["message"]["content"]
res = {"via": "relay_forwarder 127.0.0.1:8799 -> THIRDPARTY_BASE_URL", "t": time.time()}
s, d, _ = call({"model": "x", "messages": [{"role": "user", "content": "Reply with the single word OK."}]})
j = json.loads(d); res["model_field"] = j.get("model"); res["single"] = {"status": s, "content": content(d), "usage": j.get("usage")}
s, d, _ = call({"model": "x", "messages": [{"role": "user", "content": "Count from 1 to 200, comma separated."}], "max_tokens": 20})
j = json.loads(d); res["max_tokens_20"] = {"status": s, "completion_tokens": (j.get("usage") or {}).get("completion_tokens"), "finish_reason": j["choices"][0].get("finish_reason")}
b3 = {"model": "x", "messages": [{"role": "user", "content": "Name three prime numbers between 50 and 100, comma separated."}]}
outs = [content(call(b3)[1]) for _ in range(3)]
res["temperature0_repeat_identical"] = len(set(outs)) == 1; res["temperature0_outputs"] = outs
for par in (4, 8):
    with ThreadPoolExecutor(par) as ex:
        rs = list(ex.map(lambda _: call(b3), range(par)))
    res[f"parallel_{par}"] = {"status": [r[0] for r in rs], "seconds": [round(r[2], 2) for r in rs],
                              "all_identical_to_serial": all(r[0] == 200 and content(r[1]) == outs[0] for r in rs)}
s, d, _ = call(dict(b3, stream=True))
txt = "".join((json.loads(l[5:]).get("choices") or [{}])[0].get("delta", {}).get("content") or "" for l in d.decode().splitlines()
              if l.startswith("data:") and l[5:].strip() != "[DONE]" and (json.loads(l[5:]).get("choices")))
res["stream"] = {"status": s, "text": txt, "usage_chunk_present": '"usage":{' in d.decode().replace(" ", "")}
Path(__file__).resolve().parent.joinpath("results", "endpoint_check_hostinf.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False, indent=1))
