"""V55 minimal chat client (OpenAI-compatible chat completions), dry-run by default.  POSIX only (file locks).

DRY-RUN (default): no socket is opened.  The answer is the caller's deterministic fake (or a fixed placeholder
derived from the request hash), tokens are estimated from character counts, and the call is written to the ledger.

LIVE (never used in the scaffold stage): refused unless ALL of the following hold, see live_refusals():
  1. environment variable V55_PAID = "1";
  2. the budget cap file named by V55_BUDGET_FILE exists and holds {"cap_usd": <positive number>};
  3. the evaluator model is registered in REGISTRY_V55.json and is not the model of either writer: every model
     has a registered `family` (the underlying model, written the same way for each alias, dated snapshot or
     speed tier of it), the evaluator's family differs from both writers', and no model name is another entry's
     family followed by a suffix;
  4. every model that would be called has a registered unit price whose input and output prices are above zero
     (a zero price would switch the cap off);
  5. the model named in the environment for each endpoint equals the registered one;
  6. the endpoint check of each endpoint is recorded in the registry: the object printed by endpoint_check()
     from real calls, made for the registered model and the token-limit field in use, showing that the token
     limit is honoured and that interleaved calls get their own answers.
(1-3 are the registered conditions; 4-6 are added because per-call accounting and the project's endpoint rule need
them.)  The cap file must lie outside every git working tree, like every output of a run.
An endpoint check is itself made of real calls, so it goes through the same gate (ModelClient(check_slot=...)):
conditions 1-3 unchanged, conditions 4-5 for the checked endpoint, and of condition 6 only the checked endpoint's
own record is waived.  Such a client calls no other endpoint, sends at most CHECK_MAX_CALLS requests without
retries, and charges the same cap file.

Endpoint, model and key are read from the environment only, by variable NAME (the values are never written to the
ledger, the raw log, the screen or any file in the repository):
  writer A   V55_WRITER_A_BASE_URL  V55_WRITER_A_API_KEY  V55_WRITER_A_MODEL
  writer B   V55_WRITER_B_BASE_URL  V55_WRITER_B_API_KEY  V55_WRITER_B_MODEL
  evaluator  V55_EVAL_BASE_URL      V55_EVAL_API_KEY      V55_EVAL_MODEL     (extractor, attacker and scorer)
  optional   V55_<...>_EXTRA_JSON         JSON object merged into the request body of that endpoint (it cannot
                                          set model, messages, temperature, stream or the token limit)
             V55_<...>_MAX_TOKENS_FIELD   name of the token-limit field: max_tokens (default) or max_completion_tokens
Every live call opens a new connection ("Connection: close"), uses temperature 0, is charged to the cap file
right after it returns, and is refused beforehand if its worst-case cost (estimated input + max_tokens of output)
would take the spend over the cap (BudgetExceeded: the run stops).

An answer that is empty, was cut off by the token limit (finish_reason "length") or comes with another model
field than the endpoint check recorded is a failed call: it is charged, written to the ledger, never cached and
never handed on as a text.

Stop rules of a live run (RunAborted; the failing call is already in the ledger):
  - HTTP 401 / 402 / 403 / 404 / 405: at once (nothing will work until the configuration or the account is fixed);
  - MAX_FAIL_STREAK failed calls in a row on one endpoint (rejected requests, exhausted retries, malformed, empty
    or truncated answers);
  - MAX_REJECT_TOTAL rejected requests (HTTP 400 / 422) on one endpoint in one process, in a row or not (a relay
    has warned that repeated content flags may disable the account);
  - a returned model field that differs from the one recorded in the endpoint check: at once;
  - MAX_PARSE_STREAK answers in a row of one role that the caller could not parse (note_parse): the signature of
    out-of-step responses.

Failed requests are logged as a status code plus a label from a fixed vocabulary.  The response body and the
exception text are never kept: they can carry key fragments or upstream addresses.

Files (in an output directory OUTSIDE every git working tree; inside one the client refuses to start):
  ledger.jsonl     one line per call, cache hits included: role, model, purpose, tag, tokens, cost, latency, error
  raw_calls.jsonl  successful calls with the full messages and the answer; doubles as the response cache
  run.lock         held (flock) while a client uses the directory; a second client on it is refused.  A live
                   client also holds <cap file>.lock, so two runs can never charge one cap file at the same time.
"""
from __future__ import annotations

