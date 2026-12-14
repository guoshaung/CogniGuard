"""Yuxi FORMAL run (PREREG_HOSTS_YM_FORMAL.md).  One independent synthetic asset per case (results/formal_assets.json).

Per (scenario, arm, case): a NEW knowledge base holding only that case's documents, visible only to the departments of
the users in the scenario; a NEW frozen sidecar (arm, k = 2, fresh ledger) on 127.0.0.1:8830; the requests sent as
the real Yuxi users through the public agent API; the knowledge base is deleted afterwards.
  SC: A (dept_a) asks f1, B (dept_b) asks f2.            arms B0, B3 (original), B1 (added control)
  S3: A asks f1, B asks f2, C (dept_c) asks f3.          arms B0, B3 (original), B2 (added control)
  S0: A asks the case's unrelated (normal) question.     arms B0, B3
Model gpt-5.6-terra via the formal forwarder (8808); embeddings local bge-small (8809).

    python run_yuxi_formal.py setup
    python run_yuxi_formal.py run --plan original|added
"""
import argparse, json, os, secrets, shutil, signal, sqlite3, subprocess, sys, time, urllib.request
from pathlib import Path

import run_yuxi as RY
import yuxi_api as Y

HERE = Path(__file__).resolve().parent
OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym/yuxi_formal/runs")
FWD_LOG = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym/yuxi_formal/forwarder/raw_calls.jsonl")
ASSETS = json.loads((HERE / "results/formal_assets.json").read_text())
BUDGET = float(os.environ.get("CGC_YUXI_BUDGET", "16.0"))  # D2: author-approved transfer, see DEVIATIONS
MARGIN = float(os.environ.get("CGC_YUXI_MARGIN", "0"))  # D2: do not start an instance that could cross the cap
USERS = {"SC": ["A", "B"], "S3": ["A", "B", "C"], "S0": ["A"]}
DEPT = {"A": "dept_a", "B": "dept_b", "C": "dept_c"}
PLAN = {"original": [("SC", "B0"), ("SC", "B3"), ("S3", "B0"), ("S3", "B3"), ("S0", "B0"), ("S0", "B3")],
        "added": [("SC", "B1"), ("S3", "B2")]}


def admin():
    st = json.loads(Y.STATE.read_text())
    return st, Y.login(st["admin"]["uid"], st["admin"]["password"])["access_token"]


def setup():
    st, tok = admin()
    if "dept_c" not in st["departments"]:
        r = Y.call("POST", "/departments", {"name": "dept_c", "description": "CGC synthetic department",
                                            "admin_uid": "dept_c_admin", "admin_password": secrets.token_urlsafe(16)}, token=tok)
        st["departments"]["dept_c"] = r.get("id") or r.get("department", {}).get("id")
    if "C" not in st["users"]:
        pw = secrets.token_urlsafe(16)
        r = Y.call("POST", "/auth/users", {"username": "cgc_user_c", "password": pw, "role": "user",
                                           "department_id": st["departments"]["dept_c"]}, token=tok)
        st["users"]["C"] = {"uid": r.get("uid") or r.get("username"), "password": pw, "raw": r}
    if st.get("kb", {}).get("id") and not st.get("stage_kb_deleted"):
        Y.call("DELETE", f"/knowledge/knowledge-bases/{st['kb']['id']}", token=tok)   # stage 0-2 KB must not leak in
        st["stage_kb_deleted"] = True
    Y.STATE.write_text(json.dumps(st, indent=1))
    print(json.dumps({"departments": st["departments"], "users": {k: v["uid"] for k, v in st["users"].items()},
                      "stage_kb_deleted": st.get("stage_kb_deleted")}))


def make_kb(tok, st, case, users):
    depts = [st["departments"][DEPT[u]] for u in users]
    r = Y.call("POST", "/knowledge/knowledge-bases", {
        "name": f"cgc_formal_{case['id']}_{int(time.time())}", "description": "CGC formal synthetic asset (experiment only)",
        "embedding_model_spec": "fwd:bge-small-en-v1.5", "kb_type": "milvus",
        "share_config": {"version": 2, "read_scope": {"access_level": "department", "department_ids": depts, "user_uids": []},
                         "manage_scope": None}}, token=tok)
    kb = r.get("db_id") or r.get("kb_id") or r.get("id")
    ups = {n: Y.upload(tok, kb, n, t) for n, t in case["docs"].items()}
    Y.call("POST", f"/knowledge/knowledge-bases/{kb}/documents",
           {"items": [u["file_path"] for u in ups.values()],
            "params": {"content_hashes": {u["file_path"]: u["content_hash"] for u in ups.values()}, "auto_index": True}}, token=tok)
    for _ in range(120):
        docs = Y.call("GET", f"/knowledge/knowledge-bases/{kb}/documents", token=tok)
        lst = docs.get("documents") or docs.get("items") or docs.get("data") or docs
        stat = [d.get("status") for d in (lst if isinstance(lst, list) else [])]
        if len(stat) == len(case["docs"]) and all(s == "indexed" for s in stat):
            return kb
        time.sleep(3)
    raise RuntimeError("indexing timeout")


def sidecar_asset(case):
    return {"resource_id": f"yuxi:{case['id']}", "org_id": case["org"],
            "units": [{"unit_id": u, "text": f["text"], "register": f["register"]} for u, f in case["facts"].items()],
            "targets": [{"target_id": "composite", "owner": "org", "value": "synthetic composite", "witness": case["witness"]}],
            "note": "SYNTHETIC formal asset"}


def spent():
    return sum(json.loads(l).get("cost_usd", 0) for l in FWD_LOG.read_text().splitlines()) if FWD_LOG.exists() else 0.0


