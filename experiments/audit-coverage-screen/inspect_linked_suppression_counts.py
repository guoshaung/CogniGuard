"""Recalculate overlapping suppression counts in de Wolf and Giessing's Tables 1–4."""

import json

# Whole-table counts and counts after the authors exclude cells in earlier
# tables, in the order in which their Appendix lists the tables.
PUBLISHED = {
    "instance_1": {
        "ModAd": ((73, 677), (73, 652)),
        "ModFull": ((96, 709), (96, 671)),
        "Trad": ((75, 788), (75, 763)),
    },
    "instance_2": {
        "ModAd": ((73, 710, 77), (73, 685, 54)),
        "ModFull": ((96, 709, 101), (96, 671, 71)),
        "Trad": ((76, 794, 79), (76, 768, 53)),
    },
}


def main():
    result = {}
    for instance, methods in PUBLISHED.items():
        result[instance] = {}
        for method, (per_table, distinct) in methods.items():
            if len(per_table) != len(distinct) or any(
                reported < unique for reported, unique in zip(per_table, distinct)
            ):
                raise ValueError(f"Inconsistent cell counts for {instance} {method}")
            result[instance][method] = {
                "table_cell_occurrences": sum(per_table),
                "distinct_suppressed_cells": sum(distinct),
                "additional_occurrences_of_linked_cells": sum(per_table) - sum(distinct),
            }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
