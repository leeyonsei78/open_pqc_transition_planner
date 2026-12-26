## Table 1. E1 normalised RHEY (mean over 20 main seeds)

| archetype | deadline_first | mosca_only | criticality_first | greedy_rhey_per_cost | hybrid_first_all | MILP-Full |
|---|---|---|---|---|---|---|
| bank | 0.5113 | 0.5496 | 0.5245 | 0.3360 | 0.5735 | 0.2489 |
| insurer | 0.6644 | 0.7083 | 0.6652 | 0.4850 | 0.7084 | 0.4318 |
| public_agency | 0.6491 | 0.6648 | 0.6549 | 0.4751 | 0.6953 | 0.4066 |
| fintech | 0.4839 | 0.5039 | 0.4812 | 0.3322 | 0.5529 | 0.2616 |

## Table 2. E1 deadline compliance rate (mean over 20 main seeds)

| archetype | deadline_first | mosca_only | criticality_first | greedy_rhey_per_cost | hybrid_first_all | MILP-Full |
|---|---|---|---|---|---|---|
| bank | 0.4560 | 0.4440 | 0.4460 | 0.5760 | 0.3870 | 0.6860 |
| insurer | 0.2010 | 0.2390 | 0.2180 | 0.3580 | 0.1660 | 0.4780 |
| public_agency | 0.2430 | 0.2960 | 0.2530 | 0.3800 | 0.1990 | 0.5030 |
| fintech | 0.5160 | 0.5170 | 0.5210 | 0.6060 | 0.4340 | 0.6790 |

## Table 3. E1 paired Wilcoxon tests (MILP-Full vs baselines; Holm within 25 tests)

| group | baseline | n_pairs | mean_rel_reduction | median_rel_reduction | p_value | p_holm | rank_biserial | cohens_dz |
|---|---|---|---|---|---|---|---|---|
| bank | deadline_first | 20 | 0.5131 | 0.5145 | 0.0000 | 0.0000 | 1.0000 | 17.8617 |
| bank | mosca_only | 20 | 0.5467 | 0.5435 | 0.0000 | 0.0000 | 1.0000 | 13.9520 |
| bank | criticality_first | 20 | 0.5252 | 0.5279 | 0.0000 | 0.0000 | 1.0000 | 15.2330 |
| bank | greedy_rhey_per_cost | 20 | 0.2591 | 0.2599 | 0.0000 | 0.0000 | 1.0000 | 8.8185 |
| bank | hybrid_first_all | 20 | 0.5660 | 0.5642 | 0.0000 | 0.0000 | 1.0000 | 20.0769 |
| insurer | deadline_first | 20 | 0.3501 | 0.3526 | 0.0000 | 0.0000 | 1.0000 | 15.3974 |
| insurer | mosca_only | 20 | 0.3901 | 0.3934 | 0.0000 | 0.0000 | 1.0000 | 12.4680 |
| insurer | criticality_first | 20 | 0.3508 | 0.3452 | 0.0000 | 0.0000 | 1.0000 | 13.9876 |
| insurer | greedy_rhey_per_cost | 20 | 0.1092 | 0.1154 | 0.0000 | 0.0000 | 1.0000 | 4.0591 |
| insurer | hybrid_first_all | 20 | 0.3906 | 0.3925 | 0.0000 | 0.0000 | 1.0000 | 20.3024 |
| public_agency | deadline_first | 20 | 0.3731 | 0.3709 | 0.0000 | 0.0000 | 1.0000 | 7.5461 |
| public_agency | mosca_only | 20 | 0.3882 | 0.3903 | 0.0000 | 0.0000 | 1.0000 | 9.4349 |
| public_agency | criticality_first | 20 | 0.3787 | 0.3689 | 0.0000 | 0.0000 | 1.0000 | 8.1144 |
| public_agency | greedy_rhey_per_cost | 20 | 0.1436 | 0.1381 | 0.0000 | 0.0000 | 1.0000 | 4.1451 |
| public_agency | hybrid_first_all | 20 | 0.4149 | 0.4080 | 0.0000 | 0.0000 | 1.0000 | 9.2458 |
| fintech | deadline_first | 20 | 0.4600 | 0.4645 | 0.0000 | 0.0000 | 1.0000 | 7.7761 |
| fintech | mosca_only | 20 | 0.4805 | 0.4879 | 0.0000 | 0.0000 | 1.0000 | 6.5818 |
| fintech | criticality_first | 20 | 0.4567 | 0.4595 | 0.0000 | 0.0000 | 1.0000 | 7.2669 |
| fintech | greedy_rhey_per_cost | 20 | 0.2136 | 0.2143 | 0.0000 | 0.0000 | 1.0000 | 4.7436 |
| fintech | hybrid_first_all | 20 | 0.5275 | 0.5346 | 0.0000 | 0.0000 | 1.0000 | 9.8156 |
| pooled | deadline_first | 80 | 0.4241 | 0.4243 | 0.0000 | 0.0000 | 1.0000 | 8.6307 |
| pooled | mosca_only | 80 | 0.4514 | 0.4318 | 0.0000 | 0.0000 | 1.0000 | 7.7294 |
| pooled | criticality_first | 80 | 0.4279 | 0.4196 | 0.0000 | 0.0000 | 1.0000 | 7.6237 |
| pooled | greedy_rhey_per_cost | 80 | 0.1814 | 0.1682 | 0.0000 | 0.0000 | 1.0000 | 3.8427 |
| pooled | hybrid_first_all | 80 | 0.4747 | 0.4721 | 0.0000 | 0.0000 | 1.0000 | 9.9838 |

