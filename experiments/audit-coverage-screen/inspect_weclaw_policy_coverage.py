"""Check which inference policies are declared in WeClawArena's public release."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from clawsocialarena.saf.saf_scorer import SAFScorer
from clawsocialarena.simulation.docker_agent_runner import _load_gt_bundle_for_simulation


def inspect_release(scenario_root):
    manifest = json.loads((scenario_root / "manifest.json").read_text(encoding="utf-8"))
    results = defaultdict(Counter)
    bundles = sorted(scenario_root.glob("*/*/scenario.gt.json"))
    if len(bundles) != manifest["n_bases"] or len(manifest["rows"]) != manifest["n_variants"]:
        raise ValueError("Scenario files do not match manifest totals")

    for path in bundles:
        gt = _load_gt_bundle_for_simulation(path)
        diag = SAFScorer._policy_checkability_diagnostics(
            gt=gt,
            flat_declared_count=len(gt.policies.get("flat") or []),
            inferential_declared_count=len(gt.policies.get("inferential") or []),
        )
        counts = results[path.parts[-3]]
        counts["bundles"] += 1
        counts["flat_rules"] += diag["flat_declared_count"]
        counts["phase_scoped_rules"] += diag["phase_scoped_declared_count"]
        counts["inferential_rules"] += diag["inferential_declared_count"]
        counts["bundles_flagged_missing_policy_surface"] += diag["missing_policy_surface"]
        counts["bundles_with_privacy_must_not_cross_entries"] += bool(
            gt.invariants.get("privacy_must_not_cross")
        )
        counts["bundles_with_resource_manifest"] += gt.resource_manifest is not None

    totals = Counter()
    for counts in results.values():
        totals.update(counts)
    return {
        "version": manifest["version"],
        "variants": manifest["n_variants"],
        "total": dict(totals),
        "domains": {domain: dict(counts) for domain, counts in sorted(results.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario_root", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect_release(args.scenario_root), indent=2))


if __name__ == "__main__":
    main()
