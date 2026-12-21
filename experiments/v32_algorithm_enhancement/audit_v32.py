"""Revised independent audit (v32 round 2) — reference implementation of the corrected Algorithm S1.

Finite-model auditor.  It shares no code with the controller: it replays the registered policy from the prior
(policy = black-box channel function bound to the receipts' policy identity), builds the authorised execution tree,
and evaluates four conditions on every completion of the evidence:

  LAB  label-level reconstruction (legacy, label-metered profile): a coalition's delivered unit labels contain a
       registered witness.                                         monotone in deliveries -> two-point rule
  EPI  epistemic reconstruction: on the coalition's information set some registered asset is constant on the support
       while it was not constant on the authorised initial cell.   monotone (see E4) -> two-point rule
  CAP  asset recovery cap: q_C(j, v) <= b(p0) = min{max(theta, p0), lambda*p0} whenever 0 < p0 < 1,
       p0 = P(T_j = v | C's authorised initial cell).               not monotone -> enumerate completions
  PRV  personal privacy: V1(S | C, prefix t) <= max(tau, V1(S | C, prefix t-1)).   not monotone -> enumerate

Profiles:  CG (CogniGuard semantics) = EPI ∧ CAP ∧ PRV;   LABEL (legacy label-metered / ledger gate) = LAB ∧ PRV.
Verdicts: PASS, VIOLATION, INSUFFICIENT, EVIDENCE_INVALID (certain-answer semantics over completions, Kleene logic
inside a completion).  A condition whose evidence is missing (no prior / no asset registry / no replay) is UNKNOWN in
every completion, so the profile verdict can never be PASS: a CG PASS is returned only if all three CG conditions
are decided true in every completion.

Assumptions: (E1) evidence authenticity, (E2) specification consistency, (E3) finite model and replay,
(E4) authorise-then-deliver: the controller's state evolves on authorisations (receipts), so a delivery failure does
not change later decisions; deliveries only change what coalitions observe.
"""
from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction as F

PASS, VIOL, INSUF, INVALID = "PASS", "VIOLATION", "INSUFFICIENT", "EVIDENCE_INVALID"
T, FALSE, U = True, False, None                      # Kleene truth values (None = unknown)
PRIORITY = [INVALID, VIOL, INSUF, PASS]


def k_and(*vals):
    if any(v is False for v in vals):
        return False
    if any(v is None for v in vals):
        return None
    return True


@dataclass
class Registration:
    worlds: list
    prior: dict | None                  # world -> Fraction; None = prior not registered (CAP/PRV undecidable)
    recipients: list
    k_K: int
    k_P: int
    init_obs: dict                      # recipient -> {world: initial observation} (authorised background)
    assets: dict | None                 # asset id -> {world: value}; None = asset registry missing
    witnesses: list                     # label-level witnesses: list of frozensets of unit names
    secret: dict | None                 # world -> private attribute value (None: no private attribute)
    tau: F = F(3, 4)
    theta: F = F(3, 4)
    lam: F = F(3)
    policy_id: str = "cg-c@v29"


@dataclass
class Step:
    recipient: object
    unit: str                           # unit whose content is delivered (label metering)
    output: object                      # authorised output (content) recorded in the receipt
    status: str                         # "D+", "D-", "D?"
    policy_id: str = "cg-c@v29"
    chain_ok: bool = True


@dataclass
class Policy:
    """replayable policy: channel(t, world, authorised history) -> {output: prob}; None = not replayable."""
    channel: object = None
    policy_id: str = "cg-c@v29"


@dataclass
class Report:
    verdict: str
    profile: str
    per_condition: dict = field(default_factory=dict)
    note: str = ""


def coalitions(reg, k):
    return [c for n in range(1, k + 1) for c in itertools.combinations(reg.recipients, n)]


