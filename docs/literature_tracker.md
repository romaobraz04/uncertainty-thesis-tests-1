# Literature tracker

Depth codes used here are `D2` for a full read of the cited manuscript and `D3` for a replication with verified results. An accepted-manuscript cross-reference is identified separately from the fully read preprint.

## E. Distributionally robust newsvendor

| Work | Depth | Evidence and scope |
|---|---|---|
| S. Wang and E. Delage, *A Column Generation Scheme for Distributionally Robust Multi-Item Newsvendor Problems* | D3 for Wasserstein LP on archive prefixes | Read the supplied preprint in full through Appendix A. Relied on §3 (1)–(11) for recourse, ambiguity sets, affine policies, and LPs. Relied on §4 (12)–(17) and Algorithm 1 for master, pricing, strategic selection and KKT. Read §5 for the computational comparisons and Appendix A (18)–(21) for multi-cut Benders. Checked the author-accepted §3–§4, Appendix B and Appendix E for equation cross-references, the purchase-cost variant, and the unquantified decision-rule approximation gap. Verified CG against the direct LP on the retained archive prefixes. The EW-MAD model remains at D2. [Article](https://doi.org/10.1287/ijoc.2022.0010) · [Read preprint](https://optimization-online.org/wp-content/uploads/2021/11/8675.pdf) · [Accepted manuscript](https://biblos.hec.ca/biblio/libreacces/48862996.pdf) · [Acceptance CSV](../results/replication_acceptance.csv) |
| Wang and Delage, companion data and C/CPLEX code | Inspected | Recorded the pinned commit, MIT license, CPLEX and out-of-sample dependencies, and verified the data layout against the reader. Native CPLEX execution was unavailable on this host. See the [model card](MODEL_CARD.md) for precise file references. [Code and data DOI](https://doi.org/10.1287/ijoc.2022.0010.cd) · [Pinned repository](https://github.com/INFORMSJoC/2022.0010/tree/046e04dcf14763fe1fee22bf562502895fd2d638) |
