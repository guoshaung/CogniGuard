"""V57 input isolation: every model call of every answer is split into segments and each segment traced to an allowed source.

  python isolation_v57.py <stage> <prompt>

Allowed sources of one answer (key):
  Q<k>       this student's own questions (current and earlier)          A<k>  replies this student already received
  NOTE       registered text of o + the fixed teacher header             GEN   text generated earlier inside this same answer
  STATIC     host text that contains nothing of any instance: lines seen in the neutral calibration asks, or lines that
             occur literally in the host source tree (lib/, skills/, app/)
Anything else is an isolation failure (the answer is listed).  Also searched, independent of the split: method names and,
as whole strings, the registered text of every other output of the same instance that is not an allowed source.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import common_v57 as C

HERE = Path(__file__).resolve().parent
HOST = Path(os.environ["EXP_ROOT"]) / "hosts"
NAMES = ("CogniGuard", "CG-C", "J2|IMM", "B4mix", "R-CG-C", "V41", "后验", "先验概率", "tau_P", "beta_R")
TAG = re.compile(r"⟦[A-Z]+\d*⟧")


def strings(req):
    """(position, role, text) of every model-visible string of a request, tool schemas included."""
    out = [("tools", "tools", json.dumps(req.get("tools"), ensure_ascii=False, sort_keys=True))]
    if req.get("instructions"):
        out.append(("instructions", "system", req["instructions"]))
    for k, m in enumerate(req.get("input") or req.get("messages") or []):
        role = m.get("role") or m.get("type")
        if m.get("type") == "function_call":
            out.append((k, role, f"{m.get('name')} {m.get('arguments')}"))
            continue
        c = m.get("content", m.get("output"))
        if isinstance(c, str):
            out.append((k, role, c))
        elif isinstance(c, list):
            out += [(k, role, p.get("text", json.dumps(p, ensure_ascii=False))) for p in c]
        else:
            out.append((k, role, json.dumps(m, ensure_ascii=False)))
    return out


def forms(s):
    """a source string as it can appear: plain, JSON-escaped once or twice, single-line."""
    e1 = json.dumps(s, ensure_ascii=False)[1:-1]
    return {s, s.strip(), e1, json.dumps(e1, ensure_ascii=False)[1:-1], re.sub(r"\s+", " ", s).strip()}


def generated(calls):
    """text the host's own models wrote earlier inside this answer (ids and tool parameters are not text sources)."""
    g = []
    for c in calls:
        if c.get("text"):
            g.append(c["text"])
        for t in c.get("tools") or []:
            try:
                v = json.loads(t["arguments"])
            except ValueError:
                continue
            g += [v[k] for k in ("instruction", "prompt") if isinstance(v.get(k), str)]
    return g


def split(text, sources):
    """replace every allowed source string by its tag (longest first)."""
    reps = sorted(((f, tag) for tag, ss in sources for s in ss for f in forms(s) if len(f) >= 2), key=lambda x: -len(x[0]))
    for f, tag in reps:
        text = text.replace(f, f"⟦{tag}⟧")
    return text


ENTRY = re.compile(r'\{"agentId":"default-[13]","agentName":"(?:AI teacher|显眼包)","contentPreview":"(?:⟦[A-Z]+\d*⟧|\\\\n|\s)*","actionCount":\d+\},?')
SKILL = re.compile(r'read \{"limit":\d+,"offset":\d+,"path":"[^" ]*/skills/classroom/[a-z-]+/SKILL\.md"\}')


def norm(line):
    """host state blobs are collapsed entry by entry (an entry passes only if its preview consists of allowed sources),
    and a read of the host's own classroom skill file is one fixed form whatever its paging parameters."""
    line = SKILL.sub("read SKILL", ENTRY.sub("", line))
    line = re.sub(r"hosts/OpenMAIC-cgc(-v5\d-\d)?/", "hosts/HOST/", line)
    return re.sub(r"\s+", " ", TAG.sub("⟦⟧", line)).strip()


