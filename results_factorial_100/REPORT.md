# Matched operator selection and allocation repair

Six stress instances, 100 matched seeds per configuration, and 2,624 evaluations per run.
Each run uses one process. Configuration order rotates across seeds. Runtime includes search
and repair, and excludes route preparation and post-run validation.

Full admission means the search found at least one complete valid allocation.
Hypervolume is zero without a complete allocation and is divided by the pooled
observed hypervolume across all four configurations for each instance.
The reference uses the route-cost upper bound plus one and capacity cap plus one.

## Configuration summaries

| Instance | Operator selection | Decoder | Full admission | Median HV | Median seconds |
|---|---|---|---:|---:|---:|
| demands_1 | Uniform | Original | 100% | 100.00% | 0.301 |
| demands_1 | Q-learning | Original | 100% | 100.00% | 0.305 |
| demands_1 | Uniform | Repair | 100% | 100.00% | 1.511 |
| demands_1 | Q-learning | Repair | 100% | 100.00% | 1.611 |
| 30_demands_1 | Uniform | Original | 19% | 0.00% | 0.487 |
| 30_demands_1 | Q-learning | Original | 33% | 0.00% | 0.476 |
| 30_demands_1 | Uniform | Repair | 73% | 99.54% | 3.817 |
| 30_demands_1 | Q-learning | Repair | 70% | 100.00% | 3.968 |
| 30_demands_2 | Uniform | Original | 50% | 47.87% | 0.297 |
| 30_demands_2 | Q-learning | Original | 66% | 97.56% | 0.306 |
| 30_demands_2 | Uniform | Repair | 87% | 98.89% | 2.394 |
| 30_demands_2 | Q-learning | Repair | 93% | 99.15% | 2.427 |
| 30_demands_3 | Uniform | Original | 35% | 0.00% | 0.444 |
| 30_demands_3 | Q-learning | Original | 40% | 0.00% | 0.444 |
| 30_demands_3 | Uniform | Repair | 74% | 99.51% | 3.254 |
| 30_demands_3 | Q-learning | Repair | 66% | 99.51% | 3.305 |
| 30_demands_4 | Uniform | Original | 78% | 98.72% | 0.419 |
| 30_demands_4 | Q-learning | Original | 65% | 98.72% | 0.410 |
| 30_demands_4 | Uniform | Repair | 100% | 98.72% | 2.890 |
| 30_demands_4 | Q-learning | Repair | 100% | 98.72% | 3.032 |
| 20_demands_1 | Uniform | Original | 74% | 95.56% | 0.401 |
| 20_demands_1 | Q-learning | Original | 71% | 95.28% | 0.407 |
| 20_demands_1 | Uniform | Repair | 100% | 99.71% | 2.513 |
| 20_demands_1 | Q-learning | Repair | 100% | 99.71% | 2.531 |

## Paired effects

Values are left minus right, with pointwise 95% confidence intervals. Admission uses
the paired risk difference and conservative simultaneous bounds for discordant probabilities.
HV and runtime use the median paired difference and distribution-free order-statistic intervals.
Exact two-sided sign tests omit ties. Holm adjustment covers all 72 tests.
Positive admission and HV favor the left configuration. Negative runtime favors the left.

