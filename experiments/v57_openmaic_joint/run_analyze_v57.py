"""Deviation 1 (DEVIATIONS_V57.md): run the frozen analyze_v57.py with undefined descriptive values left out of plain means.

Instance q2_159 has no lawful-task mass, so its SU_task / safe-service values are None for every method alike and the
frozen descriptive table cannot average them. V49B and V56 leave such instances out of the same means. H1, H2, the
intervals and the p values do not pass through this: they are never None (numpy raises if they were).
"""
import statistics
import types

import analyze_v57 as A


def mean(x):
    x = list(x)
    y = [v for v in x if v is not None]
    if len(y) < len(x):
        SKIPPED.append(len(x) - len(y))
    return statistics.mean(y)


SKIPPED = []
A.st = types.SimpleNamespace(mean=mean, median=statistics.median)

if __name__ == "__main__":
    A.main()
    print("values left out per mean:", sorted(set(SKIPPED)), "means affected:", len(SKIPPED))
