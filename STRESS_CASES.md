# Q-learning and uniform operator selection on feasible stress traffic

The stress benchmark uses the original six-node and ten-node topologies and the six caps from the [tight-capacity experiment](OPERATOR_CONTROL.md). It retains every original demand and adds synthetic traffic to each of the six demand sets. The goal is to create cases where a complete allocation exists and where finding it within the evaluation budget is harder.

## Demand construction and calibration

Each instance starts from its previously validated complete allocation. The generator inserts additional demands into contiguous spectrum that is unused on every link of a candidate path of up to three hops. Added demands request one to four slots. For each added demand, the length limit is the assigned path length plus 20%, rounded down to an integer. The generator records its route and allocated slots as a feasibility certificate. This certificate is checked independently under the instance's actual cap.

The generator takes prefixes targeting 20%, 40%, 60%, 80%, and 100% of the added link-slot load in the fully augmented certificate. It evaluates each candidate with fixed-operator NSGA-II on five pilot seeds (1000–1004) at the same 2,624-evaluation budget. A profile qualifies if its certificate uses candidate routes or if the pilot finds a complete allocation. From the qualifying profiles, the generator chooses the full-admission rate closest to 50% in the pilot. Ties favor the profile with more added link-slot load. Neither Q-learning nor the uniform control contributes results to this choice. The comparison uses seeds 0–99.

## Paired experiment

Both methods rerun on each selected synthetic workload with the same initial populations, candidate routes, and evaluation budget. Each run evaluates 64 initial candidates and 40 batches of 64, for **2,624 evaluations**. The previously verified allocation for a workload enters the reporting reference pool and is absent from both methods' initial populations.

Effects are **Q-learning minus uniform selection**. The full-admission effect is the paired difference in success rates, in percentage points. A success is a run that returns at least one complete allocation. Its 95% confidence interval subtracts exact binomial bounds for the two discordant probabilities (Q-learning succeeds alone and uniform succeeds alone), with Bonferroni coverage within that interval. Hypervolume and runtime effects are median differences within seed pairs, with distribution-free, pointwise 95% confidence intervals from the 40th and 61st ordered differences. A run with no complete allocation has zero hypervolume and its runtime remains in the analysis. Hypervolume uses a common empirical reference point and pooled-front normalization per instance. Runtime includes operator selection, logging, and Q-learning updates when applicable.

The two-sided exact sign test compares the directions of nonzero paired differences. For full admission it is the exact McNemar test of discordant pairs. Holm correction covers all 18 tests across the six cases and three outcomes.

## Reproduce the experiment

```powershell
python make_stress_cases.py
python benchmark_pareto.py --operator-control --tight-capacity --seeds 100 --data data_stress --prior data_stress/witnesses.json --output results_operator_control_stress_100
python analyze_operator_control.py --full-admission --results results_operator_control_stress_100
```

The [workload manifest](data_stress/manifest.csv), [pilot outcomes](data_stress/pilot.csv), and [feasibility certificates](data_stress/witnesses.json) record the selected workloads. The benchmark exports [paired observations](results_operator_control_stress_100/paired.csv), [paired test results](results_operator_control_stress_100/significance.csv), and a [paired effect plot](results_operator_control_stress_100/paired_effects.png).

## Results

The table gives full-admission counts out of 100 per method and paired effects with pointwise 95% confidence intervals. Both full-admission and hypervolume effects are in percentage points. Negative runtime effects mean Q-learning was faster.

| Instance | Original → stress demands | Cap | Full admission Q / uniform | Full-admission effect [95% CI] | Hypervolume effect [95% CI] | Runtime effect [95% CI], ms |
|---|---:|---:|---:|---:|---:|---:|
| `demands_1` | 12 → 24 | 9 | 99 / 100 | −1 [−6.2, +4.3] | 0.00 [0.00, 0.00] | +1.34 [−2.14, +10.32] |
| `30_demands_1` | 30 → 38 | 13 | 24 / 25 | −1 [−18.8, +16.9] | 0.00 [0.00, 0.00] | +0.30 [−2.99, +4.12] |
| `30_demands_2` | 30 → 39 | 12 | 55 / 58 | −3 [−23.1, +17.4] | 0.00 [0.00, +6.19] | −3.65 [−8.04, +7.16] |
| `30_demands_3` | 30 → 33 | 12 | 34 / 46 | −12 [−31.2, +8.1] | 0.00 [0.00, 0.00] | −4.22 [−19.70, +7.80] |
| `30_demands_4` | 30 → 40 | 12 | 70 / 68 | +2 [−15.7, +19.6] | 0.00 [0.00, 0.00] | −4.27 [−18.20, +7.07] |
| `20_demands_1` | 20 → 23 | 7 | 66 / 75 | −9 [−27.3, +10.1] | 0.00 [−1.84, +1.34] | −1.65 [−7.83, +9.73] |

No effect reached statistical significance. All 18 Holm-adjusted p-values were 1.000, and all confidence intervals included zero. Uniform selection had a higher observed full-admission rate in five cases. The largest observed gap was on `30_demands_3`, with 18 pairs where only Q-learning succeeded and 30 where only uniform succeeded (raw exact McNemar p = 0.1114). The interval for that difference still allows effects in both directions. Zero paired-median hypervolume effects reflect ties and shared zeroes among the 100 pairs, even when individual runs differed.

The calibration pilots found full admission in two or three of five runs on five selected stress cases. The 24-demand case still passed all five pilots despite filling all 81 link-slot positions in its certificate. The final validation checked 1,200 evaluation budgets, 600 matching initial archives, 48,000 operator draws, all six feasibility certificates, and all 18 exported schedules.
