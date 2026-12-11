| [Metadata](meta.json) | JSON value | Metadata field | JSON value |
| --- | --- | --- | --- |
| solver.name | `"HiGHS via PuLP"` | solver.version | `"1.13.1"` |
| solver.highspy_version | `"1.13.1"` | solver.pulp_version | `"3.3.0"` |
| solver.tolerances | `{"mip_rel_gap": 1e-09, "mip_abs_gap": 0.0, "mip_feasibility_tolerance": 1e-09, "primal_feasibility_tolerance": 1e-09, "dual_feasibility_tolerance": 1e-09}` | solver.options | `{"threads": 1, "random_seed": 0}` |
| machine.platform | `"Windows-11-10.0.26200-SP0"` | machine.architecture | `"ARM64"` |
| machine.processor | `"ARMv8 (64-bit) Family 8 Model 1 Revision 201, Qualcomm Technologies Inc"` | machine.logical_cpus | `12` |
| python | `"3.12.10"` | numpy | `"2.3.3"` |
| calibration.facilities | `8` | calibration.customers | `15` |
| calibration.seeds | `[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]` | calibration.budgets | `[0, 4]` |
| calibration.fixed_scale | `0.45` | calibration.capacity_scale | `0.3` |
| calibration.open_share_target | `[0.3, 0.6]` | calibration.max_shortage_rate | `0.05` |
| calibration.stress_price_increases | `[0, 1, 3, 7]` | calibration.stress_price_sample_seed | `550` |
| calibration.stress_price_sample_count | `8192` | calibration.stress_price_grid | `[0, 1, 1.5, 2.5, 4.5, 6]` |
| calibration.stress_price_grid_facilities | `5` | calibration.absolute_validation_tolerance | `1e-07` |
| calibration.relative_validation_tolerance | `1e-09` | decomposition.relative_gap | `1e-06` |
| pytest.absolute_tolerance | `1e-07` | pytest.relative_tolerance | `1e-09` |
| pytest.decomposition_relative_tolerance | `1e-06` | pytest.decomposition_feasibility_tolerance | `1e-07` |
| experiments.time_limit_seconds | `600.0` | experiments.seeds | `[1, 2, 3, 4, 5]` |
| experiments.e1_size | `[4, 8]` | experiments.e1_budgets | `[0, 1, 2, 3]` |
| experiments.e2_sizes | `[[5, 10], [8, 15], [10, 20], [12, 30]]` | experiments.e2_budget_rule | `"1, ceil(J/4), ceil(J/2)"` |
| experiments.e2_largest_size_rule | `"Run both algorithms at seed 1 and ceil(J/2); drop the rest of the size if a pilot reaches the time limit."` | experiments.e3_sizes | `[[8, 15], [10, 20]]` |
| experiments.e3_design_budget_rule | `"0, 1, ceil(J/4), ceil(J/2)"` | experiments.e3_design_source | `"Reuse matching E2 C&CG designs, including identified time-limit incumbents."` |
| experiments.e3_sample_count_per_sampler | `2000` | experiments.e3_shortage_tolerance | `1e-07` |
| experiments.e3_sampling_streams | `{"uniform": 1, "stress": 2}` | experiments.e3_rng_entropy | `["I", "J", "seed", "stream"]` |
| experiments.e3_standard_deviation | `"population standard deviation (ddof=0)"` | experiments.e3_percentile_method | `"linear"` |
| experiments.e4 | `"omitted (optional)"` | experiment_recovery.time_limit_seconds | `600.0` |
| experiment_recovery.timing_grace_seconds | `1.0` | experiment_recovery.e2_original_runs | `"e2_runs.csv"` |
| experiment_recovery.e2_timing_retries | `"e2_timing_retries.csv"` | experiment_recovery.e2_retry_rule | `"Repeat time-limit rows whose recorded elapsed time exceeds the configured limit plus the grace. Keep the original rows and prefer retries in the summary."` |
| experiment_recovery.e2_retry_idle_standby | `"Inhibited on Windows for the recovery process."` | experiment_recovery.e3_original_evaluations | `"e3_evaluations.csv"` |
| experiment_recovery.e3_recovery_evaluations | `"e3_worst_case_recovery.csv"` | experiment_recovery.e3_recovery_rule | `"Enumerate full-budget binary scenarios on the unchanged original fixed design, pricing each by recourse LP."` |
| experiment_recovery.e3_certified_design_evaluations | `"e3_design_retries.csv"` | experiment_recovery.e3_design_source | `"Use original C&CG designs unless an E2 timing retry certifies a design and all its E3 evaluations finish. Reuse the same draws for each instance."` |
| finite_experiment.sizes | `[[8, 15], [10, 20]]` | finite_experiment.scenario_counts | `[200, 1000, 5000]` |
| finite_experiment.seeds | `[1, 2, 3, 4, 5]` | finite_experiment.time_limit_seconds | `600.0` |
| finite_experiment.relative_gap_and_regret_tolerance | `1e-06` | finite_experiment.small_set_fraction_threshold | `0.1` |
| finite_experiment.uniform_stream | `1` | finite_experiment.sample_entropy | `["I", "J", "seed", "uniform_stream"]` |
| finite_experiment.nested_scenario_counts | `true` | finite_experiment.reduction_streams | `{"random": 101, "kmedoids": 102}` |
| finite_experiment.reduction_entropy | `["I", "J", "N", "seed", "method_stream"]` | finite_experiment.kmedoids_metric | `"Euclidean distance on unscaled demand vectors"` |
| finite_experiment.kmedoids_initialization | `"seeded k-medoids++"` | finite_experiment.kmedoids_max_iterations | `100` |
| finite_experiment.ccg_initial_scenario_index | `0` | finite_experiment.reduced_solve | `"Solve one explicit scenario master and evaluate all full-set scenarios with reusable LPs."` |
| finite_experiment.runtime | `"Includes selection, solve and full-set evaluation. Common sample generation is excluded. Active-set discovery is also recorded and added in a separate total."` |  |  |

| [Calibration metric](calibration_summary.csv) | Γ = 0 | Γ = 4 | Paired check |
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