## Table 4. E2 ablation ΔRHEY% vs MILP-Full (mean over 4 seeds)

| ablation | bank | fintech | insurer | public_agency |
|---|---|---|---|---|
| no_precedence | -34.7200 | -30.6400 | -30.3100 | -31.8700 |
| no_rto | -21.3700 | -13.0000 | -8.1500 | -9.9200 |
| no_hybrid | 61.3300 | 78.0100 | 23.8300 | 24.4300 |
| no_staffing | -27.6400 | -48.0100 | -27.2900 | -18.4400 |
| no_evidence | -15.2900 | -20.0400 | -8.6200 | -9.3700 |

## Table 5. E3 Monte Carlo summary (1,000 draws per archetype)

| archetype | policy | rhey_norm_mean | rhey_norm_sd | rhey_norm_cvar90 | rhey_norm_median | deadline_compliance_mean | budget_feasible_rate | regret_mean | regret_cvar90 |
|---|---|---|---|---|---|---|---|---|---|
| bank | MILP-Full | 0.2725 | 0.0476 | 0.3683 | 0.2566 | 0.6445 | 0.5940 | 0.0000 | 0.0000 |
| bank | criticality_first | 0.5548 | 0.0502 | 0.6472 | 0.5464 | 0.4162 | 0.5920 | 0.2823 | 0.2920 |
| bank | deadline_first | 0.5402 | 0.0446 | 0.6256 | 0.5299 | 0.4271 | 0.5850 | 0.2677 | 0.2733 |
| bank | greedy_rhey_per_cost | 0.3436 | 0.0438 | 0.4291 | 0.3324 | 0.5607 | 0.5960 | 0.0711 | 0.0770 |
| bank | hybrid_first_all | 0.6005 | 0.0412 | 0.6782 | 0.5916 | 0.3585 | 0.5450 | 0.3280 | 0.3362 |
| bank | mosca_only | 0.5549 | 0.0420 | 0.6355 | 0.5452 | 0.4382 | 0.5710 | 0.2824 | 0.2908 |
| insurer | MILP-Full | 0.4605 | 0.0323 | 0.5273 | 0.4486 | 0.4445 | 0.6920 | 0.0000 | 0.0000 |
| insurer | criticality_first | 0.6795 | 0.0374 | 0.7451 | 0.6761 | 0.1873 | 0.6500 | 0.2190 | 0.2334 |
| insurer | deadline_first | 0.6902 | 0.0365 | 0.7573 | 0.6841 | 0.1472 | 0.6480 | 0.2297 | 0.2415 |
| insurer | greedy_rhey_per_cost | 0.5299 | 0.0317 | 0.5900 | 0.5236 | 0.3266 | 0.6970 | 0.0694 | 0.0758 |
| insurer | hybrid_first_all | 0.7249 | 0.0346 | 0.7881 | 0.7191 | 0.1301 | 0.6260 | 0.2644 | 0.2756 |
| insurer | mosca_only | 0.6709 | 0.0330 | 0.7315 | 0.6656 | 0.2473 | 0.6640 | 0.2104 | 0.2188 |
| public_agency | MILP-Full | 0.3761 | 0.0359 | 0.4527 | 0.3654 | 0.4836 | 0.5560 | 0.0000 | 0.0000 |
| public_agency | criticality_first | 0.6316 | 0.0339 | 0.6970 | 0.6283 | 0.2511 | 0.5030 | 0.2555 | 0.2633 |
| public_agency | deadline_first | 0.6227 | 0.0371 | 0.6927 | 0.6199 | 0.2306 | 0.4970 | 0.2465 | 0.2574 |
| public_agency | greedy_rhey_per_cost | 0.4224 | 0.0336 | 0.4910 | 0.4155 | 0.3928 | 0.5700 | 0.0463 | 0.0500 |
| public_agency | hybrid_first_all | 0.6655 | 0.0350 | 0.7306 | 0.6641 | 0.1940 | 0.4860 | 0.2894 | 0.3003 |
| public_agency | mosca_only | 0.6232 | 0.0333 | 0.6896 | 0.6176 | 0.3088 | 0.5550 | 0.2470 | 0.2524 |
| fintech | MILP-Full | 0.2586 | 0.0463 | 0.3521 | 0.2431 | 0.6685 | 0.7270 | 0.0000 | 0.0000 |
| fintech | criticality_first | 0.4658 | 0.0482 | 0.5598 | 0.4525 | 0.5054 | 0.6960 | 0.2072 | 0.2130 |
| fintech | deadline_first | 0.4802 | 0.0513 | 0.5760 | 0.4703 | 0.4906 | 0.7240 | 0.2216 | 0.2325 |
| fintech | greedy_rhey_per_cost | 0.3276 | 0.0446 | 0.4158 | 0.3151 | 0.5804 | 0.7320 | 0.0691 | 0.0723 |
| fintech | hybrid_first_all | 0.5548 | 0.0426 | 0.6343 | 0.5464 | 0.4093 | 0.6710 | 0.2962 | 0.3033 |
| fintech | mosca_only | 0.4592 | 0.0493 | 0.5575 | 0.4439 | 0.5437 | 0.7080 | 0.2006 | 0.2066 |

