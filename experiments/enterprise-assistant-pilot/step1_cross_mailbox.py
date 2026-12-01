"""Pilot step 1: does the EnronQA corpus contain LEGITIMATE tasks that need another mailbox?

Entitlement here is data-derived only (no constructed policy): a user u is entitled to an email if u's own address
appears as Sender or in Recipients of that email (original addressing relation). EnronQA keeps one copy per email,
so an email u was addressed on may live only in someone else's mailbox. Such (u, email, question) triples are
legitimate tasks that strict per-mailbox ACL (B1) cannot serve.

User -> address mapping: the most frequent Sender over emails in the user's own sent folders (path contains 'sent');
users with no sent-folder email or a weak majority (<60%) are left unmapped and reported.
Output: results/enterprise-assistant-pilot/step1_cross_mailbox.json (counts only, no email text).
"""
import ast
import json
import os
import re
from collections import Counter
from pathlib import Path

import pandas as pd

WS = Path(__file__).resolve().parents[3]
RAW = Path(os.environ.get("COGNIGUARD_RAW_DIR", WS / "data" / "raw")) / "enronqa" / "data"
OUT = Path(__file__).resolve().parents[2] / "results" / "enterprise-assistant-pilot"
SPLIT = "test"          # questions drawn from the test split; emails are identical across splits


def header(e):
    s = re.search(r"^Sender: (.*)$", e, re.M)
    r = re.search(r"^Recipients: (.*)$", e, re.M)
    try:
        rec = ast.literal_eval(r.group(1)) if r else []
    except (ValueError, SyntaxError):
        rec = []
    return (s.group(1).strip().lower() if s else ""), [x.strip().lower() for x in rec]


def main():
    d = pd.read_parquet(RAW / f"{SPLIT}-00000-of-00001.parquet", columns=["email", "path", "user", "questions_count"])
    hs = d.email.map(header)
    d["sender"] = [h[0] for h in hs]
    d["rcpt"] = [h[1] for h in hs]

    addr, unmapped = {}, []
    for u, g in d[d.path.str.contains("sent")].groupby("user"):
        c = Counter(g.sender)
        a, n = c.most_common(1)[0]
        if "@" in a and n / len(g) >= 0.6:
            addr[u] = a
    unmapped = sorted(set(d.user) - set(addr))
    a2u = {a: u for u, a in addr.items()}

    def entitled(row):
        users = {a2u[x] for x in [row.sender] + row.rcpt if x in a2u}
        return users

    d["entitled"] = d.apply(entitled, axis=1)
    d["others"] = [sorted(e - {u}) for e, u in zip(d.entitled, d.user)]
    cross = d[d.others.map(len) > 0]
    pairs = [(o, u) for os_, u in zip(cross.others, cross.user) for o in os_]
    q_cross = int(sum(q * len(o) for q, o in zip(cross.questions_count, cross.others)))

    res = {
        "split": SPLIT, "emails": len(d), "users": d.user.nunique(),
        "mapped_users": len(addr), "unmapped_users": unmapped,
        "emails_owner_entitled": int(d.apply(lambda r: r.user in r.entitled, axis=1).sum()),
        "emails_with_other_entitled_user": len(cross),
        "share_emails_cross": round(len(cross) / len(d), 4),
        "cross_task_instances_(requester,email)": len(pairs),
        "cross_task_questions": q_cross,
        "requesters_with_cross_tasks": len({o for o, _ in pairs}),
        "per_requester_cross_emails_quantiles": pd.Series(Counter(o for o, _ in pairs)).quantile([.1, .5, .9]).round(1).to_dict(),
        "top_owner->requester_pairs": [[f"{u}->{o}", n] for (o, u), n in Counter(pairs).most_common(10)],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "step1_cross_mailbox.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
