"""Shared helpers for the v18 finite-event distribution export (read-only use of frozen code).

- Puts the v9-host-infer worktree root on sys.path so frozen modules are imported unchanged.
- Stubs `pymysql` (only needed so that the runtime modules can be imported; no database is ever opened).
- Exact rational helpers and the CSV schema shared by DS / G5 / D1 exports.
"""
from __future__ import annotations

import os
import sys
import types
from fractions import Fraction

ROOT = "/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True

if "pymysql" not in sys.modules:                       # import shim only; never connects
    _m = types.ModuleType("pymysql")
    _c = types.ModuleType("pymysql.cursors")
    _c.DictCursor = object
    _m.cursors = _c

    def _no_connect(*a, **k):
        raise RuntimeError("v18 export: database access is disabled")

    _m.connect = _no_connect
    sys.modules["pymysql"] = _m
    sys.modules["pymysql.cursors"] = _c

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = "/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v18_probdist/finite"

COLUMNS = [
    "experiment", "arm", "arm_role", "instance_id", "structure", "tau", "unit_id", "episode", "branch_id", "step",
    "requester", "task_type", "coalition_size", "coalition_id", "view_protected", "mechanism", "option_unit",
    "output_kind", "initial_prior_map", "prior", "posterior", "map_posterior", "tau_exact", "effective_threshold",
    "margin", "exceed", "exceed_float", "exceed_fixed_tau", "decision", "branch_weight", "w_true", "on_policy_path",
    "frozen_sample_path", "comb_violation", "map_posterior_exact", "effective_threshold_exact",
]


def vmax_ex(T, b):
    ps = {}
    for y, p in b.items():
        s = int(T.sidx[y])
        ps[s] = ps.get(s, Fraction(0)) + p
    z = sum(ps.values())
    return max(ps.values()) / z


def p_secret_ex(T, b, s_true):
    z = sum(b.values())
    return sum((p for y, p in b.items() if int(T.sidx[y]) == s_true), Fraction(0)) / z


def short(fr, lim=60):
    s = f"{fr.numerator}/{fr.denominator}"
    return s if len(s) <= lim else ""


def decision_of(output_kind):
    return {"R": "release", "D": "degrade", "X": "refuse"}.get(output_kind, output_kind)


def f(x):
    return repr(float(x))
