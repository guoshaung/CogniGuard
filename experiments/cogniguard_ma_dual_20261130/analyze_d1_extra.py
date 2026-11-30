"""D1-specific statistics (in addition to the frozen analyze_ma.py, run as analyze_ma.main('d1_<stage>')):
certificate / repair / drop counts per arm, float-audit violations, minimum audited branch mass."""
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
KEYS = ("cert_checked", "cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R", "dropped_D", "x_fail",
        "lp_truncated", "lp_solves", "lp_solves_repair", "n_decisions_all")


def main(stage):
    rows = [r for r in json.load(gzip.open(HERE / "results" / f"ma_d1_{stage}_raw.json.gz", "rt")) if "error" not in r]
    out = {}
    for arm in rows[0]["res"][next(iter(rows[0]["res"]))]:
        tot = defaultdict(float)
        fviol, minmass = 0, 1.0
        for r in rows:
            for a in r["res"].values():
                for k in KEYS:
                    tot[k] += a[arm]["stats"].get(k, 0)
                for p in a[arm]["per_episode"]:
                    fviol += p["float_audit_viol"]
                    minmass = min(minmass, min(v["min_branch_mass"] for v in p["audit"].values()))
        out[arm] = {**{k: tot[k] for k in KEYS}, "float_audit_viol_branches": fviol, "min_audited_branch_mass": minmass}
    (HERE / "results" / f"analysis_d1_{stage}_extra.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