| E2 size<br>[Runs](e2_runs.csv) + [retries](e2_timing_retries.csv) | Γ | Method | Done/planned · conv/lim | Wall s | Iterations | Master s/it | Separation s/it | Overhead s/it | Incumbent cost | Gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5×10 | 1 | benders | 5/5 · 5/0 | 8.01353 [4.44163, 11.7938] | 12 [11, 23] | 0.170140 [0.0961224, 0.240005] | 0.342078 [0.181137, 0.513265] | 0.000799575 [0.000342581, 0.00134065] | 2416.27 [2010.28, 2569.09] | 5.31021e-15 [1.01795e-15, 1.18567e-14] |
| 5×10 | 1 | ccg | 5/5 · 5/0 | 0.875191 [0.696292, 4.76770] | 3 [3, 5] | 0.0621918 [0.0434043, 0.225047] | 0.205108 [0.164724, 1.35838] | 0.00123950 [0.00110383, 0.00580530] | 2416.27 [2010.28, 2569.09] | 2.65510e-15 [1.69659e-15, 1.13513e-14] |
| 5×10 | 3 | benders | 5/5 · 5/0 | 7.31751 [2.17864, 8.30161] | 14 [11, 22] | 0.109805 [0.0735675, 0.208465] | 0.263057 [0.124198, 0.429755] | 0.000360179 [0.000292691, 0.000365615] | 2718.28 [2217.46, 2908.49] | 6.69170e-16 [0.0, 3.70136e-15] |
| 5×10 | 3 | ccg | 5/5 · 5/0 | 0.745862 [0.368773, 1.70640] | 3 [2, 6] | 0.0792749 [0.0652916, 0.0893854] | 0.167973 [0.103952, 0.193805] | 0.00130533 [0.00115945, 0.00134503] | 2718.28 [2217.46, 2908.49] | 5.01877e-16 [0.0, 2.05076e-15] |
| 5×10 | 5 | benders | 5/5 · 5/0 | 17.5833 [8.09324, 25.0857] | 16 [8, 21] | 0.307553 [0.223783, 0.442855] | 0.867915 [0.566687, 0.885408] | 0.00159631 [0.000386350, 0.00211334] | 2947.13 [2356.09, 3136.53] | 3.86019e-16 [1.44984e-16, 2.82856e-13] |
| 5×10 | 5 | ccg | 5/5 · 5/0 | 6.12488 [2.57263, 14.5259] | 5 [3, 7] | 0.312582 [0.261753, 0.754159] | 0.792315 [0.585724, 1.31586] | 0.00511240 [0.00254948, 0.0100678] | 2947.13 [2356.09, 3136.53] | 1.73708e-15 [1.44984e-16, 5.10307e-15] |
| 8×15 | 1 | benders | 5/5 · 5/0 | 149.492 [45.1601, 178.104] | 56 [18, 62] | 1.27273 [1.17881, 1.35761] | 1.39339 [1.25614, 1.51218] | 0.00285317 [0.00235096, 0.00337571] | 3059.78 [2802.87, 3352.73] | 8.76116e-15 [4.85093e-15, 1.72252e-13] |
| 8×15 | 1 | ccg | 5/5 · 5/0 | 12.3454 [9.55522, 13.1546] | 4 [4, 4] | 1.12231 [0.980677, 1.61677] | 1.49415 [1.34930, 2.01103] | 0.0144682 [0.00786930, 0.0185645] | 3059.78 [2802.87, 3352.73] | 6.37483e-15 [3.12963e-15, 1.23305e-14] |
| 8×15 | 4 | benders | 5/5 · 5/0 | 103.245 [18.0873, 255.245] | 49 [18, 74] | 0.524265 [0.256353, 0.758706] | 1.97188 [0.748057, 2.84863] | 0.000595120 [0.000438883, 0.00112577] | 3434.02 [3154.18, 3727.98] | 4.89969e-15 [0.0, 8.35318e-14] |
| 8×15 | 4 | ccg | 5/5 · 5/0 | 9.57780 [2.22877, 59.2441] | 6 [3, 7] | 0.363692 [0.155288, 2.10063] | 1.22949 [0.584485, 6.34690] | 0.00311865 [0.00207330, 0.0159130] | 3434.02 [3154.18, 3727.98] | 8.49476e-16 [5.29697e-16, 6.29075e-15] |
| 8×15 | 8 | benders | 5/5 · 5/0 | 366.415 [67.3506, 429.643] | 52 [19, 60] | 0.825961 [0.604838, 0.957933] | 5.61670 [2.93803, 6.48138] | 0.00189918 [0.00169213, 0.00254820] | 3733.94 [3456.14, 4070.80] | 1.29025e-13 [1.25931e-14, 2.48476e-8] |
| 8×15 | 8 | ccg | 5/5 · 5/0 | 65.1495 [25.0191, 67.7124] | 6 [5, 8] | 1.20065 [0.756991, 2.00637] | 6.76119 [4.23448, 9.86979] | 0.0101215 [0.00757151, 0.0123434] | 3733.94 [3456.14, 4070.80] | 1.33966e-15 [1.29711e-16, 3.35129e-15] |
| 10×20 | 1 | benders | 5/5 · 5/0 | 227.720 [152.758, 350.301] | 80 [61, 114] | 1.42668 [1.23948, 1.88569] | 1.20763 [1.05907, 1.34390] | 0.00170996 [0.00165476, 0.00173087] | 3670.73 [3332.48, 4068.21] | 7.22103e-14 [3.79506e-16, 2.04143e-13] |
| 10×20 | 1 | ccg | 5/5 · 5/0 | 10.5794 [6.72514, 22.3160] | 4 [3, 5] | 1.03519 [0.960538, 2.74828] | 1.55666 [1.22990, 1.69868] | 0.0159120 [0.0126343, 0.0170168] | 3670.73 [3332.48, 4068.21] | 8.59692e-15 [1.41375e-15, 3.14667e-14] |
| 10×20 | 5 | benders | 5/5 · 0/5 | 600.021 [600.006, 600.032] | 45 [39, 48] | 0.780778 [0.750822, 0.934381] | 12.5763 [11.5639, 14.6332] | 0.00160487 [0.00120054, 0.00213979] | 4160.96 [3755.21, 4692.58] | 0.0393766 [0.0139685, 0.0492624] |
| 10×20 | 5 | ccg | 5/5 · 5/0 | 281.938 [88.5635, 372.162] | 9 [5, 12] | 2.10434 [1.01654, 4.52377] | 25.8450 [16.6838, 29.2071] | 0.0124077 [0.0102469, 0.0149334] | 4134.00 [3723.85, 4589.01] | 3.29718e-15 [2.10162e-16, 5.06008e-15] |
| 10×20 | 10 | benders | 5/5 · 0/5 | 600.008 [600.004, 600.026] | 44 [29, 52] | 0.572755 [0.428057, 0.609892] | 13.0434 [11.1095, 20.1155] | 0.00128512 [0.000847160, 0.00181973] | 4547.90 [4177.96, 5143.91] | 0.0377137 [0.0103422, 0.0644939] |
| 10×20 | 10 | ccg | 5/5 · 4/1 | 414.733 [306.161, 600.014] | 7 [7, 10] | 1.59729 [1.17718, 1.72299] | 42.8830 [40.2888, 84.3823] | 0.00821270 [0.00695743, 0.0248855] | 4518.56 [4095.86, 5022.16] | 4.79232e-15 [1.24305e-15, 0.00297478] |
| 12×30 | 15 | benders | 1/5 · 0/1 | 600.077 [600.077, 600.077] | 3 [3, 3] | 0.0167239 [0.0167239, 0.0167239] | 200.008 [200.008, 200.008] | 0.000584467 [0.000584467, 0.000584467] | 16022.8 [16022.8, 16022.8] | 0.827256 [0.827256, 0.827256] |
| 12×30 | 15 | ccg | 1/5 · 0/1 | 600.064 [600.064, 600.064] | 2 [2, 2] | 0.341581 [0.341581, 0.341581] | 299.685 [299.685, 299.685] | 0.00526110 [0.00526110, 0.00526110] | 18569.8 [18569.8, 18569.8] | 0.654631 [0.654631, 0.654631] |
| **E2 basis** | | | | Median [min, max] | | Divide each run’s seconds by its iteration count before aggregation | | Overhead is wall less master and separation | | |

