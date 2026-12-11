# Budgeted robust location and transportation

## Problem and algorithms

We study a variant of the Zeng and Zhao location-transportation problem. Adding a shortage penalty gives feasible recourse for every design and demand. The numerical results are **not comparable to those of the original paper**. [Zeng and Zhao, *Solving two-stage robust optimization problems using a column-and-constraint generation method*](https://doi.org/10.1016/j.orl.2013.05.003)

Open facilities with $y_i\in\{0,1\}$ and install $0\le z_i\le K_i y_i$. For integer $\Gamma$, demand is $d=\bar d+\hat d\odot g$, with $g\in G_\Gamma=\{g\in[0,1]^J:\sum_j g_j\le\Gamma\}$. The objective is $\min_{y,z}\{f^\top y+a^\top z+\max_{g\in G_\Gamma}Q(z,d)\}$, where

$$
\begin{aligned}
Q(z,d)&=\min_{x,u\ge0}\left\{\sum_{ij}c_{ij}x_{ij}+p^\top u:\ \sum_j x_{ij}\le z_i,\quad \sum_i x_{ij}+u_j\ge d_j\right\}\\
&=\max_{\mu\ge0,\,0\le\pi\le p}\left\{d^\top\pi-z^\top\mu:\ \pi_j-\mu_i\le c_{ij}\right\}.
\end{aligned}
$$

Both algorithms minimize $f^\top y+a^\top z+\eta$ in the master. Its best bound gives a lower bound. Evaluating a design with the shared separation MIP gives an upper bound. Separation maximizes dual recourse over binary budget vertices and uses $p_j$ to linearize $g_j\pi_j$.

**Single-cut Benders.** Start with $\eta\ge0$. At an incumbent, solve separation and add $\eta\ge(d^k)^\top\pi^k-\sum_i\mu_i^k z_i$. A previously seen demand can yield a distinct cut.

**C&CG.** Start with the nominal scenario. Add a shipment and shortage block for each new worst-case demand and constrain $\eta$ to dominate its recourse cost. A repeated scenario certifies convergence.

## Instances

Coordinates are uniform on $[0,1]^2$ and $c_{ij}$ is 10 times Euclidean distance. Nominal demands are discrete uniform from 20 through 60. Use $\hat d_j=0.5\bar d_j$, $K_i\sim U[0.4,0.8]\,D$ and $p_j=5\max_i c_{ij}$, with $D=\sum_j\bar d_j$. The calibrated costs are $f_i=0.45\bar cD/I$ and $a_i=0.30\bar c$, where $\bar c$ is the mean route cost. Calibration used seeds 0-19 and nominal designs opened 43.1% of facilities on average. Experiments used seeds 1-5. [Settings](../results/report_parameters.csv) and [calibration](../results/calibration_summary.csv)

## Results

**E1 correctness.** At 4×8 and $\Gamma\in\{0,1,2,3\}$, both methods agreed with the deterministic equivalent on all 20 cases. The maximum relative differences were 9.03e-15 for Benders and 4.66e-15 for C&CG. [E1 summary](../results/summary_e1.csv)

**E2 algorithm comparison.** Wall seconds and iterations are medians [min-max] over seeds. The relative gap tolerance was `1e-06` and the cap was 600 s. A dagger marks groups containing time-limited runs, whose observed times and iterations are included. Both 12×30 pilots at $\Gamma=15$ timed out, so the remaining cases at that size were dropped. The summaries use same-limit reruns for 5 standby-affected measurements. [E2 summary](../results/summary_e2.csv)

| Size | $\Gamma$ | Benders s | Benders it. | C&CG s | C&CG it. |
|--------|------:|-------------------------:|--------------:|-------------------------:|-------------:|
| 5×10 | 1 | 8.0 [4.4-11.8] | 12 [11-23] | 0.9 [0.7-4.8] | 3 [3-5] |
| 5×10 | 3 | 7.3 [2.2-8.3] | 14 [11-22] | 0.7 [0.4-1.7] | 3 [2-6] |
| 5×10 | 5 | 17.6 [8.1-25.1] | 16 [8-21] | 6.1 [2.6-14.5] | 5 [3-7] |
| 8×15 | 1 | 149.5 [45.2-178.1] | 56 [18-62] | 12.3 [9.6-13.2] | 4 [4-4] |
| 8×15 | 4 | 103.2 [18.1-255.2] | 49 [18-74] | 9.6 [2.2-59.2] | 6 [3-7] |
| 8×15 | 8 | 366.4 [67.4-429.6] | 52 [19-60] | 65.1 [25.0-67.7] | 6 [5-8] |
| 10×20 | 1 | 227.7 [152.8-350.3] | 80 [61-114] | 10.6 [6.7-22.3] | 4 [3-5] |
| 10×20 | 5 | 600.0 [600.0-600.0] † | 45 [39-48] | 281.9 [88.6-372.2] | 9 [5-12] |
| 10×20 | 10 | 600.0 [600.0-600.0] † | 44 [29-52] | 414.7 [306.2-600.0] † | 7 [7-10] |

\clearpage

**E3 value of robustness.** The table reports seed medians of total cost and shortage frequency. Mean (M), standard deviation (SD) and P95 summarize 2,000 paired draws per sampler and seed. Uniform draws perturb each customer independently. Stress draws put full deviations on a random quarter-budget subset. Worst cost uses the largest evaluation budget for each size. Time-limit incumbents account for 1/40 designs. [E3 summary](../results/summary_e3.csv)

| Size | $\Gamma_d$ | Nominal | Worst | Uniform M / SD / P95 | Stress M / SD / P95 | Short U / S |
|-------|-----:|---------:|---------:|-------------------------:|-------------------------:|------------------:|
| 8×15 | 0 | 2,892 | 9,955 | 8,284 / 839 / 9,713 | 5,766 / 389 / 6,328 | 100% / 100% |
| 8×15 | 1 | 2,933 | 9,035 | 7,377 / 832 / 8,794 | 4,855 / 375 / 5,423 | 100% / 100% |
| 8×15 | 4 | 3,141 | 6,586 | 4,955 / 803 / 6,353 | 3,334 / 48 / 3,398 | 95.95% / 0.15% |
| 8×15 | 8 | 3,275 | 3,734 | 3,597 / 85 / 3,690 | 3,441 / 42 / 3,509 | 1.60% / 0% |
| 10×20 | 0 | 3,520 | 13,246 | 10,908 / 1,014 / 12,565 | 7,160 / 452 / 8,018 | 100% / 100% |
| 10×20 | 1 | 3,561 | 12,304 | 9,970 / 1,007 / 11,610 | 6,242 / 443 / 7,095 | 100% / 100% |
| 10×20 | 5 | 3,728 | 8,574 | 6,275 / 976 / 7,879 | 3,970 / 51 / 4,053 | 99.40% / 0.05% |
| 10×20 | 10 | 3,956 | 4,519 | 4,346 / 112 / 4,449 | 4,144 / 48 / 4,211 | 3.10% / 0% |

## Conclusions

C&CG had lower median wall time in 9/9 groups and fewer median iterations in 9/9. Benders was faster at 5×10, $\Gamma=5$, seed 3 (14.21 vs. 14.53 s). The observed win was narrow. At the higher budgets of the largest retained size, Benders frequently hit the cap. The largest pilot yielded no certified comparison.

Half-budget designs pay more at nominal demand and incur lower mean and tail costs under uniform perturbations. Quarter-budget designs achieve the lowest stress mean and tail costs at both sizes. Shortage falls sharply with larger design budgets under uniform sampling, which can generate demand outside the chosen budget. The penalty still permits shortage in worst-cost scenarios. The optional stochastic baseline was omitted.

## Limitations

The study uses small instances from one generator and HiGHS in place of a commercial solver. It uses neither branch-and-Benders-cut nor tuned cut strategies. The timing comparison applies to this instance family and solver configuration.

## Next steps

Test scenario reduction inside C&CG as proposed in Prompt 5. Retain the full separation oracle to certify the final design and measure the effect on master size and wall time.

**Reproduce from the repository root**

```text
python -m pip install .
python -m src.report --reproduce
```

The command resumes existing CSVs. A fresh checkout with an empty `results/` reruns the study and regenerates the figures. Pandoc with XeLaTeX also exports the PDF.

\clearpage

## Figures

![Runtime vs. demand budget. Points are seed medians and whiskers show the observed minimum and maximum. A cross marks a group containing a time limit.](../results/figures/runtime.png){width=95%}

![Lower and upper bounds by iteration for 8×15, budget 4, seed 5, closest to the median C&CG runtime in this group. In the rerun, Benders took 35 iterations and C&CG took 6.](../results/figures/convergence.png){width=95%}

\clearpage

![Sample mean and 95th-percentile total cost by design budget. Each point is the median across seeds of the indicated sample statistic.](../results/figures/robustness.png){width=95%}