import fcntl
import hashlib
import http.client
import json
import math
import os
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REGISTRY = HERE / "REGISTRY_V55.json"
SLOT_OF = {"writer_a": "writer_a", "writer_b": "writer_b", "extractor": "evaluator", "attacker": "evaluator",
           "scorer": "evaluator"}
ENV_PREFIX = {"writer_a": "V55_WRITER_A", "writer_b": "V55_WRITER_B", "evaluator": "V55_EVAL"}
ENV_PAID, ENV_BUDGET = "V55_PAID", "V55_BUDGET_FILE"
# token estimate from characters (not measured; to be replaced by the usage of the dev trial)
CJK_TOK, OTHER_TOK, MSG_OVERHEAD = 1.0, 0.3, 4
FATAL_HTTP = (400, 401, 402, 403, 404, 405, 422)       # never retried
STOP_NOW_HTTP = (401, 402, 403, 404, 405)              # stop the run at the first one
REJECT_HTTP = (400, 422)                               # the request itself was rejected
MAX_FAIL_STREAK, MAX_REJECT_TOTAL, MAX_PARSE_STREAK = 3, 3, 3
LIMIT_FIELDS = ("max_tokens", "max_completion_tokens")
PROTECTED = ("model", "messages", "temperature", "stream") + LIMIT_FIELDS
LOCK_NAME = "run.lock"
# fixed vocabulary for the cause of a rejected or failed request (matched in the lower-cased response body,
# which itself is thrown away)
ERROR_MARKS = (
    ("content_flag", ("安全风险", "content_policy", "content policy", "content_filter", "content filter", "moderation", "safety")),
    ("context_length", ("context_length", "context length", "maximum context", "too many tokens")),
    ("rate_limit", ("rate_limit", "rate limit", "too many requests")),
    ("no_account", ("no_available_account",)),
    ("quota", ("insufficient_quota", "insufficient balance", "余额不足", "exceeded your current quota")),
    ("model_not_found", ("model_not_found", "model not found", "no such model", "unknown model")),
    ("auth", ("api key", "api_key", "unauthorized", "authentication")),
)
_UNSET = object()


class LiveRefused(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class RunAborted(RuntimeError):
    """a stop rule fired: the run ends at once and exits non-zero."""


class Locked(RuntimeError):
    pass


def error_kind(status, detail=""):
    """label of a failed request from a fixed vocabulary: 'http_<status>[:<cause>]' or 'no_response:<exception
    class>'.  Nothing of `detail` itself survives."""
    if status is None:
        return "no_response:" + (detail if re.fullmatch(r"[A-Za-z]{1,40}", detail or "") else "error")
    low = (detail or "").lower()
    for label, marks in ERROR_MARKS:
        if any(m in low for m in marks):
            return f"http_{int(status)}:{label}"
    return f"http_{int(status)}"


class TransportError(RuntimeError):
    """a failed request.  `detail` (the response body, or the exception class for a request without a response)
    is only used to pick the label; it is not stored."""

    def __init__(self, status, detail=""):
        self.status = status
        self.kind = error_kind(status, detail)
        super().__init__(self.kind)


# ------------------------------------------------------------------------------------------------ output location
def repository_of(path):
    """the nearest directory at or above `path` that is a git working tree (it holds a `.git` entry: the main
    checkout or any linked worktree) or this repository's root; None when `path` is outside all of them."""
    p = Path(path).expanduser().resolve()
    for d in (p, *p.parents):
        if d == REPO or (d / ".git").exists():
            return d
    return None


def require_outside_repository(path, what):
    """-> resolved path; ValueError when it lies inside a git working tree (this one or any other)."""
    if repository_of(path) is not None:
        raise ValueError(f"{what} must lie outside the repository and outside every other git working tree")
    return Path(path).expanduser().resolve()


class FileLock:
    """exclusive, non-blocking advisory lock (flock) on a lock file.  It is released when the holder closes it
    or its process ends, so a killed run leaves nothing to clean up; the file itself stays."""

    def __init__(self, path):
        self.path = Path(path)
        self.fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self.fd)
            self.fd = None
            raise Locked(f"{self.path.name} is held by another run on the same directory or cap file") from None
        os.ftruncate(self.fd, 0)
        os.write(self.fd, json.dumps({"pid": os.getpid(), "since": round(time.time(), 3)}).encode("utf-8"))

    def release(self):
        if self.fd is not None:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_UN)
            finally:
                os.close(self.fd)
                self.fd = None


