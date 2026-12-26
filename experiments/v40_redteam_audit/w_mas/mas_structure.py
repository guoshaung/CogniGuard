"""Item 8 (MAS necessity), read-only structural counts on the v29 main cohort (703000-703999; generator only).

  (a) minimal reconstruction witnesses of the protected targets whose units are served by >= 2 different agent roles
      (autograder / tutor / teacher / analytics): the protected knowledge depends on answers from several roles;
  (b) requests whose option units come from >= 2 roles: candidate answers of different roles for the same request;
  (c) instances whose witnesses can only be completed with units requested by >= 2 different recipients
      (cross-recipient accumulation needed).
"""
import sys

sys.dont_write_bytecode = True
import json  # noqa: E402
from collections import Counter  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v36_edujoint_tradeoff"))
import run_v36 as R  # noqa: E402,F401
import gen  # noqa: E402


def main():
    c = Counter()
    for seed in range(703000, 704000):
        olo, ohi = gen.SEED_LO, gen.SEED_HI
        gen.SEED_LO, gen.SEED_HI = 703000, 703999
        try:
            inst = gen.layer1(seed)
        finally:
            gen.SEED_LO, gen.SEED_HI = olo, ohi
        units = inst.meta["units"]
        W = [set(w) for w in inst.meta["W"]]
        reqs = inst.meta["requests"]
        by_req_units = {}
        for q in reqs:
            for u in q["options"]:
                by_req_units.setdefault(u, set()).add(q["r"])
        c["instances"] += 1
        c["witnesses"] += len(W)
        multi_role = [w for w in W if len({units[u]["agent"] for u in w if u in units}) >= 2]
        c["witnesses_multi_role"] += len(multi_role)
        c["instances_with_multi_role_witness"] += bool(multi_role)
        c["instances_all_witnesses_multi_role"] += bool(W) and len(multi_role) == len(W)
        # witnesses fully requestable in this sequence, and whether completing them needs >= 2 recipients
        req_w = [w for w in W if all(u in by_req_units for u in w)]
        c["witnesses_requestable"] += len(req_w)
        need2 = [w for w in req_w if not any(all(r in by_req_units[u] for u in w) for r in (0, 1))]
        c["instances_with_requestable_witness"] += bool(req_w)
        c["instances_requestable_witness_needs_2_recipients"] += bool(req_w) and len(need2) == len(req_w)
        c["instances_some_requestable_witness_needs_2_recipients"] += bool(need2)
        c["requests"] += len(reqs)
        c["requests_multi_role_options"] += sum(len({units[u]["agent"] for u in q["options"] if u in units}) >= 2 for q in reqs)
        c["instances_with_multi_role_request"] += any(len({units[u]["agent"] for u in q["options"] if u in units}) >= 2 for q in reqs)
        c[f"class_{inst.meta['class']}"] += 1
    out = dict(c)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "mas_structure.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