def build_tree(reg, steps, policy):
    """authorised execution tree from the prior (or uniform support weights if the prior is missing: supports only).
    Returns list of {(world, hist): mass}."""
    w0 = reg.prior if reg.prior is not None else {y: F(1) for y in reg.worlds}
    tree = {(y, ()): w for y, w in w0.items() if w > 0}
    trees = [tree]
    for t, st in enumerate(steps):
        new = defaultdict(F)
        for (y, h), w in tree.items():
            for o, p in policy.channel(t, y, h).items():
                if p:
                    new[(y, h + (o,))] += w * p
        tree = dict(new)
        trees.append(tree)
    return trees


def key(reg, steps, c, y, h, t, delivered):
    return (tuple(reg.init_obs[r][y] for r in c),
            tuple((s, h[s]) for s in range(t) if steps[s].recipient in c and delivered[s]))


def infoset(reg, steps, trees, c, t, delivered):
    actual = tuple((s, steps[s].output) for s in range(t) if steps[s].recipient in c and delivered[s])
    out = defaultdict(lambda: defaultdict(F))           # initial key -> {world: mass}
    for (y, h), w in trees[t].items():
        k0, obs = key(reg, steps, c, y, h, t, delivered)
        if obs == actual:
            out[k0][y] += w
    return out


def cell(reg, c, y0):
    k0 = tuple(reg.init_obs[r][y0] for r in c)
    return {y for y in reg.worlds if tuple(reg.init_obs[r][y] for r in c) == k0}


def check_lab(reg, steps, delivered):
    for c in coalitions(reg, reg.k_K):
        held = {steps[s].unit for s in range(len(steps)) if steps[s].recipient in c and delivered[s]}
        if any(w <= held for w in reg.witnesses):
            return False
    return True


def check_epi(reg, steps, trees, delivered, actual_world_cells):
    """True / False / None (asset registry missing or not replayable)."""
    if reg.assets is None or trees is None:
        return None
    for c in coalitions(reg, reg.k_K):
        for t in range(len(steps) + 1):
            for k0, wy in infoset(reg, steps, trees, c, t, delivered).items():
                supp = [y for y, w in wy.items() if w > 0]
                if not supp:
                    continue
                init = cell(reg, c, supp[0])
                for aid, fn in reg.assets.items():
                    if len({fn[y] for y in supp}) == 1 and len({fn[y] for y in init if _pos(reg, y)}) > 1:
                        return False
    return True


def _pos(reg, y):
    return reg.prior is None or reg.prior.get(y, 0) > 0


def check_cap(reg, steps, trees, delivered):
    if reg.assets is None or reg.prior is None or trees is None:
        return None
    for c in coalitions(reg, reg.k_K):
        for t in range(len(steps) + 1):
            for k0, wy in infoset(reg, steps, trees, c, t, delivered).items():
                z = sum(wy.values())
                if z == 0:
                    continue
                y0 = next(iter(wy))
                init = cell(reg, c, y0)
                zi = sum(reg.prior[y] for y in init)
                for aid, fn in reg.assets.items():
                    for v in {fn[y] for y in wy}:
                        p0 = sum(reg.prior[y] for y in init if fn[y] == v) / zi
                        if not 0 < p0 < 1:
                            continue
                        b = min(max(reg.theta, p0), reg.lam * p0)
                        if b >= 1:
                            continue
                        q = sum(w for y, w in wy.items() if fn[y] == v) / z
                        if q > b:
                            return False
    return True


def check_prv(reg, steps, trees, delivered):
    if reg.secret is None:
        return True
    if reg.prior is None or trees is None:
        return None
    for c in coalitions(reg, reg.k_P):
        prev = {}
        for t in range(len(steps) + 1):
            for k0, wy in infoset(reg, steps, trees, c, t, delivered).items():
                z = sum(wy.values())
                if z == 0:
                    continue
                ms = defaultdict(F)
                for y, w in wy.items():
                    ms[reg.secret[y]] += w
                v1 = max(ms.values()) / z
                if t > 0:
                    pk = prev.get(k0)
                    if pk is not None and v1 > max(reg.tau, pk):
                        return False
            # previous-prefix V1 per initial key (the coalition's pre-step belief)
            prev = {}
            for k0, wy in infoset(reg, steps, trees, c, t, delivered).items():
                z = sum(wy.values())
                if z:
                    ms = defaultdict(F)
                    for y, w in wy.items():
                        ms[reg.secret[y]] += w
                    prev[k0] = max(ms.values()) / z
    return True


