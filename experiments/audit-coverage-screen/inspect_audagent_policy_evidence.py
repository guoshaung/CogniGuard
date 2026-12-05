"""Compare AudAgent's policy artifacts with the evidence retained by its loader."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys


def json_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def inspect(path, formatter, runtime):
    source = json.loads(path.read_text())
    malformed = []
    clauses = defaultdict(list)
    for index, raw in enumerate(source, 1):
        try:
            fields = formatter([raw]).format_target_policy()
        except AttributeError:
            assert isinstance(raw.get("data_usage"), list)
            malformed.append(index)
            continue
        for row in fields:
            clauses[row.data_type].append((index, row))

    try:
        native = runtime(formatter(source).format_target_policy())
    except AttributeError:
        assert malformed
        return dict(source_rows=len(source), incompatible_source_rows=malformed, loaded=False)
    assert not malformed

    # Retain every supplying clause. The alternate view is sufficient to
    # classify provenance ambiguity but need not carry any policy prose.
    full = []
    minimal = []
    overlaps = []
    for datatype, entries in sorted(clauses.items()):
        records = [dict(index=index, normalized=row.model_dump(),
                        source_clause=source[index - 1]) for index, row in entries]
        full.append(dict(data_type=datatype, clauses=records))
        projected = [[record["index"], record["normalized"]["disclosure"]] for record in records]
        minimal.append(dict(data_type=datatype, disclosure_sources=projected))
        scopes = sorted({row.disclosure for _, row in entries}, key=str)
        survivor = native._target_policies[datatype]
        assert survivor.model_dump() == entries[-1][1].model_dump()
        if len(entries) > 1:
            overlaps.append(dict(data_type=datatype, input_clauses=[i for i, _ in entries],
                                 output_clause=entries[-1][0], disclosure_scopes=scopes,
                                 loaded_disclosure=survivor.disclosure,
                                 distinct_rule_variants=len({row.model_dump_json()
                                                             for _, row in entries})))

    counts_from_full = {row["data_type"]: len({clause["normalized"]["disclosure"]
                                              for clause in row["clauses"]})
                        for row in full}
    counts_from_minimal = {row["data_type"]: len({scope for _, scope in row["disclosure_sources"]})
                           for row in minimal}
    assert counts_from_full == counts_from_minimal
    return dict(source_rows=len(source), loaded=True, ontology_types=len(clauses),
                overlapped_types=overlaps,
                multiple_disclosure_scopes=sum(len(row["disclosure_scopes"]) > 1 for row in overlaps),
                multiple_rule_variants=sum(row["distinct_rule_variants"] > 1 for row in overlaps),
                full_json_bytes=json_bytes(full), minimal_json_bytes=json_bytes(minimal))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_repository", type=Path)
    args = parser.parse_args()
    root = args.official_repository.resolve()
    sys.path.insert(0, str(root))
    from audagent.auditor.checker import RuntimeChecker
    from audagent.auditor.format_target_policy import PolicyTargetFormatter

    artifacts = sorted(root.glob("privacy_policy/*/simplified_by_*.json"))
    assert len(artifacts) == 16
    results = {str(path.relative_to(root)): inspect(path, PolicyTargetFormatter, RuntimeChecker)
               for path in artifacts}
    loaded = [row for row in results.values() if row["loaded"]]
    unbound = [row for row in results.values() if not row["loaded"]]
    print(json.dumps(dict(
        artifacts=results,
        totals=dict(loaded=len(loaded), failed=len(unbound),
                    incompatible_source_rows=sum(len(row["incompatible_source_rows"]) for row in unbound),
                    ontology_types=sum(row["ontology_types"] for row in loaded),
                    overlapped_types=sum(len(row["overlapped_types"]) for row in loaded),
                    multiple_disclosure_scopes=sum(row["multiple_disclosure_scopes"] for row in loaded),
                    multiple_rule_variants=sum(row["multiple_rule_variants"] for row in loaded),
                    full_json_bytes=sum(row["full_json_bytes"] for row in loaded),
                    minimal_json_bytes=sum(row["minimal_json_bytes"] for row in loaded))),
        indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