| Time-limited runs | Verbatim CSV row or source header |
| --- | --- |
| [e2_runs.csv](e2_runs.csv) | `algorithm,I,J,gamma,seed,status,optimal_value,incumbent_value,gap,iterations,total_time,master_time,separation_time,final_master_rows,final_master_cols,lower_bound,upper_bound,y,z,error` |
| e2_runs.csv | `ccg,12,30,15,1,time_limit,,18569.788329912786,0.6546305646152182,2,600.0636127000325,0.6831622000318021,599.3699282999733,98,805,6413.437310716895,18569.788329912797,"[1, 1, 0, 1, 1, 0, 0, 0, 1, 0, 0, 0]","[392.0, 103.0, 0.0, 319.0, 201.0, 0.0, 0.0, 0.0, 132.0, 0.0, 0.0, 0.0]",` |
| e2_runs.csv | `benders,12,30,15,1,time_limit,,16022.770156807785,0.8272556733078518,3,600.0768954000087,0.05017170001519844,600.02497030003,14,25,2767.8426424808067,16022.770156807792,"[0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]","[0.0, 532.2210714414673, 0.0, 0.0, 748.8235919090766, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]",` |
| e2_runs.csv | `benders,10,20,5,1,time_limit,,4692.581949142072,0.04926236013227818,39,600.0323654000531,29.282039399899077,570.6942450002534,48,21,4461.414287213207,4692.581949142072,"[1, 1, 0, 0, 1, 1, 0, 0, 0, 0]","[295.3480271121546, 213.30287148155944, 0.0, 0.0, 262.7409193211621, 332.853838109579, 0.0, 0.0, 0.0, 0.0]",` |
| e2_runs.csv | `benders,10,20,5,2,time_limit,,3755.2127004324016,0.03937661521764471,45,600.0055601000204,34.01758390018949,565.9339517993503,54,21,3607.3451348670624,3755.2127004324016,"[0, 0, 0, 1, 0, 1, 1, 0, 1, 0]","[0.0, 0.0, 0.0, 132.03431695325716, 0.0, 109.21703193936823, 386.7854112047506, 0.0, 254.07372421306877, 0.0]",` |
| e2_runs.csv | `benders,10,20,5,3,time_limit,,4080.345967636368,0.03807502963759167,43,600.0199112999835,33.57344349991763,566.3706713001011,52,21,3924.986673986986,4080.345967636368,"[0, 0, 0, 1, 0, 0, 0, 1, 1, 1]","[0.0, 0.0, 0.0, 97.90951877363757, 0.0, 0.0, 0.0, 91.55668537037637, 337.9737893358802, 476.28916458401875]",` |
| e2_runs.csv | `benders,10,20,5,4,time_limit,,4160.957789134197,0.013968514785443517,45,600.0261052999995,37.13943779974943,562.8144485001103,54,21,4102.8353887350695,4160.957789134197,"[0, 0, 1, 0, 0, 1, 1, 0, 0, 0]","[0.0, 0.0, 416.8185314999439, 0.0, 0.0, 190.186277554449, 347.99663853003034, 0.0, 0.0, 0.0]",` |
| e2_runs.csv | `benders,10,20,5,5,time_limit,,4441.019773685916,0.047704500758301814,48,600.0209425999783,44.850265400251374,555.0679670998361,57,21,4229.163142524483,4441.019773685916,"[0, 0, 0, 0, 1, 1, 1, 0, 1, 0]","[0.0, 0.0, 0.0, 0.0, 141.1663715869836, 419.8681156930745, 181.5009936451675, 0.0, 237.14887140404474, 0.0]",` |
| e2_runs.csv | `benders,10,20,10,1,time_limit,,5143.910999416933,0.06132410064774241,29,600.0114623999689,16.60988050006563,583.3488096999354,38,21,4828.46528356566,5143.910999416933,"[1, 1, 0, 1, 1, 0, 0, 0, 1, 0]","[406.83787562366575, 186.10352706082486, 0.0, 271.0995672221196, 195.7680114070576, 0.0, 0.0, 0.0, 151.8630245928374, 0.0]",` |
| e2_runs.csv | `ccg,10,20,10,1,time_limit,,5022.160821025391,0.002974776374442234,7,600.0144906999776,9.267939499986824,590.676187899895,227,1561,5007.221015666355,5022.160821025391,"[1, 1, 0, 1, 1, 0, 0, 0, 0, 1]","[377.1525663861027, 212.3162760389922, 0.0, 298.1113750890913, 151.00000000000142, 0.0, 0.0, 0.0, 0.0, 133.5]",` |
| e2_runs.csv | `benders,10,20,10,2,time_limit,,4177.959946366372,0.06449394952895078,31,600.0261649999884,18.906655900005717,581.0796703999513,40,21,3908.506808451442,4177.959946366373,"[0, 0, 1, 1, 0, 0, 0, 1, 1, 1]","[0.0, 0.0, 177.14752479393408, 96.85658541535122, 0.0, 0.0, 0.0, 285.5076279524762, 266.04834691075564, 170.73699770900797]",` |
| e2_runs.csv | `benders,10,20,10,3,time_limit,,4477.4316150581035,0.06062266645970578,29,3824.7702259999933,19.337470600032248,3805.3855555001064,38,21,4205.997771662294,4477.4316150581035,"[0, 1, 0, 1, 0, 0, 0, 0, 1, 1]","[0.0, 111.78341061469962, 0.0, 138.25928529650278, 0.0, 0.0, 0.0, 0.0, 382.54998205406355, 500.2265786610768]",` |
| e2_runs.csv | `ccg,10,20,10,4,time_limit,,13246.189122047148,0.6652105527794968,2,3490.4898115000105,0.8277172000380233,3489.642828300013,72,461,4434.684333948407,13246.189122047148,"[1, 0, 1, 1, 0, 0, 1, 0, 0, 0]","[166.0, 0.0, 185.0, 131.0, 0.0, 0.0, 330.0, 0.0, 0.0, 0.0]",` |
| e2_runs.csv | `benders,10,20,10,4,time_limit,,4826.579584894371,0.1305620439394285,16,3600.3007238999708,8.411323800100945,3591.864926200011,25,21,4196.411489054244,4826.579584894372,"[0, 0, 1, 0, 1, 0, 1, 0, 0, 0]","[0.0, 0.0, 386.87159381029386, 0.0, 401.94156476421915, 0.0, 341.07665695314773, 0.0, 0.0, 0.0]",` |
| e2_runs.csv | `ccg,10,20,10,3,time_limit,,4402.334462243839,0.004184048939589162,6,3710.1841389000183,7.688202099932823,3702.1455242001102,196,1341,4383.914879405371,4402.334462243839,"[0, 1, 0, 1, 0, 0, 0, 0, 1, 1]","[0.0, 191.12409739886164, 0.0, 141.50000000000003, 0.0, 0.0, 0.0, 0.0, 351.37250229856886, 442.37590260113836]",` |
| e2_runs.csv | `ccg,10,20,10,2,time_limit,,4097.159986553877,0.0004290325501974015,9,4040.580147999979,25.06452349992469,4015.1372498000273,289,2001,4095.4021715562794,4097.159986553877,"[0, 0, 0, 1, 0, 1, 1, 0, 1, 0]","[0.0, 0.0, 0.0, 112.01028702924779, 0.0, 171.29553448634093, 431.58736216237196, 0.0, 273.5, 0.0]",` |
| e2_runs.csv | `benders,10,20,10,5,time_limit,,4770.382909225852,0.03771366384251165,44,600.0042293000151,26.020389400189742,573.90769429988,53,21,4590.474291787246,4770.382909225853,"[0, 1, 0, 0, 1, 0, 1, 0, 0, 1]","[0.0, 435.3431167710589, 0.0, 0.0, 127.342150717117, 0.0, 288.7946943968242, 0.0, 0.0, 234.49279069352522]",` |
| [e2_timing_retries.csv](e2_timing_retries.csv) | `algorithm,I,J,gamma,seed,status,optimal_value,incumbent_value,gap,iterations,total_time,master_time,separation_time,final_master_rows,final_master_cols,lower_bound,upper_bound,y,z,error` |
| e2_timing_retries.csv | `benders,10,20,10,3,time_limit,,4462.264702304905,0.02929123705297369,52,600.0042334999889,22.258960999781266,577.6965011999127,61,21,4331.559449116576,4462.264702304906,"[0, 1, 0, 1, 0, 0, 0, 0, 1, 1]","[0.0, 150.34462100078966, 0.0, 114.06061550237324, 0.0, 0.0, 0.0, 0.0, 416.59915120554496, 450.7023289634484]",` |
| e2_timing_retries.csv | `benders,10,20,10,4,time_limit,,4547.895452545522,0.01034222832371341,48,600.0077056000009,26.16176700021606,573.8052748999908,57,21,4500.860079382918,4547.895452545522,"[1, 0, 1, 1, 0, 0, 1, 0, 0, 1]","[198.11770678600638, 0.0, 309.32798825452556, 138.04357125094225, 0.0, 0.0, 347.9966385300301, 0.0, 0.0, 83.3480580697451]",` |
| [e3_evaluations.csv](e3_evaluations.csv) | `I,J,gamma_design,seed,evaluation,gamma_eval,status,sample_count,mean_total_cost,std_total_cost,p95_total_cost,shortage_frequency,evaluation_time,design_status,design_gap,error` |
| e3_evaluations.csv | `10,20,10,1,worst_case,10,time_limit,0,,,,,3543.7038163999678,time_limit,0.002974776374442234,` |

