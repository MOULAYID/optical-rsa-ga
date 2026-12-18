# Optical RSA with Genetic Algorithms

Research code for the Routing and Spectrum Assignment (RSA) problem in elastic optical networks. This repository began as a **Master’s research project at Université Clermont Auvergne in 2021**, studying genetic algorithms and reinforcement learning for optical network routing and spectrum allocation.

## Read the evidence

- [Baseline benchmark](benchmark.py) and [multi-objective solver](pareto_rsa.py) are entry points for the experiments.
- [Stress cases](STRESS_CASES.md) describe the harder instances and their construction.
- [Operator-control experiments](OPERATOR_CONTROL.md) explain the paired comparisons. Interpret the results within the supplied topologies, demand sets, and run budgets.

The project now includes reproducible single-objective and multi-objective experiments, adaptive operator selection, verified feasible stress instances, and paired statistical comparisons. The experiments use two supplied network topologies and six demand sets, plus six generated stress demand sets on the same topologies.

## Research question

How can a genetic algorithm choose routes and allocate contiguous spectrum slots to demands, and can reinforcement learning improve its search by selecting genetic operators adaptively?

The implemented RSA model assigns each demand a simple route and a contiguous block of spectrum. Spectrum must remain continuous along that route. Demands that share a link cannot use overlapping slots. Routes must respect each demand’s maximum length. Links are undirected and have the same shared spectrum pool in both directions.

## Results at a glance

