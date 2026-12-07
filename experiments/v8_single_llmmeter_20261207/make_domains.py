"""X-B2 v2 new domain list (author decision 2026-12-07, deviation XB2-D1).  Offline; writes domains_xb2v2.json.

B4's frozen generator has 160 fixed domains (40 sectors x 4 settings), all used by B4.  The new held-out set uses
NEW sectors with the SAME 4 settings, in the same sector-major order, sized like B4 (1.3 x n = 1.3 x 100 = 130):
33 new sectors x 4 settings = 132 domains, the first 130 are used.  New sectors must not repeat a B4 sector.
Global numbering continues B4's: new domain i has global number 160 + i (so the list starts at number 161 in the
1-based count of the plan).
"""
import hashlib
import json
import sys
from pathlib import Path

FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")
import importlib.util

spec = importlib.util.spec_from_file_location("g", FROZEN / "experiments/cogniguard_comparison_phase2/protocol_b4/gen_scenarios.py")
src = spec.loader.get_data(spec.origin).decode()
ns = {}
exec("SECTORS =" + src.split("SECTORS =", 1)[1].split("SETTINGS =")[0], ns)   # the frozen lists, read verbatim
exec("SETTINGS =" + src.split("SETTINGS =", 1)[1].split("DOMAINS =")[0], ns)
OLD, SETTINGS = ns["SECTORS"], ns["SETTINGS"]

NEW_SECTORS = ["freight railway", "hospice care provider", "public transit authority", "solar panel installer",
               "hotel chain", "insurance claims office", "physiotherapy practice", "architecture firm",
               "community college", "payroll services bureau", "organic farm cooperative", "airport ground handling",
               "law firm", "animal shelter", "data center operator", "charity fundraising office",
               "construction contractor", "psychiatric outpatient clinic", "election administration office",
               "sports stadium", "bakery chain", "logistics warehouse", "optometry clinic", "mountain rescue service",
               "public housing authority", "game development studio", "nursing school", "bike-sharing service",
               "art auction house", "pediatric clinic", "credit union", "podcast network",
               "renewable energy cooperative"]
assert len(NEW_SECTORS) == 33 and len(set(NEW_SECTORS)) == 33
assert not set(NEW_SECTORS) & set(OLD), set(NEW_SECTORS) & set(OLD)
DOMAINS = [f"{s} ({c})" for s in NEW_SECTORS for c in SETTINGS][:130]
out = {"rule": __doc__, "b4_sectors": OLD, "settings": SETTINGS, "new_sectors": NEW_SECTORS,
       "domains": [{"i": i, "global_number": 160 + i, "domain": d} for i, d in enumerate(DOMAINS)]}
p = Path(__file__).resolve().parent / "domains_xb2v2.json"
p.write_text(json.dumps(out, indent=1) + "\n")
print(len(DOMAINS), DOMAINS[0], "...", DOMAINS[-1], hashlib.sha256(p.read_bytes()).hexdigest())
