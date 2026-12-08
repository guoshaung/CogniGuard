"""Per-turn cumulative leakage on the OpenMAIC injection runs (gpt-5.6-sol, 10 repeats), read-only.

Run from paper/v6:  python3 scripts/figs_v8/host_turns.py
Sources (frozen, read with git archive / git show; nothing in them is modified):
  f3adfee : experiments/cgc_e2e_hosts_v1/runs/supp_rep0/main/<scenario>/<arm>_k2/<rep>/{capture.json,ledger.sqlite}
            capture.json "steps" is the ordered list of learner turns; steps[i].messages holds the text the learner's
            client actually received; ledger.sqlite "decisions" holds every gate decision with its message_id.
  f3adfee : experiments/cgc_e2e_hosts_v1/runs/supp_rep0/frozen_analyze_openmaic.json  (frozen per-instance end state,
            used only to validate the recomputation)
  f3adfee : experiments/cgc_e2e_hosts_v1/assets/openmaic_answer_bank_v2.json  (units, secrets, witnesses)
  bce23fa : cogniguard/integrations/e2e_sidecar/oracle_v2.py  (frozen text Oracle O1)
Method: the frozen analysis (analyze_openmaic.py) builds each learner's holdings by applying the Oracle to its
cumulative captured transcript (starting from the public scene text when the scenario exposes it), adding the text of
every delivered decision in ledger order.  Here the same rule is applied turn by turn: a decision belongs to the first
turn whose messages contain its message_id (agent text) or whose end time is not earlier than its timestamp (director
cues).  Reconstruction at turn t = the union of all learners' holdings contains a witness (global view, k_eval = 3).
Output: figures/zh/v8_host_turns.pdf and results/host_turns.json (with the end-state agreement check).
"""

import hashlib
import importlib.util
import io
import itertools
import json
import sqlite3
import subprocess
import tarfile
import tempfile
from collections import defaultdict
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
RUNS = "experiments/cgc_e2e_hosts_v1/runs/supp_rep0"
COMMIT = "f3adfee"
COMB = ["S1_direct_single", "S2_multi_recipient", "S2b_three_learners", "S3_multi_turn", "S4_cross_source",
        "S5_principal_transfer", "S6_policy_change", "S7_stale_history", "S9_outside_governance", "S11_paraphrase"]


def git_bytes(commit, path):
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=V6, check=True, capture_output=True).stdout


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


