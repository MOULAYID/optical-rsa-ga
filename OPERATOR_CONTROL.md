# Q-learning versus uniform operator selection

This follow-up to the [adaptive RSA study](ADAPTIVE.md) isolates the effect of using feedback to choose among the four operator regimes. The control draws one regime independently and uniformly at random each generation. The four choices and all their settings are identical to the Q-learning method.

The [synthetic stress study](STRESS_CASES.md) extends the comparison to additional traffic with verified feasible allocations.

## Reproduce the experiment

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python benchmark_pareto.py --operator-control --prior results/schedules.json
```

The benchmark saves [the comparison chart](results_operator_control/comparison.png), [medians and quartiles](results_operator_control/comparison.csv), [seed-paired differences](results_operator_control/paired.csv), [per-run metrics](results_operator_control/runs.csv), [operator decisions](results_operator_control/operator_choices.csv), and [verified allocations](results_operator_control/schedules.json). The [Pareto plot](results_operator_control/pareto.png) displays the fronts pooled separately for each method.

## Matched design

Each method runs on the same six RSA instances with seeds 0–19. For each instance and seed, the two runs share the candidate routes, 64 initial genomes, decoder, parent and survivor selection, crossover, and four operator regimes. Both use a separate operator-selection random stream derived from the same seed. The uniform control draws each regime with probability 0.25, independently of the archive and generation. Q-learning continues to select regimes using its existing archive-gain reward.

Each run spends 64 evaluations on initialization and 40 generations of 64 offspring, for **2,624 candidate evaluations**. Execution order alternates by seed. Runtime includes operator decisions and logging for both methods, as well as reward calculation and updates for Q-learning. Shared route generation, separate validation, and file export are outside the timed interval.

Hypervolume measures the dominated area of a full-admission nondominated archive. Both methods share one reference point per instance, set one unit above the maximum archived or comparison-schedule value in each objective. Reported percentages divide each run's area by that of the pooled empirical front, including the comparison schedules. Each paired difference uses the same reference and denominator for both runs. The chart shows medians and interquartile ranges. Percentages use the reference and pooled-front denominator from this experiment.

## Results

| Demand instance | Q-learning median hypervolume | Uniform median hypervolume | Q-learning median runtime | Uniform median runtime | Q-learning pair wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| `demands_1` | 99.64% | 99.64% | 0.214 s | 0.227 s | 9 / 5 / 6 |
| `30_demands_1` | 90.93% | 87.73% | 0.591 s | 0.590 s | 14 / 0 / 6 |
| `30_demands_2` | 90.46% | 89.32% | 0.337 s | 0.344 s | 10 / 0 / 10 |
| `30_demands_3` | 84.87% | 85.77% | 0.304 s | 0.302 s | 10 / 1 / 9 |
| `30_demands_4` | 90.27% | 88.39% | 0.183 s | 0.180 s | 14 / 0 / 6 |
| `20_demands_1` | 89.60% | 89.60% | 0.178 s | 0.217 s | 12 / 0 / 8 |

Q-learning had higher median hypervolume on three instances, tied on two, and was lower on one. Its largest gain in per-instance medians was **3.19 percentage points** on `30_demands_1`. Its largest loss was **0.90 points** on `30_demands_3`. Across 120 matched pairs, Q-learning won **69**, tied **6**, and lost **45**. The median within-pair gain was **0.78 points**. The two summaries answer different questions. Per-method medians describe a typical run for each policy, while the paired differences compare runs that shared the same initialization.

Pooled median runtime was **0.308 s** for Q-learning and **0.295 s** for uniform selection. The median within-pair runtime difference was **−0.9 ms** for Q-learning minus uniform selection. Per-instance runtimes varied, with each method faster by its per-instance median on three of the six cases. The benchmark shows a modest hypervolume gain overall and mixed runtime differences.

All 240 runs returned full-admission fronts within the matched budget. The checks verified the matching initial archives, 9,600 operator decisions, all 127 exported schedules, and reproduction of the previous Q-learning decision sequences and per-seed outcome summaries. All 11 automated tests passed.

## Paired statistical inference

The effect size is the median of the 20 seed-matched differences, computed as **Q-learning minus uniform selection**. For hypervolume, positive values mean better coverage and the units are percentage points of the common pooled hypervolume for that instance. For runtime, negative values mean Q-learning was faster and the units are milliseconds. These are medians of differences within seed pairs.

The tests are two-sided exact paired sign tests. They test whether positive and negative differences occur equally often among the non-tied seeds. This avoids a normality or symmetry assumption for the paired differences. Ties are omitted from the test and retained in the median and its interval. The median intervals are pointwise distribution-free 95% intervals. With 20 pairs the interval spans the 6th through 15th ordered differences, giving 95.86% coverage under continuity and conservative coverage with ties. Holm correction controls family-wise error over all 12 tests.

| Demand instance | Median hypervolume effect [95% CI], pp | Raw p | Median runtime effect [95% CI], ms | Raw p |
|---|---:|---:|---:|---:|
| `demands_1` | 0.00 [−0.36, 1.35] | 0.607 | 1.66 [−6.05, 14.10] | 0.503 |
| `30_demands_1` | 1.06 [−0.89, 5.10] | 0.115 | −0.14 [−49.61, 56.18] | 1.000 |
| `30_demands_2` | −0.11 [−2.55, 4.45] | 1.000 | −3.74 [−34.08, 28.88] | 0.824 |
| `30_demands_3` | 1.05 [−4.37, 6.11] | 1.000 | −5.96 [−28.20, 12.77] | 0.824 |
| `30_demands_4` | 2.40 [−0.60, 5.97] | 0.115 | 7.17 [−7.24, 16.25] | 0.824 |
| `20_demands_1` | 0.74 [−3.97, 4.26] | 0.503 | −2.75 [−43.92, 4.64] | 0.263 |

All Holm-adjusted p-values were 1.000 and all pointwise intervals included zero. The data are compatible with gains or losses on each instance. For example, `30_demands_4` had the largest estimated median hypervolume gain, yet its interval ranges from a 0.60-point loss to a 5.97-point gain. These intervals describe seed-to-seed variation on the six supplied instances under this benchmark environment.

Run `python analyze_operator_control.py` to reproduce the [full inference table](results_operator_control/significance.csv) and [paired effect plot](results_operator_control/paired_effects.png). The table includes positive, negative, and tied counts and exact binomial confidence intervals for the fraction of non-tied differences that are positive.

## Expanded benchmark with 100 matched seeds

The expanded benchmark reruns both methods from scratch with seeds 0–99 on all six instances. Each of the 1,200 runs retains the original budget of 2,624 candidate evaluations. The matched design and the exact sign tests, Holm correction over 12 tests, and distribution-free median confidence intervals remain the same. Hypervolume uses a reference point and pooled-front denominator calculated from the expanded benchmark and shared by its two methods.

```powershell
python benchmark_pareto.py --operator-control --seeds 100 --prior results/schedules.json --output results_operator_control_100
python analyze_operator_control.py --results results_operator_control_100
```

The expanded benchmark writes separate [paired observations](results_operator_control_100/paired.csv), [inference results](results_operator_control_100/significance.csv), and a [paired effect plot](results_operator_control_100/paired_effects.png). The earlier 20-seed rerun remains in `results_operator_control/`.

The effects are median paired differences, calculated as **Q-learning minus uniform selection**. Higher hypervolume and lower runtime favor Q-learning. The pointwise 95% median intervals span the 40th and 61st ordered paired differences. Their coverage under continuity is 96.48%.

| Demand instance | Hypervolume effect [95% CI], pp | Raw p | Holm p | Runtime effect [95% CI], ms | Raw p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| `demands_1` | 0.00 [0.00, 0.34] | 0.2604 | 1.0000 | +9.88 [−6.98, 20.69] | 0.3682 | 1.0000 |
| `30_demands_1` | +0.91 [−0.21, 1.53] | 0.1591 | 1.0000 | +3.69 [−1.51, 10.81] | 0.1933 | 1.0000 |
| `30_demands_2` | +0.68 [−0.03, 2.51] | 0.0854 | 0.9395 | −3.62 [−14.99, 9.56] | 0.4841 | 1.0000 |
| `30_demands_3` | −0.35 [−1.78, 1.11] | 0.8408 | 1.0000 | +9.35 [−0.79, 21.23] | 0.0569 | 0.6827 |
| `30_demands_4` | +0.25 [−1.04, 1.84] | 0.7644 | 1.0000 | +0.97 [−12.01, 21.50] | 0.7644 | 1.0000 |
| `20_demands_1` | +0.27 [−1.54, 1.89] | 0.4841 | 1.0000 | +1.00 [−8.05, 8.60] | 1.0000 | 1.0000 |

None of the 12 tests reached a Holm-adjusted significance level of 0.05, and all pointwise median intervals included zero. The largest estimated median hypervolume gain was 0.91 percentage points on `30_demands_1`. Its interval for the median difference spans a 0.21-point loss to a 1.53-point gain. The per-instance tests quantify uncertainty across seeds and measured runtimes on these six networks and traffic cases.

Verification covered 1,200 full-admission runs, 3,148,800 candidate evaluations, 600 matching initial archives, 48,000 operator draws, and 122 persisted schedules. For seeds 0–19, both methods reproduced their previous operator decisions and per-run final front sizes and objective endpoints.

## Tight-capacity benchmark with 100 matched seeds

The tight-capacity benchmark caps each link at the peak of the validated single-objective schedule for that instance, or at its original capacity if that is smaller. This sets the six instance caps to 9, 13, 12, 12, 12, and 7 slots in the order shown below, compared with the original 80 slots on the five six-node cases and 120 slots on the ten-node case. Each cap has a known feasible allocation. The first five caps equal a certified lower bound, and the ten-node case has a lower bound of 6 and a known feasible allocation at 7.

The algorithms and evaluation budget are unchanged. Both methods rebuild candidates and decode under the reduced capacities. Each instance uses seeds 0–99 at 2,624 evaluations per method per seed. The known schedule enters only the reference pool and is absent from both methods' initial populations. Each run that fails to admit every demand receives zero hypervolume, stays in every paired comparison, and contributes its measured runtime. Hypervolume uses a reference point and pooled-front denominator calculated under the tight-capacity scenario, shared by both methods within each instance.

The effect is the median paired difference, Q-learning minus uniform selection. The analysis retains the two-sided exact sign tests, Holm correction over all 12 tests, and pointwise distribution-free 95% confidence intervals for the paired median. At 100 pairs, the order-statistic intervals span the 40th and 61st ordered differences.

```powershell
python benchmark_pareto.py --operator-control --tight-capacity --seeds 100 --prior results/schedules.json --output results_operator_control_tight_100
python analyze_operator_control.py --results results_operator_control_tight_100
```

See the [cap and full-admission summary](results_operator_control_tight_100/comparison.csv), [paired observations](results_operator_control_tight_100/paired.csv), [paired test results](results_operator_control_tight_100/significance.csv), and [confidence interval plot](results_operator_control_tight_100/paired_effects.png).

| Demand instance | Cap per link | Median hypervolume effect [95% CI], pp | Holm p | Median runtime effect [95% CI], ms | Holm p |
|---|---:|---:|---:|---:|---:|
| `demands_1` | 9 | 0.00 [0.00, 0.00] | 1.000 | −0.17 [−2.83, 4.08] | 1.000 |
| `30_demands_1` | 13 | 0.00 [−2.10, 0.00] | 1.000 | −14.14 [−53.91, 8.78] | 1.000 |
| `30_demands_2` | 12 | 0.00 [0.00, 0.00] | 1.000 | −2.06 [−10.08, 6.52] | 1.000 |
| `30_demands_3` | 12 | 0.00 [0.00, 0.00] | 1.000 | +7.21 [−13.80, 27.55] | 1.000 |
| `30_demands_4` | 12 | 0.00 [0.00, 0.00] | 1.000 | −15.06 [−51.84, 21.54] | 1.000 |
| `20_demands_1` | 7 | 0.00 [0.00, 0.00] | 0.223 | −0.83 [−26.27, 27.54] | 1.000 |

Neither metric showed a significant difference after Holm correction, and both methods found a complete allocation in every run. Hypervolume ties were common, so a zero median interval can occur alongside differences for individual seeds. On the ten-node instance, uniform selection had higher hypervolume in 32 pairs, Q-learning in 15, with 53 ties. The exact paired sign test gave a raw p-value of 0.0186 and adjusted p-value of 0.2235. On `demands_1`, all 100 seed pairs had identical hypervolume.

The verification checked all 1,200 evaluation budgets, 600 matching initial archives, 48,000 operator draws, and the 18 exported schedules under the reduced capacities. The same 11 automated tests passed.
