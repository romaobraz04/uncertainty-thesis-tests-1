# Distributionally robust newsvendor assortment

## Model

The Phase A model orders before demand and protects expected sales under an event-wise Wasserstein ambiguity set. The order vector has the paper's purchase-budget equality. Affine leftover policies give the sparse LP. Column generation prices missing policy coefficients, uses strategic column selection, and checks KKT feasibility at stalls. Phase B adds listing binaries and a common shelf constraint, charges purchase and shortage costs, and uses zero salvage. Branch-and-price fixes first-stage listing variables and shares policy columns across nodes. [Model card](../docs/MODEL_CARD.md)

## Replication

CG and the direct LP agreed on 9/9 tested instances. The largest relative difference was 1.1e-15. CG was faster than the direct LP in 5/9 paired solves and faster than Benders in 5/9. The pilot dropped 10×500, 20×100. Timing evidence concerns the retained archive prefixes. [Acceptance](../results/replication_acceptance.csv) [Paired comparisons](../results/paired_replication.csv)

| Items × samples | Direct median s | CG median s | Benders median s | CG pricing share |
|---|---:|---:|---:|---:|
| 10x25 | 3.05 | 2.81 | 4.15 | 3.7% |
| 10x50 | 6.23 | 3.75 | 8.58 | 0.6% |
| 20x20 | 23.67 | 59.33 | 35.21 | 0.9% |

## Extension

The monolithic model is the reference for cost regret. B1 rounds the CG relaxation and re-solves with its listings fixed. B2 branches on the listings. The nested Phase A check retains the original budget and revenue accounting. Small tests verify the SAA limit, shelf and radius monotonicity, and the optimum against exhaustive assortments.

## Results

The assortment grid has no finished measurements.

No complete DR, SAA and mean-demand hold-out comparison is available.

## Conclusions

The paired results identify the instances where decomposition helped. Finished-run medians describe completed runs and PAR2 incorporates time limits. Pricing shares are measured for each solver call, including event subproblems and KKT checks. Hold-out comparisons use common draws across designs.

## Limitations

The port uses HiGHS and Wasserstein ambiguity. The paper's other ambiguity model is documented in the model card. The source gives no numerical bound on the loss from restricting policies to the affine class, so that gap is unquantified here. The timing comparison is specific to these data, solver settings and hardware.

```text
python -m pip install .
python -m pytest -q
python -m src.news_experiments --phase all --jobs 3
python -m src.news_oos_runs --jobs 3
python -m src.news_report
```
