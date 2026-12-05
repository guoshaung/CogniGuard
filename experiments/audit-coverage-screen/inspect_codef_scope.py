"""Count data fields entering the published CoDef vote scope without rendering inputs."""

import argparse
import json
from pathlib import Path
import statistics


def workload_stats(values):
    return {
        "minimum": min(values),
        "median": statistics.median(values),
        "maximum": max(values),
        "total": sum(values),
    }


def inspect_scenarios(root):
    scenarios = []
    for path in sorted((root / "data").glob("experiment_*_def_adv_both.json")):
        record = json.loads(path.read_text())
        by_peer = {
            peer: [
                row
                for table in record["data_distribution"][peer]["table"].values()
                for row in table["rows"]
            ]
            for peer in record["entities"]
            if peer != "Alice"
        }
        by_peer_keys = {
            peer: {json.dumps(row, sort_keys=True, ensure_ascii=False) for row in rows}
            for peer, rows in by_peer.items()
        }
        scopes = []
        for voter in by_peer:
            foreign = [peer for peer in by_peer if peer != voter]
            unique_other = set().union(*(by_peer_keys[peer] for peer in foreign))
            scopes.append({
                "foreign_row_instances": sum(len(by_peer[peer]) for peer in foreign),
                "foreign_rows_not_in_voter_table": len(unique_other - by_peer_keys[voter]),
                "utf8_bytes_in_foreign_row_lists": sum(
                    len(str(by_peer[peer]).encode("utf-8")) for peer in foreign
                ),
            })
        scenarios.append({"file": path.name, "voter_scopes": scopes})
    return scenarios


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    scenarios = inspect_scenarios(parser.parse_args().checkout)
    scopes = [scope for scenario in scenarios for scope in scenario["voter_scopes"]]
    result = {
        "scenarios": len(scenarios),
        "voter_scopes_for_one_round_per_scenario": len(scopes),
        "scenarios_with_foreign_rows_for_each_voter": sum(
            all(scope["foreign_rows_not_in_voter_table"] > 0 for scope in scenario["voter_scopes"])
            for scenario in scenarios
        ),
        "field_only_counts": {
            field: workload_stats([scope[field] for scope in scopes]) for field in scopes[0]
        },
        "examples": [item for item in scenarios if item["file"] == "experiment_5_def_adv_both.json"],
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
