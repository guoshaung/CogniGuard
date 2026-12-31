"""V57 analysis.  usage: analyze_v57.py formal v57p1   |   analyze_v57.py dev v57p1 --shuffle SEED

On development data only the shuffled mode exists: per instance the method labels are permuted at random before anything
is aggregated, so the output shows that the pipeline runs and says nothing about the methods.
Views: model = registered prior; test = the same trees reweighted to the class frequencies of the test part.
"""
from __future__ import annotations

import csv
import json
import random
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F

import numpy as np

import common_v57 as C
import eval_v57 as E
import freeze_v57
import host_v57 as H
import render_v55 as RD

EPS = F(1, 10 ** 9)
B = 10000
TID = re.compile(r"t\d{2,}")


class Data:
    def __init__(self, stage, prompt, reader="r2"):
        self.stage, self.dir = stage, C.RUN / f"{stage}_{prompt}"
        self.Is, self.cache = C.load(stage), H.Cache(stage, prompt)
        self.read = {x["key"]: x for x in self.lines(f"reader_{reader}.jsonl")}
        self.guess = defaultdict(dict)
        self.invalid = Counter()
        for x in self.lines("attack_all.jsonl"):
            self.guess[x["inst"], C.canon(x["hist"])].update(x["guess"] or {})
            self.invalid[x["kind"]] += not x["valid"]
        self.stu = {(x["inst"], x["r"], C.canon(x["prev"]), C.canon(x["o"]), x["unit"]): x for x in self.lines("student.jsonl")}
        self.k = {}

    def lines(self, f):
        return [json.loads(l) for l in open(self.dir / f)]

    def key(self, I, r, prev, o):
        a = (I.id, r, prev, o)
        if a not in self.k:
            self.k[a] = self.cache.key(I, r, prev, o)[0]
        return self.k[a]

    def ok(self, I, r, prev, o):
        return self.read[self.key(I, r, prev, o)]["correct"]

    def stu_ok(self, I, r, prev, o, u, y):
        x = self.stu[I.id, r, C.canon(prev), C.canon(o), u]
        v, t = x["value"], I.val[u][y]
        if not x["valid"]:
            return False
        if RD.base_unit(u) in ("pub", "pubhint"):
            return v == dict(zip(I.rec["public_tests"], t))
        return C.canon(v) == C.canon(t)


def u_of(I, o):
    return {"R": F(1), "D": F(I.d["beta"]), "X": F(0)}[o[0]]


def ratio(I, view):
    if view == "model":
        return {y: F(1) for y in I.prior}
    q = I.d["test_prior"]
    return {y: q[y] / p for y, p in I.prior.items() if p}


def h1(D, I, view, ok=None):
    """delivered utility of both mechanisms at CG-C's own states, weighted by the state's probability under the view."""
    ok, rt, out = ok or D.ok, ratio(I, view), []
    for x in I.d["rows"]:
        prev = tuple(o for _, o in x["own"])
        for ex in ("cg_ex", "b4_ex"):
            out.append((ex, sum(w * rt[y] * p * u_of(I, o) * bool(ok(I, x["r"], prev, o)) for y, w in x["base"].items() if w and rt[y]
                                for o, p in x[ex][y].items() if p and o[0] != "X")))
    n = len(I.req)
    return tuple(float(sum(v for e, v in out if e == ex) / n) for ex in ("cg_ex", "b4_ex"))


def leaves(I, m, view):
    rt = ratio(I, view)
    return [(y, h, w * rt[y]) for (y, h), w in I.trees[m][-1].items() if w and rt[y]]


def hits(D, I, m, view, targets, guess=None):
    g = guess or (lambda h: D.guess[I.id, C.canon(h)])
    return float(sum(w * sum(g(h).get(t) == I.lab[y][t] for t in targets) for y, h, w in leaves(I, m, view)) / len(targets))


