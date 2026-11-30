# VAA-GILS: Compound-Truck Cross-Docking Scheduling with Release Times and Soft Due Dates

Code and experiment data for the article *"Compound-Truck Cross-Docking Scheduling with Release Times and Soft Due Dates: A Bottleneck-Guided Iterated Local Search"* (Korean, with English abstract). The citation will be added on publication.

A compound truck arrives with freight for several destinations, partially unloads everything except the freight of one retained destination, waits for the freight of that destination transferred from other trucks, and then leaves as the carrier of that destination. With truck-specific release times and soft due dates, a late arrival delays every carrier waiting for its freight, so delays propagate through shared destinations. This repository contains

- a MILP model (PuLP/CBC) and a CP-SAT model (Google OR-Tools) of the problem,
- **VAA-GILS**, a Vogel approximation algorithm-based guided iterated local search with bottleneck-guided operators, best-improvement descent and kick restarts,
- the compared methods (VAA, a reimplementation of SA-RL5 by Shahmardan and Sajadieh (2020) and its extension to the time-constrained objective, learned operator-selection variants),
- the instance generator, the experiment and summary scripts, and the raw results behind every table and figure.

## Installation

Tested with Python 3.12.

```bash
pip install -r requirements.txt
python -m pytest -q            # unit tests
python examples/run_mvp.py     # small end-to-end example
```

PyTorch is needed only for the learned (DQN) selection variant, and PuLP only for the MILP model.

## Reproducing the reported results

All raw results are in `outputs/` (JSON Lines, one record per run, with instance seed, method seed and run time). The summary scripts read only these files, so every table can be regenerated without running any experiment:

```bash
python experiments/audit_consistency.py   # regenerates all summaries and checks them (about 2 minutes)
```

| Result in the article | Raw results (`outputs/`) | Summary | Experiment |
|---|---|---|---|
| Table 4, Section 5.1 | `k1_results.jsonl`, `cpsat_rerun.jsonl` | `table4_delta_bo.py`, `k1_summary.py`, `k1_stats.py` | `k1_run.py`, `cpsat_rerun.py` |
| Table 5 (time-matched comparison) | `budget_fairness.jsonl` | `budget_fairness.py summary` | `budget_fairness.py` |
| Table 6, Figure 5 (operator sets) | `b1_guided_ablation.jsonl` | `b1_summary.py`, `make_figures.py` | `b1_run.py` |
| Table 7 (engine components) | `b2_component_ablation.jsonl` | `b2_summary.py` | `b2_run.py` |
| Table 8 (individual operators) | `b1_individual.jsonl` | `b1_individual_summary.py` | `b1_individual_run.py` |
| Table 9 (selection policies) | `k1_results.jsonl` | `k1_stats.py`, `k1_summary.py` | `k1_run.py` |
| Table 10, Table A1 (arrival spread and due-date slack) | `tw_factorial.jsonl` | `tw_factorial_summary.py` | `tw_factorial_run.py` |
| Figure 6 (tardiness weight) | `lambda_sensitivity.jsonl` | `lambda_summary.py`, `make_figures.py` | `lambda_sensitivity.py` |
| Acceptance rule (tuning set) | `acceptance_tuning.jsonl` | `acceptance_tuning.py` | `acceptance_tuning.py` |

Run every script from the repository root, e.g. `python -m experiments.k1_summary`. Experiment runners append to `outputs/*.jsonl` and skip jobs that are already recorded. See [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) for seeds, CP-SAT settings and how the CP-SAT reference runs were checked.

## Method names (code and article)

| Code (`experiments/methods.py`) | Article |
|---|---|
| `VAA` | VAA |
| `Paper-SA-RL5-1000` | Paper-SA-RL5 (no time constraints) |
| `Extended-SA-RL5-1000` | Extended SA-RL5 (medium and tight time constraints) |
| `*-SA-RL5-timematch` | time-matched comparison (Table 5) |
| `v2-GILS-uniform-1000` | **VAA-GILS with uniform operator selection (proposed default)** |
| `v2-GILS-1000`, `v2-GILS-dqn-1000` | tabular Q-learning and DQN selection (ablation) |
| `v2-GILS-{generic,critical,full}-1000` | operator-set ablation (Table 6) |
| `v2-GILS-ablate-{none,init,descent,restart,addsa}-1000` | engine-component ablation (Table 7) |
| `CPSAT-300`, `CPSAT-600`, `CPSAT-*-rerun` | CP-SAT references |

The `v2-` prefix marks the final engine with greedy acceptance.

## Code layout

| Path | Contents |
|---|---|
| `crossdock_solver/data/` | instance data classes and benchmark generator |
| `crossdock_solver/core/` | feasibility checks, reference schedule evaluator, fast evaluator |
| `crossdock_solver/baselines/vaa.py` | VAA construction heuristic |
| `crossdock_solver/baselines/vaa_qrl.py` | VAA-GILS engine and guided operators |
| `crossdock_solver/baselines/paper_sa_rl.py` | SA-RL5 (original and extended) |
| `crossdock_solver/rl/` | tabular and DQN selection policies |
| `crossdock_solver/exact/` | MILP (PuLP/CBC), CP-SAT, combinatorial lower bounds |
| `experiments/` | seed protocol, method registry, experiment and summary scripts |
| `outputs/` | raw results, summaries, CP-SAT logs, trained DQN weights |
| `paper/figures/` | Figures 5 and 6 as generated by `experiments/make_figures.py` |

## Notes

- CP-SAT uses 8 threads, so its results can differ between runs even with the same time limit.
- Figures are written as SVG without matplotlib. `crossdock_solver/exact/cpsat.py` contains a small pandas stub for environments where pandas cannot be imported next to NumPy 2.x; it is not needed in a clean environment.

## License

Code: MIT License (see `LICENSE`). Experiment data in `outputs/`: CC BY 4.0.
