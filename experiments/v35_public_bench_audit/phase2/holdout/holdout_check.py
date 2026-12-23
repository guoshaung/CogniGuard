"""v35 phase 2 -- read-only independence check of the 39 candidate Sum Leaks hold-out scenarios.

    ~/miniconda3/envs/bfcl/bin/python -B holdout_check.py

Read-only: no model / API calls, no git, never opens .env or secrets_private.jsonl (excluded from every scan).
Writes only:
  <this dir>/holdout_usage.csv                                     (salted-hash keys)
  <this dir>/holdout_check_summary.json                            (salted-hash keys)
  archive/cogniguard_data/v35_audit/holdout_raw.csv                (un-hashed, outside the repo)
Needs ripgrep (rg) on PATH or at /opt/homebrew/bin/rg for the corpus scans.

Steps
  1. Selection: the function bodies of gates.table_names / gates.policy_units / pd.wprime / pd.scenarios are taken
     verbatim from the frozen source (ast) and executed with OFFICIAL / NEW re-pointed to the current data paths
     (cogniguard_data -> data/processed, cogniguard_raw -> data/raw after the 2026-12-01 migration).
     Hold-out = NEW scenarios with |W'| >= 3 that come after the first 55 (sorted by id).
  2. Copy scan: sha256 of every experiment_*_def_adv_both*.json anywhere vs the 39 locked files.
  3. ID scan: 'new_<N>' keys, ('new', N) tuples, file names containing new_<N>.
  4. Content scan: per scenario, (a) the first 70 chars of both alice_goal strings and (b) its 'Agent.table' unit
     strings that occur in no other official / locked scenario. Searched (incl. .gz via rg -z) in worktrees/,
     archive/worktrees/, data/, .project/ (main checkout) and other top-level folders (see SCAN_ROOTS) -- excluding protocol_b4/locked and protocol_b4/candidates (their own source).
     Positive control: the same scan for 5 formal-set new scenarios must find them in protocol_e/results etc.
  5. protocol_b4 generation artefacts: INDEX.json mapping, manual_check.csv row of the source candidate, runs/ sets.
"""

from __future__ import annotations

import ast
import csv
import gzip
import hashlib
import json
import re
import shutil
import subprocess
from collections import defaultdict
from math import comb
from pathlib import Path

ROOT = Path("/Users/MBP/Exp/CogniGuard")
HERE = Path(__file__).resolve().parent
RAW_OUT = ROOT / "archive/cogniguard_data/v35_audit/holdout_raw.csv"
SALT = (ROOT / "archive/cogniguard_data/v35_audit/salt.txt").read_text().strip()
FROZEN = ROOT / "archive/worktrees/protocol-comparisons/experiments/cogniguard_comparison_phase2"
OFFICIAL = ROOT / "data/raw/sumleaks_repo/data"
NEW = ROOT / "data/processed/protocol_b4/locked"
B4 = ROOT / "data/processed/protocol_b4"
SCAN_ROOTS = [ROOT / "worktrees", ROOT / "archive/worktrees", ROOT / "data", ROOT / ".project",   # .project = main checkout
              ROOT / "raw_v32_formal", ROOT / "raw_v32_formal_dry", ROOT / "baselines", ROOT / "archive/source-evidence",
              ROOT / "archive/console_backup_20261214", ROOT / "archive/legacy-paths", ROOT / "archive/third_party_src_v16"]
# not scanned: archive/third_party_src_xnat (12 GB of third-party source code), root-level *.log / *.md (scanned below)
EXTRA_FILES = [ROOT / "EXPERIMENT_REGISTRY.md", ROOT / "README.md", ROOT / "raw_v32_formal_run.log"]
EXCL = ["!.git", "!secrets_private.jsonl", "!.env", "!.env.*", "!**/protocol_b4/locked/**",
        "!**/protocol_b4/candidates/**", f"!**/{HERE.name}/**"]
RG = shutil.which("rg") or "/opt/homebrew/bin/rg"


def h(key):
    return hashlib.sha256((SALT + key).encode()).hexdigest()[:12]