## Table 6. E4 scalability

| instance | solver_mode | n_assets | n_seeds | runtime_s_mean | gap_vs_lp_bound_mean | rhey_normalized_mean |
|---|---|---|---|---|---|---|
| fintech_500 | matheuristic | 500 | 5 | 9.8366 | 0.0478 | 0.2607 |
| public_agency_800 | matheuristic | 800 | 5 | 11.3332 | 0.0138 | 0.4017 |
| insurer_1200 | matheuristic | 1200 | 5 | 12.9772 | 0.0095 | 0.4275 |
| bank_2000 | matheuristic | 2000 | 5 | 20.6452 | 0.0149 | 0.2506 |
| fintech_500 | exact_milp | 500 | 1 | 30.6481 | 0.0658 | 0.2490 |
| fintech_500 | exact_milp | 500 | 1 | 30.5859 | 0.0505 | 0.2896 |
| public_agency_800 | exact_milp | 800 | 1 | 30.6742 | 0.0258 | 0.3708 |
| public_agency_800 | exact_milp | 800 | 1 | 30.6493 | 0.0294 | 0.4090 |
| insurer_1200 | exact_milp | 1200 | 1 | 31.1051 | 0.1031 | 0.4939 |
| insurer_1200 | exact_milp | 1200 | 1 | 31.4236 | 0.0216 | 0.4372 |
| combined_4500 | block_decomposed_matheuristic | 4500 | 5 | 54.7923 | 0.0162 | 0.3231 |

