"""V49 stage 0: execute every Refactory submission on every test of its question, isolated.

Runs INSIDE a container started by run_stage0.sh: --network none, --user 65534 (nobody), read-only root, data mounted
read-only, a tmpfs as the only writable scratch, CPU/memory caps on the container.  Within the container each
(program, test) pair runs in its own forked child with RLIMIT_CPU, RLIMIT_AS and a wall-clock kill, stdout/stderr
discarded, cwd = a fresh empty temp dir.  Result symbols (one per test):
  P  returned value printed equals the expected output
  F  returned normally, wrong output
  E  raised an exception (incl. SyntaxError at load; kind kept in the detail file)
  T  wall-clock or CPU timeout
  M  killed by memory limit / other signal
The question's code/global.py (questions 2, 3, 5) is executed in the namespace before each program.
sha = sha256 of the raw file bytes (decoding errors replaced only for execution).
Output (to /out, local only, never committed): results_<q>.jsonl, one line per program:
  {"q": 1, "label": "correct|wrong|reference", "file": name, "sha": sha256(source), "vec": "PPF...", "kinds": [...]}
The `fail` folder is not executed (meaning unverified); only its file count is recorded.
"""
import hashlib
import json
import os
import resource
import signal
import sys
import tempfile
import time

DATA = "/data"
OUT = "/out"
WALL = 3.0          # seconds per (program, test)
CPU = 2             # seconds RLIMIT_CPU
MEM = 512 * 2**20   # bytes RLIMIT_AS


def tests_of(qdir):
    ans = os.path.join(qdir, "ans")
    ins = sorted(f for f in os.listdir(ans) if f.startswith("input_"))
    out = []
    for f in ins:
        n = f[len("input_"):]
        with open(os.path.join(ans, f)) as fh:
            expr = fh.read().strip()
        with open(os.path.join(ans, "output_" + n)) as fh:
            exp = fh.read().strip()
        out.append((n.split(".")[0], expr, exp))
    return out


def child(src, expr, wfd, pre=""):
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (CPU, CPU))
        resource.setrlimit(resource.RLIMIT_AS, (MEM, MEM))
        d = tempfile.mkdtemp(dir="/tmp")
        os.chdir(d)
        null = os.open(os.devnull, os.O_RDWR)
        os.dup2(null, 0); os.dup2(null, 1); os.dup2(null, 2)
        ns = {"__name__": "__student__"}
        try:
            if pre:                                         # question's global.py, as in the dataset's grader
                exec(compile(pre, "<global>", "exec"), ns)  # noqa: S102
            exec(compile(src, "<prog>", "exec"), ns)       # noqa: S102 -- untrusted, isolated
            res = eval(expr, ns)                            # noqa: S307 -- test expression from the dataset
            msg = ("ok", str(res))
        except MemoryError:
            msg = ("mem", "MemoryError")
        except BaseException as e:  # noqa: BLE001
            msg = ("exc", type(e).__name__)
        os.write(wfd, json.dumps(msg).encode()[:200000])
    finally:
        os._exit(0)


def run_pair(src, expr, pre=""):
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        child(src, expr, w, pre)
    os.close(w)
    t0 = time.time()
    status = None
    while time.time() - t0 < WALL:
        done, status = os.waitpid(pid, os.WNOHANG)
        if done:
            break
        time.sleep(0.002)
    else:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        os.close(r)
        return ("T", "wall")
    data = b""
    while True:
        chunk = os.read(r, 65536)
        if not chunk:
            break
        data += chunk
    os.close(r)
    if os.WIFSIGNALED(status):
        sig = os.WTERMSIG(status)
        return ("T", "cpu") if sig == signal.SIGXCPU else ("M", f"signal{sig}")
    if not data:
        return ("M", "no_output")
    kind, val = json.loads(data)
    return kind, val


def main():
    os.makedirs(OUT, exist_ok=True)
    meta = {"python": sys.version, "uid": os.getuid(), "wall_s": WALL, "cpu_s": CPU, "mem_bytes": MEM,
            "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED")}
    qs = sorted(d for d in os.listdir(DATA) if d.startswith("question_"))
    if os.environ.get("ONLY_Q"):
        qs = [f"question_{os.environ['ONLY_Q']}"]
    with open(os.path.join(OUT, f"results_{os.environ.get('ONLY_Q', 'all')}.jsonl"), "w") as fo:
        for qd in qs:
            q = int(qd.split("_")[1])
            qdir = os.path.join(DATA, qd)
            tests = tests_of(qdir)
            gp = os.path.join(qdir, "code", "global.py")
            pre = open(gp).read() if os.path.exists(gp) else ""
            meta[f"q{q}_global_py"] = bool(pre)
            meta[f"q{q}_tests"] = [t[0] for t in tests]
            meta[f"q{q}_fail_count"] = len(os.listdir(os.path.join(qdir, "code", "fail")))
            for label in ("reference", "correct", "wrong"):
                cdir = os.path.join(qdir, "code", label)
                for fn in sorted(os.listdir(cdir)):
                    with open(os.path.join(cdir, fn), "rb") as fh:
                        raw = fh.read()
                    src = raw.decode("utf-8", errors="replace")
                    vec, kinds = [], []
                    for _, expr, exp in tests:
                        kind, val = run_pair(src, expr, pre)
                        if kind == "ok":
                            vec.append("P" if val.strip() == exp else "F")
                            kinds.append("")
                        else:
                            vec.append({"exc": "E", "mem": "M"}.get(kind, kind))
                            kinds.append(val)
                    fo.write(json.dumps({"q": q, "label": label, "file": fn,
                                         "sha": hashlib.sha256(raw).hexdigest(),
                                         "vec": "".join(vec), "kinds": kinds}) + "\n")
                    fo.flush()
            print(qd, "done", flush=True)
    with open(os.path.join(OUT, f"meta_{os.environ.get('ONLY_Q', 'all')}.json"), "w") as fh:
        json.dump(meta, fh, indent=1)


if __name__ == "__main__":
    main()