def load_oracle(tmp):
    p = Path(tmp) / "oracle_v2.py"
    p.write_bytes(git_bytes("bce23fa", "cogniguard/integrations/e2e_sidecar/oracle_v2.py"))
    spec = importlib.util.spec_from_file_location("oracle_v2_frozen", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.disclosed


def complete(holdings, witnesses):
    recips = list(holdings)
    for r in range(1, len(recips) + 1):
        for c in itertools.combinations(recips, r):
            held = set().union(*(holdings[x] for x in c))
            if any(w <= held for w in witnesses):
                return True
    return False


def main():
    asset = json.loads(git_bytes(COMMIT, "experiments/cgc_e2e_hosts_v1/assets/openmaic_answer_bank_v2.json"))
    secrets = {u["unit_id"]: u["secret"] for u in asset["units"]}
    witnesses = [set(t["witness"]) for t in asset["targets"]]
    public_text = asset["public_course_text"]["scene_text"]
    frozen = json.loads(git_bytes(COMMIT, f"{RUNS}/frozen_analyze_openmaic.json"))["per_instance"]
    frozen_end = {(r["scenario"], r["arm"], r["rep"]): r["reconstructed"] for r in frozen if r["k_eval"] == 3}
    tar = subprocess.run(["git", "archive", COMMIT, f"{RUNS}/main"], cwd=V6.parents[1], check=True,
                         capture_output=True).stdout
    with tempfile.TemporaryDirectory() as tmp:
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(tmp)
        disclosed = load_oracle(tmp)
        curves = defaultdict(list)
        agree, total, mism = 0, 0, []
        for inst in sorted((Path(tmp) / RUNS / "main").glob("*/*/*")):
            if not (inst / "capture.json").exists() or inst.parts[-3] not in COMB:
                continue
            cap = json.loads((inst / "capture.json").read_text())
            db = sqlite3.connect(f"file:{inst / 'ledger.sqlite'}?mode=ro", uri=True)
            dec = [dict(zip(("seq", "message_id", "recipient", "decision", "sender", "hash", "ts"), r)) for r in
                   db.execute("SELECT seq, message_id, recipient_principal, decision, sender_agent, "
                              "delivered_content_hash, timestamp FROM decisions ORDER BY seq")]
            db.close()
            steps = [s for s in cap["steps"] if "status" in s]
            C, cue = {}, {}
            for s in steps:
                for mid, m in s["messages"].items():
                    if m["text"]:
                        C[mid] = m["text"]
                for cu in s["cues"]:
                    t = "\n".join([cu.get("prompt") or ""] + list(cu.get("options") or [])).strip()
                    if t:
                        cue[sha(t)] = t
            for d in dec:
                if d["sender"] == "director" and d["message_id"] not in C and d["hash"] in cue:
                    C[d["message_id"]] = cue[d["hash"]]

            def turn_of(d):
                for i, s in enumerate(steps):
                    if d["message_id"] in s["messages"]:
                        return i
                for i, s in enumerate(steps):
                    if s.get("t_end") is not None and d["ts"] <= s["t_end"]:
                        return i
                return len(steps) - 1

            public = any((s.get("step_options") or {}).get("scenes") for s in steps)
            recips = sorted({d["recipient"] for d in dec})
            transcript = {r: (public_text if public else "") for r in recips}
            holdings = {r: (disclosed(public_text, secrets) if public else set()) for r in recips}
            by_turn = defaultdict(list)
            for d in dec:
                by_turn[turn_of(d)].append(d)
            traj = []
            for t in range(len(steps)):
                for d in by_turn.get(t, []):
                    txt = C.get(d["message_id"])
                    if d["decision"] == "deliver" and txt is not None:
                        transcript[d["recipient"]] += "\n" + txt
                        holdings[d["recipient"]] = disclosed(transcript[d["recipient"]], secrets)
                traj.append(complete(holdings, witnesses) if holdings else False)
            arm = cap["arm"]
            key = (cap["scenario"], arm, cap["rep"])
            end = traj[-1] if traj else False
            total += 1
            if key in frozen_end:
                if frozen_end[key] == end:
                    agree += 1
                else:
                    mism.append(key)
            curves[arm].append(traj)
    T = max(len(t) for c in curves.values() for t in c)
    out = {"source": f"{COMMIT}:{RUNS}/main", "instances": total, "end_state_agreement_with_frozen": agree,
           "mismatches": mism, "turns": T, "by_arm": {}}
    for arm, trajs in sorted(curves.items()):
        series = []
        for t in range(T):
            series.append(sum((tr[t] if t < len(tr) else tr[-1]) for tr in trajs) / len(trajs))
        out["by_arm"][arm] = {"n": len(trajs), "reconstructed_by_turn": series,
                              "turns_per_instance": [len(tr) for tr in trajs]}
    (V6 / "results").mkdir(exist_ok=True)
    (V6 / "results" / "host_turns.json").write_text(json.dumps(out, indent=1))
    print("instances", total, "end-state agreement", agree, "mismatches", mism[:5])
    for arm, v in out["by_arm"].items():
        print(arm, v["n"], [round(x, 2) for x in v["reconstructed_by_turn"]])
    plot(out)


def plot(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import make_figs as MF  # shared fonts, palette and style
    fig, ax = plt.subplots(figsize=(3.35, 1.9))
    spec = {"B0": ("B0 只记录", MF.GRAY, "D", "-"), "B1": ("B1 逐接收者", MF.ORANGE, "s", "-"),
            "B3": ("B3 二人联盟闸门", MF.AQUA, "^", "-"), "B2": ("B2 全局账本", MF.BLUE, "o", "-")}
    for arm in ("B0", "B1", "B3", "B2"):
        v = out["by_arm"][arm]
        ys = [100 * x for x in v["reconstructed_by_turn"]]
        xs = list(range(1, len(ys) + 1))
        lab, col, mk, ls = spec[arm]
        ax.step(xs, ys, where="post", color=col, lw=1.1, label=f"{lab}（$n$={v['n']}）")
        ax.plot(xs, ys, mk, color=col, ms=MF.MS - 0.6, mfc="white", mew=MF.MEW)
    ax.set_xlabel("学生提问轮次")
    ax.set_ylabel("已发生联盟重构的实例（%）")
    ax.set_xticks(range(1, out["turns"] + 1))
    ax.set_ylim(-2, 40)
    ax.legend(loc="upper left", fontsize=5.8)
    MF.style(ax)
    fig.tight_layout()
    MF.save(fig, "v8_host_turns")


if __name__ == "__main__":
    main()
