"""Benchmark adapter: convert an old V29/V32/V38 instance object into a V41 Instance snapshot.

This file is only used for paired comparison; engine core imports nothing from old code.
"""
from __future__ import annotations

import pickle
from fractions import Fraction as F
from pathlib import Path

from .instance import Instance


def snapshot_from_old(inst, name=None, extra_meta=None):
    I, M = inst.I, inst.M
    Y = list(I.Y)
    yid = {y: i for i, y in enumerate(Y)}
    W = len(Y)
    prior = tuple(F(I.prior[y]) for y in Y)
    sec = tuple(I.sec[y] for y in Y)
    values = {u: tuple(I.val[u][y] for y in Y) for u in I.val}
    classes = {u: tuple(I.cls[u][y] for y in Y) for u in I.cls}
    types = tuple((r, tuple(opts)) for r, opts in I.types)
    K0 = {m: tuple(I.K0[m][y] for y in Y) for m in I.K0}
    held0 = {m: frozenset(I.held0[m]) for m in I.held0}
    atoms = {a: frozenset(yid[y] for y in ys) for a, ys in M.atoms.items()}
    witnesses = tuple((tid, frozenset(ws)) for tid, ws in M.wits)
    rules = tuple((frozenset(body), head) for body, head in (M.rules or ()))
    targets = []
    for a, ys in atoms.items():
        if isinstance(a, tuple) and len(a) == 3 and a[0] == "tgt":
            targets.append((a[1], a[2], ys))
    targets.sort(key=lambda t: (repr(t[0]), repr(t[1])))
    meta = {}
    for k, v in (inst.meta or {}).items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            meta[k] = v
        else:
            meta[k] = repr(v)[:300]
    if extra_meta:
        meta.update(extra_meta)
    return Instance(
        name=name or getattr(inst, "name", "instance"),
        prior=prior, sec=sec, values=values, classes=classes, types=types,
        K0=K0, held0=held0,
        views_comb=tuple(tuple(c) for c in I.views_comb),
        views_prob=tuple(tuple(c) for c in I.views_prob),
        tau=F(I.tau), beta=F(I.beta), q=tuple(F(x) for x in I.q),
        atoms=atoms, witnesses=witnesses, rules=rules, targets=tuple(targets),
        meta=meta, k_comb=getattr(I, "k_comb", 2), k_prob=getattr(I, "k_prob", 2),
        metering=getattr(I, "metering", "frozen"), world_labels=tuple(Y),
    )


def save_snapshot(inst, path: Path, name=None, extra_meta=None):
    snap = snapshot_from_old(inst, name=name, extra_meta=extra_meta)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        pickle.dump(snap, fh)
    return snap


def load_snapshot(path: Path) -> Instance:
    with open(path, "rb") as fh:
        return pickle.load(fh)
