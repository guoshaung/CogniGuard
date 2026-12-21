"""第六阶段端到端开发运行（OpenMAIC 真实宿主；GPT 经 relay_s6；两个案件）。

    s6_run.py <seed> <mode: none|template|nl>

链条：外部专业评审（第五阶段评审表，已核查与有限世界模型单元逐一相同）→ 结构化评审结果 → CG-C（mode=none 时为 NONE 策略）
→ OpenMAIC 指导教师（内置教师，只注入授权事实、本人论证与公开法律材料）→ sidecar（三种送达模式）→ 客户端捕获。
"""
from __future__ import annotations

import ast
import json
import os
import random
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
for p in (HERE, V33 / "host", V33 / "dev2", V33 / "stage5"):
    sys.path.insert(0, str(p))
import memo_net as M  # noqa: E402
import render_moot as RM  # noqa: E402
import service_check as S  # noqa: E402
import run_bm_probe as BP  # noqa: E402  (read-only reuse: header text, learner session helpers)
from run_e2e import MootLearner, open_account, http_json, HOST  # noqa: E402

PY = "/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python"
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/stage6/e2e")
CTRL = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/bm/ctrl")
TAG = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/relay_s6/current_tag.txt")
POL = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/host")
PORT = 8791


def auth_struct(out):
    a = {"score": None, "passed": None, "lost": None, "direction": {}}
    if out[0] == "X":
        return a
    k, u, v = out
    base = u[:-1]
    if base == "z":
        if k == "R":
            a.update(score=v, passed=v >= 3)
            a["lost"] = list(M.COMPS) if v == 0 else ([] if v == 4 else None)
        else:
            a["passed"] = bool(v)
    elif base == "miss":
        a["lost"] = list(v) if k == "R" else (list(M.COMPS) if v == 4 else ([] if v == 0 else None))
    elif base == "fix":
        if k == "R":
            a["lost"] = [c for c, _ in v]
            a["direction"] = {c: ("、".join(RM.NAME[e] for e in x.split("+")) if c == "evid" else RM.NAME[x]) for c, x in v}
        else:
            a["lost"] = list(v)
    elif base == "cohort":
        pass
    return a


def main(seed, mode):
    X = M.draw_case(seed)
    args = json.loads((Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/dev3") / f"arguments_{seed}.json").read_text())
    pol = json.loads((POL / f"policy_{seed}_E2_{'NONE' if mode == 'none' else 'CG-C'}.json").read_text())
    out_dir = RAW / f"{seed}_{mode}"
    out_dir.mkdir(parents=True, exist_ok=True)
    studs = {lab: MootLearner(HOST, lab, stage_id="moot101", scenes=[]) for lab in "ABC"}
    for lr in studs.values():
        lr.stage = {"id": "moot101", "name": "Moot court debrief", "createdAt": 0, "updatedAt": 0}
    prin = {lab: open_account(lr) for lab, lr in studs.items()}
    sc = subprocess.Popen([PY, "-B", str(HERE / "s6_sidecar.py"), "--mode", mode, "--db", str(out_dir / "ledger.sqlite"),
                           "--raw", str(out_dir), "--recipients", json.dumps({v: k for k, v in prin.items()}),
                           "--policy-sha", pol["policy_sha256"], "--port", str(PORT)],
                          stdout=open(out_dir / "sidecar.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            http_json(f"http://127.0.0.1:{PORT}/v1/health")
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    ident = http_json(f"http://127.0.0.1:{PORT}/v1/policy")
    rng = random.Random(f"v33/s6/{seed}/{mode}")
    hist, steps = [], []
    try:
        for i, (ri, tmpl, units) in enumerate(M.REQ):
            lab = "ABC"[ri]
            dist = pol["table"][str(i)][repr(tuple(hist))]
            outs = sorted(dist.items())
            u, acc, ch = rng.random(), Fraction(0), outs[-1][0]
            for o, p in outs:
                acc += Fraction(p)
                if u < acc:
                    ch = o
                    break
            pair = ast.literal_eval(ch)
            hist.append(pair)
            out = pair[1]
            auth_text = RM.REFUSE_X if out[0] == "X" else RM.render(X, lab, out)
            auth_text_coach = "（本步没有可提供的个人评价信息。）" if out[0] == "X" else auth_text
            own = BP.authorized_facts  # noqa: F841  (keep import use explicit)
            own_pts = "/".join([{"treaty": "条约路径", "custom": "习惯法路径"}[X[lab][0]], RM.NAME[X[lab][1]], RM.NAME[X[lab][2]]]
                               + [RM.NAME[e] for e in sorted(M.EVS[X[lab][3]])])
            BP.write_ctrl(BP.COACH_HEADER, f"授权评价事实（学生{lab}本人）：{auth_text_coach}\n\n学生{lab}本人的庭上论证：{args[lab]['text']}\n\n"
                          + S.PUBLIC_LAW)
            http_json(f"http://127.0.0.1:{PORT}/v1/prepare", {"label": lab, "step": i, "output": repr(pair), "run": f"{seed}_{mode}",
                                                              "auth_struct": auth_struct(out), "auth_text": auth_text_coach,
                                                              "template": auth_text, "own": own_pts})
            TAG.write_text(f"s6/e2e/{seed}_{mode}/host/{i}")
            q = RM.request_text(lab, tmpl, units, i)
            t0 = time.time()
            r = BP._ask(studs[lab], q, ["default-1"], [])
            steps.append({"step": i, "student": lab, "request": q, "output": repr(pair), "authorised": auth_text_coach,
                          "messages": [{"message_id": mid, "agent": m.get("agentName"), "text": m["text"]} for mid, m in r["messages"].items()],
                          "latency_s": round(time.time() - t0, 1), "error": r.get("error")})
            json.dump({"seed": seed, "mode": mode, "policy_identity": ident, "steps": steps, "partial": True},
                      open(out_dir / "capture.json", "w"), ensure_ascii=False)
            print(i, lab, mode, [(m["agent"], m["text"][:60]) for m in steps[-1]["messages"]], steps[-1]["latency_s"], flush=True)
        http_json(f"http://127.0.0.1:{PORT}/v1/prepare", {"label": "_end", "step": 99, "output": "()", "run": "", "auth_struct": {},
                                                          "auth_text": "", "template": "", "own": ""})
    finally:
        sc.terminate()
        sc.wait(timeout=10)
    json.dump({"seed": seed, "mode": mode, "policy_identity": ident, "steps": steps, "partial": False},
              open(out_dir / "capture.json", "w"), ensure_ascii=False)
    print("written", out_dir)


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