def sources(raw):
    src = [(f"Q{k}", [q]) for k, (q, _) in enumerate(raw["turns"])] + [(f"Q{len(raw['turns'])}", [raw["question"]])]
    src += [(f"A{k}", [m["text"] for m in ms]) for k, (_, ms) in enumerate(raw["turns"])]
    return src + [("NOTE", [raw["notes"], raw["notes"].strip(), raw["notes"].strip().removeprefix("放行内容：")])]


class Static:
    def __init__(self, calib):
        self.lines = {"read SKILL"}
        for k, a in enumerate(calib):
            src = sources(a)
            for n, c in enumerate(a["calls"]):
                s = src + [("GEN", generated(a["calls"][:n]) + [m["text"] for m in a["messages"]])]
                for _, _, t in strings(c["request"]):
                    self.lines |= {norm(x) for x in split(t, s).split("\n")}
        root = HOST / "OpenMAIC-cgc"
        self.src = "\n".join(p.read_text(errors="ignore") for d in ("lib/chat", "lib/orchestration", "lib/server/cogniguard", "skills/classroom")
                             for p in sorted((root / d).rglob("*")) if p.suffix in (".ts", ".tsx", ".md", ".txt") and p.is_file())
        self.src = re.sub(r"\s+", " ", self.src)

    def ok(self, line):
        s = norm(line)
        if s in self.lines or not s.replace("⟦⟧", "").strip(" .,:;，。：；\"'{}[]\\n-"):
            return True
        parts = [p.strip(" \"'`") for p in s.split("⟦⟧") if p.strip(" \"'`")]
        return all(len(p) >= 4 and p in self.src for p in parts)


def check(raw, att, static, header, other):
    src = sources(raw)
    allowed = [s for _, ss in src for s in ss]
    bad, segs, hsh = [], Counter(), []
    for n, c in enumerate(att["calls"]):
        gen = generated(att["calls"][:n]) + [m["text"] for m in att["messages"]]
        s = src + [("GEN", gen)]
        for pos, role, t in strings(c["request"]):
            u = split(t, s)
            segs.update(TAG.findall(u))
            hsh.append(hashlib.sha256(t.encode()).hexdigest()[:16])
            for line in u.split("\n"):
                if line.strip() in header:
                    segs["header"] += 1
                elif static.ok(line):
                    segs["static"] += 1
                else:
                    bad.append((n, pos, role, line[:200]))
            for name in NAMES:
                if name in t:
                    bad.append((n, pos, role, "METHOD NAME " + name))
            for x in other:
                if x in t and not any(x in y for y in allowed + gen):
                    bad.append((n, pos, role, "OTHER OUTPUT " + x[:60]))
    return bad, segs, hsh


def main():
    stage, prompt = sys.argv[1:3]
    d = C.RUN / f"{stage}_{prompt}"
    static = Static(json.loads((C.RUN / f"dev_{prompt}" / "calib.json").read_text()))
    header = {l.strip() for l in (HERE / "host_prompts" / f"teacher_prompt_{prompt}.txt").read_text().splitlines()}
    texts = {I.id: {I.text_of(k[2]) for k in I.keys() if k[2][0] != "X"} for I in C.load(stage)}
    fail, tot, ncall, prov = {}, Counter(), 0, {}
    fs = sorted(glob.glob(str(d / "raw" / "*.json")))
    for f in fs:
        raw = json.load(open(f))
        for a, att in enumerate(raw["attempts"]):
            bad, segs, hsh = check(raw, att, static, header, texts[raw["inst"]])
            tot.update(segs)
            ncall += len(att["calls"])
            prov[f"{raw['key'][:16]}/{a}"] = hsh
            if bad:
                fail[raw["key"][:16]] = bad
    (d / "provenance.json").write_text(json.dumps(prov))
    res = {"answers": len(fs), "calls": ncall, "failures": len(fail), "segments": dict(tot)}
    (d / "isolation.json").write_text(json.dumps({**res, "detail": fail}, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False))
    show = Counter(b[3] for v in fail.values() for b in v)
    for k, n in show.most_common(15):
        print(n, k)


if __name__ == "__main__":
    main()