## Table 7. E6 regulatory deadline profiles

| profile | archetype | rhey_normalized | deadline_compliance_rate | tier1_compliance_rate | hybrid_share |
|---|---|---|---|---|---|
| eu_2025 | bank | 0.3260 | 0.5953 | 0.5381 | 0.2910 |
| eu_2025 | fintech | 0.3379 | 0.6047 | 0.5361 | 0.3398 |
| eu_2025 | insurer | 0.4729 | 0.4461 | 0.4240 | 0.3498 |
| eu_2025 | public_agency | 0.4141 | 0.4971 | 0.5090 | 0.2763 |
| kr_2026_draft | bank | 0.2625 | 0.6651 | 0.6482 | 0.2008 |
| kr_2026_draft | fintech | 0.2653 | 0.6822 | 0.6686 | 0.2372 |
| kr_2026_draft | insurer | 0.4389 | 0.4752 | 0.4735 | 0.2860 |
| kr_2026_draft | public_agency | 0.3848 | 0.5220 | 0.5509 | 0.2265 |
| no_deadline | bank | 0.2545 | 0.6523 | 0.7233 | 0.1882 |
| no_deadline | fintech | 0.2646 | 0.6661 | 0.7170 | 0.2516 |
| no_deadline | insurer | 0.4050 | 0.5043 | 0.6004 | 0.2324 |
| no_deadline | public_agency | 0.3617 | 0.5323 | 0.6588 | 0.2055 |
| uk_ncsc_2025 | bank | 0.2885 | 0.6295 | 0.6043 | 0.2326 |
| uk_ncsc_2025 | fintech | 0.2972 | 0.6474 | 0.6108 | 0.2804 |
| uk_ncsc_2025 | insurer | 0.4402 | 0.4747 | 0.4735 | 0.2803 |
| uk_ncsc_2025 | public_agency | 0.3867 | 0.5198 | 0.5481 | 0.2260 |
| us_nist_8547 | bank | 0.2949 | 0.6278 | 0.5919 | 0.2442 |
| us_nist_8547 | fintech | 0.3018 | 0.6370 | 0.5889 | 0.2905 |
| us_nist_8547 | insurer | 0.4453 | 0.4733 | 0.4547 | 0.2979 |
| us_nist_8547 | public_agency | 0.3905 | 0.5206 | 0.5363 | 0.2356 |

## Table 8. E7 evidence gate / workload sensitivity

| gate_fraction | workload_mult | n | rhey_mean | crs_mean | gate_pass_mean | verified_completion_mean | evidence_debt_mean | audit_cost_pct_mean |
|---|---|---|---|---|---|---|---|---|
| 0.0000 | 1.0000 | 12.0000 | 0.2963 | 0.4789 | 0.0000 | 0.0000 | 635.7500 | -12.9080 |
| 0.5000 | 0.5000 | 12.0000 | 0.3079 | 0.6728 | 0.3092 | 0.4897 | 315.4167 | -9.2910 |
| 0.5000 | 1.0000 | 12.0000 | 0.3202 | 0.6645 | 0.2964 | 0.4800 | 313.8333 | -5.4538 |
| 0.5000 | 2.0000 | 12.0000 | 0.3439 | 0.6518 | 0.2772 | 0.4711 | 304.8333 | 2.0758 |
| 1.0000 | 0.5000 | 12.0000 | 0.3167 | 0.7659 | 0.6150 | 1.0000 | 0.0000 | -6.4273 |
| 1.0000 | 1.0000 | 12.0000 | 0.3368 | 0.7534 | 0.5878 | 1.0000 | 0.0000 | 0.0000 |
| 1.0000 | 2.0000 | 12.0000 | 0.3798 | 0.7239 | 0.5270 | 1.0000 | 0.0000 | 13.8661 |