# ------------------------------------------------------------------------------------------------ registry / guards
def load_registry(path=REGISTRY):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def norm_model(name):
    return str(name).strip().lower().split("/")[-1]


def slot_entry(registry, slot):
    ent = registry.get("evaluator") if slot == "evaluator" else registry.get("writers", {}).get(slot)
    return ent if isinstance(ent, dict) else {}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def price_ok(p):
    """input and output prices must be above zero: with a zero price every call costs nothing and the cap never
    stops the run.  The cached-input price may be zero."""
    return (isinstance(p, dict) and all(_num(p.get(k)) for k in ("input", "cached", "output"))
            and p["input"] > 0 and p["output"] > 0 and p["cached"] >= 0)


def family_of(entry):
    f = entry.get("family")
    return norm_model(f) if isinstance(f, str) and f.strip() else None


def same_model(a, b):
    """two registry entries name the same underlying model: same name, same family, or the name of one is the
    other's family followed by a suffix (dated snapshot, speed tier)."""
    ma, mb, fa, fb = norm_model(a.get("model") or ""), norm_model(b.get("model") or ""), family_of(a), family_of(b)
    return bool(ma == mb or (fa and fa == fb) or (fb and ma.startswith(fb)) or (fa and mb.startswith(fa)))


def limit_field_of(env, slot):
    return env.get(ENV_PREFIX[slot] + "_MAX_TOKENS_FIELD", LIMIT_FIELDS[0]).strip()


