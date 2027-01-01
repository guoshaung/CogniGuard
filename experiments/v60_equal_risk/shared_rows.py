"""V60: build each block of exact LP rows once per instance.
RobustEngine.build_problem = rows of the reference prior, then the rows of every candidate prior that are not there yet.  For one prior,
one state and one option the joint rows are exactly the privacy rows followed by the asset rows, so the two blocks are built once by the
unchanged Engine.build_problem and reused: by the three programs of RMIX, by the joint program solved at the states of RMIX, by levels
that share a state (privacy rows do not depend on delta) and by nested candidate sets.  Same rows, same order, same program."""
from experiments.v41_core_engine.engine.engine import Engine
from experiments.v41_core_engine.engine.instance import InvariantError
from experiments.v41_core_engine.engine.lp import LPProblem


class Store:
    def __init__(self):
        self.blocks, self.states, self.priors, self.hits, self.built = {}, {}, {}, 0, 0

    def sid(self, G):
        return self.states.setdefault(tuple(G.items()), len(self.states))

    def pid(self, e):
        if "_v60_pid" not in e.__dict__:
            e._v60_pid = self.priors.setdefault(tuple(e.inst.prior), len(self.priors))
        return e._v60_pid


class SharedRows:
    """mixin in front of RobustEngine; self.store (one Store per instance) must be set."""
    store = None

    def _block(self, e, sid, G, ti, u, base, side, cons, groups, kappa):
        key = (self.store.pid(e), sid, ti, u, side, None if side == "P" else self.policy, kappa)
        hit = self.store.blocks.get(key)
        if hit is None:
            self.store.built += 1
            out = Engine.build_problem(e, G, ti, option_u=u, base=e.inst.agg(G) if base is None else base, cons=cons, groups=groups,
                                       useP=side == "P", useK=side == "K", v2=side == "K", kappa=kappa)
            hit = self.store.blocks[key] = (out, [(tuple(sorted(r.items())), r) for r in out[0].ub_rows])
        else:
            self.store.hits += 1
        return hit

    def build_problem(self, G, ti, option_u=None, base=None, cons=None, groups=None, useP=True, useK=True, v2=True, kappa=None):
        sides = [s for s, on in (("P", useP and cons is not None), ("K", useK and groups is not None)) if on]
        if self.store is None or option_u is None or not sides or (useP and not useK and groups is not None):
            return super().build_problem(G, ti, option_u=option_u, base=base, cons=cons, groups=groups, useP=useP, useK=useK, v2=v2, kappa=kappa)
        sid, rows, seen, first, cap_cons = self.store.sid(G), [], set(), None, []
        for s in sides:
            out, kr = self._block(self, sid, G, ti, option_u, base, s, cons if s == "P" else None, groups if s == "K" else None, kappa)
            first = first or out
            cap_cons = out[4] if s == "K" else cap_cons
            for k, r in kr:
                seen.add(k)
                rows.append(r)
        pb, idx, allowed, xs, _ = first
        for e, Gk, consk, groupsk, _ in self._ctx:
            for s in sides:
                out, kr = self._block(e, sid, Gk, ti, option_u, None, s, consk if s == "P" else None, groupsk if s == "K" else None, kappa)
                if out[1] != idx:
                    raise InvariantError("candidate LP column layout differs")
                for k, r in kr:
                    if k not in seen:
                        seen.add(k)
                        rows.append(r)
                        self.rob_rows += 1
        self.st.lp_max_cols = max(self.st.lp_max_cols, pb.n)
        self.st.lp_max_rows = max(self.st.lp_max_rows, len(rows))
        return LPProblem(pb.n, pb.c, pb.eq_rows, rows, pb.world_cols, pb.min_col), idx, allowed, xs, cap_cons
