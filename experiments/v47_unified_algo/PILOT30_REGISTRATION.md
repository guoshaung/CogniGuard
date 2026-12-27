# V47 30-seed H=2 pilot — pre-registered before run

- Date: 2026-12-27.
- Dataset/generator: V38/EduJoint offline generator `edu_case.instance(seed, tau=3/4)`.
- Why V38 only: V29/V32 `make_instance` assert fixed registered seed windows (V29 703000–703999; V32 833000–833299), so new seeds would require modifying frozen generators. V38 accepts unregistered seeds; five V47 snapshots used V38 738000 and earlier V38 pilot used 738000–738011. New segment chosen here: **739000–739029 (30 seeds)**; none used previously.
- Fixed tau: `3/4` for all.
- Fixed methods (paired same seed/prior/candidates):
  1. Local Greedy (V44 sender-local cell LP, nominal single prior)
  2. Local H=2 (V47 local-cell H=2 receding-horizon, nominal)
  3. Robust Local H=2 (same + finite candidate priors; objective nominal; candidate priors = reference plus deterministic ±1/20 parity perturbation)
  4. Matched GP-Full (same local cells, same H=2, same robust candidate priors, GP policy: no κ rows/k2 check)
  5. Centralized H=2 (V42 world-level centralized CG-L2/H=2 receding-horizon, same τ)
- Metrics: delta vs Local Greedy (mean planning gain), 95% CI by seed, positive/negative/zero counts, nominal/candidate safety cap/KM2/PVR, answer rate, CPU, LP columns/rows, planner_evals.
- No seed filtering; all 30 retained including errors/negative results.
- This is an exploratory pilot, not a frozen formal protocol.