On the original six instances, the single-objective GA admitted every demand and matched the proven minimum peak spectrum on five instances. See [the single-objective report](README.md#reproduce-the-research) for reproduction commands and the generated result files.

For the multi-objective experiments, the goals are minimizing **total link routing cost** and **peak spectrum usage**. The adaptive operator selector is Q-learning. Its control selects uniformly at random from the same four operator regimes.

![Pareto trade-offs between routing cost and peak spectrum](results_pareto/pareto.png)

The plot shows the observed nondominated schedules for the six original instances. Lower values on both axes are preferable. See [the Pareto study](PARETO.md) for methods and results.

On six synthetic, tighter-capacity stress cases, both Q-learning and the uniform control used 100 matched seeds and 2,624 evaluations per run. Neither method showed a statistically significant advantage in full admission, hypervolume, or runtime after adjusting for the 18 per-instance comparisons. Uniform selection had a higher observed full-admission rate in five of six cases, though the confidence intervals include effects in both directions.

## Repository guide

| File or directory | Purpose |
|---|---|
| [rsa.py](rsa.py) | RSA input handling, feasible path candidates, slot decoder, independent schedule checker, and single-objective GA |
| [pareto_rsa.py](pareto_rsa.py) | Multi-objective NSGA-II, Q-learning operator selection, and uniform operator control |
| [benchmark.py](benchmark.py) | Single-objective baselines, GA variants, bounds, and experiments |
| [benchmark_pareto.py](benchmark_pareto.py) | Pareto and operator-selection benchmarks |
| [analyze_operator_control.py](analyze_operator_control.py) | Paired confidence intervals and exact tests with Holm correction |
| [make_stress_cases.py](make_stress_cases.py) | Generates feasible stress demand sets and held-out pilot profiles |
| [data](data/) | Supplied topology and demand CSV files |
| [data_stress](data_stress/) | Generated stress data, manifest, calibration runs, and feasibility certificates |
| [results](results/) | Single-objective metrics, bounds, schedules, and convergence |
| [results_pareto](results_pareto/) | Original multi-objective Pareto benchmark |
| [results_operator_control_100](results_operator_control_100/) | 100-seed Q-learning, fixed NSGA-II, and random search benchmark |
| [results_operator_control_tight_100](results_operator_control_tight_100/) | 100-seed benchmark with tighter per-link capacities |
| [results_operator_control_stress_100](results_operator_control_stress_100/) | Main 100-seed benchmark on generated stress traffic |

Additional experiment descriptions and reports are in [PARETO.md](PARETO.md), [ADAPTIVE.md](ADAPTIVE.md), [OPERATOR_CONTROL.md](OPERATOR_CONTROL.md), and [STRESS_CASES.md](STRESS_CASES.md).

The [allocation repair experiment](REPAIR.md) evaluates a bounded rerouting step that improved full admission on five of six stress cases in a ten-seed pilot, with increased runtime.

The [100-seed repair study](results_factorial_100/REPORT.md) compares uniform and Q-learning operator selection with and without repair across six stress instances. Repair significantly improved admission on five instances after Holm correction, with additional runtime. Q-learning showed no significant advantage over uniform selection in these tests. The report includes paired effects, confidence intervals, and plots.

![Paired repair effects with 95% confidence intervals](results_factorial_100/repair_effects.png)

## Getting started

Tested with Python 3.14. From the project root, install the dependencies, run the checks, and reproduce the original single-objective benchmark:

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python benchmark.py
```

The dependencies are NetworkX, SciPy, and Matplotlib. NumPy is installed with SciPy.

## Reproduce the research

Run the original Pareto study and 100-seed operator experiments with:

```powershell
python benchmark_pareto.py --prior results/schedules.json
python benchmark_pareto.py --adaptive --prior results/schedules.json
python benchmark_pareto.py --operator-control --seeds 100 --prior results/schedules.json --output results_operator_control_100
python analyze_operator_control.py --results results_operator_control_100
python benchmark_pareto.py --operator-control --tight-capacity --seeds 100 --prior results/schedules.json --output results_operator_control_tight_100
python analyze_operator_control.py --results results_operator_control_tight_100
```

Reproduce the stress data and its main comparison with:

```powershell
python make_stress_cases.py
python benchmark_pareto.py --operator-control --tight-capacity --seeds 100 --data data_stress --prior data_stress/witnesses.json --output results_operator_control_stress_100
python analyze_operator_control.py --full-admission --results results_operator_control_stress_100
```

Each stochastic run uses seeds 0–99 for a 100-seed experiment. By default, the multi-objective algorithms evaluate 64 initial candidates and 40 batches of 64 offspring, for 2,624 candidate evaluations per run. Reduce runtime while developing with `--seeds 2 --generations 3 --population 16`.

The benchmark writes per-run CSV records, pooled Pareto coordinates, convergence checkpoints, plots, and JSON schedules. Every schedule in the reported fronts is checked independently for route validity, path-length limits, spectrum capacity, and link-slot conflicts. Hypervolume is normalized against the pooled empirical front for that instance. Read the experiment report for the exact reference points, paired statistics, and limits.

Reproduce the 100-seed repair study using seeds 2000–2099:

```powershell
python benchmark_factorial.py --seeds 100 --start-seed 2000 --output results_factorial_100
python report_factorial.py --seeds 100 --results results_factorial_100
```

The benchmark resumes from existing checkpoints. Use a new output directory for fresh timings. The implementation and analysis are in [benchmark_factorial.py](benchmark_factorial.py), [analyze_factorial.py](analyze_factorial.py), and [report_factorial.py](report_factorial.py).

## Notes on interpreting the experiments

- The link CSV `length` field determines route length and the demand reach constraint. The `cost` field determines the multi-objective routing-cost score. The source files do not state physical units.
- The cost of a route is the sum of its link costs, counted once per demand regardless of its requested slot width.
- Synthetic stress cases retain the original traffic and add demands. A saved schedule verifies that a feasible allocation exists under each capacity cap. Some generated witness paths may be outside the bounded candidate pool, so the certificate establishes RSA feasibility independently of whether a particular search run discovers it.
- The 2021 thesis topic proposes reinforcement learning as an extension to a genetic algorithm. The current Q-learning comparison is an experiment on these supplied and generated instances, not evidence that Q-learning generally outperforms a uniform operator policy.

## Original research context

The original thesis research topic was **“A genetic algorithm enhanced with machine-learning functionalities for the routing and spectrum assignment problem.”** Its proposed progression was to build a single-objective GA, extend it to nondominated multi-objective solutions, then investigate reinforcement-learning components.

## License and attribution

This project is available under the [MIT License](LICENSE). Cite this repository and the original project documentation when reusing the research results.