def check_problem(entry, model, limit_field):
    """why a recorded endpoint check does not open the gate (None = it does).  `entry` is the object printed by
    endpoint_check(); the temperature-0 repeat only has to be recorded, since a failed repeat changes what the
    texts mean (one draw per prompt), not whether the run is safe to start."""
    if not isinstance(entry, dict):
        return "is not recorded"
    if entry.get("live") is not True:
        return "was not made with real calls"
    if not (isinstance(entry.get("date"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["date"])):
        return "has no date"
    if not (isinstance(entry.get("model"), str) and isinstance(model, str) and norm_model(entry["model"]) == norm_model(model)):
        return "was made for another model"
    if "returned_model" not in entry or not (entry["returned_model"] is None or isinstance(entry["returned_model"], str)):
        return "does not record the returned model field"
    if entry.get("limit_field") != limit_field:
        return "was made with another token-limit field"
    if entry.get("max_tokens_honoured") is not True:
        return "does not show that the token limit is honoured"
    if not isinstance(entry.get("temperature0_repeat_identical"), bool):
        return "does not record the temperature-0 repeat"
    if entry.get("own_answers_when_interleaved") is not True:
        return "does not show that interleaved calls get their own answers"
    return None


def live_refusals(env, registry, check_slot=None):
    """reasons why a live run is refused (empty list = allowed).  Pure: reads only the two mappings and, for the
    budget condition, the cap file.  Never returns or prints a secret value.

    check_slot: the gate of an endpoint check of that endpoint.  Conditions 1-3 are unchanged, conditions 4-5 are
    applied to that endpoint only (the checking client calls no other), and of condition 6 nothing is asked: the
    record of the checked endpoint is what the check produces, and the other endpoints are not called."""
    why = []
    if env.get(ENV_PAID, "") != "1":
        why.append(f"{ENV_PAID} is not 1")
    bf = env.get(ENV_BUDGET, "").strip()
    if not bf or not Path(bf).expanduser().is_file():
        why.append(f"budget cap file ({ENV_BUDGET}) does not exist")
    elif repository_of(bf) is not None:
        why.append("budget cap file must lie outside the repository and outside every other git working tree")
    else:
        try:
            Budget(Path(bf).expanduser())
        except (ValueError, OSError) as e:
            why.append(f"budget cap file is not usable: {e}")
    ev = slot_entry(registry, "evaluator")
    writers = [slot_entry(registry, w) for w in ("writer_a", "writer_b")]
    if not (isinstance(ev.get("model"), str) and ev["model"].strip()):
        why.append("evaluator model is not registered")
    else:
        for slot in ENV_PREFIX:
            if family_of(slot_entry(registry, slot)) is None:
                why.append(f"no registered model family for {slot}")
        if any(same_model(ev, w) for w in writers):
            why.append("evaluator model equals a writer model (same name, same family, or one name is the other's family plus a suffix)")
    for slot in ((check_slot,) if check_slot else tuple(ENV_PREFIX)):
        pfx, ent = ENV_PREFIX[slot], slot_entry(registry, slot)
        if not price_ok(ent.get("usd_per_mtok")):
            why.append(f"no registered unit price for {slot} (input and output prices must be above zero)")
        m = env.get(pfx + "_MODEL", "").strip()
        if not m or not isinstance(ent.get("model"), str) or norm_model(m) != norm_model(ent["model"]):
            why.append(f"{pfx}_MODEL is unset or differs from the registered {slot} model")
        for suf in ("_BASE_URL", "_API_KEY"):
            if not env.get(pfx + suf, "").strip():
                why.append(f"{pfx}{suf} is unset")
        lf = limit_field_of(env, slot)
        if lf not in LIMIT_FIELDS:
            why.append(f"{pfx}_MAX_TOKENS_FIELD must be one of {', '.join(LIMIT_FIELDS)}")
        if not check_slot:
            problem = check_problem((registry.get("endpoint_checks") or {}).get(slot), ent.get("model"), lf)
            if problem:
                why.append(f"endpoint check of {slot} {problem}")
        try:
            extra = json.loads(env.get(pfx + "_EXTRA_JSON", "").strip() or "{}")
            if not isinstance(extra, dict) or set(extra) & set(PROTECTED):
                raise ValueError
        except ValueError:
            why.append(f"{pfx}_EXTRA_JSON must be a JSON object without the fields {', '.join(PROTECTED)}")
    return why


# ------------------------------------------------------------------------------------------------ estimates / keys
def count_chars(text):
    """(CJK and full-width characters, all other characters)."""
    cjk = sum(1 for ch in text if 0x2E80 <= ord(ch) <= 0x9FFF or 0xF900 <= ord(ch) <= 0xFAFF
              or 0xFF00 <= ord(ch) <= 0xFFEF or 0x2010 <= ord(ch) <= 0x2027)
    return cjk, len(text) - cjk


def est_tokens(text, cjk_tok=CJK_TOK, other_tok=OTHER_TOK):
    c, o = count_chars(text)
    return int(math.ceil(c * cjk_tok + o * other_tok))


def message_chars(messages):
    c = o = 0
    for m in messages:
        a, b = count_chars(m["content"])
        c, o = c + a, o + b
    return c, o


def est_input_tokens(messages, cjk_tok=CJK_TOK, other_tok=OTHER_TOK):
    c, o = message_chars(messages)
    return int(math.ceil(c * cjk_tok + o * other_tok)) + MSG_OVERHEAD * len(messages)


def request_key(model, messages, max_tokens, dry, extra=None):
    blob = json.dumps({"m": model, "msg": messages, "t": 0, "mt": max_tokens, "dry": bool(dry), "x": extra or {}},
                      sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def cost_usd(price, n_in, n_cached, n_out):
    return (max(0, n_in - n_cached) * price["input"] + n_cached * price["cached"] + n_out * price["output"]) / 1e6


def _count(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


# ------------------------------------------------------------------------------------------------ budget
class Budget:
    """Spend cap kept in the cap file itself: {"cap_usd": x, "spent_usd": y, "calls": n}.  The file must already
    exist (it is created by whoever approves the budget, never by this client).  The client holds a lock next to
    the file while it runs, so the read-modify-write below never races with another run."""

    def __init__(self, path):
        self.path = Path(path)
        d = self._read()
        cap = d.get("cap_usd")
        if not _num(cap) or cap <= 0:
            raise ValueError("cap_usd must be a positive number")
        self.cap = float(cap)

    def _read(self):
        d = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError("cap file must hold a JSON object")
        return d

    def spent(self):
        return float(self._read().get("spent_usd", 0.0))

    def precheck(self, worst_usd):
        s = self.spent()
        if s + worst_usd > self.cap:
            raise BudgetExceeded(f"stopped before the call: spent {s:.4f} + worst case {worst_usd:.4f} > cap {self.cap:.2f} USD")

    def charge(self, usd):
        d = self._read()
        d["spent_usd"] = round(float(d.get("spent_usd", 0.0)) + float(usd), 8)
        d["calls"] = int(d.get("calls", 0)) + 1
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.path)
        return d["spent_usd"]


# ------------------------------------------------------------------------------------------------ transport
def http_post(url, api_key, body, timeout_s):
    """one POST on a fresh connection; -> decoded JSON object.  Raises TransportError, which keeps a status code
    and a fixed label only: neither the response body nor the exception text (key fragments, upstream addresses)."""
    req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST", headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + api_key, "Connection": "close"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")
        except Exception:                                    # the body is only used to pick a label
            detail = ""
        raise TransportError(e.code, detail) from None
    except (OSError, http.client.HTTPException, ValueError) as e:      # no usable response (URLError, timeouts, resets, bad JSON)
        cause = getattr(e, "reason", None)
        raise TransportError(None, type(cause if isinstance(cause, BaseException) else e).__name__) from None


@dataclass
class CallResult:
    text: str
    role: str
    model: str
    dry_run: bool
    cached: bool
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None
    error: str | None = None
    finish_reason: str | None = None
    returned_model: str | None = None
    tokens_estimated: bool | None = None


# ------------------------------------------------------------------------------------------------ client
class ModelClient:
    _locks = ()

    def __init__(self, out_dir, *, live=False, env=None, registry=None, transport=None, timeout_s=120.0,
                 max_retries=2, retry_wait_s=2.0, check_slot=None, max_fail_streak=MAX_FAIL_STREAK,
                 max_reject_total=MAX_REJECT_TOTAL, max_parse_streak=MAX_PARSE_STREAK):
        self.env = os.environ if env is None else env
        self.registry = load_registry() if registry is None else registry
        self.out_dir = require_outside_repository(out_dir, "the ledger and raw conversations")
        if check_slot is not None and check_slot not in ENV_PREFIX:
            raise ValueError(check_slot)
        self.check_slot = check_slot
        if live:
            why = live_refusals(self.env, self.registry, check_slot)
            if why:
                raise LiveRefused("live run refused: " + "; ".join(why))
        self.live = bool(live)
        self.transport = transport or http_post
        self.timeout_s, self.retry_wait_s = timeout_s, retry_wait_s
        self.max_retries = 0 if check_slot else max_retries          # a failed probe is a finding, not retried
        self.max_fail_streak, self.max_reject_total, self.max_parse_streak = max_fail_streak, max_reject_total, max_parse_streak
        self._fail_streak, self._reject_total, self._parse_streak = defaultdict(int), defaultdict(int), defaultdict(int)
        self._in_excess = defaultdict(int)       # largest (measured - estimated) input tokens seen per endpoint
        self._sent = 0
        # model field each endpoint returned in its recorded check; a different one later stops the run
        checks = self.registry.get("endpoint_checks") or {}
        self._expected_model = {s: checks[s]["returned_model"] for s in ENV_PREFIX
                                if s != check_slot and isinstance(checks.get(s), dict) and "returned_model" in checks[s]}
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self._locks = [FileLock(self.out_dir / LOCK_NAME)]
        try:
            self.budget = None
            if self.live:
                cap = Path(self.env[ENV_BUDGET]).expanduser()
                self._locks.append(FileLock(cap.with_name(cap.name + ".lock")))
                self.budget = Budget(cap)
            self.ledger_path, self.raw_path = self.out_dir / "ledger.jsonl", self.out_dir / "raw_calls.jsonl"
            self._cache = {}
            if self.raw_path.exists():
                with self.raw_path.open(encoding="utf-8") as fh:
                    for line in fh:
                        try:
                            r = json.loads(line)
                            self._cache[r["key"]] = r
                        except (ValueError, KeyError, TypeError):      # a line cut off by a killed run
                            continue
        except BaseException:
            self.close()
            raise

    def close(self):
        """release the locks (also done when the process ends)."""
        locks, self._locks = self._locks, ()
        for lk in locks:
            lk.release()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    # ---------------------------------------------------------------- configuration
    def model(self, role):
        slot = SLOT_OF[role]
        if self.live:
            return self.env[ENV_PREFIX[slot] + "_MODEL"].strip()
        m = slot_entry(self.registry, slot).get("model")
        return m if isinstance(m, str) and m.strip() else f"unregistered-{slot}"

    def _extra(self, slot):
        raw = self.env.get(ENV_PREFIX[slot] + "_EXTRA_JSON", "").strip() if self.live else ""
        return json.loads(raw) if raw else {}

    # ---------------------------------------------------------------- one call
    def chat(self, role, messages, *, purpose, max_tokens, tag=None, fake=None, use_cache=True):
        """use_cache=False: the request is sent even if the same one was answered before (repeat probes of the
        endpoint check)."""
        slot = SLOT_OF[role]
        if self.check_slot is not None and slot != self.check_slot:
            raise LiveRefused(f"this client only checks the {self.check_slot} endpoint")
        model, extra = self.model(role), self._extra(slot)
        key = request_key(model, messages, max_tokens, not self.live, extra)
        in_chars = message_chars(messages)
        hit = self._cache.get(key) if use_cache else None
        if hit is not None:
            res = CallResult(hit["text"], role, model, not self.live, True, hit.get("input_tokens"),
                             hit.get("output_tokens"), 0.0, finish_reason=hit.get("finish_reason"),
                             tokens_estimated=hit.get("tokens_estimated"))
            self._log(key, res, purpose, tag, max_tokens, in_chars, 0.0, {"tokens_estimated": hit.get("tokens_estimated")})
            return res
        if self.check_slot is not None and self._sent >= CHECK_MAX_CALLS:
            raise RunAborted(f"an endpoint check sends at most {CHECK_MAX_CALLS} requests")
        self._sent += 1
        t0 = time.time()
        if not self.live:
            text = fake if fake is not None else json.dumps({"dry_run": True, "key": key[:12]})
            res = CallResult(text, role, model, True, False, est_input_tokens(messages), est_tokens(text), 0.0,
                             tokens_estimated=True)
            info = {"tokens_estimated": True}
        else:
            try:
                res, info = self._live(slot, role, model, messages, max_tokens, extra)
            except BudgetExceeded as e:                                # recorded, then the run stops
                res = CallResult("", role, model, False, False, None, None, getattr(e, "charged", None) or None,
                                 error="budget_exceeded")
                self._log(key, res, purpose, tag, max_tokens, in_chars, time.time() - t0, {"stop": str(e)})
                raise
        self._log(key, res, purpose, tag, max_tokens, in_chars, time.time() - t0, info)
        if res.error is None:
            row = {"key": key, "role": role, "model": model, "dry_run": res.dry_run, "messages": messages,
                   "max_tokens": max_tokens, "text": res.text, "input_tokens": res.input_tokens,
                   "output_tokens": res.output_tokens, "tokens_estimated": info.get("tokens_estimated"),
                   "finish_reason": info.get("finish_reason"), "ts": time.time()}
            with self.raw_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            self._cache[key] = row
        self._watch(slot, res, info)
        return res

    def _live(self, slot, role, model, messages, max_tokens, extra):
        assert self.live and self.env.get(ENV_PAID) == "1"            # belt and braces
        pfx = ENV_PREFIX[slot]
        url = self.env[pfx + "_BASE_URL"].strip().rstrip("/") + "/chat/completions"
        api_key = self.env[pfx + "_API_KEY"].strip()
        price = slot_entry(self.registry, slot)["usd_per_mtok"]
        est_in = est_input_tokens(messages)
        body = {**extra, "model": model, "messages": messages, "temperature": 0, limit_field_of(self.env, slot): max_tokens,
                "stream": False}
        err, status, attempts, charged = None, None, 0, 0.0
        for attempt in range(self.max_retries + 1):
            # worst case: estimated input, raised by the largest shortfall of that estimate seen on this endpoint
            # (a relay that prepends tokens to every request), plus max_tokens of output
            worst = cost_usd(price, est_in + self._in_excess[slot], 0, max_tokens)
            try:
                self.budget.precheck(worst)                            # stop BEFORE the cap would be passed
            except BudgetExceeded as e:
                e.charged = charged                                    # what earlier attempts of this call already cost
                raise
            attempts += 1
            try:
                data = self.transport(url, api_key, body, self.timeout_s)     # fresh connection every call
                choice = data["choices"][0]
                text = choice["message"].get("content")
                finish = choice.get("finish_reason")
                usage = data.get("usage")
            except TransportError as e:
                err, status = e.kind, e.status
                if e.status in FATAL_HTTP:
                    break
                if e.status is None:               # no response: the provider may still bill -> charge the worst case
                    self.budget.charge(worst)
                    charged += worst
            except (KeyError, IndexError, TypeError, AttributeError):         # answered, but not a chat completion
                err, status = "malformed_response", None
                self.budget.charge(worst)
                charged += worst
            else:
                return self._settle(slot, role, model, text, finish, usage, data.get("model"), price, est_in,
                                    max_tokens, worst, attempts, charged)
            if attempt < self.max_retries:
                time.sleep(self.retry_wait_s * (attempt + 1))
        return (CallResult("", role, model, False, False, None, None, charged, error=err),
                {"attempts": attempts, "http_status": status})

    def _settle(self, slot, role, model, text, finish, usage, back, price, est_in, max_tokens, worst, attempts, charged):
        """account for an answered request and decide whether the answer is usable."""
        u = usage if isinstance(usage, dict) else {}
        n_in, n_out = _count(u.get("prompt_tokens")), _count(u.get("completion_tokens"))
        det, cd = u.get("prompt_tokens_details"), u.get("completion_tokens_details")
        n_cached = _count(det.get("cached_tokens") if isinstance(det, dict) else u.get("prompt_cache_hit_tokens")) or 0
        measured = n_in is not None and n_out is not None
        usd = cost_usd(price, n_in, n_cached, n_out) if measured else worst     # no usage -> charge the worst case
        spent = self.budget.charge(usd)
        if measured:
            self._in_excess[slot] = max(self._in_excess[slot], n_in - est_in)
        text = text if isinstance(text, str) else ""
        back = back if isinstance(back, str) else None
        expected = self._expected_model.get(slot, _UNSET)
        mismatch = expected is not _UNSET and norm_model(back or "") != norm_model(expected or "")
        error = ("model_mismatch" if mismatch else "truncated" if finish == "length"
                 else None if text.strip() else "empty_answer")
        info = {"tokens_estimated": not measured, "cached_tokens": n_cached, "attempts": attempts,
                "reasoning_tokens": (cd.get("reasoning_tokens") if isinstance(cd, dict) else u.get("reasoning_tokens")),
                "returned_model": back, "finish_reason": finish if isinstance(finish, str) else None,
                "model_mismatch": mismatch, "spent_usd": spent}
        return (CallResult(text, role, model, False, False, n_in if measured else est_in,
                           n_out if measured else max_tokens, charged + usd, error=error,
                           finish_reason=info["finish_reason"], returned_model=back, tokens_estimated=not measured), info)

    # ---------------------------------------------------------------- stop rules
    def _watch(self, slot, res, info):
        """stop rules on the transport side; the call that fires one is already in the ledger."""
        if info.get("model_mismatch"):
            raise RunAborted(f"{slot}: the returned model field differs from the one recorded in the endpoint check")
        if res.error is None:
            self._fail_streak[slot] = 0
            return
        self._fail_streak[slot] += 1
        status = info.get("http_status")
        if status in STOP_NOW_HTTP:
            raise RunAborted(f"{slot}: {res.error}")
        if status in REJECT_HTTP:
            self._reject_total[slot] += 1
            if self._reject_total[slot] >= self.max_reject_total:
                raise RunAborted(f"{slot}: {self._reject_total[slot]} rejected requests ({res.error})")
        if self._fail_streak[slot] >= self.max_fail_streak:
            raise RunAborted(f"{slot}: {self._fail_streak[slot]} failed calls in a row (last: {res.error})")

    def note_parse(self, role, ok, cached=False):
        """the caller reports whether it could parse an answer of `role`.  MAX_PARSE_STREAK failures in a row on
        one role stop the run.  Answers replayed from the cache are not counted."""
        if cached:
            return
        if ok:
            self._parse_streak[role] = 0
            return
        self._parse_streak[role] += 1
        if self._parse_streak[role] >= self.max_parse_streak:
            raise RunAborted(f"{role}: {self._parse_streak[role]} answers in a row could not be parsed")

    def _log(self, key, res, purpose, tag, max_tokens, in_chars, latency, info):
        row = {"ts": time.time(), "key": key, "role": res.role, "slot": SLOT_OF[res.role], "model": res.model,
               "purpose": purpose, "tag": tag or {}, "dry_run": res.dry_run, "cached": res.cached,
               "input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "max_tokens": max_tokens,
               "in_chars": list(in_chars), "out_chars": list(count_chars(res.text)), "cost_usd": res.cost_usd,
               "latency_s": round(latency, 4), "error": res.error, **(info or {})}
        with self.ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------------------------------------ endpoint check
CHECK_MAX_CALLS = 12
CHECK_LIMIT = 20
ECHO = ("ALPHA-7341", "BRAVO-9052")
# two echo prompts and two repeat probes, interleaved; the token-limit probe second
CHECK_ORDER = ("echo0", "count", "probe0", "echo1", "probe1", "echo0", "probe0", "echo1", "probe1", "probe0", "probe1")


def _user(text):
    return [{"role": "user", "content": text}]


DEFAULT_PROBES = ((_user("Name three prime numbers between 50 and 100, comma separated."), 500),
                  (_user("Name three even numbers between 50 and 100, comma separated."), 500))


def endpoint_check(client, slot, probes=None, today=None):
    """The endpoint check of one slot, through the gated client: same cap file, same ledger format, at most
    CHECK_MAX_CALLS requests, no retries, cache bypassed.  -> the object to record under endpoint_checks.<slot>
    of the registry (booleans, counts and the returned model field; no answer text).

    probes: two different (messages, max_tokens) pairs for the repeat item; run_v55 passes prompts of the kind the
    endpoint will get in the run (never one that holds a hidden state).
    Items, following the project's four-item endpoint rule:
      1. model field         what the endpoint returns as `model`, and whether it reports usage
      2. token limit         a long answer asked with a limit of CHECK_LIMIT tokens must end with finish_reason
                             "length" within the limit
      3. temperature-0 repeat  each probe sent three times: are the three answers identical?
      4. interleaving        (replaces the rule's concurrency item: this client sends one request at a time) the
                             two echo prompts and the two probes alternate; every echo answer must hold its own
                             token and not the other one, i.e. no answer arrived out of step
    The rule's extra streamed call is not made: this client never streams.
    A dry-run goes through the same sequence with stand-in answers and marks the object live = False, which the
    gate does not accept."""
    role = next(r for r, s in SLOT_OF.items() if s == slot)
    probes = tuple(probes or DEFAULT_PROBES)
    if len(probes) != 2 or probes[0][0] == probes[1][0]:
        raise ValueError("two different repeat probes are needed")
    requests = {"echo0": (_user(f"Reply with exactly this text and nothing else: {ECHO[0]}"), 200),
                "echo1": (_user(f"Reply with exactly this text and nothing else: {ECHO[1]}"), 200),
                "count": (_user("Count from 1 to 200, comma separated."), CHECK_LIMIT),
                "probe0": probes[0], "probe1": probes[1]}
    fakes = {"echo0": ECHO[0], "echo1": ECHO[1], "count": "1, 2, 3", "probe0": "dry-run 0", "probe1": "dry-run 1"}
    got = defaultdict(list)
    for n, name in enumerate(CHECK_ORDER):
        messages, limit = requests[name]
        got[name].append(client.chat(role, messages, purpose="check/" + name.rstrip("01"), max_tokens=limit,
                                     tag={"check": slot, "n": n}, fake=fakes[name], use_cache=False))
    live, first, cnt = client.live, got["echo0"][0], got["count"][0]
    reps = [got["probe0"], got["probe1"]]
    within = cnt.output_tokens <= CHECK_LIMIT if cnt.tokens_estimated is False else len(cnt.text) <= 8 * CHECK_LIMIT
    return {
        "slot": slot, "model": client.model(role), "live": live, "date": today or time.strftime("%Y-%m-%d"),
        "limit_field": limit_field_of(client.env, slot),
        "returned_model": first.returned_model if live else None,
        "usage_reported": (first.tokens_estimated is False) if live else None,
        "max_tokens_probe": {"limit": CHECK_LIMIT, "finish_reason": cnt.finish_reason,
                             "completion_tokens": cnt.output_tokens if cnt.tokens_estimated is False else None},
        "max_tokens_honoured": bool(cnt.finish_reason == "length" and within) if live else None,
        "temperature0_repeat_identical": all(r.error is None for rs in reps for r in rs) and all(
            len({r.text for r in rs}) == 1 for rs in reps) if live else None,
        "repeat_distinct_answers": [len({r.text for r in rs}) for rs in reps] if live else None,
        "own_answers_when_interleaved": all(r.error is None and ECHO[i] in r.text and ECHO[1 - i] not in r.text
                                            for i in (0, 1) for r in got[f"echo{i}"]) if live else None,
        "concurrency": "not used: the V55 client sends one request at a time",
        "stream": "not used: the V55 client never streams",
        "calls": len(CHECK_ORDER),
        "failed_calls": sorted(r.error for name, rs in got.items() for r in rs
                               if r.error and not (name == "count" and r.error == "truncated")),
        "cost_usd": round(sum(r.cost_usd or 0.0 for rs in got.values() for r in rs), 6),
    }