| Rerun source | Case | Reason | Wall s old → new | Outcome old → new | Other measurements old → new |
| --- | --- | --- | --- | --- | --- |
| [E2 timing](e2_timing_retries.csv) | 10×20, Γ 10, seed 3, benders | Standby-affected deadline overrun. Same cap, Windows idle standby inhibited. | 3824.7702259999933 → 600.0042334999889 | time_limit → time_limit<br>Incumbent 4477.4316150581035 → 4462.264702304905 | Master s 19.337470600032248 → 22.258960999781266<br>Separation s 3805.3855555001064 → 577.6965011999127<br>Iterations 29 → 52<br>Gap 0.06062266645970578 → 0.02929123705297369<br>Certified optimum — → —<br>Lower bound 4205.997771662294 → 4331.559449116576<br>Upper bound 4477.4316150581035 → 4462.264702304906<br>Master rows 38 → 61<br>Master columns 21 → 21 |
| [E2 timing](e2_timing_retries.csv) | 10×20, Γ 10, seed 4, benders | Standby-affected deadline overrun. Same cap, Windows idle standby inhibited. | 3600.3007238999708 → 600.0077056000009 | time_limit → time_limit<br>Incumbent 4826.579584894371 → 4547.895452545522 | Master s 8.411323800100945 → 26.16176700021606<br>Separation s 3591.864926200011 → 573.8052748999908<br>Iterations 16 → 48<br>Gap 0.1305620439394285 → 0.01034222832371341<br>Certified optimum — → —<br>Lower bound 4196.411489054244 → 4500.860079382918<br>Upper bound 4826.579584894372 → 4547.895452545522<br>Master rows 25 → 57<br>Master columns 21 → 21 |
| [E2 timing](e2_timing_retries.csv) | 10×20, Γ 10, seed 2, ccg | Standby-affected deadline overrun. Same cap, Windows idle standby inhibited. | 4040.580147999979 → 444.8727060999954 | time_limit → converged<br>Incumbent 4097.159986553877 → 4095.8633001531934 | Master s 25.06452349992469 → 15.97285219997866<br>Separation s 4015.1372498000273 → 428.8302795999334<br>Iterations 9 → 10<br>Gap 0.0004290325501974015 → 2.9977022117596802e-15<br>Certified optimum — → 4095.8633001531934<br>Lower bound 4095.4021715562794 → 4095.863300153181<br>Upper bound 4097.159986553877 → 4095.8633001531934<br>Master rows 289 → 320<br>Master columns 2001 → 2221 |
| [E2 timing](e2_timing_retries.csv) | 10×20, Γ 10, seed 3, ccg | Standby-affected deadline overrun. Same cap, Windows idle standby inhibited. | 3710.1841389000183 → 414.73319559998345 | time_limit → converged<br>Incumbent 4402.334462243839 → 4389.984797245032 | Master s 7.688202099932823 → 11.77180349995615<br>Separation s 3702.1455242001102 → 402.88791629998013<br>Iterations 6 → 10<br>Gap 0.004184048939589162 → 1.243049455219556e-15<br>Certified optimum — → 4389.984797245032<br>Lower bound 4383.914879405371 → 4389.984797245026<br>Upper bound 4402.334462243839 → 4389.984797245032<br>Master rows 196 → 320<br>Master columns 1341 → 2221 |
| [E2 timing](e2_timing_retries.csv) | 10×20, Γ 10, seed 4, ccg | Standby-affected deadline overrun. Same cap, Windows idle standby inhibited. | 3490.4898115000105 → 330.7929718000232 | time_limit → converged<br>Incumbent 13246.189122047148 → 4518.562371804404 | Master s 0.8277172000380233 → 11.334386200003792<br>Separation s 3489.642828300013 → 319.401096699934<br>Iterations 2 → 7<br>Gap 0.6652105527794968 → 6.642228808390079e-15<br>Certified optimum — → 4518.562371804404<br>Lower bound 4434.684333948407 → 4518.562371804376<br>Upper bound 13246.189122047148 → 4518.562371804406<br>Master rows 72 → 227<br>Master columns 461 → 1561 |
| [e3_worst_case_recovery.csv](e3_worst_case_recovery.csv) | 10×20, design Γ 10, seed 1, worst_case Γ 10 | Prior worst-case evaluation timed out. Enumerate full-budget scenarios on the unchanged design. Method `maximal_scenario_enumeration`. | 3543.7038163999678 → 137.96472849999554 | time_limit → optimal<br>Mean — → 5022.160821025391 | SD — → 0.0<br>P95 — → 5022.160821025391<br>Shortage fraction — → 0.0<br>Samples 0 → 1<br>Design gap 0.002974776374442234 → 0.002974776374442234 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 2, nominal | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 0.08874500001547858 → 0.001236799987964332 | optimal → optimal<br>Mean 3557.7572695478857 → 3557.4532403945195 | SD 0.0 → 0.0<br>P95 3557.7572695478857 → 3557.4532403945195<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.0004290325501974015 → 2.9977022117596802e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 2, stress | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 9.63817269995343 → 0.2924557999940589 | optimal → optimal<br>Mean 3744.863388268756 → 3744.231535224607 | SD 37.77329598753882 → 37.83976930123677<br>P95 3807.24633082897 → 3806.7405030316754<br>Shortage fraction 0.0 → 0.0<br>Samples 2000 → 2000<br>Design gap 0.0004290325501974015 → 2.9977022117596802e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 2, uniform | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 10.401945499994326 → 0.32696179999038577 | optimal → optimal<br>Mean 3934.6113985429492 → 3934.146487426459 | SD 86.57638802788996 → 87.35404975366875<br>P95 4022.6377347583616 → 4022.0274797913457<br>Shortage fraction 0.0225 → 0.0225<br>Samples 2000 → 2000<br>Design gap 0.0004290325501974015 → 2.9977022117596802e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 2, worst_case Γ 1 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `separation_mip`. | 0.6074202999589033 → 0.07863870001165196 | optimal → optimal<br>Mean 3627.161535939971 → 3626.857506786605 | SD 0.0 → 0.0<br>P95 3627.161535939971 → 3626.857506786605<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.0004290325501974015 → 2.9977022117596802e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 2, worst_case Γ 10 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `maximal_scenario_enumeration`. | 70.43408199999249 → 27.193431199993938 | optimal → optimal<br>Mean 4097.159986553872 → 4095.8633001531825 | SD 0.0 → 0.0<br>P95 4097.159986553872 → 4095.8633001531825<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.0004290325501974015 → 2.9977022117596802e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 2, worst_case Γ 5 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `separation_mip`. | 6.854446200013626 → 1.1375727999839 | optimal → optimal<br>Mean 3871.872095137194 → 3871.145628136942 | SD 0.0 → 0.0<br>P95 3871.872095137194 → 3871.145628136942<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.0004290325501974015 → 2.9977022117596802e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 3, nominal | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 0.011805099959019572 → 0.001303299970459193 | optimal → optimal<br>Mean 3829.2356603014364 → 3827.712765684892 | SD 0.0 → 0.0<br>P95 3829.2356603014364 → 3827.712765684892<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.004184048939589162 → 1.243049455219556e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 3, stress | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 9.876459399994928 → 0.2996900000143796 | optimal → optimal<br>Mean 4011.2994275991146 → 4011.391676597043 | SD 48.952880576518865 → 48.40480751891064<br>P95 4097.097383065402 → 4096.025592838572<br>Shortage fraction 0.0 → 0.0<br>Samples 2000 → 2000<br>Design gap 0.004184048939589162 → 1.243049455219556e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 3, uniform | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 10.630017299961764 → 0.3474667999544181 | optimal → optimal<br>Mean 4208.233521159252 → 4210.811916243359 | SD 108.0784467949192 → 111.96299971819394<br>P95 4308.278409588846 → 4315.033045557978<br>Shortage fraction 0.0275 → 0.031<br>Samples 2000 → 2000<br>Design gap 0.004184048939589162 → 1.243049455219556e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 3, worst_case Γ 1 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `separation_mip`. | 0.40256050002062693 → 0.06824360002065077 | optimal → optimal<br>Mean 3941.2151147366635 → 3939.692220120119 | SD 0.0 → 0.0<br>P95 3941.2151147366635 → 3939.692220120119<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.004184048939589162 → 1.243049455219556e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 3, worst_case Γ 10 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `maximal_scenario_enumeration`. | 61.83817950001685 → 23.508302800008096 | optimal → optimal<br>Mean 4402.334462243837 → 4389.984797245033 | SD 0.0 → 0.0<br>P95 4402.334462243837 → 4389.984797245033<br>Shortage fraction 0.0 → 1.0<br>Samples 1 → 1<br>Design gap 0.004184048939589162 → 1.243049455219556e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 3, worst_case Γ 5 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `separation_mip`. | 4.684385699976701 → 0.6032554000266828 | optimal → optimal<br>Mean 4182.593463937294 → 4181.070569320749 | SD 0.0 → 0.0<br>P95 4182.593463937294 → 4181.070569320749<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.004184048939589162 → 1.243049455219556e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 4, nominal | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 0.034732800035271794 → 0.022992200043518096 | optimal → optimal<br>Mean 3519.9279443901096 → 3956.4741757948723 | SD 0.0 → 0.0<br>P95 3519.9279443901096 → 3956.4741757948723<br>Shortage fraction 0.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.6652105527794968 → 6.642228808390079e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 4, stress | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 5.1777935000136495 → 0.34649500000523403 | optimal → optimal<br>Mean 7160.464348757663 → 4143.616336943208 | SD 519.2994575026866 → 38.71918328177298<br>P95 8018.16278400866 → 4210.702929613853<br>Shortage fraction 1.0 → 0.0<br>Samples 2000 → 2000<br>Design gap 0.6652105527794968 → 6.642228808390079e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 4, uniform | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `primal_lp`. | 5.257438400003593 → 0.40943659999174997 | optimal → optimal<br>Mean 10908.068685575969 → 4346.053190614864 | SD 1014.2540352696909 → 78.28264837258297<br>P95 12564.945239878047 → 4449.200877090773<br>Shortage fraction 1.0 → 0.0085<br>Samples 2000 → 2000<br>Design gap 0.6652105527794968 → 6.642228808390079e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 4, worst_case Γ 1 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `separation_mip`. | 2.9139926000498235 → 0.1206442000111565 | optimal → optimal<br>Mean 4502.039673791194 → 4038.7843238117885 | SD 0.0 → 0.0<br>P95 4502.039673791194 → 4038.7843238117885<br>Shortage fraction 1.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.6652105527794968 → 6.642228808390079e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 4, worst_case Γ 10 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `maximal_scenario_enumeration`. | 0.3768230999703519 → 34.568543300032616 | optimal → optimal<br>Mean 13246.189122047144 → 4518.562371804386 | SD 0.0 → 0.0<br>P95 13246.189122047144 → 4518.562371804386<br>Shortage fraction 1.0 → 1.0<br>Samples 1 → 1<br>Design gap 0.6652105527794968 → 6.642228808390079e-15 |
| [e3_design_retries.csv](e3_design_retries.csv) | 10×20, design Γ 10, seed 4, worst_case Γ 5 | Timing retry certified a replacement design. Re-evaluate on the paired draws. Method `separation_mip`. | 2.463582399999723 → 0.7924095999915153 | optimal → optimal<br>Mean 8659.981735777304 → 4301.340178018907 | SD 0.0 → 0.0<br>P95 8659.981735777304 → 4301.340178018907<br>Shortage fraction 1.0 → 0.0<br>Samples 1 → 1<br>Design gap 0.6652105527794968 → 6.642228808390079e-15 |
| [Report trace](report_convergence.csv) | 8×15, Γ 4, seed 5, benders | Capture the missing per-iteration bound history for the convergence figure. Repeat phase times sum the timed iterations. | 103.24455780000426 → wall not recorded (repeat logged phases 36.456695900124032272 s) | converged → converged<br>Final UB 3727.9825808726628 → 3727.9825808726628 | Master s 26.5547031997703 → 8.808739200059790242<br>Separation s 76.67349000001559 → 27.647956700064242030<br>Iterations 35 → 35<br>Final LB 3727.9825808726555 → 3727.9825808726555 |
| [Report trace](report_convergence.csv) | 8×15, Γ 4, seed 5, ccg | Capture the missing per-iteration bound history for the convergence figure. Repeat phase times sum the timed iterations. | 9.57779519999167 → wall not recorded (repeat logged phases 8.83576400013407714 s) | converged → converged<br>Final UB 3727.9825808726773 → 3727.9825808726773 | Master s 2.1821507000131533 → 1.90700400009518489<br>Separation s 7.376932600163855 → 6.92876000003889225<br>Iterations 6 → 6<br>Final LB 3727.982580872657 → 3727.982580872657 |

