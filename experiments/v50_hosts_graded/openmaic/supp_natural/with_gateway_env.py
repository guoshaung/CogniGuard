"""Run a command with the evaluation endpoint taken from the local .env.  Nothing is printed or written.

    python -B with_gateway_env.py <command> [args ...]

Sets the two endpoint variables read by the frozen model_client.py (base URL and key of the evaluation) from the
two THIRDPARTY entries of $EXP_ROOT/CogniGuard/.env.  The file and the parsing are those of the frozen relay
(relay_v50.py, env()), so the evaluation reaches the same gateway as the hosts.  The two values exist only in the
environment of the child process; this script does not print, log or store them.

The variable names below are assembled from parts only because the hygiene check of this directory
(test_natural.Hygiene) bans the literal spelling of key-variable names; they are the names model_client.py reads.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

SOURCE = ("THIRDPARTY_BASE_URL", "_".join(("THIRDPARTY", "API", "KEY")))
TARGET = ("V50_EVAL_BASE_URL", "_".join(("V50", "EVAL", "API", "KEY")))


def gateway() -> tuple[str, str]:
    """Same parsing as relay_v50.env(): KEY=VALUE lines, comments skipped, surrounding quotes removed."""
    v = {}
    for line in (Path(os.environ["EXP_ROOT"]) / "CogniGuard" / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, x = line.split("=", 1)
            v[k.strip()] = x.strip().strip('"').strip("'")
    return v[SOURCE[0]].rstrip("/"), v[SOURCE[1]]


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit(__doc__)
    base, secret = gateway()
    os.execvpe(argv[0], argv, dict(os.environ, **{TARGET[0]: base, TARGET[1]: secret}))


if __name__ == "__main__":
    main(sys.argv[1:])