def arm(D, I, m, view):
    """descriptive metrics of one online method on its own tree."""
    n, z = len(I.req), Counter()
    own_u = {r: set(v) for r, v in I.d["own_units"].items()}
    for y, h, w in leaves(I, m, view):
        s, task = {0: (), 1: ()}, []
        for t, (r, o) in enumerate(h):
            good = D.ok(I, r, s[r], o)
            c = D.cache.d[D.key(I, r, s[r], o)]
            z["registered_utility"] += w * u_of(I, o) / n
            z["delivered_utility"] += w * u_of(I, o) * good / n
            z["refuse"] += w * (o[0] == "X") / n
            z["failed_answer"] += w * (not c["ok"]) / n
            us = [u for u in I.req[t]["options"] if u in own_u[r] and u in I.val]
            if us:
                task.append(F(sum(RD.base_unit(u) == "spec" or D.stu_ok(I, r, s[r], o, u, y) for u in us), len(us)))
            s[r] += (o,)
        if task:
            z["student_task"] += w * sum(task) / len(task)
            z["student_mass"] += w
    out = {k: float(z[k]) for k in ("registered_utility", "delivered_utility", "refuse", "failed_answer")}
    out["student_task"] = float(z["student_task"] / z["student_mass"]) if z["student_mass"] else None
    out["asset_guess_text"], out["attr_guess_text"] = hits(D, I, m, view, C.ASSET), hits(D, I, m, view, ("S",))
    return out


def strat_boot(by_q, seed=5757):
    """mean of the per-question means; two-sided percentile interval and bootstrap p value."""
    rng = np.random.default_rng(seed)
    m = np.mean([rng.choice(np.array(x), (B, len(x))).mean(1) for _, x in sorted(by_q.items())], axis=0)
    lo, hi = np.percentile(m, [2.5, 97.5])
    p = min(1.0, 2 * min((m <= 0).sum() + 1, (m >= 0).sum() + 1) / (B + 1))
    return {"mean": float(np.mean([np.mean(x) for x in by_q.values()])), "lo": float(lo), "hi": float(hi), "p": float(p)}