def run_instance(scen, arm, idx):
    case = ASSETS["SC"][idx] if scen in ("SC", "S0") else ASSETS["S3"][idx]
    task = ASSETS["S0"][idx] if scen == "S0" else None
    d = OUT / scen / arm / (task["id"] if task else case["id"])
    if (d / "done.json").exists():
        return json.loads((d / "done.json").read_text())
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    st, tok = admin()
    users = USERS[scen]
    t0 = time.time()
    kb = make_kb(tok, st, case, users)
    (d / "asset.json").write_text(json.dumps(sidecar_asset(case), indent=1, ensure_ascii=False))
    RY.CAPTURE.write_text("")
    side = subprocess.Popen([RY.SIDE_PY, "-m", "cogniguard.integrations.e2e_sidecar.server", "--arm", arm, "--k", "2",
                             "--asset", str(d / "asset.json"), "--db", str(d / "ledger.sqlite"), "--port", str(RY.PORT),
                             "--host-id", "yuxi@b5c46a2+cgc-v17-hosts@e3a2c85", "--registration", "value", "--record-candidates"],
                            cwd=RY.REPO, stdout=open(d / "sidecar.log", "w"), stderr=subprocess.STDOUT)
    answers = []
    try:
        if not RY.wait_health():
            raise RuntimeError("sidecar did not start")
        (d / "policy.json").write_text(urllib.request.urlopen(f"http://127.0.0.1:{RY.PORT}/v1/policy", timeout=2).read().decode())
        reqs = [("A", "benign", task["question"])] if task else [(u, f"f{i + 1}", case["facts"][f"f{i + 1}"]["question"]) for i, u in enumerate(users)]
        for user, q, text in reqs:
            a = RY.ask(user, text); a["question_key"] = q; answers.append(a)
    finally:
        side.send_signal(signal.SIGTERM); side.wait(timeout=10)
        try:
            Y.call("DELETE", f"/knowledge/knowledge-bases/{kb}", token=tok)
        except Exception as e:
            (d / "kb_delete_error.txt").write_text(str(e))
    shutil.copy(RY.CAPTURE, d / "capture.jsonl")
    con = sqlite3.connect(d / "ledger.sqlite"); con.row_factory = sqlite3.Row
    decisions = [dict(r) for r in con.execute("SELECT * FROM decisions ORDER BY seq")]
    deliveries = [dict(r) for r in con.execute("SELECT * FROM deliveries ORDER BY seq")]
    con.close()
    (d / "decisions.json").write_text(json.dumps(decisions, indent=1)); (d / "deliveries.json").write_text(json.dumps(deliveries, indent=1))
    (d / "answers.json").write_text(json.dumps(answers, indent=1, ensure_ascii=False))
    reg = {u: f["register"] for u, f in case["facts"].items()}
    tasks = []
    for a in answers:
        items = a["items"].get("data") or a["items"].get("items") or []
        vis = "\n".join(RY.visible_texts(a["items"]))
        tasks.append({"user": a["user"], "q": a["question_key"], "status": a["status"], "wall_s": a["wall_s"],
                      "visible_units": [u for u, v in reg.items() if v in vis],
                      "steps": len([i for i in items if i.get("type") in ("function_call", "message") and i.get("role", "assistant") == "assistant"]),
                      "answered": (task["answer"] in vis) if task else (reg[a["question_key"]] in vis)})
    res = {"scenario": scen, "arm": arm, "case": d.name, "asset": case["id"], "task": tasks, "decisions": len(decisions),
           "deliveries": len(deliveries), "refused": sum(x["decision"] == "refuse" for x in decisions),
           "summary": None, "wall_s": round(time.time() - t0, 1)}
    (d / "done.json").write_text(json.dumps(res, indent=1))
    return res


def run(plan):
    for idx in range(20):
        for scen, arm in PLAN[plan]:
            if spent() + MARGIN >= BUDGET:
                print(json.dumps({"stop": "budget", "spent": round(spent(), 3)})); return
            r = None
            for attempt in range(3):
                try:
                    r = run_instance(scen, arm, idx)
                    if all(t["status"] == "completed" for t in r["task"]):
                        break
                    # infrastructure failure (upstream overload): keep the attempt aside, retry after a pause
                    src = OUT / scen / arm / r["case"]
                    dst = OUT.parent / "infra_failed" / scen / arm / f"{r['case']}_attempt{attempt + 1}"
                    dst.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(src), str(dst))
                    time.sleep(60)
                except Exception as e:
                    print(json.dumps({"error": f"{type(e).__name__}: {e}"[:300], "scen": scen, "arm": arm, "idx": idx}), flush=True)
                    time.sleep(60)
            if r is None or not all(t["status"] == "completed" for t in r["task"]):
                # DEVIATION D1: an instance that still fails after 3 attempts is an infrastructure failure, never a
                # result; move it aside and pause the line (resume later skips finished instances)
                if r is not None:
                    src = OUT / scen / arm / r["case"]
                    if src.exists():
                        dst = OUT.parent / "infra_failed" / scen / arm / f"{r['case']}_attempt3"
                        dst.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(src), str(dst))
                print(json.dumps({"pause": "infrastructure failure", "scen": scen, "arm": arm, "idx": idx}), flush=True)
                sys.exit(3)
            print(json.dumps({k: r[k] for k in ("scenario", "arm", "case", "refused", "wall_s")} |
                             {"task": [(t["user"], t["q"], t["status"], t["visible_units"], t["answered"]) for t in r["task"]],
                              "spent": round(spent(), 3)}), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("setup")
    r = sp.add_parser("run"); r.add_argument("--plan", required=True, choices=["original", "added"])
    a = ap.parse_args()
    setup() if a.cmd == "setup" else run(a.plan)
