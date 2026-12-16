# Routing cost and spectrum trade-offs

This benchmark extends the [single-objective RSA study](README.md) to two minimization objectives on the same six traffic instances and their original topologies.

The [adaptive operator study](ADAPTIVE.md) compares online Q-learning with the fixed NSGA-II and random-search baselines.

## Reproduce the benchmark

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python benchmark_pareto.py --prior results/schedules.json
```

The last argument adds the best exported schedules from the previous spectrum-only benchmark as a comparison. The new benchmark saves [the Pareto plot](results_pareto/pareto.png), [front coordinates](results_pareto/fronts.csv), [instance summaries](results_pareto/summary.csv), [run metrics](results_pareto/runs.csv), [hypervolume checkpoints](results_pareto/convergence.csv), and [verified allocations](results_pareto/schedules.json). Each exported schedule uses one-based start slots and explicit node paths.

## Objectives and search

Routing cost is the sum, over all demands, of the `cost` of each link in the demand's route. Each routed demand contributes its link costs once, regardless of its requested width. The CSV supplies no cost unit. Peak spectrum is the highest occupied slot in the network, using one-based reporting. Paths respect `max_length` through the separate CSV `length` field. Slot contiguity, continuity, capacity, and shared undirected link occupancy follow the single-objective model.

The candidate pool merges up to seven physically eligible routes ranked by cost and seven ranked by length for each demand. A chromosome encodes a demand order and preferred routes, with a slot-first option. The decoder uses contiguous first-fit on a feasible preferred route and falls back to the earliest common block across other candidates. Full-admission solutions dominate partial schedules during selection. Only full-admission schedules enter the Pareto archive.

The GA uses NSGA-II environmental selection with nondomination rank, crowding distance, and preference for distinct objective pairs when truncating a front. Binary tournament selection picks parents. Demand order uses permutation crossover and swap mutation, and route preferences use uniform crossover and cost-biased mutation. Both methods start from the same four greedy seeds. The random-search comparator samples the same representation and initial proposal distribution without selection or evolution. Each method uses seeds 0–19, population or batch size 64, and 40 further batches, for 2,624 evaluations per seed. The previous spectrum-only schedules are comparison points and are absent from both methods' initial populations.

The front chart shows the nondominated objective pairs pooled across each method's 20 seeds, with markers at actual schedules. A point dominates another if it is at least as good in both objectives and strictly better in one. Each run's hypervolume is divided by that of the empirical pooled front across both methods and the comparison schedules, using the same per-instance reference point. Its two coordinates are one greater than the largest recorded cost and peak in that instance's archives and comparison schedules. The ratio measures coverage relative to that observed front. Exact certification here applies to individual objective bounds, while intermediate Pareto points are empirical.

## Results

The endpoints below are from each NSGA-II front pooled across 20 runs. Pairs are written as **(routing cost, peak slot)**. The points column counts distinct nondominated pairs on that method's front.

| Demand file | Cheapest NSGA-II | Lowest peak NSGA-II | NSGA-II points | Median hypervolume, NSGA-II | Median hypervolume, random |
|---|---:|---:|---:|---:|---:|
| `demands_1.csv` | (712, 13) | (770, 9) | 3 | 96.6% | 100.0% |
| `30_demands_1.csv` | (1,516, 22) | (1,813, 13) | 8 | 85.7% | 87.4% |
| `30_demands_2.csv` | (1,516, 20) | (1,794, 12) | 6 | 87.9% | 89.4% |
| `30_demands_3.csv` | (1,516, 22) | (1,880, 12) | 7 | 78.0% | 84.8% |
| `30_demands_4.csv` | (1,516, 20) | (1,884, 12) | 7 | 86.7% | 88.5% |
| `20_demands_1.csv` | (942, 28) | (1,388, 7) | 12 | 85.5% | 92.4% |

NSGA-II reached the global routing-cost lower bound on every instance by finding a complete allocation on independently cheapest eligible paths. It matched the previous spectrum-only benchmark's lowest peak on all six instances and lowered the routing cost at that peak by **6.5%–15.2%** compared with the previous exported schedules. Five of those peaks meet a topology-wide lower bound. On the ten-node instance, the best observed peak is 7 and the lower bound is 6. A peak certified optimal by itself does not certify the routing cost at that peak.

On the ten-node instance, the pooled benchmark gives practical choices between the endpoint schedules. Cost **942** uses **28 slots**, cost **1,063** uses **12 slots**, and cost **1,339** uses **7 slots**. The first 16 slots of reduction cost 121 additional units, while the last five cost 276 additional units. This is one way to choose a schedule under a spectrum budget.

Matched-budget random search had higher median hypervolume on all six instances and tied or improved the routing cost at the best peak. Some intermediate cost–spectrum pairs still came from NSGA-II alone. Across all six instances, median runtime was 0.276 seconds for NSGA-II and 0.358 seconds for random search, excluding shared candidate generation and validation. Each of the 240 runs returned a nonempty full-admission front. All 125 saved schedules across the method and pooled fronts passed independent validation, and all eight automated tests passed.
