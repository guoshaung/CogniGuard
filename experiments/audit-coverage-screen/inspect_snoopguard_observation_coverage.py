"""Recount aggregate cross-group coverage from the SnoopGuard artifact."""
import argparse
from collections import defaultdict
import datetime
import json
from pathlib import Path
import pickle


class DataOnlyUnpickler(pickle.Unpickler):
    """Read the data containers used by the pinned artifact without arbitrary imports."""

    def find_class(self, module, name):
        approved = {("collections", "defaultdict"): defaultdict,
                    ("builtins", "set"): set,
                    ("datetime", "datetime"): datetime.datetime,
                    ("datetime", "timezone"): datetime.timezone,
                    ("datetime", "timedelta"): datetime.timedelta}
        if (module, name) not in approved:
            raise pickle.UnpicklingError(f"Unexpected artifact type {module}.{name}")
        return approved[module, name]


def read_file(directory, name):
    with (directory / f"{name}.pickle").open("rb") as file:
        return DataOnlyUnpickler(file).load()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_analysis_directory", type=Path)
    args = parser.parse_args()
    source = args.artifact_analysis_directory
    bots = read_file(source, "bot_users")
    user_groups = read_file(source, "user_to_channels")
    encounters = read_file(source, "bot_encounters")
    readers = {row["id"] for row in bots if row["bot_chat_history"]}
    assert set(encounters) <= readers

    # Counters contain source identifiers only in memory. The report and
    # stdout carry aggregate counts and never retain subject-level rows.
    single_group = {}
    multiple_same_bot = set()
    multiple_different_bots = set()
    bot_observations = defaultdict(int)

    pair_total = 0
    repeated_pair_total = 0
    for bot, subjects in encounters.items():
        for subject, grouped in subjects.items():
            groups = set(grouped)
            assert groups and groups == user_groups[subject] & user_groups[bot]
            bot_observations[subject] += 1
            pair_total += 1
            if len(groups) > 1:
                multiple_same_bot.add(subject)
                repeated_pair_total += 1
            else:
                group, = groups
                previous = single_group.setdefault(subject, group)
                if previous != group:
                    multiple_different_bots.add(subject)
    assert set(bot_observations) <= set(user_groups)

    single_bot_subjects = {s for s, count in bot_observations.items() if count == 1}
    count_only_undecidable = {s for s, count in bot_observations.items()
                              if count > 1 and s not in multiple_same_bot}
    assert len(single_bot_subjects - multiple_same_bot) + len(count_only_undecidable) + len(
        multiple_same_bot) == len(bot_observations)
    joint_only = multiple_different_bots - multiple_same_bot
    assert joint_only <= count_only_undecidable
    # A stronger marginal baseline also knows the person's number of active
    # groups in the corpus, but it does not equate groups from different bots.
    with_total_group_count = {s for s in count_only_undecidable if len(user_groups[s]) > 1}
    assert joint_only <= with_total_group_count
    print(json.dumps(dict(
        active_users=len(user_groups), bots_total=len(bots), bots_metadata_history_enabled=len(readers),
        history_enabled_bots_with_encounters=len(encounters), users_with_at_least_one_eligible_bot=len(bot_observations),
        user_bot_pairs=pair_total, repeated_user_bot_pairs=repeated_pair_total,
        cross_group_users_one_bot_sufficient=len(multiple_same_bot),
        cross_group_users_at_least_two_bots_required=len(joint_only),
        cross_group_users_supported_with_any_number_of_bots=len(multiple_same_bot | joint_only),
        per_bot_counts_only_positive=len(multiple_same_bot),
        per_bot_counts_only_undecidable=len(count_only_undecidable),
        per_bot_counts_only_undecidable_true_under_full_group_join=len(joint_only),
        per_bot_counts_only_undecidable_false_under_full_group_join=len(count_only_undecidable - joint_only),
        total_group_count_and_per_bot_counts_undecidable=len(with_total_group_count),
        total_group_count_and_per_bot_counts_undecidable_true=len(joint_only),
        total_group_count_and_per_bot_counts_undecidable_false=len(with_total_group_count - joint_only),
        artifact_user_bot_group_counts_verified_against_recorded_group_sets=pair_total), indent=2))


if __name__ == "__main__":
    main()
