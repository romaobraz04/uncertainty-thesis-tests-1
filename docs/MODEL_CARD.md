# Wang–Delage newsvendor model card

## Sources and scope

Equation numbers below refer to the supplied November 2021 preprint unless explicitly marked **accepted**. The preprint was read in full, including its proofs, computational sections and Benders appendix. The later author-accepted manuscript was checked for the corresponding formulation, algorithms, and purchase-cost variant. The published article is Wang and Delage, *INFORMS Journal on Computing*, 2024. [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf) · [Accepted manuscript](https://biblos.hec.ca/biblio/libreacces/48862996.pdf) · [Published article](https://doi.org/10.1287/ijoc.2022.0010)

## Orders, demand and recourse

The first-stage order vector is $x\ge 0$. With positive unit selling revenues $b$, purchase prices $c$ and budget $d$, the benchmark enforces $c^\top x=d$. At demand $u$, sales are $\min(x_i,u_i)$, leftovers have zero salvage value and there is no separate stockout charge. Maximizing worst-case expected operating revenue under this fixed expenditure is equivalent to minimizing

$$
 -b^\top x+\sup_{P\in\mathcal F}\mathbb E_P[Q(x,\tilde u)],\qquad
 Q(x,u)=\min_{y\ge 0}\{b^\top y:y\ge x-u\}.
$$

The optimal recourse is the positive part of $x-u$. The term $b^\top y$ represents revenue lost on unsold units. **Source** §3, (1)–(4) (accepted §3.1 and §3.3, same numbers). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

## Ambiguity sets and decision rules

The event-wise framework in §3.1 places probability restrictions on a discrete label $s$, conditional moment restrictions on $\tilde z=(\tilde u,\tilde v)$ within events, and conditional support restrictions $W_s$ on each label. Assumption 1 requires polyhedral representability. In the Type 1 Wasserstein example, $s$ labels a sample $\hat u_s$ with probability $1/N$. Assumption 3 specializes the ground metric to the $\ell_1$ norm. The demand marginal is supported on $[\underline u,\bar u]$ and is within radius $\theta$ of the empirical distribution. In the lifted set $W_s$, $v\ge\lVert u-\hat u_s\rVert_1$ and the aggregate moment is $\mathbb E[v]=\theta$. The epigraph slack allows equality in this lifted moment even when the transportation cost is below the radius. **Source** §3.1, Example 1 and §3.3, Assumption 3 and Corollary 1 (accepted §3.2 and Appendix B, Corollary 5). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

The EW-MAD example is a fixed-weight mixture of components with a common bounded box. Within component $s$, mean demand is $\mu_s$, and each mean absolute deviation about $\mu_s$ is bounded by the corresponding component of $\sigma_s$. Here $v_i$ majorizes $|u_i-\mu_{is}|$ and the moments are component-conditional. This is a separate specialization and uses LP (11). **Source** §3.1, Example 2 and §3.3, Corollary 2 (accepted §3.2 and Appendix B, Corollary 6, (17)). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

Each item's recourse in scenario $s$ is affine in the full demand vector and in the lifted variables. For Wasserstein, write $y_i(u,v,s)=y^0_{is}+(y^u_{is})^\top u+y^v_{is}v$, with coefficients indexed by the empirical label. All scenarios require $y_i\ge x_i-u_i$ and $y_i\ge 0$ on their entire lifted support. The label is part of the mathematical policy argument. It is not assumed to be observed in out-of-sample evaluation of physical stock or sales. **Source** §3.2, (4)–(7) (accepted §3.3, (4)–(6)). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

## Wasserstein LP

The full master is the affine-policy approximation (5), dualized as (10). The objective after eliminating its epigraph $\gamma$ is $-b^\top x+\theta\beta+N^{-1}\sum_s\alpha_s$. The following support-block notation gives the same row families. With $H_s(q,t)=\sup_{(u,v)\in W_s}(q^\top u-tv)$, the scenario objective row is

$$
\alpha_s\ge\sum_i b_i y^0_{is}+H_s\left(\sum_i b_i y^u_{is},\ \beta-\sum_i b_i y^v_{is}\right).
$$

Two feasibility blocks impose

$$
y^0_{is}\ge x_i+H_s(-e_i-y^u_{is},y^v_{is}),\qquad
y^0_{is}\ge H_s(-y^u_{is},y^v_{is}).
$$

For each block introduce $\eta^+,\eta^-\ge0$, set $a=q-\eta^++\eta^-$, impose $|a_j|\le w$ for all coordinates and $w\le t$, and use $a^\top\hat u_s+\bar u^\top\eta^+-\underline u^\top\eta^-$ as the dual upper bound. These are linear inequalities after expanding the absolute values. The model includes every scenario row from the start. **Source** (10a–b) for the objective, (10c–f) for the scenario objective block, (10g–j) for the leftover lower bound and (10k–o) for nonnegativity and variable domains (accepted Appendix B, (16)). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

### Approximation bound

The affine restriction gives an upper bound on the minimization with fully adjustable recourse. The LP, CG certificates, and Benders bounds concern the affine-policy problem. The paper does not supply a separate lower bound or prescribed gap estimate for the fully adjustable problem on these instances. Its approximation error therefore remains unquantified by the paper. The accepted manuscript also reports contextual and out-of-sample studies, which measure decision performance rather than certify this gap. **Source** §3.2, (4)–(5), §5 and Appendix A, (20)–(21) (accepted §§3.3, 5.2 and Appendix E.2). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf) · [Accepted manuscript](https://biblos.hec.ca/biblio/libreacces/48862996.pdf)

## Column generation and Benders

| Step | Specification and source |
|---|---|
| Full and restricted masters | Add inequality slacks and split free variables in the paper's standard form. The full LP is $\min c_m^\top\lambda: A\lambda=q,\ \lambda\ge0$, with $c_m$ denoting the master cost vector, distinct from purchase prices. The restricted master uses a subset $J'$ of columns. Its initial set keeps intercepts and lifted slopes, variables affecting the objective, and auxiliary variables needed for feasibility. Initially omit the primary demand slopes and support-dual columns. Preprint §4, (12)–(15), Proposition 1, Corollary 3 and Algorithm 1. Accepted §4.1, (7)–(10), Proposition 2 and Corollary 3. |
| Pricing | For an optimal restricted-master dual $\tau$, evaluate $\bar c_j=c_{m,j}-a_j^\top\tau$ on omitted columns. A negative value violates a full-master dual constraint. All nonnegative reduced costs certify optimality together with the restricted primal solution. A restricted-master primal objective is an upper bound on the full LP while omitted improving columns remain. Preprint §4, (13)–(15) and Algorithm 1. Accepted §4.1, (8)–(10). |
| Strategic column selection | When a demand-slope group $(i,j)$ has an improving column, admit that group across empirical scenarios. For support duals, choose the most negative omitted pair $(j,s)$ in each relevant item/block family, then admit the corresponding coordinate $j$ across scenarios. The objective support blocks have no item index. The paper compares this with admitting all improving columns and tests interior-point and simplex master solves. Preprint §4.1 and §5.2. Accepted §4.2 and §5.1. |
| KKT early stop | For the restricted primal solution extended by zero, find a full-master dual that satisfies each column's dual inequality and makes it tight wherever the extended primal variable is positive. Feasibility certifies that primal solution even if the current restricted dual exhibits negative reduced costs. The paper tests this each iteration and on objective stagnation. Preprint Lemma 2, (16)–(17) and §5.2. Accepted Lemma 4, (11)–(12) and §5.1. |
| Multi-cut Benders | Fix $(x,\beta)$ in one event LP per sample. Use the event-row duals for a separate affine optimality cut for each event epigraph. The master minimizes $-b^\top x+\theta\beta+\sum_s\rho_s$. Preprint (18a) scales each event's $\alpha_s$ contribution by $1/N$ before the sum. Master and re-evaluated event objectives give lower and upper bounds. Preprint Appendix A, (18)–(21), Algorithm 2. Accepted Appendix E.2, (24)–(26), Algorithm 2. |

The accepted manuscript's (24a) prints an event objective without the $1/N$ factor while (25a) and (26) sum its contributions. The benchmark LP (16b) uses the average, and preprint (18a) makes the scaling explicit. The port uses consistently normalized event contributions. The paper presents EW-MAD Benders as analogous, leaving the full derivation out of the appendix. [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf) · [Accepted manuscript](https://biblos.hec.ca/biblio/libreacces/48862996.pdf)

## Assortment and shelf-space extension

The listed-item bounds $z\in\{0,1\}^n$, $0\le x_i\le M_i z_i$, optional $L\le\sum_i z_i\le U$, and $a^\top x\le S$ are project extensions. They join first-stage rows. Lost or expired stock has zero salvage as in preprint §3 and accepted §3.1. The accepted paper's optional purchase-cost variant adds $c^\top x$ to the net-cost objective and uses an inequality spend limit if a limit is imposed. The stockout amount is the positive part of $u_i-x_i$. With a leftover rule $y_i$, the affine expression $y_i+u_i-x_i$ represents the stockout when the leftover is at its physical minimum. An added stockout cost must retain its term in $u$ in the worst-case expected objective. These are adaptations of the recourse identities in (2)–(4), the policy family (5), and the accepted manuscript's Appendix E.5, (31)–(32). [Accepted manuscript](https://biblos.hec.ca/biblio/libreacces/48862996.pdf)

Branching on $z_i$ only changes first-stage bounds. The row coefficients of omitted affine-policy columns in these bounds and in shelf or listing rows are zero. The same pricing calculation is valid at each node, evaluated at that node's dual, and columns can be reused. A raw restricted-master optimum with missing improving columns does not certify a node lower bound. This applies the paper's dual feasibility criterion, preprint (13)–(15) (accepted §4.1, (8)–(10)). [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

For the Phase A nesting check, impose the original equality budget, zero added listing and shortage costs, and slack shelf and order limits with all items listed. If purchase expenditure remains in the objective, it adds the fixed budget $d$, which is removed when comparing to (2a). Fixing the assortment and relaxing shelf space alone leaves different economics if the added shortage term or purchase policy differs. At Wasserstein radius zero, the lifted distribution places mass at $u=\hat u_s, v=0$. A rule that starts at physical leftover for $u=\hat u_s$ and increases by $v$ is feasible everywhere by the $\ell_1$ support constraint and tight at the empirical points. This verifies recovery of the matching SAA objective from §3.1, Example 1 and (4)–(5). With tied SAA optima, objective agreement does not identify a unique assortment. [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf)

## Reference implementation and data

The source snapshot is `vendor/2022.0010`, upstream commit `046e04dcf14763fe1fee22bf562502895fd2d638`. The root `LICENSE` is MIT and is preserved with the upstream artifact. The computational comparison directories `code/wasserstein` and `code/ew_mad` use C and IBM CPLEX Callable Library headers and calls. The out-of-sample program `code/oos_performance/DRO_Mitem.cpp` also uses C++, Eigen and Boost.Random. Paper §5.1 records CPLEX 12.10. On this host the native CPLEX path was not available. The pinned optimized CG sources also include a `CGsolver.h` dependency not present in the checkout. The Python/HiGHS implementation reconstructs the mathematical models independently. [Code and data DOI](https://doi.org/10.1287/ijoc.2022.0010.cd) · [Pinned repository](https://github.com/INFORMSJoC/2022.0010/tree/046e04dcf14763fe1fee22bf562502895fd2d638) · [License](../vendor/2022.0010/LICENSE)

Preprint §5.1 describes drawing nonnegative upper demand bounds, then sampling demands uniformly within the itemwise bounds. It sets unit purchase costs and a budget of fifty times item count, and draws selling prices uniformly. The checked-in `data/1-10/o5001.dat` and reader `code/wasserstein/cg.c` show an itemwise file layout: one selling-revenue row, one upper-bound row, then one row per item containing that item's scenario draws. This inspection resolves a repository README claim about storing a collection of instances per file. The paper describes continuous uniform generation, while the shipped file has integer demands and rounded revenues. Use the checked-in values when describing reference data and the reported seeds/settings for independently generated instances. [Preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf) · [Upstream reader](https://github.com/INFORMSJoC/2022.0010/blob/046e04dcf14763fe1fee22bf562502895fd2d638/code/wasserstein/cg.c)
