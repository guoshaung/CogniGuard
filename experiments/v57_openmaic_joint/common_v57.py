"""V57 shared: public record of an instance (for rendering), answer keys, exact tree weights.  No model call.
The trees come from the local stage files (V57_RUN_DIR/stage0/<stage>_q*.pkl.gz, written by stage0_v57.unit)."""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import os
import pickle
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_v57 as G7  # noqa: E402
import render_v55 as RD  # noqa: E402  (verbatim copy of the V55 template module)

RUN = Path(os.environ["V57_RUN_DIR"]).expanduser()
S0 = "stage0_v2"
ONLINE = ("NONE", "J2|IMM", "B4mix-same", "CG-C", "R-CG-C")
ASSET = ("T1", "T2", "BEH")


def enc(x):
    return [enc(e) for e in x] if isinstance(x, (tuple, list)) else x


def canon(x):
    return json.dumps(enc(x), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def own(h, r):
    return tuple(o for (rr, o) in h if rr == r)


class Inst:
    def __init__(self, f):
        with gzip.open(f, "rb") as g:
            d = pickle.load(g)
        self.d, self.q, self.i = d, d["q"], d["i"]
        self.id = f"q{self.q}_{self.i}"
        stage = Path(f).name.split("_")[0]
        inst, a, dr, worlds = G7.instance(self.q, self.i, stage)
        I = inst.I
        fam = list(a.progs)
        self.lab = [{"T1": w["th"][0], "T2": w["th"][1], "BEH": repr(a.behaviour_class(w["th"], fam)), "S": I.sec[y]}
                    for y, w in enumerate(worlds)]
        self.prior = {y: F(I.prior[y]) for y in range(len(worlds))}
        tot = sum(dr["train_counts"].values())
        self.beh = {f"{w['th'][0]}|{w['th'][1]}": self.lab[y]["BEH"] for y, w in enumerate(worlds)}
        self.rec = {"tests": [[t, a.cat[t]] for t in a.tests], "pool": list(dr["pool"]), "public_tests": list(a.public),
                    "members": {"A": dr["progA"], "B": dr["progB"], "D": dr["others"][0], "E": dr["others"][1]},
                    "support": [{"vec": v, "prior": str(F(dr["train_counts"][v], tot))} for v in dr["support"]],
                    "beh_of_pair": self.beh}
        self.val = I.val
        self.req = [{"r": r["r"], "template": r["template"], "text": r["text"], "options": list(r["options"])}
                    for r in inst.meta["requests"]]
        assert [(r["r"], r["template"]) for r in self.req] == [tuple(x) for x in d["seq"]]
        self.steps = {r: [t for t, x in enumerate(self.req) if x["r"] == r] for r in (0, 1)}
        self.trees = d["trees"]

    def text_of(self, o):
        return RD.template(self.rec, enc(o))

    def keys(self):
        """{(r, own earlier outputs, o)}: part (a) every online method's tree, part (b) B4mix-same at CG-C's states."""
        ks = set()
        for m in ONLINE:
            for t in range(len(self.req)):
                r = self.req[t]["r"]
                for (_, h), w in self.trees[m][t + 1].items():
                    if w:
                        ks.add((r, own(h[:-1], r), h[-1][1]))
        for x in self.d["rows"]:
            for o, p in x["b4_dist"].items():
                if p:
                    ks.add((x["r"], tuple(oo for _, oo in x["own"]), o))
        return sorted(ks, key=lambda k: (len(k[1]), k[0], canon(k)))

    def question(self, r, n):
        return self.req[self.steps[r][n]]

    def terminal(self, methods=ONLINE):
        out = {}
        for m in methods:
            for (y, h), w in self.trees[m][-1].items():
                if w:
                    out.setdefault(h, defaultdict(lambda: defaultdict(F)))[m][y] += w
        return out


def load(stage="dev"):
    fs = sorted(glob.glob(str(RUN / S0 / f"{stage}_q*.pkl.gz")))
    return sorted((Inst(f) for f in fs), key=lambda d: (d.q, d.i))
