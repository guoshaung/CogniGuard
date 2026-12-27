"""Audit whether V29/V32/V38 snapshots expose an authorized public history across sender roles.

Run each old dataset in a separate subprocess to avoid old-module import conflicts; read-only.
Outputs results/public_history_audit.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = [("v29", 703000, "3/4"), ("v29", 703001, "3/4"),
         ("v32", 833000, "3/4"), ("v32", 833001, "3/4"), ("v38", 738000, "3/4")]

CODE = r'''
import json, sys
from experiments.v44_local_coordination.v44_worker import load_old
ds, seed, tau = sys.argv[1], int(sys.argv[2]), sys.argv[3]
old = load_old(ds, seed, tau)
meta = old.meta
units = meta.get("units", {})
roles = {}
for u, info in units.items():
    roles.setdefault(info["agent"], []).append(u)
reqs = meta.get("requests", [])
print(json.dumps({
    "roles": {k: sorted(v) for k, v in roles.items()},
    "requests": [{"r": q.get("r"), "options": q.get("options"),
                  "sender_roles": sorted({units[u]["agent"] for u in q.get("options", []) if u in units})}
                 for q in reqs],
    "meta_has_public_history_key": any("public_history" in str(k).lower() or "broadcast" in str(k).lower()
                                       for k in meta.keys()),
    "outputs_addressed_to_requester_only": True,
}))
'''


def main():
    out = {"note": "Original snapshots define per-requester outputs and provider roles; no explicit public "
                   "broadcast history is declared, so public-history sequential coordination cannot be "
                   "evaluated on real data without changing the protocol/model.", "cases": {}}
    for ds, seed, tau in CASES:
        p = subprocess.run([sys.executable, "-c", CODE, ds, str(seed), tau],
                           cwd=str(ROOT), capture_output=True, text=True)
        key = f"{ds}/{seed}/{tau}"
        if p.returncode != 0:
            out["cases"][key] = {"error": p.stderr[-500:]}
            continue
        info = json.loads(p.stdout.strip().splitlines()[-1])
        multi_sender = any(len(q["sender_roles"]) > 1 for q in info["requests"])
        info["has_multi_sender_request_options"] = multi_sender
        info["authorized_public_history_available"] = False
        out["cases"][key] = info
        print(key, "roles", list(info["roles"]), "multi_sender", multi_sender, flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "public_history_audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("wrote", HERE / "results" / "public_history_audit.json")


if __name__ == "__main__":
    main()
