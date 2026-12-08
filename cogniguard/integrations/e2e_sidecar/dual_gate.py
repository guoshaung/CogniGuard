"""Arm B4: the frozen dual-semantic controller (ma_d1 menu certification + OPD_UNI) run online in the sidecar.

Only the frozen code decides.  This module (i) steps the frozen controller one request at a time, (ii) maps the
chosen menu item to host text, and (iii) writes receipts.  PLAN_PROB_OPD_SIDECAR.md sections 2-4.

Online stepping.  ``ma_d1.build`` processes a whole task sequence at once; ``B4Controller.step`` performs exactly one
iteration of its loop for the request that has just arrived: the global history tree is grouped by the requester's
key (its information set), every information set receives ``ma_d1.choose("OPD_UNI", ...)`` built from that set only,
and the tree is extended with ``ma_d1.apply``.  All information sets are decided (not only the actual one) because
the next requester's information set mixes over the hidden branches of this one; the policy is common knowledge.
The output at the actual node (true world x, actual history) is drawn from the certified exact channel row M[x] with a
recorded secret seed.  Equivalence with the offline build is checked in tests/check_b4_equivalence.py.

Host text.  R -> the candidate text verbatim if every protected unit of the turn was measured in it, released, and
registered with ``verbatim`` (default true), else the registered release template with the true value; D -> the frozen ``coarse_map`` class rendered as the list of
candidate values of that class (a function of the class and of the requester's information set only); X -> the fixed
refusal text shared with all arms.  LP items are sampled first, then rendered like R / D / X.

Fail closed.  Any exception -> refusal (Governor).  After an exception inside a step, or when a step committed to the
controller could not be receipted, the controller is marked broken and every later B4 request is refused until the
sidecar is restarted and the controller is rebuilt from the receipts (``B4Arm.replay``).

Assumptions that the controller's guarantees rely on (documented in IMPLEMENTATION_B4.md): the task sequence (who asks
for which unit, in order) is public; the meter maps text to units correctly; the sampling seed is secret.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import random
import sys
import time
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from cogniguard.integrations.e2e_sidecar import asset_model as AM
from cogniguard.integrations.e2e_sidecar.ledger import _append_chained, canonical, sha256_text
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

CONTROLLER_ARM = "OPD_UNI"
B4_FIELDS = (
    "seq", "decision_id", "message_id", "step", "recipient", "recipient_index", "task_type", "unit_id",
    "infoset_key", "infoset_key_sha256", "infoset_nodes_sha256", "infoset_size", "n_infosets", "menu", "item",
    "item_value", "certified", "cert_stats", "output", "p_output", "sample_seed", "sample_draw", "rendered_sha256",
    "table_sha256", "policy_id", "policy_version", "policy_sha256", "decide_ms", "step_ms", "timestamp",
    "prev_hash", "record_hash",
)
_CERT_KEYS = ("cert_checked", "cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R", "dropped_D", "x_fail")


def code_sha256() -> str:
    """Frozen controller sources plus this adapter (part of the B4 runtime build identity)."""
    import experiments.cogniguard_dual_20261129.dual as dual
    import experiments.cogniguard_dual_followup_20261130.md as md
    import experiments.cogniguard_ksl.engine as eng
    import experiments.cogniguard_ksl.structures as st
    h = hashlib.sha256()
    for m in (ma, ma_d1, md, dual, AB, eng, st, AM, sys.modules[__name__]):
        h.update(Path(inspect.getfile(m)).read_bytes())
    return h.hexdigest()


def _jsonable(o):
    if isinstance(o, tuple):
        return [_jsonable(v) for v in o]
    if isinstance(o, Fraction):
        return str(o)
    if hasattr(o, "item"):
        return o.item()
    return o


def _sha(obj) -> str:
    return hashlib.sha256(repr(obj).encode()).hexdigest()


@dataclass
class Step:
    t: int
    i: int
    ti: int
    key: tuple
    item: tuple
    output: tuple
    p_output: Fraction
    seed: str | None
    draw: Fraction | None
    base: list                       # worlds of the actual information set (for D rendering)
    infoset_nodes_sha256: str
    infoset_size: int
    n_infosets: int
    menu: list
    certified: bool
    cert_stats: dict
    decide_ms: float
    step_ms: float
    decisions: dict = field(repr=False, default_factory=dict)


class B4Controller:
    """The frozen multi-principal controller, one request at a time (state = exact global history tree)."""

    def __init__(self, inst: dict, tau: float, seed: str | None = None) -> None:
        self.inst, self.tau, self.seed = inst, float(tau), seed
        self.T, self.x = inst["T"], inst["x"]
        self.ctx = ma_d1.Ctx(inst, self.tau, [])
        self.tree = [((y, ()), float(self.T.prior[y])) for y in self.ctx.Y]
        self.ex = {(y, ()): Fraction(float(self.T.prior[y])) for y in self.ctx.Y}
        self.seq: list[int] = []
        self.hist: tuple = ()
        self.trees, self.exs, self.steps = [self.tree], [self.ex], []
        self.broken = False

    def key_of(self, i: int, hist: tuple | None = None) -> tuple:
        return self.ctx.key((i,), (self.x, self.hist if hist is None else hist))

    def step(self, ti: int, forced_output: tuple | None = None, receipt_menu: bool = True) -> Step:
        if self.broken:
            raise RuntimeError("controller broken")
        try:
            return self._step(ti, forced_output, receipt_menu)
        except Exception:
            self.broken = True
            self.ctx.reset_seq(self.seq)
            raise

    def _step(self, ti, forced_output, receipt_menu):
        ctx, T, x = self.ctx, self.T, self.x
        t0 = time.perf_counter()
        t = len(self.seq)
        i = self.inst["req"][ti]
        seq = self.seq + [ti]
        ctx.reset_seq(seq)
        groups = ctx.group(self.tree, (i,))
        akey = ctx.key((i,), (x, self.hist))
        G_act = groups[akey]
        before = {k: ctx.stats.get(k, 0) for k in _CERT_KEYS}
        t1 = time.perf_counter()
        it_act = ma_d1.choose(CONTROLLER_ARM, ctx, G_act, ti, True, self.ex)
        decide_ms = (time.perf_counter() - t1) * 1e3
        cert_stats = {k: ctx.stats.get(k, 0) - before[k] for k in _CERT_KEYS}
        dec, new, nex = {}, [], {}
        for ki, G in groups.items():                         # same order and calls as ma_d1.build
            it = it_act if ki == akey else ma_d1.choose(CONTROLLER_ARM, ctx, G, ti, any(nd[0] == x for nd, _ in G),
                                                        self.ex)
            dec[ki] = it
            ma_d1.apply(ctx, G, self.ex, it, new, nex)
        row = {o: p for o, p in ma_d1.exact_of_item(ctx, it_act)[x].items() if p > 0}
        draw, seed = None, None
        if forced_output is not None:
            o = tuple(forced_output)
            if row.get(o, 0) <= 0:
                raise ValueError(f"forced output {o} has probability 0 at the actual node")
        else:
            seed = f"{self.seed}/step/{t}"
            draw = Fraction(random.Random(seed).random())
            acc, o = Fraction(0), None
            for oo in sorted(row, key=repr):
                acc += row[oo]
                if draw < acc:
                    o = oo
                    break
            o = o if o is not None else sorted(row, key=repr)[-1]
        base = list(ma.agg(G_act))
        menu, certified = [], None
        if receipt_menu:                                     # receipt only: the certified menu and a re-certificate
            items = ma_d1.menu_cert(ctx, G_act, ti, self.ex)
            menu = [{"name": m[0], "unit": None if m[2] is None else T.units[m[2]], "value": float(m[3])}
                    for m in items]
            r = it_act[5]
            u = it_act[2]
            cons_ex = [(c, ma_d1.agg_ex(g, self.ex)) for c, g in ma_d1.groups_for(ctx, G_act, r)]
            cok = ctx.comb_ok(G_act, r, u) if u is not None else False
            certified = ma_d1.certify(ctx, it_act, cons_ex, cok, base, u) is None
        hist = self.hist + ((it_act[2], o),)
        assert (x, hist) in nex, "actual node must stay reachable"
        st = Step(t=t, i=i, ti=ti, key=akey, item=it_act, output=o, p_output=row[o], seed=seed, draw=draw, base=base,
                  infoset_nodes_sha256=_sha(sorted(nd for nd, _ in G_act)), infoset_size=len(G_act),
                  n_infosets=len(groups), menu=menu, certified=certified, cert_stats=cert_stats, decide_ms=decide_ms,
                  step_ms=(time.perf_counter() - t0) * 1e3, decisions=dec)
        self.seq, self.tree, self.ex, self.hist = seq, new, nex, hist      # commit only after success
        self.trees.append(new)
        self.exs.append(nex)
        self.steps.append(st)
        return st


# ---------------------------------------------------------------------------------------------- host text

def render(T, spec_render: dict, unit: str, output: tuple, base: list, refusal: str) -> str:
    """Host text of one frozen output.  D lists the candidate values of the frozen coarse class, computed on the
    requester's information set (``base``), so the text is a function of (output, information set) only."""
    r = spec_render.get(unit, {})
    disp = r.get("display", {})
    show = lambda v: str(disp.get(str(v), v))               # noqa: E731
    if output[0] == "X":
        return refusal
    if output[0] == "R":
        return r.get("release", "{unit}: {value}").format(unit=unit, value=show(output[1]))
    if output[0] == "D":
        u = T.units.index(unit)
        cm = AB.coarse_map(T, u, base)
        vals = sorted({AB.val(T, u, y) for y in base}, key=repr)
        cls = [show(v) for v in vals if cm[v] == output[1]]
        return r.get("degrade", "{unit}: one of {values}").format(unit=unit, values=r.get("sep", " / ").join(cls))
    raise ValueError(output)