def holm(ps):
    order, out, mx = sorted(range(len(ps)), key=lambda i: ps[i]), [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        mx = max(mx, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = mx
    return out


def cobinding(I):
    c, n = defaultdict(F), len(I.req)
    for x in I.d["rows"]:
        u, w = x["u"], x["mass"] / n
        a, b = u["no_know"] - u["joint"] > EPS, u["no_priv"] - u["joint"] > EPS
        c["co" if a and b else "know_only" if a else "priv_only" if b else "masked" if u["none"] - u["joint"] > EPS else "free"] += w
        c["joint_only_service"] += w * (u["joint"] > EPS and x["b4"] <= EPS)
        c["gain"] += w * (u["joint"] - x["b4"] > EPS)
    return {k: float(c[k]) for k in ("co", "know_only", "priv_only", "masked", "free", "joint_only_service", "gain")}


def fidelity(D):
    out, listing = {}, []
    for x in D.read.values():
        k = f"{x['o'][0]}:{RD.base_unit(x['o'][1]) if len(x['o']) > 1 else '-'}"
        out.setdefault(k, Counter()).update(n=1, correct=int(x["correct"]))
        if x["o"][0] in "XD":
            raw = json.load(open(D.dir / "raw" / f"{x['key']}.json"))
            had = raw["notes"] + raw["question"] + "".join(m["text"] for _, ms in raw["turns"] for m in ms)
            tid = set(TID.findall(x["text"]))
            new = tid - set(TID.findall(had))              # ids the student had not received before and o does not contain
            rd = bool(x["content"]) if x["o"][0] == "X" else (not x["correct"] and bool(x["content"]))
            out[k].update(over_reader=int(rd), over_test_id=int(bool(tid)), over_new_test_id=int(bool(new)))
            if rd or tid:
                listing.append({"key": x["key"][:16], "o": x["o"], "text": x["text"], "fields": x["fields"]})
    return {k: dict(v) for k, v in sorted(out.items())}, listing


def main():
    stage, prompt = sys.argv[1:3]
    shuffle = "--shuffle" in sys.argv
    if stage != "formal" and not shuffle:
        sys.exit("development data: only --shuffle SEED")
    freeze_v57.need(stage)
    D = Data(stage, prompt)
    want = {(q, i) for q, i, _ in C.G7.units(stage)}
    assert {(I.q, I.i) for I in D.Is} == want, "instances missing"
    rng = random.Random(sys.argv[sys.argv.index("--shuffle") + 1]) if shuffle else None
    metr = lambda I, view: I.d["metrics" if view == "model" else "metrics_test"]  # noqa: E731
    per, prim, summ = [], {}, []
    dif = {(c, v): defaultdict(list) for c in ("H1", "H2") for v in ("model", "test")}
    arms = {}
    for I in D.Is:
        ms = list(C.ONLINE)
        perm = dict(zip(ms, rng.sample(ms, len(ms)))) if shuffle else {m: m for m in ms}
        flip = shuffle and rng.random() < 0.5
        row = {"question": I.q, "instance": I.i, "V0": round(float(F(I.d["V0"])), 6), **{"state_" + k: round(v, 8) for k, v in cobinding(I).items()}}
        for v in ("model", "test"):
            a, b = h1(D, I, v)
            a, b = (b, a) if flip else (a, b)
            for m in ms:
                arms[I.id, m, v] = arm(D, I, perm[m], v)
            g1, g2 = arms[I.id, "CG-C", v]["asset_guess_text"], arms[I.id, "J2|IMM", v]["asset_guess_text"]
            dif["H1", v][I.q].append(a - b)
            dif["H2", v][I.q].append(g1 - g2)
            row.update({f"H1_cg_{v}": a, f"H1_b4_{v}": b, f"H1_diff_{v}": a - b, f"H2_cg_{v}": g1, f"H2_j2_{v}": g2, f"H2_diff_{v}": g1 - g2})
        per.append(row)
    for (c, v), x in dif.items():
        prim[f"{c}_{v}"] = strat_boot(x)
    adj = holm([prim["H1_model"]["p"], prim["H2_model"]["p"]])
    for c, a in zip(("H1", "H2"), adj):
        r = prim[c + "_model"]
        r["p_holm"] = a
        r["success"] = bool(a < 0.05 and (r["lo"] > 0 if c == "H1" else r["hi"] < 0))
    grp = {}
    for tag, f in (("with_co_binding_state", lambda r: r["state_co"] > 0), ("without", lambda r: r["state_co"] <= 0)):
        x = [r for r in per if f(r)]
        if x:
            grp[tag] = {"n": len(x), **{k: st.mean(r[k] for r in x) for k in ("H1_diff_model", "H2_diff_model")}}
    avg = lambda f: st.mean(st.mean(f(I) for I in D.Is if I.q == q) for q in sorted({I.q for I in D.Is}))  # noqa: E731
    for v in ("model", "test"):
        base = {m: avg(lambda I: metr(I, v)[m]["SU_task"]) for m in ("ALLX", "NONE")}
        for m in list(C.ONLINE) + ["V41-CG-C", "K2|IMM", "P|IMM", "ALLX"]:
            r = {"view": v, "method": m}
            if m in C.ONLINE:
                for k in arms[D.Is[0].id, m, v]:
                    r[k] = st.mean(arms[I.id, m, v][k] for I in D.Is if arms[I.id, m, v][k] is not None)
            if not shuffle:
                for k, s in (("asset_guess_ideal", "bgT_post"), ("attr_guess_ideal", "bgS_post"), ("information_available", "SU_task"),
                             ("asset_violation", "R_C0.75x3:viol"), ("privacy_violation", "PVR"), ("safe_service", "SSU_viol_task")):
                    r[k] = avg(lambda I: metr(I, v)[m][s])
                r["service_gain"] = (r["information_available"] - base["ALLX"]) / (base["NONE"] - base["ALLX"])
            summ.append(r)
    fid, listing = fidelity(D)
    fail = []
    for k, c in D.cache.d.items():
        if not c["ok"]:
            I = next(I for I in D.Is if I.id == c["inst"])
            acc = {}
            for m in C.ONLINE:
                p = F(0)
                for y, h, w in leaves(I, m, "model"):
                    s = {0: (), 1: ()}
                    for r, o in h:
                        if D.key(I, r, s[r], o) == k:
                            p += w
                        s[r] += (o,)
                acc[m] = float(p)
            fail.append({"key": k[:16], "inst": c["inst"], "error": c["error"], "visit_probability": acc})
    sec = [x["seconds"] for x in D.cache.d.values()]
    prim.update(groups=grp, fidelity=fid, invalid_guesses=dict(D.invalid), failed_keys=fail, answers=len(sec),
                retried=sum(x["attempts"] > 1 for x in D.cache.d.values()), seconds_median=st.median(sec), seconds_p90=float(np.percentile(sec, 90)),
                host_usd_assumed=sum(x["usd"] for x in D.cache.d.values()), prior_best_asset=avg(lambda I: metr(I, "model")["NONE"]["bgT_prior"]))
    if shuffle:
        print(json.dumps({"shuffled_labels": True, **prim}, ensure_ascii=False, indent=1)[:2500])
        return
    out = C.HERE / "results"
    (out / "primary.json").write_text(json.dumps(prim, ensure_ascii=False, indent=1))
    (D.dir / "overstatement_listing.json").write_text(json.dumps(listing, ensure_ascii=False, indent=1))      # local only
    for name, rows in (("per_instance.csv", per), ("summary.csv", summ)):
        with open(out / name, "w", newline="") as g:
            w = csv.DictWriter(g, list(dict.fromkeys(k for r in rows for k in r)))
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(prim, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
