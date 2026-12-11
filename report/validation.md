# Model validation

The calibration uses paired budgets on the same seeded instances. Each
robust case first solves a static subset of scenarios selected before optimization.
Exact separation evaluates the design over the full uncertainty set. The design is
certified when the subset MIP's lower bound agrees with the separation MIP's upper
bound plus first-stage cost within the recorded tolerance. If the certificate does
not close, the calibration tries larger subsets selected independently of the
solver results. The calibration records completed runs only after certification.

The opening cost multiplies the fixed-cost coefficient by the mean route cost and
total nominal demand divided by the facility count. The per-unit capacity cost
multiplies the capacity-cost coefficient by the mean route cost. The shortage
rate counts binary scenarios whose total demand exceeds installed capacity beyond
the recorded tolerance. Every generated shortage penalty exceeds all route costs
to its customer, so optimal recourse uses spare capacity before leaving demand
unmet. The report also counts designs with any shortage and designs with shortage
in the scenario returned by separation.

Run `python -m src.validation` to refresh these tables. Calibration appends each
finished run to its CSV and reuses matching rows on restart. The solver versions,
machine information, and tolerances are recorded with the results.
[Run metadata](../results/meta.json)

The tables are generated from the saved CSV summaries.
[Calibration runs](../results/calibration_runs.csv), [calibration summary](../results/calibration_summary.csv), and [test results](../results/test_results.csv)

## Calibration check

| Metric | Gamma = 0 | Gamma = 4 | Paired check |
| --- | --- | --- | --- |
| Completed seeds | 20 | 20 |  |
| Facilities per instance | 8 | 8 |  |
| Customers per instance | 15 | 15 |  |
| Mean facilities open | 3.45 | 3.65 |  |
| Mean opening share | 43.1% | 45.6% |  |
| Designs in the 30% to 60% opening range | 20/20 | 18/20 | Pass at nominal demand |
| Mean installed capacity | 603.70 | 713.99 | 20/20 seeds increased |
| Mean installed capacity change |  |  | +110.29 |
| Binary scenarios with shortage | 0/20 | 81/38820 |  |
| Share of binary scenarios with shortage | 0.00% | 0.21% | Pass (limit 5%) |
| Designs with shortage in any scenario | 0/20 | 16/20 |  |
| Designs with shortage in the returned worst-cost scenario | 0/20 | 6/20 |  |
| Largest shortage in any scenario | 0.00 | 4.63 |  |
| Largest optimality certificate gap | 3.18e-12 | 2.99e-10 |  |
| Mean fixed cost | 616.49 | 658.05 |  |
| Mean capacity cost | 958.91 | 1134.49 |  |
| Mean worst-case recourse cost | 1300.20 | 1581.23 |  |
| Fixed-cost coefficient | 0.45 | 0.45 |  |
| Capacity-cost coefficient | 0.3 | 0.3 |  |

## Test results

| Test | Result |
| --- | --- |
| tests.test_decomposition::test_decompositions_match_enumeration[0-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[1-2] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[2-3] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[3-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[4-2] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[5-3] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[6-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[7-2] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[8-3] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[9-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[10-2] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[11-3] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[12-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[13-2] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[14-3] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[15-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[16-2] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[17-3] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[18-1] | Passed |
| tests.test_decomposition::test_decompositions_match_enumeration[19-2] | Passed |
| tests.test_decomposition::test_benders_repeated_scenario_can_need_another_cut | Passed |
| tests.test_decomposition::test_zero_time_limit_returns_a_certified_incumbent[solve_benders] | Passed |
| tests.test_decomposition::test_zero_time_limit_returns_a_certified_incumbent[solve_ccg] | Passed |
| tests.test_decomposition::test_timed_out_master_updates_only_with_reported_lower_bound | Passed |
| tests.test_models::test_recourse_strong_duality_on_100_random_inputs | Passed |
| tests.test_models::test_separation_matches_brute_force | Passed |
| tests.test_models::test_gamma_zero_equals_nominal | Passed |
| tests.test_models::test_deterministic_equivalent_is_nondecreasing_in_gamma | Passed |
| tests.test_models::test_deterministic_equivalent_handles_an_unused_binary_variable | Passed |