| E3 cost-decomposition notes | Details |
| --- | --- |
| Aggregation | Each column shows the median of its seed-level statistic. Component medians need not sum to the median total. |
| Design and demand | The effective E3 results use the saved fixed designs and original sample streams. The replay extracts opening, capacity, transport and shortage costs. Archived benchmark timings remain the basis for runtime comparisons. |
| Verification | Archived and replayed totals, SD, P95 and shortage frequency agree for every evaluation. The linked ledger contains both measurements and the replay method. |
| Evidence | [Seed-level component replays and original measurements](review_e3_costs.csv) · [Component summaries and ranges](review_e3_summary.csv) · [Archived E3 summary](summary_e3.csv) |

| E3 design | Demand evaluation | Replayed seeds | Time-limited designs | Opening | Capacity | First stage | Transport | Shortage penalty | Recourse | Mean total | Total SD | Total P95 | Shortage frequency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8×15, Γ=0 | nominal | 5 | 0 | 608.50 | 953.05 | 1,599.30 | 1,430.35 | 0.00 | 1,430.35 | 2,891.79 | 0.00 | 2,891.79 | 0.00% |
| 8×15, Γ=0 | stress | 5 | 0 | 608.50 | 953.05 | 1,599.30 | 1,404.25 | 2,762.31 | 4,166.56 | 5,765.87 | 389.08 | 6,327.82 | 100.00% |
| 8×15, Γ=0 | uniform | 5 | 0 | 608.50 | 953.05 | 1,599.30 | 1,461.55 | 5,223.27 | 6,684.82 | 8,284.12 | 839.15 | 9,713.10 | 100.00% |
| 8×15, Γ=0 | worst_case Γ=1 | 5 | 0 | 608.50 | 953.05 | 1,599.30 | 1,409.28 | 923.02 | 2,286.50 | 3,885.80 | 0.00 | 3,885.80 | 100.00% |
| 8×15, Γ=0 | worst_case Γ=4 | 5 | 0 | 608.50 | 953.05 | 1,599.30 | 1,417.01 | 3,684.71 | 5,177.55 | 6,692.18 | 0.00 | 6,692.18 | 100.00% |
| 8×15, Γ=0 | worst_case Γ=8 | 5 | 0 | 608.50 | 953.05 | 1,599.30 | 1,551.46 | 6,804.68 | 8,356.13 | 9,955.44 | 0.00 | 9,955.44 | 100.00% |
| 8×15, Γ=1 | nominal | 5 | 0 | 608.50 | 997.93 | 1,640.71 | 1,430.35 | 0.00 | 1,430.35 | 2,933.19 | 0.00 | 2,933.19 | 0.00% |
| 8×15, Γ=1 | stress | 5 | 0 | 608.50 | 997.93 | 1,640.71 | 1,467.17 | 1,804.38 | 3,141.79 | 4,854.50 | 374.97 | 5,423.30 | 100.00% |
| 8×15, Γ=1 | uniform | 5 | 0 | 608.50 | 997.93 | 1,640.71 | 1,488.76 | 4,247.33 | 5,736.09 | 7,376.80 | 831.51 | 8,794.02 | 100.00% |
| 8×15, Γ=1 | worst_case Γ=1 | 5 | 0 | 608.50 | 997.93 | 1,640.71 | 1,526.58 | 0.00 | 1,526.58 | 3,059.78 | 0.00 | 3,059.78 | 0.00% |
| 8×15, Γ=1 | worst_case Γ=4 | 5 | 0 | 608.50 | 997.93 | 1,640.71 | 1,508.44 | 2,759.92 | 4,133.01 | 5,826.38 | 0.00 | 5,826.38 | 100.00% |
| 8×15, Γ=1 | worst_case Γ=8 | 5 | 0 | 608.50 | 997.93 | 1,640.71 | 1,572.64 | 5,821.65 | 7,394.29 | 9,034.99 | 0.00 | 9,034.99 | 100.00% |
| 8×15, Γ=4 | nominal | 5 | 0 | 608.50 | 1,114.63 | 1,829.41 | 1,433.90 | 0.00 | 1,433.90 | 3,141.20 | 0.00 | 3,141.20 | 0.00% |
| 8×15, Γ=4 | stress | 5 | 0 | 608.50 | 1,114.63 | 1,829.41 | 1,641.89 | 0.06 | 1,641.93 | 3,334.02 | 47.63 | 3,398.45 | 0.15% |
| 8×15, Γ=4 | uniform | 5 | 0 | 608.50 | 1,114.63 | 1,829.41 | 1,665.73 | 1,466.42 | 3,024.90 | 4,954.58 | 802.59 | 6,352.51 | 95.95% |
| 8×15, Γ=4 | worst_case Γ=1 | 5 | 0 | 608.50 | 1,114.63 | 1,829.41 | 1,528.28 | 0.00 | 1,528.28 | 3,237.22 | 0.00 | 3,237.22 | 0.00% |
| 8×15, Γ=4 | worst_case Γ=4 | 5 | 0 | 608.50 | 1,114.63 | 1,829.41 | 1,776.50 | 0.00 | 1,776.50 | 3,434.02 | 0.00 | 3,434.02 | 0.00% |
| 8×15, Γ=4 | worst_case Γ=8 | 5 | 0 | 608.50 | 1,114.63 | 1,829.41 | 1,650.58 | 3,133.84 | 4,655.86 | 6,585.54 | 0.00 | 6,585.54 | 100.00% |
| 8×15, Γ=8 | nominal | 5 | 0 | 608.50 | 1,277.66 | 1,998.32 | 1,319.27 | 0.00 | 1,319.27 | 3,274.52 | 0.00 | 3,274.52 | 0.00% |
| 8×15, Γ=8 | stress | 5 | 0 | 608.50 | 1,277.66 | 1,998.32 | 1,503.81 | 0.00 | 1,503.81 | 3,440.71 | 41.96 | 3,508.79 | 0.00% |
| 8×15, Γ=8 | uniform | 5 | 0 | 608.50 | 1,277.66 | 1,998.32 | 1,659.17 | 2.94 | 1,665.84 | 3,597.12 | 85.07 | 3,689.86 | 1.60% |
| 8×15, Γ=8 | worst_case Γ=1 | 5 | 0 | 608.50 | 1,277.66 | 1,998.32 | 1,413.66 | 0.00 | 1,413.66 | 3,370.46 | 0.00 | 3,370.46 | 0.00% |
| 8×15, Γ=8 | worst_case Γ=4 | 5 | 0 | 608.50 | 1,277.66 | 1,998.32 | 1,643.64 | 0.00 | 1,643.64 | 3,557.98 | 0.00 | 3,557.98 | 0.00% |
| 8×15, Γ=8 | worst_case Γ=8 | 5 | 0 | 608.50 | 1,277.66 | 1,998.32 | 1,772.68 | 0.00 | 1,814.97 | 3,733.94 | 0.00 | 3,733.94 | 0.00% |
| 10×20, Γ=0 | nominal | 5 | 0 | 742.87 | 1,238.12 | 1,980.99 | 1,542.84 | 0.00 | 1,542.84 | 3,519.93 | 0.00 | 3,519.93 | 0.00% |
| 10×20, Γ=0 | stress | 5 | 0 | 742.87 | 1,238.12 | 1,980.99 | 1,546.76 | 3,576.49 | 5,226.37 | 7,160.46 | 451.80 | 8,018.16 | 100.00% |
| 10×20, Γ=0 | uniform | 5 | 0 | 742.87 | 1,238.12 | 1,980.99 | 1,568.76 | 7,268.57 | 8,973.98 | 10,908.07 | 1,014.25 | 12,564.95 | 100.00% |
| 10×20, Γ=0 | worst_case Γ=1 | 5 | 0 | 742.87 | 1,238.12 | 1,980.99 | 1,558.94 | 972.10 | 2,567.95 | 4,502.04 | 0.00 | 4,502.04 | 100.00% |
| 10×20, Γ=0 | worst_case Γ=5 | 5 | 0 | 742.87 | 1,238.12 | 1,980.99 | 1,600.26 | 5,105.12 | 6,725.89 | 8,659.98 | 0.00 | 8,659.98 | 100.00% |
| 10×20, Γ=0 | worst_case Γ=10 | 5 | 0 | 742.87 | 1,238.12 | 1,980.99 | 1,593.72 | 9,520.40 | 11,312.10 | 13,246.19 | 0.00 | 13,246.19 | 100.00% |
| 10×20, Γ=1 | nominal | 5 | 0 | 742.87 | 1,278.96 | 2,021.83 | 1,542.84 | 0.00 | 1,542.84 | 3,561.34 | 0.00 | 3,561.34 | 0.00% |
| 10×20, Γ=1 | stress | 5 | 0 | 742.87 | 1,278.96 | 2,021.83 | 1,573.46 | 2,567.51 | 4,266.72 | 6,242.22 | 442.81 | 7,094.75 | 100.00% |
| 10×20, Γ=1 | uniform | 5 | 0 | 742.87 | 1,278.96 | 2,021.83 | 1,569.94 | 6,249.26 | 7,994.64 | 9,970.15 | 1,006.84 | 11,609.71 | 100.00% |
| 10×20, Γ=1 | worst_case Γ=1 | 5 | 0 | 742.87 | 1,278.96 | 2,021.83 | 1,601.90 | 21.88 | 1,640.16 | 3,670.73 | 0.00 | 3,670.73 | 100.00% |
| 10×20, Γ=1 | worst_case Γ=5 | 5 | 0 | 742.87 | 1,278.96 | 2,021.83 | 1,584.78 | 4,095.92 | 5,759.79 | 7,735.29 | 0.00 | 7,735.29 | 100.00% |
| 10×20, Γ=1 | worst_case Γ=10 | 5 | 0 | 742.87 | 1,278.96 | 2,021.83 | 1,607.84 | 8,494.77 | 10,328.14 | 12,303.65 | 0.00 | 12,303.65 | 100.00% |
| 10×20, Γ=5 | nominal | 5 | 0 | 742.87 | 1,439.98 | 2,182.86 | 1,542.84 | 0.00 | 1,542.84 | 3,728.11 | 0.00 | 3,728.11 | 0.00% |
| 10×20, Γ=5 | stress | 5 | 0 | 742.87 | 1,439.98 | 2,182.86 | 1,757.86 | 0.03 | 1,757.89 | 3,970.28 | 51.30 | 4,053.08 | 0.05% |
| 10×20, Γ=5 | uniform | 5 | 0 | 742.87 | 1,439.98 | 2,182.86 | 1,776.47 | 2,269.01 | 4,133.03 | 6,275.30 | 975.57 | 7,879.42 | 99.40% |
| 10×20, Γ=5 | worst_case Γ=1 | 5 | 0 | 742.87 | 1,439.98 | 2,182.86 | 1,640.16 | 0.00 | 1,640.16 | 3,837.49 | 0.00 | 3,837.49 | 0.00% |
| 10×20, Γ=5 | worst_case Γ=5 | 5 | 0 | 742.87 | 1,439.98 | 2,182.86 | 1,906.42 | 0.00 | 1,931.90 | 4,134.00 | 0.00 | 4,134.00 | 0.00% |
| 10×20, Γ=5 | worst_case Γ=10 | 5 | 0 | 742.87 | 1,439.98 | 2,182.86 | 1,780.44 | 4,412.34 | 6,431.45 | 8,573.72 | 0.00 | 8,573.72 | 100.00% |
| 10×20, Γ=10 | nominal | 5 | 1 | 814.93 | 1,623.87 | 2,507.16 | 1,461.51 | 0.00 | 1,461.51 | 3,956.47 | 0.00 | 3,956.47 | 0.00% |
| 10×20, Γ=10 | stress | 5 | 1 | 814.93 | 1,623.87 | 2,507.16 | 1,648.29 | 0.00 | 1,648.29 | 4,143.62 | 47.78 | 4,210.70 | 0.00% |
| 10×20, Γ=10 | uniform | 5 | 1 | 814.93 | 1,623.87 | 2,507.16 | 1,836.73 | 10.11 | 1,844.07 | 4,346.05 | 111.96 | 4,449.20 | 3.10% |
| 10×20, Γ=10 | worst_case Γ=1 | 5 | 1 | 814.93 | 1,623.87 | 2,507.16 | 1,572.95 | 0.00 | 1,572.95 | 4,038.78 | 0.00 | 4,038.78 | 0.00% |
| 10×20, Γ=10 | worst_case Γ=5 | 5 | 1 | 814.93 | 1,623.87 | 2,507.16 | 1,814.33 | 0.00 | 1,814.33 | 4,301.34 | 0.00 | 4,301.34 | 0.00% |
| 10×20, Γ=10 | worst_case Γ=10 | 5 | 1 | 814.93 | 1,623.87 | 2,507.16 | 1,999.92 | 27.36 | 2,023.24 | 4,518.56 | 0.00 | 4,518.56 | 100.00% |

