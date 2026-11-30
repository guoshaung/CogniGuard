from experiments.cogniguard_c2_diag_20261130 import c2fix


def test_toy_counterexample_and_fix():
    r = c2fix.toy()
    assert abs(r["requester_excess_stitched"] - 0.16) < 1e-9          # md.py logic leaks: P(s|D) = 1/2 > 0.34
    assert r["requester_posterior_stitched"]["D"] == {4: 0.5, 5: 0.5}
    assert all(v <= 1e-9 for v in r["joint_fix_excess"].values())     # joint channel is safe for every view
    assert abs(r["joint_fix_value"]) < 1e-9                           # ...and here must refuse everything
