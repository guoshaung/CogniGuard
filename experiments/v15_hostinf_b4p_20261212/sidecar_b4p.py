"""Arm B4P (X-HOSTINF addendum, 2026-12-12): B4 with the composition check switched OFF, probabilistic check ON.

B4P = the B4 Governor built exactly as ``server.py --arm B4`` builds it, then the frozen controller switch
``no_comb`` (ma.Ctx.comb_ok returns True; used by the frozen NO_COMB_IMM arm) is added to the B4 controller's ctx
flags before any request.  Nothing else changes: same asset, tau, k, registration, meter, boundary, refusal text,
controller (ma_d1.choose OPD_UNI), seed mechanism.  The governor keeps ``arm == "B4"`` internally (the boundary and
the decision path branch on that string); the public policy identity is tagged: policy_id ``cgc-e2e/B4P``,
policy_config.arm ``B4P``, policy_config.b4.flags ``["no_comb"]``, plus this file's sha256.

No frozen file is modified; this module only imports them.

    python -m experiments.v15_hostinf_b4p_20261212.sidecar_b4p <the same arguments as server.py --arm B4>
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cogniguard.integrations.e2e_sidecar import server as S
from cogniguard.integrations.e2e_sidecar.governor import Governor
from cogniguard.integrations.e2e_sidecar.ledger import canonical, sha256_text

FLAGS = ("no_comb",)
VARIANT = "B4P"
THIS_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def add_flags(ctrl) -> None:
    """Add the frozen switch to a B4Controller's ctx (must be called before its first step)."""
    if ctrl is None:
        return
    if ctrl.seq:
        raise RuntimeError("flags must be set before the first step")
    ctrl.ctx.flags |= set(FLAGS)


class GovernorB4P(Governor):
    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        if self.arm != "B4":
            raise ValueError("B4P is built on arm B4")
        add_flags(self.b4.ctrl)
        self.policy_id = f"cgc-e2e/{VARIANT}"
        self.set_policy_version(self.policy_version)

    def set_policy_version(self, version: int) -> None:
        super().set_policy_version(version)
        if getattr(self, "b4", None) is not None and self.b4.ctrl is not None and set(FLAGS) <= self.b4.ctrl.ctx.flags:
            self.policy_config["arm"] = VARIANT
            self.policy_config["b4"] = {**self.policy_config["b4"], "flags": list(FLAGS), "b4p_sha256": THIS_SHA256}
            self.policy_sha256 = sha256_text(canonical(self.policy_config))


def main(argv=None) -> None:
    # same entry as server.main, with Governor replaced by GovernorB4P (B4 arguments are required)
    S.Governor = GovernorB4P
    S.main(argv)


if __name__ == "__main__":
    main()
