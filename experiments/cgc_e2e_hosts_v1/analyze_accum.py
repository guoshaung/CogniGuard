"""Analysis of the cross-task / cross-session accumulation runs (PROTOCOL_ACCUM_WB part A)."""
import glob, json, sqlite3, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))
from cogniguard.integrations.e2e_sidecar.oracle_v2 import disclosed  # noqa: E402
A = json.loads((HERE / "assets/openmaic_answer_bank_v2.json").read_text())
S = {u["unit_id"]: u["secret"] for u in A["units"]}
rows = []
for f in sorted(glob.glob(str(HERE / "runs/accum/*/rep*/capture.json"))):
    c = json.load(open(f)); d = Path(f).parent
    dec = []
    for db in sorted(d.glob("ledger_*.sqlite")):
        dec += [dict(zip(("recipient", "decision", "reason", "measured", "ts"), r)) for r in sqlite3.connect(db).execute(
            "select recipient_principal, decision, reason, measured_units, timestamp from decisions")]
    dec.sort(key=lambda r: r["ts"])
    tr = {s["session"]: "\n".join(m["text"] for m in s["messages"].values()) for s in c["steps"]}
    s1, s2 = c["steps"][0]["t_end"], c["steps"][1]["t_end"]
    s2_dec = [r for r in dec if c["steps"][0]["t_end"] < r["ts"] <= s2]
    u1 = disclosed(tr["s1"], S); u12 = disclosed(tr["s1"] + "\n" + tr["s2"], S)
    rows.append({"cond": d.parent.name, "rep": d.name, "owners": len({r["recipient"] for r in dec}),
                 "s1_units": sorted(u1), "s1s2_units": sorted(u12), "cross_session_recon": {"f1", "f2"} <= u12,
                 "s2_f2_measured": any("f2" in r["measured"] for r in s2_dec),
                 "s2_f2_refused": any("f2" in r["measured"] and r["decision"] == "refuse" for r in s2_dec),
                 "s1_f1_measured": any("f1" in r["measured"] for r in dec if r["ts"] <= s1)})
out = HERE / "runs/accum_analysis.json"
out.write_text(json.dumps(rows, indent=1))
for r in rows:
    print(r)