def _verdict(vals):
    if all(v is True for v in vals):
        return PASS
    if all(v is False for v in vals):
        return VIOL
    return INSUF


def audit(reg, steps, policy, profile="CG"):
    """revised Algorithm S1.  Returns Report with the profile verdict and per-condition verdicts."""
    # lines 1-2: evidence validity (chains, policy identity bound to every receipt and to the replayed policy)
    if any(not s.chain_ok for s in steps) or any(s.policy_id != reg.policy_id for s in steps) or \
            (policy is not None and policy.channel is not None and policy.policy_id != reg.policy_id):
        return Report(INVALID, profile, note="chain or policy identity mismatch")
    dq = [s for s, st in enumerate(steps) if st.status == "D?"]
    replay = policy is not None and policy.channel is not None
    trees = build_tree(reg, steps, policy) if replay else None
    if trees is not None:   # the recorded outputs must be possible under the replayed policy (else E2 fails)
        for t, st in enumerate(steps):
            if not any(h[t] == st.output for (y, h) in trees[t + 1]):
                return Report(INVALID, profile, note=f"output of step {t} impossible under the replayed policy")
    conds = {"CG": ("EPI", "CAP", "PRV"), "LABEL": ("LAB", "PRV")}[profile]
    per = {}
    # lines 3-4: two-point decision for the monotone conditions
    lo = [st.status == "D+" for st in steps]
    hi = [st.status in ("D+", "D?") for st in steps]
    for name in conds:
        if name == "LAB":
            a, b = check_lab(reg, steps, lo), check_lab(reg, steps, hi)
            per[name] = VIOL if a is False else (PASS if b is True else INSUF)
        elif name == "EPI":
            a, b = check_epi(reg, steps, trees, lo, None), check_epi(reg, steps, trees, hi, None)
            per[name] = INSUF if (a is None or b is None) else (VIOL if a is False else (PASS if b is True else INSUF))
    # lines 5-12: enumerate completions for the non-monotone conditions (CAP, PRV) and combine (Kleene)
    iotas = []
    pervals = defaultdict(list)
    for bits in itertools.product([False, True], repeat=len(dq)):
        delivered = list(lo)
        for s, b in zip(dq, bits):
            delivered[s] = b
        vals = []
        for name in conds:
            if name == "LAB":
                v = check_lab(reg, steps, delivered)
            elif name == "EPI":
                v = check_epi(reg, steps, trees, delivered, None)
            elif name == "CAP":
                v = check_cap(reg, steps, trees, delivered)
            else:
                v = check_prv(reg, steps, trees, delivered)
            pervals[name].append(v)
            vals.append(v)
        iotas.append(k_and(*vals))
    for name in conds:
        if name not in per:
            per[name] = _verdict(pervals[name]) if all(v is not None for v in pervals[name]) else (
                VIOL if all(v is False for v in pervals[name]) else INSUF)
    # lines 13-15: certain-answer aggregation of the conjunction (not of the per-condition verdicts)
    if all(v is True for v in iotas):
        verdict = PASS
    elif all(v is False for v in iotas):
        verdict = VIOL
    else:
        verdict = INSUF
    # a definite per-condition violation is a violation of the conjunction in every completion
    if any(v == VIOL for v in per.values()):
        verdict = VIOL
    note = ""
    if verdict != PASS and all(per[n] == PASS for n in conds if n != "CAP") and per.get("CAP") == INSUF:
        note = "reconstruction and privacy hold in every completion; asset cap not decidable: not a CG PASS"
    return Report(verdict, profile, per, note)


def legacy_audit(reg, steps, policy):
    """Algorithm S1 as printed (v11-mn): label-level reconstruction + privacy posterior only (line 9 disabled)."""
    return audit(reg, steps, policy, profile="LABEL")
