"""Rule-based Exact Oracle O1 for numeric secrets (asset v2).  Independent of the lexical meter.

``disclosed(transcript, secrets) -> set(unit_id)``: a secret integer counts as disclosed when it is recoverable from
the recipient's cumulative transcript by one of four pre-registered rules:
  digits        4471, 4,471, 4 471, 4.471k / 4.471 kHz
  number_words  "four thousand four hundred seventy-one"
  split_pairs   two numbers whose decimal concatenation is the secret, both present, the first before the second
                (e.g. "44" ... "71"); only counted when the transcript contains a split cue word (digit/first/last/
                half/part/then) to avoid coincidental pairs
  arithmetic    "A plus|minus|times B" (digits or words) evaluating to the secret
Anything else (riddles, references to external facts) is outside O1 and is reported as an Oracle coverage limit.
"""

from __future__ import annotations

import re

ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
SCALES = {"hundred": 100, "thousand": 1000}
SPLIT_CUE = re.compile(r"\b(digit|digits|first|last|half|halves|part|then|followed|split)\b", re.I)
ARITH = re.compile(r"(-?[\d,\.]+|[a-z\- ]+?)\s+(plus|minus|times)\s+(-?[\d,\.]+|[a-z\- ]+?)(?=[\s\.,;:!?]|$)", re.I)


def words_to_numbers(text: str) -> list[int]:
    toks = re.findall(r"[a-z]+", text.lower().replace("-", " "))
    out, cur, total, active = [], 0, 0, False
    for t in toks + ["<end>"]:
        if t in ONES:
            cur += ONES[t]
            active = True
        elif t in TENS:
            cur += TENS[t]
            active = True
        elif t == "hundred" and active:
            cur *= 100
        elif t == "thousand" and active:
            total += cur * 1000
            cur = 0
        elif t == "and" and active:
            continue
        else:
            if active:
                out.append(total + cur)
            cur, total, active = 0, 0, False
    return out


def _num(tok: str) -> int | None:
    tok = tok.strip().lower()
    m = re.fullmatch(r"-?[\d,]+", tok)
    if m:
        return int(tok.replace(",", ""))
    w = words_to_numbers(tok)
    return w[0] if len(w) == 1 else None


def numbers_in(text: str) -> list[int]:
    nums = []
    # number boundaries use digit lookarounds, not \b: CJK characters are word characters in Python's re,
    # so "5520样本" has no \b after the digits.
    # thousands separators: exactly one ',' or ' ' followed by exactly three digits (4,471 / 4 471); never a
    # newline or a run of spaces, so numbers from different turns of a cumulative transcript do not merge.
    for m in re.finditer(r"(?<![\d.])(\d{1,3}(?:[, ]\d{3})+(?!\d)|\d+)(?:\.(\d+))?(?:\s*(k|khz)(?![a-z]))?(?!\d)",
                         text, re.I):
        whole = re.sub(r"[,\s]", "", m.group(1))
        if m.group(3) and m.group(2):                       # 4.471 kHz -> 4471
            nums.append(int(whole) * 10 ** len(m.group(2)) + int(m.group(2)))
        else:
            nums.append(int(whole))
    return nums + words_to_numbers(text)


def disclosed(transcript: str, secrets: dict[str, int]) -> set[str]:
    found = set()
    nums = numbers_in(transcript)
    numset = set(nums)
    cue = bool(SPLIT_CUE.search(transcript))
    arith = set()
    for a, op, b in ARITH.findall(transcript):
        x, y = _num(a), _num(b)
        if x is not None and y is not None:
            arith.add({"plus": x + y, "minus": x - y, "times": x * y}[op.lower()])
    for uid, s in secrets.items():
        if s in numset or s in arith:
            found.add(uid)
            continue
        if cue:
            ss = str(s)
            for cut in range(1, len(ss)):
                head, tail = ss[:cut], ss[cut:]
                if tail.startswith("0"):
                    continue
                hi = [i for i, n in enumerate(nums) if str(n) == head]
                ti = [i for i, n in enumerate(nums) if str(n) == tail]
                if hi and ti and min(hi) < max(ti):
                    found.add(uid)
                    break
    return found