| Instance | Contrast | Metric | Effect [95% CI] | Holm p |
|---|---|---|---:|---:|
| demands_1 | q_minus_uniform_original | admission_pp | 0.000 [-4.287, 4.287] | 1 |
| demands_1 | q_minus_uniform_original | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| demands_1 | q_minus_uniform_original | runtime_ms | 2.458 [-4.350, 15.226] | 1 |
| demands_1 | q_minus_uniform_repair | admission_pp | 0.000 [-4.287, 4.287] | 1 |
| demands_1 | q_minus_uniform_repair | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| demands_1 | q_minus_uniform_repair | runtime_ms | 25.416 [-51.430, 74.896] | 1 |
| demands_1 | repair_minus_original_uniform | admission_pp | 0.000 [-4.287, 4.287] | 1 |
| demands_1 | repair_minus_original_uniform | hypervolume_pp | 0.000 [0.000, 0.000] | 0.07617 |
| demands_1 | repair_minus_original_uniform | runtime_ms | 1227.303 [1071.275, 1354.792] | 1.136e-28 |
| demands_1 | repair_minus_original_q | admission_pp | 0.000 [-4.287, 4.287] | 1 |
| demands_1 | repair_minus_original_q | hypervolume_pp | 0.000 [0.000, 0.000] | 0.03906 |
| demands_1 | repair_minus_original_q | runtime_ms | 1198.924 [1053.046, 1426.331] | 1.136e-28 |
| 30_demands_1 | q_minus_uniform_original | admission_pp | 14.000 [-3.713, 30.559] | 0.8993 |
| 30_demands_1 | q_minus_uniform_original | hypervolume_pp | 0.000 [0.000, 0.000] | 0.3601 |
| 30_demands_1 | q_minus_uniform_original | runtime_ms | -0.031 [-9.296, 10.629] | 1 |
| 30_demands_1 | q_minus_uniform_repair | admission_pp | -3.000 [-21.727, 15.967] | 1 |
| 30_demands_1 | q_minus_uniform_repair | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| 30_demands_1 | q_minus_uniform_repair | runtime_ms | 40.083 [-98.690, 169.749] | 1 |
| 30_demands_1 | repair_minus_original_uniform | admission_pp | 54.000 [35.437, 68.186] | 1.529e-11 |
| 30_demands_1 | repair_minus_original_uniform | hypervolume_pp | 98.456 [1.289, 99.538] | 1.466e-11 |
| 30_demands_1 | repair_minus_original_uniform | runtime_ms | 3314.521 [3087.778, 3507.224] | 1.136e-28 |
| 30_demands_1 | repair_minus_original_q | admission_pp | 37.000 [16.835, 54.234] | 3.306e-05 |
| 30_demands_1 | repair_minus_original_q | hypervolume_pp | 2.188 [0.000, 98.225] | 8.082e-06 |
| 30_demands_1 | repair_minus_original_q | runtime_ms | 3458.747 [3175.999, 3669.032] | 1.136e-28 |
| 30_demands_2 | q_minus_uniform_original | admission_pp | 16.000 [-4.590, 35.332] | 1 |
| 30_demands_2 | q_minus_uniform_original | hypervolume_pp | 0.000 [0.000, 0.924] | 1 |
| 30_demands_2 | q_minus_uniform_original | runtime_ms | 8.488 [-0.392, 14.648] | 1 |
| 30_demands_2 | q_minus_uniform_repair | admission_pp | 6.000 [-7.875, 19.320] | 1 |
| 30_demands_2 | q_minus_uniform_repair | hypervolume_pp | 0.024 [0.000, 0.450] | 1 |
| 30_demands_2 | q_minus_uniform_repair | runtime_ms | -15.547 [-76.419, 69.790] | 1 |
| 30_demands_2 | repair_minus_original_uniform | admission_pp | 37.000 [17.469, 53.570] | 1.113e-05 |
| 30_demands_2 | repair_minus_original_uniform | hypervolume_pp | 1.705 [0.853, 98.224] | 2.578e-06 |
| 30_demands_2 | repair_minus_original_uniform | runtime_ms | 2113.159 [1996.622, 2308.012] | 1.136e-28 |
| 30_demands_2 | repair_minus_original_q | admission_pp | 27.000 [10.738, 40.907] | 6.025e-05 |
| 30_demands_2 | repair_minus_original_q | hypervolume_pp | 1.303 [0.853, 2.203] | 6.176e-06 |
| 30_demands_2 | repair_minus_original_q | runtime_ms | 2131.483 [2042.624, 2305.439] | 1.136e-28 |
| 30_demands_3 | q_minus_uniform_original | admission_pp | 5.000 [-15.653, 25.261] | 1 |
| 30_demands_3 | q_minus_uniform_original | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| 30_demands_3 | q_minus_uniform_original | runtime_ms | -4.499 [-24.577, 11.944] | 1 |
| 30_demands_3 | q_minus_uniform_repair | admission_pp | -8.000 [-23.870, 8.545] | 1 |
| 30_demands_3 | q_minus_uniform_repair | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| 30_demands_3 | q_minus_uniform_repair | runtime_ms | 33.980 [-37.225, 138.462] | 1 |
| 30_demands_3 | repair_minus_original_uniform | admission_pp | 39.000 [19.036, 55.865] | 7.449e-06 |
| 30_demands_3 | repair_minus_original_uniform | hypervolume_pp | 2.889 [0.000, 98.629] | 1.883e-05 |
| 30_demands_3 | repair_minus_original_uniform | runtime_ms | 2776.821 [2707.434, 2925.213] | 1.136e-28 |
| 30_demands_3 | repair_minus_original_q | admission_pp | 26.000 [6.030, 43.905] | 0.01285 |
| 30_demands_3 | repair_minus_original_q | hypervolume_pp | 0.000 [0.000, 2.987] | 0.03749 |
| 30_demands_3 | repair_minus_original_q | runtime_ms | 2848.320 [2762.753, 2958.887] | 1.136e-28 |
| 30_demands_4 | q_minus_uniform_original | admission_pp | -13.000 [-30.990, 6.034] | 1 |
| 30_demands_4 | q_minus_uniform_original | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| 30_demands_4 | q_minus_uniform_original | runtime_ms | -4.137 [-11.698, 9.208] | 1 |
| 30_demands_4 | q_minus_uniform_repair | admission_pp | 0.000 [-4.287, 4.287] | 1 |
| 30_demands_4 | q_minus_uniform_repair | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| 30_demands_4 | q_minus_uniform_repair | runtime_ms | 46.858 [-29.990, 130.498] | 1 |
| 30_demands_4 | repair_minus_original_uniform | admission_pp | 22.000 [9.135, 32.744] | 2.146e-05 |
| 30_demands_4 | repair_minus_original_uniform | hypervolume_pp | 0.499 [0.000, 1.283] | 1.635e-06 |
| 30_demands_4 | repair_minus_original_uniform | runtime_ms | 2416.896 [2027.724, 2708.820] | 1.136e-28 |
| 30_demands_4 | repair_minus_original_q | admission_pp | 35.000 [20.267, 46.597] | 3.376e-09 |
| 30_demands_4 | repair_minus_original_q | hypervolume_pp | 1.283 [0.000, 2.993] | 3.167e-06 |
| 30_demands_4 | repair_minus_original_q | runtime_ms | 2534.572 [2109.735, 2894.451] | 1.136e-28 |
| 20_demands_1 | q_minus_uniform_original | admission_pp | -3.000 [-19.909, 14.157] | 1 |
| 20_demands_1 | q_minus_uniform_original | hypervolume_pp | 0.000 [-0.493, 0.000] | 1 |
| 20_demands_1 | q_minus_uniform_original | runtime_ms | 0.984 [-6.343, 16.704] | 1 |
| 20_demands_1 | q_minus_uniform_repair | admission_pp | 0.000 [-4.287, 4.287] | 1 |
| 20_demands_1 | q_minus_uniform_repair | hypervolume_pp | 0.000 [0.000, 0.000] | 1 |
| 20_demands_1 | q_minus_uniform_repair | runtime_ms | -30.238 [-69.570, 58.455] | 1 |
| 20_demands_1 | repair_minus_original_uniform | admission_pp | 26.000 [12.448, 37.115] | 1.609e-06 |
| 20_demands_1 | repair_minus_original_uniform | hypervolume_pp | 3.142 [0.657, 7.228] | 4.084e-08 |
| 20_demands_1 | repair_minus_original_uniform | runtime_ms | 2076.731 [2024.323, 2193.927] | 1.136e-28 |
| 20_demands_1 | repair_minus_original_q | admission_pp | 29.000 [15.003, 40.326] | 2.049e-07 |
| 20_demands_1 | repair_minus_original_q | hypervolume_pp | 4.415 [2.094, 7.064] | 4.893e-09 |
| 20_demands_1 | repair_minus_original_q | runtime_ms | 2117.731 [2016.297, 2225.073] | 1.136e-28 |

## Reproduction

```powershell
python benchmark_factorial.py --seeds 100 --start-seed 2000 --output results_factorial_100
python report_factorial.py --seeds 100 --results results_factorial_100
```

The seed range overlaps the earlier repair pilot. Results are conditional on these
six instances and this implementation. Runtime depends on the machine and system load.
The raw runs and full inference are in [runs.csv](runs.csv) and [paired_effects.csv](paired_effects.csv).
