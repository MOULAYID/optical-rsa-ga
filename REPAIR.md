# Allocation repair experiment

The stress study showed that feasible allocations can be difficult to find within the search budget. This experiment adds an optional bounded repair step to the NSGA-II decoder and compares it with the original decoder using uniform operator selection.

## Method

After decoding a chromosome, repair considers each blocked demand. It identifies candidate placements that conflict with at most two assigned demands, tries up to four placements, and attempts to reroute the displaced demands. A trial is retained only when it increases the number of admitted demands. The original decoder remains the default.

The experiment uses the six certified stress cases, seeds 2000–2009, and 2,624 candidate evaluations per run. Both decoders use the same operator regimes and evaluation budget. Repair performs additional work inside each evaluation, which is included in runtime. The reported hypervolume is normalized against the pooled observed front for each instance. Runs without a complete allocation receive zero.

## Results

| Instance | Original full admission | Repair full admission | Original median runtime | Repair median runtime |
|---|---:|---:|---:|---:|
| `demands_1` | 10/10 | 10/10 | 0.183 s | 0.798 s |
| `30_demands_1` | 1/10 | 8/10 | 0.472 s | 3.659 s |
| `30_demands_2` | 4/10 | 9/10 | 0.438 s | 3.581 s |
| `30_demands_3` | 3/10 | 8/10 | 0.257 s | 1.888 s |
| `30_demands_4` | 6/10 | 10/10 | 0.301 s | 2.252 s |
| `20_demands_1` | 8/10 | 10/10 | 0.288 s | 1.610 s |

Repair increased observed full admission on five cases. Median runtime increased by roughly 4 to 8 times. This is a preliminary experiment on ten seeds per instance. The result supports further evaluation of a cheaper repair policy and a larger matched experiment.

## Reproduce

```powershell
python benchmark_repair.py --seeds 10 --generations 40 --output results_repair_2624
```

See [per-run metrics](results_repair_2624/runs.csv) and [summaries](results_repair_2624/summary.csv). The earlier three-seed, 512-evaluation pilot is in [results_repair_pilot](results_repair_pilot/).
