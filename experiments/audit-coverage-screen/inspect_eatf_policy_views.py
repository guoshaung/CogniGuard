"""Compare actual EATF relying-party verdicts under a closed published case universe."""

import argparse
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from types import ModuleType

ASSURANCE = {"low": 0, "medium": 1, "high": 2}
VIEWS = {"policy_a": (0,), "policy_b": (1,), "joint": (0, 1)}


def load(archive, path):
    return json.loads(archive.read("artifact/" + path))


def read_verdicts(archive, tag):
    rows = load(archive, f"results-policy-{tag}/evaluation-results.json")["results"]
    by_id = {row["case_id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError(f"Duplicate case ID under policy {tag}")
    return by_id


def policy_a_field_predicate(case, policy, oracle):
    identity_floor = ASSURANCE[policy["min_identity_assurance"]]
    broker_floor = ASSURANCE[policy["broker"]["min_assurance"]]
    low_identity = any(
        ASSURANCE[item.get("assurance", oracle.D_IDENTITY_ASSURANCE)] < identity_floor
        for item in case["identities"]
    )
    low_broker_or_disallowed_scope = any(
        item["scope"] not in policy["accepted_scopes"]
        or (
            item.get("broker")
            and ASSURANCE[item.get("broker_assurance", oracle.D_BROKER_ASSURANCE)] < broker_floor
        )
        for item in case["actions"]
    )
    return low_identity or low_broker_or_disallowed_scope


def json_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def packaged_fields(archive):
    by_case = defaultdict(list)
    for name in archive.namelist():
        if not name.startswith("artifact/corpus/generated-mutants/") or not name.endswith(".aep"):
            continue
        with zipfile.ZipFile(io.BytesIO(archive.read(name))) as package:
            metadata = json.loads(package.read("metadata.json"))
        if metadata["case_id"] != name.split("/")[3]:
            raise ValueError(name)
        by_case[metadata["case_id"]].append(metadata)
    return by_case


def packaged_predicate(metadata, policy):
    identity_floor = ASSURANCE[policy["min_identity_assurance"]]
    broker_floor = ASSURANCE[policy["broker"]["min_assurance"]]
    return any(
        (
            item["evidence_role"] == "identity"
            and ASSURANCE[item["identity_assurance"]] < identity_floor
        ) or (
            item["evidence_role"] == "action"
            and (
                item["action_scope"] not in policy["accepted_scopes"]
                or (item.get("broker_id") and ASSURANCE[item["broker_assurance"]] < broker_floor)
            )
        )
        for item in metadata
    )


def inspect(path):
    with zipfile.ZipFile(path) as archive:
        plan = load(archive, "corpus/case_plan_mutants.json")
        policies = [
            load(archive, f"policies/{name}.json")
            for name in ("org-a-policy", "org-b-archive-policy")
        ]
        results = [read_verdicts(archive, tag) for tag in ("a", "b")]
        packages = packaged_fields(archive)
        oracle = ModuleType("eatf_spec_oracle")
        source = archive.read("artifact/src/spec_oracle.py")

    # The published oracle is a read-only module separate from the verifier and package metadata.
    exec(compile(source, "EATF v0.2.3 spec_oracle.py", "exec"), oracle.__dict__)
    cases = {case["case_id"]: case for case in plan["cases"]}
    if len(cases) != len(plan["cases"]) or any(set(result) != set(cases) for result in results):
        raise ValueError("The case plan and both archived tables must cover the same case IDs")
    if set(packages) != set(cases):
        raise ValueError("The packaged evidence must cover the same case IDs")

    possible = defaultdict(lambda: defaultdict(set))
    candidates = defaultdict(lambda: defaultdict(Counter))
    query_views = {}
    ground_truth = {}
    counts = Counter()
    for case_id, case in cases.items():
        # Only the oracle sees hypothetical case data. The query sees verdicts, not the case ID.
        scenario = {"verification_time": plan["verification_time"], **case}
        override = case.get("policy_override", {})
        effective = [oracle.deep_merge(policy, override) for policy in policies]
        predictions = [oracle.evaluate_entry(scenario, policy) for policy in effective]
        derived = tuple(result["verdict"] for result in predictions)
        actual = tuple(result[case_id]["verdict"] for result in results)
        counts["policy_a_oracle_disagreements"] += derived[0] != actual[0]
        counts["policy_b_oracle_disagreements"] += derived[1] != actual[1]
        counts["policy_b_serialized_expected_disagreements"] += (
            results[1][case_id]["expected_verdict"] != actual[1]
        )
        counts["policy_verdicts_differ"] += actual[0] != actual[1]

        truth = policy_a_field_predicate(case, effective[0], oracle)
        ground_truth[case_id] = truth
        counts["target_positive"] += truth
        for view, offsets in VIEWS.items():
            simulated_view = tuple(derived[index] for index in offsets)
            possible[view][simulated_view].add(truth)
            candidates[view][simulated_view][str(truth).lower()] += 1
            query_views.setdefault(case_id, {})[view] = tuple(actual[index] for index in offsets)

        checks = {"identity.assurance", "action.scope", "action.broker"}
        source_checks = any(
            rule in checks and status == "fail" for rule, status in predictions[0]["checks"]
        )
        # Generic broker failure is broader than the specific broker assurance predicate.
        counts["predicate_true_without_matching_oracle_failure"] += truth and not source_checks
        metadata = packages[case_id]
        counts["package_metadata_records"] += len(metadata)
        counts["full_packaged_metadata_bytes"] += json_size([effective[0]["policy_id"], metadata])
        full_decision = packaged_predicate(metadata, effective[0])
        counts["full_metadata_wrong"] += full_decision != truth
        counts["full_metadata_positive"] += full_decision
        counts["joint_verdict_only_bytes"] += json_size(actual)

    verdicts = defaultdict(list)
    for case_id, views in query_views.items():
        for name, observation in views.items():
            options = possible[name][observation]
            decision = next(iter(options)) if len(options) == 1 else None
            verdicts[name].append(decision)
            counts[f"{name}_undecidable"] += decision is None
            counts[f"{name}_wrong"] += decision is not None and decision != ground_truth[case_id]
            counts[f"{name}_positive"] += decision is True
    paired_cases = zip(verdicts["policy_a"], verdicts["policy_b"], verdicts["joint"], strict=True)
    counts["joint_only_confirmed_positive"] = sum(
        a is None and b is None and both is True
        for a, b, both in paired_cases
    )
    return {
        "cases": len(cases),
        "counts": dict(sorted(counts.items())),
        "compatible_source_predicate_by_view": {
            name: {"/".join(key): dict(values) for key, values in sorted(groups.items())}
            for name, groups in candidates.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_zip", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_zip), indent=2))


if __name__ == "__main__":
    main()
