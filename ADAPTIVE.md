# Adaptive operator selection in NSGA-II

This study compares online Q-learning, the original fixed-operator NSGA-II, and random search on the six [multi-objective RSA instances](PARETO.md). The objectives remain total routing cost and peak spectrum slot. The three methods share the candidate routes, decoder, full-admission constraint, four greedy initial genomes, remaining initial proposal distribution, and seeds 0–19. Each run evaluates 64 initial candidates and 40 batches of 64, for **2,624 candidate evaluations**.

The [uniform operator control study](OPERATOR_CONTROL.md) compares Q-learning with random regime selection from the same four operators.

## Reproduce the experiment

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python benchmark_pareto.py --adaptive --prior results/schedules.json
```

The command writes to `results_adaptive/`. It produces the [comparison chart](results_adaptive/comparison.png), [medians and quartiles](results_adaptive/comparison.csv), [run metrics](results_adaptive/runs.csv), [learning decisions](results_adaptive/operator_choices.csv), [hypervolume checkpoints](results_adaptive/convergence.csv), [Pareto fronts](results_adaptive/pareto.png), and [verified allocations](results_adaptive/schedules.json).

## Learning and measurement

The learner starts with a fresh Q-table in each run and selects a mutation regime for each generation. Its state records whether the run is in its first or second half and whether the preceding generation increased archive hypervolume. For each generation it samples an action with an epsilon-greedy policy, using 20% exploration and random tie-breaking. It updates that action's value from the observed reward and the best value in the next state, with learning rate 0.30 and discount 0.40. The final update uses the immediate reward.

| Operator regime | Order swap | Route change | Reset route preferences |
|---|---:|---:|---:|
| Original | 50% | 75% | 0% |
| Order-focused | 90% | 10% | 0% |
| Route-focused | 20% | 100% | 0% |
| Diversify | 85% | 100% | 15% |

All regimes share 90% crossover. Resetting route preferences selects between slot-first decoding and the cheapest preferred route for every demand. Reward comes from the gain in hypervolume of the full-admission archive over one generation, scaled by a rectangle fixed from the candidate-pool cost ceiling and the maximum link capacity, each plus one. The learner uses only schedules encountered during the current run. Controller decisions require zero additional candidate evaluations.

The benchmark uses a separate reporting reference point for each instance, shared by every method and seed. The two reference coordinates are one greater than the largest archived or reference-schedule objective values observed for that instance. Normalized hypervolume is the run's dominated area divided by the empirical pooled front's dominated area. First-fit and previous spectrum-only reference schedules enter only the reporting pool.

Runtime is wall time around the complete search, including initialization, archive updates, and, for the adaptive method, action selection, reward calculation, Q-updates, and decision logging. It excludes shared route generation, separate validation, chart generation, and file export. Execution order rotates by seed. The chart shows per-instance medians and interquartile ranges for both metrics.

## Results

Each cell reports median normalized hypervolume and median runtime across 20 seeds.

| Demand instance | Fixed NSGA-II | Adaptive NSGA-II | Random search |
|---|---:|---:|---:|
| `demands_1` | 96.6% / 0.082 s | 99.6% / 0.082 s | 100.0% / 0.077 s |
| `30_demands_1` | 86.1% / 0.312 s | 88.5% / 0.314 s | 87.7% / 0.374 s |
| `30_demands_2` | 88.0% / 0.581 s | 90.2% / 0.654 s | 89.6% / 0.792 s |
| `30_demands_3` | 79.7% / 0.614 s | 83.3% / 0.636 s | 85.9% / 0.771 s |
| `30_demands_4` | 86.1% / 0.832 s | 89.8% / 0.809 s | 87.9% / 1.015 s |
| `20_demands_1` | 85.3% / 0.452 s | 88.0% / 0.436 s | 92.3% / 0.471 s |

Adaptive NSGA-II improved median hypervolume over fixed NSGA-II on all six instances by **2.2–3.7 percentage points**. Across the 120 matched instance–seed pairs it won 73, tied 8, and lost 39. Compared with random search, adaptive NSGA-II had higher median hypervolume on three instances and lower median hypervolume on three. It won 46 matched pairs, tied 6, and lost 68. The per-instance differences and the paired outcomes describe this benchmark's runs on the six supplied instances.

Pooled median runtime was **0.524 s** for adaptive NSGA-II, **0.506 s** for fixed NSGA-II, and **0.636 s** for random search. Adaptive NSGA-II was about 4% slower than fixed NSGA-II and 18% faster than random search by this measure. Each timing includes all work done by that search configuration. Operator choices can change decoding work as well as controller time.

The learner selected order-focused mutation in 1,353 generations, diversification in 1,331, the original regime in 1,151, and route-focused mutation in 965. The experiment measures the adaptive configuration against the original fixed operators. Estimating the contribution of learned selection by itself would require a control using the same four regimes with a fixed or random schedule.

All 360 runs returned a full-admission front and used the stated evaluation budget. All 168 exported schedules passed independent validation. The fixed and random methods also reproduced their previous per-seed front sizes and objective endpoints. All 10 automated tests passed.
