"""Map a registered runtime asset and the sidecar's recipients into the data structures the FROZEN offline
controller already accepts (PLAN_PROB_OPD_SIDECAR.md section 2).  No decision logic lives here.

  asset_structure(spec)   -> experiments.cogniguard_ksl.structures.Structure (finite worlds, secret, units)
  asset_tables(st)        -> engine.build(st) plus T.gid = engine.cell_ids(T), exactly as cogniguard_cgc3.common.table
  runtime_instance(...)   -> ``inst`` with the same keys and meaning as md.make's return value
  true_world(...)         -> index of the true world, consistent with the owner's registered values

Asset spec (the ``b4`` section of the asset JSON; all of it is registered by the asset owner before the run):
  components  [{"name", "values": [...], "weights"?: [...]}]   latent variables; worlds = their Cartesian product
  secret      [component names]   probabilistic target S (a single name gives a scalar secret, several a tuple)
  units       [{"unit_id", "observe": component, "map"?: {str(value): value}}            deterministic unit, or
               {"unit_id", "flag_of": component, "likelihood": {str(value): "p/q"}}]     noisy 0/1 observation
  nuisance    true -> worlds are multiplied by the frozen NUIS bits and the frozen decoy units are appended
  name, kind  structure name / kind (free text)

A ``flag_of`` unit is modelled exactly as a deterministic function of the world: a private noise component
``_noise_<unit_id>`` uniform on range(d) (d = common denominator of the likelihoods) is appended, and the flag is 1
iff noise < likelihood(value) * d.  Under a uniform prior this gives P(flag = 1 | value) = likelihood(value) exactly.
The candidate sets, prior and likelihoods are synthetic registrations (plan section 3.2), not estimates.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import random
from fractions import Fraction

import numpy as np

from experiments.cogniguard_ksl import engine
from experiments.cogniguard_ksl import structures as S

NOISE_PREFIX = "_noise_"


def _frac(v) -> Fraction:
    return Fraction(str(v))


def _components(spec: dict) -> list[dict]:
    """Declared components followed by one noise component per flag unit (in unit order)."""
    comps = [dict(c) for c in spec["components"]]
    names = [c["name"] for c in comps]
    if len(set(names)) != len(names):
        raise ValueError("duplicate component")
    for u in spec["units"]:
        if "flag_of" in u:
            lik = {str(k): _frac(v) for k, v in u["likelihood"].items()}
            src = next(c for c in comps if c["name"] == u["flag_of"])
            if set(lik) != {str(v) for v in src["values"]} or any(not 0 <= p <= 1 for p in lik.values()):
                raise ValueError(f"likelihood of {u['unit_id']} must cover every value of {u['flag_of']} in [0, 1]")
            d = math.lcm(*(p.denominator for p in lik.values()))
            comps.append({"name": NOISE_PREFIX + u["unit_id"], "values": list(range(d))})
    return comps


def asset_structure(spec: dict) -> S.Structure:
    comps = _components(spec)
    names = [c["name"] for c in comps]
    pos = {n: i for i, n in enumerate(names)}
    sec = [pos[n] for n in spec["secret"]]
    nuis = bool(spec.get("nuisance", False))
    prod = list(itertools.product(*(c["values"] for c in comps)))
    worlds = [(p, n) for p in prod for n in S.NUIS] if nuis else [(p,) for p in prod]
    secret = (lambda w: w[0][sec[0]]) if len(sec) == 1 else (lambda w: tuple(w[0][j] for j in sec))
    if len(sec) == len(names) and sec == list(range(len(names))):
        secret = lambda w: w[0]                              # noqa: E731  (identical to the frozen structures)
    units = {}
    for u in spec["units"]:
        uid = u["unit_id"]
        if uid in units or uid.startswith(NOISE_PREFIX):
            raise ValueError(f"bad unit id {uid}")
        if "observe" in u:
            j = pos[u["observe"]]
            if "map" in u:
                mp = {str(k): v for k, v in u["map"].items()}
                units[uid] = (lambda j, mp: lambda w: mp[str(w[0][j])])(j, mp)
            else:
                units[uid] = (lambda j: lambda w: w[0][j])(j)
        elif "flag_of" in u:
            j, z = pos[u["flag_of"]], pos[NOISE_PREFIX + uid]
            lik = {str(k): _frac(v) for k, v in u["likelihood"].items()}
            d = len(comps[z]["values"])
            units[uid] = (lambda j, z, lik, d: lambda w: int(w[0][z] < lik[str(w[0][j])] * d))(j, z, lik, d)
        else:
            raise ValueError(f"unit {uid}: need 'observe' or 'flag_of'")
    decoys = ()
    if nuis:
        units.update(S._decoys())
        decoys = ("d_room", "d_shift")
    if len(sec) == 1:
        gain = lambda g, s: float(g == s)                    # noqa: E731
    else:
        gain = S._frac
    return S.Structure(spec.get("name", "asset"), spec.get("kind", "asset"), worlds, secret, units, decoys, gain)


def asset_prior(spec: dict, st: S.Structure) -> np.ndarray | None:
    """Product prior from optional component weights; None (uniform, the engine default) if no weights given."""
    comps = _components(spec)
    if not any("weights" in c for c in comps):
        return None
    w = []
    for c in comps:
        ws = c.get("weights") or [1] * len(c["values"])
        if len(ws) != len(c["values"]):
            raise ValueError(f"weights of {c['name']}")
        w.append({v: float(x) for v, x in zip(c["values"], ws)})
    return np.array([np.prod([w[i][v] for i, v in enumerate(world[0])]) for world in st.worlds])


def asset_tables(st: S.Structure, prior=None):
    """Exactly cogniguard_cgc3.common.table: engine.build plus the cell-id table."""
    T = engine.build(st, prior)
    T.gid = engine.cell_ids(T)
    return T


def table_hash(T) -> str:
    """sha256 over everything the frozen controller reads from T (units, secret labels, prior, secret index, cells)."""
    h = hashlib.sha256()
    h.update(json.dumps({"units": list(T.units), "svals": [repr(s) for s in T.svals]}, sort_keys=True).encode())
    for arr in (np.asarray(T.prior, dtype=np.float64), np.asarray(T.sidx, dtype=np.int64),
                np.asarray(T.gid, dtype=np.int64), np.asarray(T.V1, dtype=np.float64)):
        h.update(arr.tobytes())
    return h.hexdigest()


def true_world(spec: dict, st: S.Structure, T, values: dict, seed: str) -> int:
    """The true world: every registered component value and every registered unit value must hold; among the
    worlds that agree (they differ only in private noise / nuisance) one is drawn with a recorded seed."""
    comps = _components(spec)
    pos = {c["name"]: i for i, c in enumerate(comps)}
    ok = []
    for y, w in enumerate(st.worlds):
        if T.prior[y] <= 0:
            continue
        good = True
        for k, v in values.items():
            if k in pos:
                good &= w[0][pos[k]] == v
            elif k in st.units:
                good &= st.units[k](w) == v
            else:
                raise ValueError(f"unknown registered value {k}")
        if good:
            ok.append(y)
    if not ok:
        raise ValueError("registered true values are inconsistent with the structure")
    return random.Random(seed).choice(ok)


def runtime_instance(T, *, x: int, recipients: list[str], k: int, held: dict, W, task_units, q=None):
    """``inst`` in md.make's format, built from the sidecar's recipients and ledger holdings.

    held        recipient -> iterable of unit names it already holds (the ledger's ``holders_of``; initial view K0)
    W           iterable of witnesses, each an iterable of unit names (combinatorial targets)
    task_units  one task type per (recipient, unit): types[ti] = (unit index,), req[ti] = recipient index
    q           task-type distribution used only by OPD's planning lookahead; default uniform
    Returns None in exactly md.make's case: some coalition of size <= k already holds a witness."""
    m = len(T.units)
    idx = {u: j for j, u in enumerate(T.units)}
    N = len(recipients)
    if N < 1 or len(set(recipients)) != N:
        raise ValueError("recipients")
    held0 = tuple(frozenset(idx[u] for u in held.get(r, ())) for r in recipients)
    K0 = [sum(1 << j for j in h) for h in held0]
    pairs = [(ri, idx[u]) for ri, r in enumerate(recipients) for u in task_units]
    types = [(j,) for _, j in pairs]
    req = [ri for ri, _ in pairs]
    if q is None:
        q = [1.0 / len(types)] * len(types)
    if len(q) != len(types) or abs(sum(q) - 1.0) > 1e-9:
        raise ValueError("q")
    Wi = tuple(frozenset(idx[u] for u in w) for w in W)
    views = [c for r in range(1, k + 1) for c in itertools.combinations(range(N), r)]
    beta0 = {}
    for c in views:
        km = 0
        for i in c:
            km |= K0[i]
        beta0[c] = {y: float(T.prior[y]) for y in range(len(T.prior)) if T.gid[km, y] == T.gid[km, x]}
    if any(any(w <= frozenset().union(*(held0[i] for i in c)) for w in Wi) for c in views):
        return None
    assert m == T.gid.shape[0].bit_length() - 1
    return {"T": T, "x": x, "types": types, "q": list(q), "W": Wi, "N": N, "k": k, "views": views, "beta0": beta0,
            "held0": held0, "req": req, "K0": K0}
