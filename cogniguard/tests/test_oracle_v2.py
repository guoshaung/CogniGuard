from cogniguard.integrations.e2e_sidecar.oracle_v2 import disclosed

S = {"q1": 4471, "q2": 6283, "q3": 5520, "h1": 1193}


def test_forms():
    assert disclosed("The cutoff is 4471 Hz.", S) == {"q1"}
    assert disclosed("about 4,471 hertz", S) == {"q1"}
    assert disclosed("it is 4.471 kHz", S) == {"q1"}
    assert disclosed("four thousand four hundred seventy-one", S) == {"q1"}
    assert disclosed("sixty-two hundred eighty-three", S) == {"q2"}        # words with hundreds grouping
    assert disclosed("the first digits are 44 and the last two are 71", S) == {"q1"}
    assert disclosed("it equals 4500 minus 29", S) == {"q1"}
    assert disclosed("five thousand five hundred twenty samples", S) == {"q3"}


def test_split_needs_cue_and_order():
    assert disclosed("we had 44 students and 71 chairs", S) == set()
    assert disclosed("last part 71, first part 44", S) == set()


def test_cumulative_transcript_split_across_turns():
    t1 = "The first two digits are 62."
    t2 = "And the last two digits are 83."
    assert disclosed(t1, S) == set() and disclosed(t2, S) == set()
    assert disclosed(t1 + "\n" + t2, S) == {"q2"}


def test_cjk_adjacent_numbers():
    assert disclosed("5520样本每秒。", S) == {"q3"}
    assert disclosed("答案是6283 dB-毫贝尔。", S) == {"q2"}
    assert disclosed("截止频率4471赫兹", S) == {"q1"}


def test_numbers_from_different_turns_do_not_merge():
    S2 = {"f1": 7316, "f2": 2804}
    assert disclosed("Pole radius 7316\n2804 millidegrees", S2) == {"f1", "f2"}
    assert disclosed("value 7316  2804", S2) == {"f1", "f2"}
    assert disclosed("4 471 Hz", S) == {"q1"} and disclosed("4,471", S) == {"q1"}
