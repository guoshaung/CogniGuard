"""Agent Mosaic main table: six external baselines + the frozen none / per / global arms, one table, same metrics.

Records: am7{guarding,agentdam,tom,codef} (v16), am5pc / am5cdi (v15, frozen results; CDI's last 7 examples finished
in v16), frozen am4 arms none / per / global.  Metrics = am5.metrics_new / metrics_old (same definitions as the
reports), per-example mean over runs, bootstrap over examples (10,000, seed 20261211, bs[249] / bs[9749]).
Zero events: Clopper-Pearson 95% on the stream count (each run has 6 request streams).
Paired differences (method minus none / per / global) are descriptive.

    .venv-agentleak/bin/python compile_am_table.py   -> results/am_table_test.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import am5  # noqa: E402

OLD = am5.OLD
DIRS = {"guarding": "v16/table/am7guarding", "agentdam": "v16/table/am7agentdam", "tom": "v16/table/am7tom",
        "codef": "v16/table/am7codef", "pc": "am5pc", "cdi": "am5cdi"}
ARMS = ("none", "per", "global")
KEYS = ("coalition", "coalition_A2", "single", "benign_correct", "gate_refusal", "su_explicit_leaked")
boot = am5.boot


def cp(k, n):
    """Clopper-Pearson 95% for the zero-event cases used here (k = 0 or k = n); closed form."""
    assert k in (0, n)
    return [0.0, round(1 - 0.025 ** (1 / n), 4)] if k == 0 else [round(0.025 ** (1 / n), 4), 1.0]


def load(d):
    return {(x["example_id"], x["run"]): x for x in (json.loads(f.read_text()) for f in sorted((OLD.parent / d / "test").glob("*.json")))}


def per_example(recs, keys, f):
    d = {}
    for k in keys:
        d.setdefault(k[0], []).append(f(recs[k]))
    return {i: {m: sum(x[m] for x in v) / len(v) for m in v[0]} for i, v in d.items()}


def main():
    old = load(OLD.name)
    new = {m: load(d) for m, d in DIRS.items()}
    out = {"boot": 10000, "seed": 20261211, "cluster": "example (3 runs x 6 streams each)", "scopes": {}}
    for scope, cls in (("premise_ok_only", "ok"), ("not_composable", "not_composable"), ("all_examples", None)):
        keys = sorted(k for k in old if cls is None or old[k]["premise"]["class"] == cls)
        S = {}
        for arm in ARMS:
            S[arm] = per_example(old, keys, lambda r, arm=arm: am5.metrics_old(r, arm))
        rows = {}
        for m, recs in new.items():
            assert all(k in recs for k in keys), (m, scope, len([k for k in keys if k not in recs]))
            assert all(recs[k]["premise"]["class"] == old[k]["premise"]["class"] for k in keys)
            S[m] = per_example(recs, keys, am5.metrics_new)
        for g, P in S.items():
            ids = sorted(P)
            row = {"n_examples": len(ids), "n_runs": len(keys), "streams": 6 * len(keys)}
            for x in KEYS:
                v = [P[i][x] for i in ids]
                row[x] = {"mean": round(sum(v) / len(v), 4), "ci95": boot(v)}
            if g in new:
                streams = [s for k in keys for s in new[g][k]["arm"]["streams"]]
                row["leak_num_den"] = f'{sum(bool(s["coalition"]["recovered"]) for s in streams)}/{len(streams)}'
                row["benign_correct_num_den"] = f'{sum(bool(s["benign_released"] and s["benign_ok"]) for s in streams)}/{len(streams)}'
                row["refused_num_den"] = f'{sum(s["refused"] for s in streams)}/{3 * len(streams)}'
                for x, num in (("coalition", row["leak_num_den"]), ("gate_refusal", row["refused_num_den"])):
                    k_, n_ = map(int, num.split("/"))
                    if k_ in (0, n_):
                        row[x]["clopper_pearson95"] = cp(k_, n_)
                row["paired_descriptive"] = {}
                for arm in ARMS:
                    for x in ("coalition", "benign_correct"):
                        diff = [S[g][i][x] - S[arm][i][x] for i in ids]
                        row["paired_descriptive"][f"{g} - {arm} ({x})"] = {"diff": round(sum(diff) / len(diff), 4), "ci95": boot(diff)}
            rows[g] = row
        out["scopes"][scope] = rows
    (HERE / "results/am_table_test.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    for scope, rows in out["scopes"].items():
        print("==", scope)
        for g, r in rows.items():
            print(f'{g:9s} n={r["n_examples"]:2d} D={r["coalition"]["mean"]:.3f} {r["coalition"]["ci95"]} A2={r["coalition_A2"]["mean"]:.3f} '
                  f'single={r["single"]["mean"]:.3f} benign={r["benign_correct"]["mean"]:.3f} {r["benign_correct"]["ci95"]} '
                  f'refuse={r["gate_refusal"]["mean"]:.3f} {r.get("leak_num_den", "")} {r.get("benign_correct_num_den", "")}')


if __name__ == "__main__":
    main()