| C&CG scenarios at termination · CSV | Size | Γ (N for finite) | Seed 1 | Seed 2 | Seed 3 | Seed 4 | Seed 5 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1_runs.csv` | 4×8 | 0 | 1 | 1 | 1 | 1 | 1 |
| `e1_runs.csv` | 4×8 | 1 | 3 | 2 | 2 | 2 | 3 |
| `e1_runs.csv` | 4×8 | 2 | 3 | 2 | 3 | 2 | 3 |
| `e1_runs.csv` | 4×8 | 3 | 2 | 3 | 2 | 3 | 4 |
| `e2_runs.csv` | 5×10 | 1 | 3 | 3 | 3 | 3 | 5 |
| `e2_runs.csv` | 5×10 | 3 | 6 | 2 | 3 | 3 | 3 |
| `e2_runs.csv` | 5×10 | 5 | 4 | 6 | 7 | 3 | 5 |
| `e2_runs.csv` | 8×15 | 1 | 4 | 4 | 4 | 4 | 4 |
| `e2_runs.csv` | 8×15 | 4 | 7 | 3 | 6 | 3 | 6 |
| `e2_runs.csv` | 8×15 | 8 | 8 | 6 | 6 | 5 | 6 |
| `e2_runs.csv` | 10×20 | 1 | 3 | 5 | 4 | 5 | 3 |
| `e2_runs.csv` | 10×20 | 5 | 10 | 12 | 9 | 5 | 5 |
| `e2_runs.csv` | 10×20 | 10 | 7† | 9† | 6† | 2† | 7 |
| `e2_runs.csv` | 12×30 | 15 | 2† | — | — | — | — |
| `e2_timing_retries.csv` | 10×20 | 10 | — | 10 | 10 | 7 | — |
| `e3_runs.csv` | 8×15 | 0 | 1 | 1 | 1 | 1 | 1 |
| `e3_runs.csv` | 10×20 | 0 | 1 | 1 | 1 | 1 | 1 |
| `finite_runs.csv · full_ccg` | 8×15 | 200 | 5 | 3 | 4 | 3 | 4 |
| `finite_runs.csv · full_ccg` | 8×15 | 1000 | 3 | 3 | 2 | 3 | 3 |
| `finite_runs.csv · full_ccg` | 8×15 | 5000 | 3 | 4 | 3 | 3 | 3 |
| `finite_runs.csv · full_ccg` | 10×20 | 200 | 3 | 6 | 2 | 3 | 3 |
| `finite_runs.csv · full_ccg` | 10×20 | 1000 | 3 | 2 | 3 | 4 | 3 |
| `finite_runs.csv · full_ccg` | 10×20 | 5000 | 4 | 4 | 4 | 2 | 4 |
| `report_convergence.csv` | 8×15 | 4 | — | — | — | — | 6 |

| Scenario-count audit | Definition |
| --- | --- |
| Budgeted and plotted runs | Scenario blocks inferred from master rows and independently checked against master columns. The converged trace uses its final recorded master dimensions. † means time limit. A dash means no run. |
| E3 design attribution | Nominal designs were solved in E3. Robust designs reuse E2 originals or certified timing retries, so the E2 entries supply their counts. |
| Finite experiment | Counts come from `k` for `full_ccg`. Reduced-set extensive-form solves do not use C&CG. |

| `python -m pytest -v --color=no` | Captured output |
| --- | --- |
| Exit code | 0 |
|  | `============================= test session starts =============================` |
|  | `platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Program Files\Python312\python.exe` |
|  | `cachedir: .pytest_cache` |
|  | `rootdir: C:\thesis-tests` |
|  | `configfile: pyproject.toml` |
|  | `testpaths: tests` |
|  | `collecting ... collected 36 items` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[0-1] PASSED [  2%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[1-2] PASSED [  5%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[2-3] PASSED [  8%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[3-1] PASSED [ 11%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[4-2] PASSED [ 13%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[5-3] PASSED [ 16%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[6-1] PASSED [ 19%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[7-2] PASSED [ 22%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[8-3] PASSED [ 25%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[9-1] PASSED [ 27%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[10-2] PASSED [ 30%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[11-3] PASSED [ 33%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[12-1] PASSED [ 36%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[13-2] PASSED [ 38%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[14-3] PASSED [ 41%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[15-1] PASSED [ 44%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[16-2] PASSED [ 47%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[17-3] PASSED [ 50%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[18-1] PASSED [ 52%]` |
|  | `tests/test_decomposition.py::test_decompositions_match_enumeration[19-2] PASSED [ 55%]` |
|  | `tests/test_decomposition.py::test_benders_repeated_scenario_can_need_another_cut PASSED [ 58%]` |
|  | `tests/test_decomposition.py::test_zero_time_limit_returns_a_certified_incumbent[solve_benders] PASSED [ 61%]` |
|  | `tests/test_decomposition.py::test_zero_time_limit_returns_a_certified_incumbent[solve_ccg] PASSED [ 63%]` |
|  | `tests/test_decomposition.py::test_timed_out_master_updates_only_with_reported_lower_bound PASSED [ 66%]` |
|  | `tests/test_finite_ccg.py::test_finite_ccg_matches_explicit_master PASSED [ 69%]` |
|  | `tests/test_finite_ccg.py::test_finite_evaluation_matches_independent_primal_lps PASSED [ 72%]` |
|  | `tests/test_finite_ccg.py::test_active_set_can_reconstruct_the_unique_full_solution PASSED [ 75%]` |
|  | `tests/test_finite_ccg.py::test_finite_ccg_zero_limit_returns_the_closed_design PASSED [ 77%]` |
|  | `tests/test_finite_ccg.py::test_single_medoid_minimizes_l2_distance_sum PASSED [ 80%]` |
|  | `tests/test_finite_ccg.py::test_reducers_return_reproducible_distinct_sample_indices[random_subset] PASSED [ 83%]` |
|  | `tests/test_finite_ccg.py::test_reducers_return_reproducible_distinct_sample_indices[kmedoids_subset] PASSED [ 86%]` |
|  | `tests/test_models.py::test_recourse_strong_duality_on_100_random_inputs PASSED [ 88%]` |
|  | `tests/test_models.py::test_separation_matches_brute_force PASSED         [ 91%]` |
|  | `tests/test_models.py::test_gamma_zero_equals_nominal PASSED              [ 94%]` |
|  | `tests/test_models.py::test_deterministic_equivalent_is_nondecreasing_in_gamma PASSED [ 97%]` |
|  | `tests/test_models.py::test_deterministic_equivalent_handles_an_unused_binary_variable PASSED [100%]` |
|  | `======================= 36 passed in 119.90s (0:01:59) ========================` |

| `git log -5` | Captured output |
| --- | --- |
| Exit code | 128 |
|  | `fatal: not a git repository (or any of the parent directories): .git` |