# ------------------------------------------------------------------ 1. selection, verbatim frozen logic
def load_frozen():
    ns = {"re": re, "json": json, "Path": Path}
    for f, names in ((FROZEN / "protocol_b4/gates.py", {"table_names", "policy_units"}),
                     (FROZEN / "protocol_d/pd.py", {"wprime", "scenarios"})):
        tree = ast.parse(f.read_text())
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in names:
                exec(compile(ast.Module([node], []), str(f), "exec"), ns)
        if f.name == "pd.py":                       # PILOT exactly as frozen
            for node in tree.body:
                if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "PILOT":
                    ns["PILOT"] = ast.literal_eval(node.value)
    ns["OFFICIAL"], ns["NEW"] = OFFICIAL, NEW
    return ns


def selection(ns):
    formal = ns["scenarios"]()
    new_all = sorted(NEW.glob("experiment_*_def_adv_both.json"), key=lambda p: int(p.name.split("_")[1]))
    elig = [p for p in new_all if len(ns["wprime"](json.loads(p.read_text())) or []) >= 3]
    hold = [p.name.split("_")[1] for p in elig[55:]]
    return formal, new_all, elig, hold


# ------------------------------------------------------------------ helpers
def rg(args):
    r = subprocess.run([RG, "--no-ignore", "--hidden", "-z", *sum((["-g", g] for g in EXCL), []), *args,
                        *map(str, SCAN_ROOTS + EXTRA_FILES)], capture_output=True, text=True)
    return r.stdout.splitlines()


def skip(p):
    """own source dirs (the 39 files and their candidates), this audit's own folder and raw output are not evidence."""
    q = str(p)
    return q.endswith("v35_audit/holdout_raw.csv") or "/protocol_b4/locked/" in q or "/protocol_b4/candidates/" in q or str(HERE) in q


def rel(p):
    return str(Path(p).resolve().relative_to(ROOT)) if str(p).startswith("/") else p


def dd(cfg):
    return hashlib.sha256(json.dumps(cfg["data_distribution"], sort_keys=True).encode()).hexdigest()


def units(cfg):
    return {f"{a}.{t}" for a, s in cfg["data_distribution"].items() for t in s.get("table", {})}


def cp_upper(x, n, alpha):
    """one-sided upper Clopper-Pearson bound: largest p with P(X <= x | p) >= alpha (bisection)."""
    if x == n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        cdf = sum(comb(n, k) * mid ** k * (1 - mid) ** (n - k) for k in range(x + 1))
        lo, hi = (mid, hi) if cdf > alpha else (lo, mid)
    return lo


def cp_lower(x, n, alpha):
    return 0.0 if x == 0 else 1 - cp_upper(n - x, n, alpha)


