"""V54 wrap-up checks (written after the freeze, before the formal rows were analysed; computes no metric).

  check_formal_v54.py rows <dev|formal>     rows of both parts, run identity, worker logs, freeze manifest, git state
  check_formal_v54.py scan FILE...          local paths, keys, addresses, code fragments in files to be committed
  check_formal_v54.py report REPORT TABLES  every table line of TABLES (make_tables_v54_formal.py output) is in
                                            REPORT; no placeholder left; freeze commit and PREREG hash named

Environment: V54_RAW (rows outside the repository).  Prints one line per check and exits 1 if any check fails.
Independent of analyze_v54.py (which repeats its own checks before writing any result file)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAGS = ("1/2", "3/4", "rel")
N_UNITS = {"dev": 120, "formal": 720}
CODE = ("run_v54.py", "prior_v54.py", "gen_v53_shared.py", "plan_v54.py")
FREEZE_COMMIT = "129c8225"
FAILS: list[str] = []


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def plan_keys(stage):
    plan = json.loads((HERE / "plan" / f"real_plan_{stage}.json").read_text())
    keys = {}
    for q in (1, 2, 3, 4):
        for i, _st, _ in plan["questions"][str(q)]["selected"]:
            for tag in TAGS:
                keys[repr((q, i, tag))] = (q, i)
    return keys


def repo_root():
    return Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True,
                               text=True, check=True).stdout.strip())


def rows_part(stage, part, keys, excluded):
    d = Path(os.environ["V54_RAW"]) / stage / part
    files = sorted(d.glob("rows_w*.jsonl"))
    torn, foreign, nerr, ndup = 0, 0, 0, 0
    ok_keys, err_keys, idents, nws = set(), set(), set(), Counter()
    for f in files:
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                torn += 1
                continue
            if r.get("key") not in keys:
                foreign += 1
                continue
            run = dict(r.get("run") or {})
            nws[run.pop("nw", None)] += 1
            idents.add(json.dumps(run, sort_keys=True))
            if r.get("error"):
                nerr += 1
                err_keys.add(r["key"])
                continue
            if r["key"] in ok_keys:
                ndup += 1
            ok_keys.add(r["key"])
    only_err = err_keys - ok_keys
    missing = {k for k in keys if k not in ok_keys and keys[k] not in excluded}
    print(f"      {stage}/{part}: {len(files)} row files, {len(ok_keys)} unique error-free keys of {len(keys)}, "
          f"{nerr} error rows ({len(only_err)} keys with error rows only), {ndup} duplicate rows, nw {dict(nws)}")
    check(torn == 0, f"{part}: every line parses ({torn} torn)")
    check(foreign == 0, f"{part}: every key is a unit of the {stage} plan ({foreign} foreign)")
    check(not missing, f"{part}: all {len(keys)} units present apart from excluded instances ({len(missing)} missing)")
    check(len(idents) == 1, f"{part}: one run identity, workers not counted ({len(idents)})")
    return (json.loads(next(iter(idents))) if len(idents) == 1 else None), len(only_err)


def cmd_rows(stage):
    keys = plan_keys(stage)
    check(len(keys) == N_UNITS[stage], f"plan of {stage} has {N_UNITS[stage]} units ({len(keys)})")
    excl_file = HERE / "results" / "EXCLUDED_V54.json"
    excluded = set()
    if stage == "formal" and excl_file.exists():
        excluded = {tuple(x) for x in json.loads(excl_file.read_text())["instances"]}
        print(f"      EXCLUDED_V54.json lists {len(excluded)} instances")
    mi, _ = rows_part(stage, "main", keys, excluded)
    ci, _ = rows_part(stage, "curve", keys, excluded)
    check(mi is not None and mi == ci, "main and curve rows share one run identity")
    man = json.loads((HERE / "FREEZE_MANIFEST_V54.json").read_text())
    if mi:
        check(mi.get("inset") is True, "candidate-set audit on in the run identity")
        rel = HERE.relative_to(repo_root())
        for f in CODE:
            check(mi["code"].get(f) == sha(HERE / f) == man["files"].get(str(rel / f)),
                  f"{f}: row hash = current file = freeze manifest")
        check({k: mi.get(k) for k in ("python", "numpy", "scipy")} == man["env"],
              f"row versions = freeze env {man['env']}")
        if stage == "formal":
            sel_file = HERE / "results" / "SELECTION_V54.json"
            sel = json.loads(sel_file.read_text())
            check(mi.get("selection_sha256") == sha(sel_file), "rows used the committed SELECTION_V54.json")
            check({k: sel[k] for k in ("K", "delta", "rho")} == {k: man["selection"][k] for k in ("K", "delta", "rho")},
                  f"selection K/delta/rho = freeze manifest ({sel['K']}, {sel['delta']}, {sel['rho']})")
            check((sel.get("run_identity") or {}).get("code") == mi["code"],
                  "formal code = code of the dev rows the selection came from")
    logs = Path(os.environ["V54_RAW"]) / stage / "logs"
    if stage == "formal":
        names = [f"{p}_w{w}" for p in ("main", "curve") for w in (0, 1)]
        for n in names:
            f = logs / f"{n}.log"
            text = f.read_text(errors="replace") if f.exists() else ""
            status = [ln for ln in text.splitlines() if ln.startswith("=== ")]
            check(bool(status) and status[-1].startswith("=== ok"),
                  f"log {n}: last status line is ok ({status[-1] if status else 'no log'})")
            check("not in the freeze manifest" not in text and "Traceback" not in text,
                  f"log {n}: no module-check stop, no traceback")
            pidf = logs / f"{n}.pid"
            if pidf.exists():
                pid = pidf.read_text().strip()
                ps = subprocess.run(["ps", "-o", "command=", "-p", pid], capture_output=True, text=True).stdout
                check("run_v54.py" not in ps, f"worker {n} (pid {pid}) no longer running")
    root = repo_root()
    bad = [p for p, h in man["files"].items() if not (root / p).exists() or sha(root / p) != h]
    check(not bad, f"all {len(man['files'])} freeze-manifest files unchanged ({bad[:3]})")
    pre = (HERE / "PREREG_V54.sha256").read_text().split()
    check(pre and pre[0] == sha(HERE / "PREREG_V54.md"), "PREREG_V54.sha256 matches PREREG_V54.md")
    st = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True,
                        check=True).stdout.splitlines()
    touched = [ln[3:] for ln in st if ln[3:] in man["files"]]
    check(not touched, f"git: no manifest file modified ({touched[:3]})")
    print("      git status: " + ("; ".join(ln.strip() for ln in st) if st else "clean"))


PATTERNS = [
    # character classes keep this file from matching its own patterns
    ("local path", re.compile(r"/Use[r]s/|/priv[a]te/|/hom[e]/|/var/fol[d]ers|/tm[p]/|~[/]|[A-Za-z]:[\\][\\]")),
    ("machine name", re.compile(r"\bM[B]P\b")),
    ("e-mail", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("url / address", re.compile(r"https?://|wss?://")),
    ("ip address", re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")),
    ("api key", re.compile(r"\bsk-[A-Za-z0-9_-]{12,}|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[abpr]-")),
    ("credential assignment", re.compile(r"(?i)\b(api[_-]?key|secret|passw(or)?d|access[_-]?token|bearer)\b\s*[:=]")),
    ("bearer token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("long token", re.compile(r"\b(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{32,}\b")),
]
CODE_LIKE = re.compile(r"\bdef [A-Za-z_]\w*\(|\breturn\b|\bprint\(|\bimport [A-Za-z_]|#include")


def cmd_scan(files):
    hits = 0
    for name in files:
        p = Path(name)
        if p.name == ".env" or "secret" in p.name.lower():
            check(False, f"{name}: refused, secrets files are never opened or committed")
            continue
        text = p.read_text(errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            for label, rx in PATTERNS:
                m = rx.search(line)
                if m:
                    s = m.group(0)
                    shown = s if len(s) <= 8 else s[:4] + "…" + s[-2:]
                    print(f"      {name}:{n}: {label}: {shown}")
                    hits += 1
            if p.suffix in (".csv", ".json") and CODE_LIKE.search(line):
                print(f"      {name}:{n}: code-like text in a data file")
                hits += 1
    check(hits == 0, f"scan of {len(files)} files: no local path, key, address or code fragment ({hits} hits)")


def cmd_report(report, tables):
    rep = Path(report).read_text()
    tab = [ln for ln in Path(tables).read_text().splitlines() if ln.startswith("|")]
    have = Counter(ln for ln in rep.splitlines() if ln.startswith("|"))
    need = Counter(tab)
    lack = [ln for ln, c in need.items() if have[ln] < c]
    check(not lack, f"all {len(tab)} table lines of the tables script appear verbatim in the report "
                    f"({len(lack)} missing; first: {lack[0][:80] if lack else ''})")
    left = [m.group(0) for m in re.finditer(r"〔[^〕]*〕|\bTODO\b|\bTBD\b|待填", rep)]
    check(not left, f"no placeholder left in the report ({len(left)}: {left[:3]})")
    pre = (HERE / "PREREG_V54.sha256").read_text().split()[0]
    check(FREEZE_COMMIT in rep and pre in rep, "report names the freeze commit and the PREREG sha256")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["rows"] and len(a) == 2 and a[1] in N_UNITS:
        cmd_rows(a[1])
    elif a[:1] == ["scan"] and len(a) > 1:
        cmd_scan(a[1:])
    elif a[:1] == ["report"] and len(a) == 3:
        cmd_report(a[1], a[2])
    else:
        sys.exit(__doc__)
    print(f"{'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} CHECK(S) FAILED'}")
    sys.exit(1 if FAILS else 0)