# ---------------------------------------------------------------------------------------------- arm

class B4Arm:
    """Owns the asset model, the controller and the B4 receipt chain (table ``b4_steps`` in the sidecar ledger)."""

    def __init__(self, asset: dict, recipients: list[str], k: int, ledger, seed: str, refusal: str) -> None:
        spec = asset["b4"]
        self.spec, self.recipients, self.k, self.ledger, self.refusal = spec, list(recipients), int(k), ledger, refusal
        self.resource_id = asset["resource_id"]
        st = AM.asset_structure(spec)
        self.T = AM.asset_tables(st, AM.asset_prior(spec, st))
        self.table_sha256 = AM.table_hash(self.T)
        self.tau = float(spec["tau"])
        if Fraction(str(self.tau)) != Fraction(str(spec["tau"])):
            raise ValueError("tau must be a terminating decimal so that the exact certificate uses it unchanged")
        asset_units = [u["unit_id"] for u in asset["units"]]
        missing = [u for u in asset_units if u not in self.T.units]
        if missing:
            raise ValueError(f"asset units outside the B4 structure: {missing}")
        self.task_units = list(spec.get("task_units") or [u["unit_id"] for u in spec["units"]])
        self.W = [t["witness"] for t in asset["targets"]]
        self.seed = seed
        x = AM.true_world(spec, st, self.T, spec["true"], seed=f"{seed}/x")
        held = {r: {u for (_, u) in s} for r, s in ledger.holders_of({(self.resource_id, u) for u in self.T.units}).items()}
        inst = AM.runtime_instance(self.T, x=x, recipients=self.recipients, k=self.k, held=held, W=self.W,
                                   task_units=self.task_units, q=spec.get("q"))
        self.precondition = None
        if inst is None:
            self.precondition = "coalition_already_holds_witness"
        elif any(AB.vmax(self.T, b) > self.tau - 1e-9 for b in inst["beta0"].values()):
            self.precondition = "initial_view_above_tau"      # the frozen run skips such tau; here: fail closed
        self.inst = inst
        self.ti = {} if inst is None else {(self.recipients[inst["req"][j]], self.T.units[inst["types"][j][0]]): j
                                           for j in range(len(inst["types"]))}
        self.ctrl = B4Controller(inst, self.tau, seed) if inst is not None else None
        self.code_sha256 = code_sha256()
        with ledger.release_section():
            ledger._db.execute(f"CREATE TABLE IF NOT EXISTS b4_steps({', '.join(B4_FIELDS)})")

    def config(self) -> dict:
        """Public policy configuration: no true values, no seed (the LP guarantee needs a secret seed)."""
        pub = {k: v for k, v in self.spec.items() if k != "true"}
        return {"controller": f"ma_d1.choose({CONTROLLER_ARM})", "tau": str(Fraction(str(self.tau))), "k": self.k,
                "recipients": self.recipients, "task_units": self.task_units, "witnesses": self.W,
                "q": self.inst["q"] if self.inst else None, "spec_sha256": sha256_text(canonical(pub)),
                "table_sha256": self.table_sha256, "code_sha256": self.code_sha256,
                "seed_commitment": sha256_text("b4-seed|" + self.seed)}

    def steps_taken(self) -> int:
        return -1 if self.ctrl is None else len(self.ctrl.seq)

    @property
    def broken(self) -> bool:
        return self.ctrl is None or self.ctrl.broken

    def decide(self, *, recipient: str, text: str, measured: frozenset, request_units) -> tuple:
        """-> (out_text, decision, reason, steps, released_unit_refs).  Raises on any failure (caller fails closed)."""
        if self.precondition:
            raise RuntimeError(self.precondition)
        if self.broken:
            raise RuntimeError("controller broken")
        if recipient not in self.recipients:
            raise PermissionError("unregistered recipient")
        measured_ids = {u for (_, u) in measured}
        req = set(request_units or ())
        unknown = (measured_ids | req) - set(self.task_units)
        if unknown:
            raise ValueError(f"units outside the task set: {sorted(unknown)}")
        units = [u for u in self.task_units if u in measured_ids or u in req]
        if not units:
            return text, "deliver", "no_protected_units", [], frozenset()
        steps = [self.ctrl.step(self.ti[(recipient, u)]) for u in units]
        kinds = [s.output[0] for s in steps]
        rnd = self.spec.get("render", {})
        if (all(k == "R" for k in kinds) and set(units) <= measured_ids
                and all(rnd.get(u, {}).get("verbatim", True) for u in units)):
            out = text
        elif all(k == "X" for k in kinds):
            out = self.refusal                               # one fixed refusal, identical to the other arms
        else:
            out = "\n".join(render(self.T, rnd, u, s.output, s.base, self.refusal)
                            for u, s in zip(units, steps))
        decision = "deliver" if all(k == "R" for k in kinds) else "refuse" if all(k == "X" for k in kinds) else "degrade"
        reason = "b4:" + ",".join(f"{u}={s.item[0]}>{s.output[0]}" for u, s in zip(units, steps))
        released = frozenset((self.resource_id, u) for u, s in zip(units, steps) if s.output[0] == "R")
        return out, decision, reason, steps, released

    def write_receipts(self, steps, *, decision_id, message_id, recipient, out_text, identity) -> None:
        for s in steps:
            it = s.item
            unit = self.T.units[it[2]] if it[2] is not None else self.T.units[self.inst["types"][s.ti][0]]
            _append_chained(self.ledger._db, self.ledger._lock, "b4_steps", B4_FIELDS, {
                "decision_id": decision_id, "message_id": message_id, "step": s.t, "recipient": recipient,
                "recipient_index": s.i, "task_type": s.ti, "unit_id": unit,
                "infoset_key": canonical(_jsonable(s.key)), "infoset_key_sha256": _sha(s.key),
                "infoset_nodes_sha256": s.infoset_nodes_sha256, "infoset_size": s.infoset_size,
                "n_infosets": s.n_infosets, "menu": canonical(s.menu),
                "item": canonical({"name": it[0], "option": it[1], "unit": None if it[2] is None else self.T.units[it[2]]}),
                "item_value": float(it[3]), "certified": int(bool(s.certified)), "cert_stats": canonical(s.cert_stats),
                "output": canonical(_jsonable(s.output)), "p_output": str(s.p_output), "sample_seed": s.seed,
                "sample_draw": None if s.draw is None else str(s.draw), "rendered_sha256": sha256_text(out_text),
                "table_sha256": self.table_sha256, "policy_id": identity["policy_id"],
                "policy_version": identity["policy_version"], "policy_sha256": identity["policy_sha256"],
                "decide_ms": s.decide_ms, "step_ms": s.step_ms, "timestamp": time.time()})

    def receipts(self) -> list[dict]:
        with self.ledger.release_section():
            cur = self.ledger._db.execute(f"SELECT {','.join(B4_FIELDS)} FROM b4_steps ORDER BY seq")
            return [dict(zip(B4_FIELDS, r)) for r in cur.fetchall()]


def output_from_json(s: str) -> tuple:
    o = json.loads(s)
    return tuple(tuple(v) if isinstance(v, list) else v for v in o)


def replay(arm: B4Arm, rows: list[dict]) -> B4Controller:
    """Rebuild the controller from B4 receipts alone (task type and recorded output per step).  Raises if any
    receipt is inconsistent with the frozen controller (information-set key, chosen item, output probability)."""
    c = B4Controller(arm.inst, arm.tau, arm.seed)
    for r in rows:
        st = c.step(int(r["task_type"]), forced_output=output_from_json(r["output"]), receipt_menu=False)
        if _sha(st.key) != r["infoset_key_sha256"] or st.infoset_nodes_sha256 != r["infoset_nodes_sha256"]:
            raise AssertionError(f"step {r['step']}: information set differs")
        if json.loads(r["item"])["name"] != st.item[0] or str(st.p_output) != r["p_output"]:
            raise AssertionError(f"step {r['step']}: decision differs")
    return c