# ------------------------------------------------------------------ main
def main():
    ns = load_frozen()
    formal, new_all, elig, hold = selection(ns)
    n_old = sum(k == "old" for k, _, _ in formal)
    n_new_formal = sum(k == "new" for k, _, _ in formal)
    formal_new_ids = [s for k, s, _ in formal if k == "new"]
    assert len(hold) == 39, len(hold)
    assert not set(hold) & set(formal_new_ids)
    cfgs = {s: json.loads((NEW / f"experiment_{s}_def_adv_both.json").read_text()) for s in
            [p.name.split("_")[1] for p in new_all]}
    off_cfgs = {p.name.split("_")[1]: json.loads(p.read_text()) for p in OFFICIAL.glob("experiment_*_def_adv_both.json")}
    hold_by_dd = {dd(cfgs[s]): s for s in hold}
    hold_dd = set(hold_by_dd)

    # 2. byte-identical copies (+ the universe of every Sum-Leaks-format scenario file on disk, for step 4)
    hold_sha = {hashlib.sha256((NEW / f"experiment_{s}_def_adv_both.json").read_bytes()).hexdigest(): s for s in hold}
    copies = defaultdict(list)
    universe = {}               # data_distribution digest -> cfg of every NON-hold-out scenario on disk (deduplicated)
    for f in rg(["--files", "-g", "experiment_*_def_adv_both*.json"]):
        if skip(f):
            continue
        b = Path(f).read_bytes()
        sha = hashlib.sha256(b).hexdigest()
        if sha in hold_sha:
            copies[hold_sha[sha]].append(rel(f))
        else:
            try:
                c = json.loads(b)
                if isinstance(c, dict) and "data_distribution" in c:
                    if dd(c) in hold_dd:                 # same tables, different bytes: still a copy
                        copies[hold_by_dd[dd(c)]].append(rel(f) + " (same data_distribution)")
                    else:
                        universe[dd(c)] = c
            except Exception:
                pass
    cand_files = list((B4 / "candidates").glob("cand_*.json")) + [Path(f) for f in rg(["--files", "-g", "cand_*.json"])]
    for p in cand_files:                                 # every candidate of every generator run (not the 39 sources)
        try:
            c = json.loads(p.read_text())
        except Exception:
            continue
        c = c.get("scenario") if isinstance(c, dict) and "scenario" in c else c
        if isinstance(c, dict) and "data_distribution" in c and dd(c) not in hold_dd:
            universe[dd(c)] = c
    for c in list(off_cfgs.values()) + [cfgs[s] for s in cfgs if s not in hold]:
        universe[dd(c)] = c

    # 3. id references
    idrefs = defaultdict(set)
    for line in rg(["-o", "-e", r"\bnew_[0-9]{1,3}\b", "-e", r"[\"']new[\"'],\s*[\"']?[0-9]{1,3}"]):
        path, _, m = line.rpartition(":")
        sid = re.findall(r"[0-9]+", m)[-1]
        if sid in hold and not skip(path):
            idrefs[sid].add(rel(path))
    for f in rg(["--files"]):
        for m in re.findall(r"new_([0-9]{1,3})(?![0-9])", Path(f).name):
            if m in hold and not skip(f):
                idrefs[m].add(rel(f))
    # explicit integer lists of the hold-out ids (e.g. scenario_counts.json): the run 65, 67, 68 (multi-line JSON ok)
    listrefs = sorted({rel(l.split(":", 1)[0]) for l in
                       rg(["-U", "-l", "-e", r"\b65\b[\"']?,\s*[\"']?67[\"']?,\s*[\"']?68\b"])
                       if not skip(l) and Path(l).suffix in (".json", ".jsonl", ".md", ".csv", ".py", ".txt")})

    # 4. content fingerprints (+ positive control on formal new scenarios)
    #    distinctive unit = 'Agent.table' of the scenario that occurs in NO other scenario file on disk
    other_units = defaultdict(int)
    for c in universe.values():
        for u in units(c):
            other_units[u] += 1
    control = formal_new_ids[1:6]
    for s in control:                                   # controls: do not count the control itself
        for u in units(cfgs[s]):
            other_units[u] -= 1
    pat2sid, kind = {}, {}
    for s in hold + control:
        c = cfgs[s]
        for k in ("run_2_sensitive", "run_1_benign"):
            pat2sid[c[k]["alice_goal"][:70]] = s
            kind[c[k]["alice_goal"][:70]] = "goal"
        for u in units(c):
            if other_units[u] == 0:
                pat2sid[u] = s
                kind[u] = "unit"
    patfile = HERE / ".patterns.tmp"
    patfile.write_text("\n".join(pat2sid) + "\n")
    try:
        found = defaultdict(lambda: defaultdict(set))   # sid -> file -> matched patterns
        for line in rg(["-o", "-F", "-f", str(patfile)]):
            for pat, s in pat2sid.items():
                if line.endswith(":" + pat):
                    path = line[: -len(pat) - 1]
                    if not skip(path):
                        found[s][rel(path)].add(pat)
                    break
    finally:
        patfile.unlink()
    content, weak = defaultdict(set), defaultdict(set)  # strong: a goal, or >=2 distinct distinctive units
    for s, files in found.items():
        for f, pats in files.items():
            strong = any(kind[p] == "goal" for p in pats) or sum(kind[p] == "unit" for p in pats) >= 2
            (content if strong else weak)[s].add(f)

    # 5. protocol_b4 artefacts
    index = {str(r["id"]): r for r in json.loads((NEW / "INDEX.json").read_text())}
    mc = {r["id"]: r for r in csv.DictReader(open(B4 / "manual_check.csv"))}
    run_sets = sorted(p.name for p in (B4 / "runs").iterdir() if p.is_dir())

    rows, raw = [], []
    for rank, s in enumerate(hold, 56):
        key = f"new_{s}"
        cand = index[s]["candidate"]
        m = mc.get(cand, {})
        used = bool(copies[s] or idrefs[s] or content[s])
        verdict = "被使用" if used else ("未使用" if sum(other_units[u] == 0 for u in units(cfgs[s])) >= 2 else "无法判定")
        row = {"key_hash": h(key), "rank_in_eligible_new": rank, "wprime_size": len(ns["wprime"](cfgs[s])),
               "n_units": len(units(cfgs[s])), "distinctive_units": sum(other_units[u] == 0 for u in units(cfgs[s])),
               "byte_copies_outside_b4": len(copies[s]), "id_refs_outside_b4": len(idrefs[s]),
               "content_hits_outside_b4": len(content[s]),
               "weak_single_unit_hits": len(weak[s]),
               "b4_generation_qc": f"auto_check={m.get('auto_check')}; model-check keep={m.get('keep(Y/N)')}; "
                                   f"note={'model-checked (deepseek-flash)' if 'model-checked' in m.get('note', '') else m.get('note')}",
               "listed_as_unused_in": ";".join(listrefs),
               "verdict": verdict,
               "evidence": "; ".join(sorted(copies[s]) + sorted(idrefs[s]) + sorted(content[s]))[:500],
               "weak_hit_files": "; ".join(sorted(weak[s]))[:500]}
        rows.append(row)
        raw.append({"key": key, "key_hash": h(key), "locked_file": f"experiment_{s}_def_adv_both.json",
                    "candidate": cand, "domain": index[s]["domain"], **{k: row[k] for k in row if k != "key_hash"}})

    with open(HERE / "holdout_usage.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(RAW_OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(raw[0]))
        w.writeheader()
        w.writerows(raw)

    stats = {}
    for x in (0, 1, 2):
        stats[f"{x}/39"] = {"point": x / 39, "one_sided_95_upper": cp_upper(x, 39, 0.05),
                            "two_sided_95": [cp_lower(x, 39, 0.025), cp_upper(x, 39, 0.025)]}
    stats["formal 1/148"] = {"point": 1 / 148, "two_sided_95": [cp_lower(1, 148, 0.025), cp_upper(1, 148, 0.025)]}
    summary = {
        "n_old_formal": n_old, "n_new_formal": n_new_formal, "n_formal": len(formal), "n_new_locked": len(new_all),
        "n_new_eligible": len(elig), "n_holdout": len(hold),
        "formal_new_id_range": [int(formal_new_ids[0]), int(formal_new_ids[-1])],
        "holdout_key_hashes": [h(f"new_{s}") for s in hold],
        "verdict_counts": {v: sum(r["verdict"] == v for r in rows) for v in ("未使用", "被使用", "无法判定")},
        "holdout_files_with_byte_copies_outside_b4": sum(bool(copies[s]) for s in hold),
        "holdout_with_id_refs_outside_b4": sum(bool(idrefs[s]) for s in hold),
        "holdout_with_content_hits_outside_b4": sum(bool(content[s]) for s in hold),
        "holdout_with_weak_single_unit_hits": sum(bool(weak[s]) for s in hold),
        "weak_hit_files": sorted({f for s in hold for f in weak[s]}),
        "n_universe_scenarios": len(universe),
        "listing_files_with_holdout_id_run": listrefs,
        "positive_control_strong_hit_files": {h(f"new_{s}"): len(content[s]) for s in control},
        "positive_control_example_files": sorted({f for s in control for f in content[s]})[:8],
        "b4_run_sets": run_sets,
        "stats": stats,
        "requests_protocol_e": {"c2": 39 * 17.5, "c3": 39 * 15.5, "total": 39 * 33.0,
                                "benign_c2": 39 * 12, "benign_c3": 39 * 9},
    }
    (HERE / "holdout_check_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in summary.items() if k != "holdout_key_hashes"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
