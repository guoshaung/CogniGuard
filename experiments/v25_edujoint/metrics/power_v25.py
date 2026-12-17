"""EduJoint 样本量与检测能力（PREREG_DRAFT.md §8）。方法与 v24 protocol/power_calc.py 相同（精确二项 CP、
GO/STOP 门槛功效、配对差 MDE），只换成 v25 的种子数与比较族。不读任何结果文件，不生成任何实例。

  <venv>/bin/python experiments/v25_edujoint/metrics/power_v25.py   # -> power_v25.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
Z = stats.norm.ppf


def cp_upper(k, n, conf=0.95, one_sided=True):
    a = 1 - conf if one_sided else (1 - conf) / 2
    return 1.0 if k >= n else float(stats.beta.ppf(1 - a, k + 1, n - k))


def cp_lower(k, n, conf=0.95, one_sided=True):
    a = 1 - conf if one_sided else (1 - conf) / 2
    return 0.0 if k == 0 else float(stats.beta.ppf(a, k, n - k + 1))


def gate_power(n, p, thr, side):
    ks = np.arange(n + 1)
    if side == "go":
        ok = np.array([cp_lower(k, n, one_sided=False) > thr for k in ks])
    else:
        ok = np.array([cp_upper(k, n, one_sided=False) < thr for k in ks])
    return round(float(stats.binom.pmf(ks, n, p)[ok].sum()), 3)


def mde(sd, n, m=1, alpha=0.05, power=0.8):
    """two-sided, Holm worst case alpha/m, normal approximation on seed-level paired differences"""
    return round((Z(1 - alpha / (2 * m)) + Z(power)) * sd / math.sqrt(n), 4)


def main():
    res = {}
    res["zero_event_upper"] = {n: {"one_sided": round(cp_upper(0, n), 5), "two_sided": round(cp_upper(0, n, one_sided=False), 5),
                                   "k=1_one_sided": round(cp_upper(1, n), 5)}
                               for n in (100, 200, 300, 500, 1000, 1500, 2000)}
    res["n_for_zero_event_bound"] = {b: math.ceil(math.log(0.05) / math.log(1 - b)) for b in (0.01, 0.005, 0.003, 0.002, 0.001)}
    res["rate_gate_power"] = {n: {"GO(CPlo>1%)": {p: gate_power(n, p, 0.01, "go") for p in (0.02, 0.025, 0.03, 0.05)},
                                  "STOP(CPhi<1%)": {p: gate_power(n, p, 0.01, "stop") for p in (0.0, 0.001, 0.0025, 0.005)}}
                              for n in (300, 1000, 2000)}
    # preservation-rate falsification: P(at least one failure observed) when the true failure rate among premise seeds is q
    res["detect_any_failure"] = {n: {q: round(1 - (1 - q) ** n, 3) for q in (0.001, 0.003, 0.005, 0.01)} for n in (300, 600, 1000)}
    # paired-difference MDE; sd grid spans v23 paired SD (0.014-0.022), v23 seed SD of gaps (0.05-0.06), binary outcomes
    res["paired_mde"] = {f"sd={sd}": {f"n={n},m={m}": mde(sd, n, m) for n in (300, 500, 1000) for m in (1, 4, 8)}
                         for sd in (0.02, 0.05, 0.10, 0.20, 0.30)}
    # paired binary outcome: MDE given discordance probability pd (var of paired diff ~ pd)
    res["paired_binary_mde"] = {f"pd={pd}": {n: mde(math.sqrt(pd), n) for n in (300, 1000)} for pd in (0.02, 0.05, 0.10, 0.20)}
    (HERE / "power_v25.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
