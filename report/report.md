# Distributionally robust newsvendor assortment

## Model

The Phase A model orders before demand and protects expected sales under an event-wise Wasserstein ambiguity set. The order vector has the paper's purchase-budget equality. Affine leftover policies give the sparse LP. Column generation prices missing policy coefficients, uses strategic column selection, and checks KKT feasibility at stalls. Phase B adds listing binaries and a common shelf constraint, charges purchase and shortage costs, and uses zero salvage. Branch-and-price fixes first-stage listing variables and shares policy columns across nodes. [Model card](../docs/MODEL_CARD.md)

## Replication

CG and the direct LP agreed on 9/9 tested instances. The largest relative difference was 1.1e-15. CG was faster than the direct LP in 5/9 paired solves and faster than Benders in 5/9. The pilot dropped 10×500, 20×100. CG had the slowest median time for 20×20. Table entries are medians. [Acceptance](../results/replication_acceptance.csv) [Paired comparisons](../results/paired_replication.csv)

| Items × samples | Direct s | CG s | Benders s | CG pricing s (share) | Benders pricing s (share) |
|---|---:|---:|---:|---:|---:|
| 10x25 | 3.05 | 2.81 | 4.15 | 0.15 (3.7%) | 3.68 (88.7%) |
| 10x50 | 6.23 | 3.75 | 8.58 | 0.02 (0.6%) | 7.67 (89.4%) |
| 20x20 | 23.67 | 59.33 | 35.21 | 0.53 (0.9%) | 32.97 (93.6%) |

## Extension

B1 rounds the CG relaxation and re-solves with listings fixed. B2 branches on listings. The nested Phase A check retains its budget and revenue accounting. Small tests verify the zero-radius SAA limit, shelf and radius monotonicity, and agreement with exhaustive assortments.

## Results

The baseline pilot retained 2/9 sizes (10×50, 10×100). B2 was faster in 33/90 paired finishes and its maximum absolute objective difference was 8.6e-12. It had higher median paired speed in the following (items, samples, radius, shelf ratio) cells. (10, 50, 5, 0.4), (10, 50, 5, 1.0), (10, 100, 1, 0.4), (10, 100, 5, 0.7). B1 was faster in 84/90, with median cost regret 67.56. [Per-seed speedups and gaps](../results/paired_assortment.csv) [Cells](../results/news_methods_by_cell.csv) [Pilot decisions](../results/news_size_decisions_b.csv)

| Items × samples | Method | Finished / logged | Median s | PAR2 s | Pricing s (share) |
|---|---|---:|---:|---:|---:|
| 10x50 | B0 | 45/45 | 20.22 | 32.36 | 0.00 (0.0%) |
| 10x50 | B1 | 45/45 | 5.01 | 5.20 | 0.76 (15.9%) |
| 10x50 | B2 | 45/45 | 26.38 | 27.95 | 1.83 (6.5%) |
| 10x100 | B0 | 45/45 | 42.07 | 57.41 | 0.00 (0.0%) |
| 10x100 | B1 | 45/45 | 10.23 | 10.54 | 1.16 (11.6%) |
| 10x100 | B2 | 45/45 | 49.97 | 57.28 | 4.18 (8.3%) |

DR listings differed from SAA in 33/90 cases. Regret uses the best realized profit of the three fixed designs on each paired draw. The table shows medians across matched cases. The CSV separates purchase, listing and shortage expenses. Unsold units have zero salvage. Foregone sales on leftovers are recorded separately. [Hold-out results](../results/news_oos.csv) [Paired designs](../results/paired_news_oos.csv)

| Sampler | Paired cases | DR − SAA mean profit | DR − SAA lower-tail profit | Mean regret DR / SAA / mean |
|---|---:|---:|---:|---:|
| correlated | 90 | -0.45 | -0.31 | 10.48 / 9.88 / 19.24 |
| generating | 90 | -0.47 | -3.16 | 10.15 / 9.39 / 21.15 |
| mean_shift | 90 | +0.04 | -2.26 | 6.50 / 6.29 / 23.72 |
| outside_box | 90 | +5.60 | +5.60 | 0.00 / 6.99 / 51.05 |
| shifted_pareto | 90 | +0.17 | +0.22 | 4.45 / 4.96 / 23.45 |

In the middle-radius and middle-shelf penalty slice, shifted-Pareto median DR regret was 0.05× → 2.88, 0.1× → 3.33, 0.25× → 3.84, 0.5× → 3.48, 1× → 4.32. [Penalty slice](../results/summary_news_penalty.csv)

## Conclusions

DR's median mean regret was lower under the Pareto shift and outside the box. SAA's was lower under generating and correlated demand. The generating law uses an inner box within the paper's support framework. The audit places all test laws outside the fitted sets. It uses marginal Wasserstein lower bounds for bounded laws and support violations for the Pareto and outside-box laws. [Membership audit](../results/news_oos_membership.csv)

## Limitations

The assortment timings cover the sizes that passed the local pilot. Time limits are censored and penalized at twice the cap in PAR2. The port uses HiGHS and Wasserstein ambiguity. The source does not quantify the affine-policy approximation gap. The timing ledger preserves 2 repeated measurements with both attempts and the flag reason. [Repeat audit](../results/news_measurement_repeats.csv) [Per-call timings](../results/news_calls.csv)

```text
python -m pip install .
python -m pytest -q
python -m src.news_experiments --phase a --jobs 3
python -m src.news_experiments --phase b --jobs 2
python -m src.news_experiments --phase b --jobs 2 --retry-flagged
python -m src.news_oos_runs --jobs 2
python -m src.news_membership
python -m src.news_report
```
