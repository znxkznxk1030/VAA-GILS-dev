# Reproducibility notes

## Checking the reported numbers without new runs

```bash
python experiments/audit_consistency.py
```

The script re-runs every summary script on the saved results and checks that

1. each summary reproduces the committed `outputs/*.txt` file byte for byte,
2. Figures 5 and 6 regenerate to the same SVG files in `paper/figures/`, and the bar values written into `experiments/make_figures.py` equal the operator-set summary,
3. every stored objective equals makespan + total tardiness (tardiness weight 1),
4. the time-matched comparison keeps its conclusion when unusually slow SA-RL5 replications are dropped,
5. every CP-SAT run that stopped before its time limit without proving optimality has a valid rerun, and the CP-SAT times quoted in Section 5.1 match the references actually used.

It changes no file and exits with status 1 if a check fails. (The check of the article's table values needs the manuscript source, which is not part of this repository, and is skipped.)

## Seeds and instances

- Instance seed: `cell_seed(pool, cell, index) = POOL_BASES[pool] + cell_index * 1000 + index` in `experiments/protocol.py`, with pool bases train 100,000, tuning 200,000 and test 300,000. Methods and parameters were fixed on the tuning pool; all reported results use the test pool.
- Method seed: `instance_seed * 100 + replication` (`experiments/runner.py`). Every record stores `instance_seed`, `method_seed`, `runtime_sec` (`time.perf_counter`) and `finished_at`.
- The metaheuristics stop after a fixed number of iterations (1,000 unless stated), so a slower or paused machine changes only the run time, not the search. The exception is the time-matched comparison (Table 5), in which SA-RL5 runs until it has used the time that VAA-GILS needed.

## CP-SAT references

- OR-Tools 9.15.6755, 8 search workers, no fixed random seed. CP-SAT is a multi-threaded search, so two runs with the same limit can return different solutions.
- Time limits: 300 s for S instances (20 per condition), 600 s for M and L instances (2 per condition). Reported CP-SAT times are wall-clock times including model building, so they can exceed the nominal limit slightly.
- S without time constraints: `CPSAT-300` records in `k1_results.jsonl`. All 20 instances were solved to proven optimality.
- S-medium and S-tight (40 runs) and M and L (12 runs): `experiments/cpsat_rerun.py`, one solver at a time, results in `cpsat_rerun.jsonl` (`CPSAT-300-rerun`, `CPSAT-600-rerun`). The original runs in `k1_results.jsonl` were started two at a time by `experiments/k1_run.py` (`workers=2`) on an 8-core machine, and some of them stopped early because the machine was suspended; they are kept for completeness but are not used as references.
- Each rerun records both perf_counter time (`runtime_sec`) and wall-clock time (`wall_sec`). A run whose wall-clock time exceeds its perf_counter time by more than 15 s was interrupted; such records stay in the file but are never used as references, and the job is repeated. Run the script under `caffeinate -i` (macOS) or an equivalent so that the machine does not sleep.
- Logs: `outputs/logs/cpsat_rerun_*.log`.

## Run-time outliers

Six 200-iteration GILS runs on one L instance in `k1_results.jsonl` record about 635 s instead of about 1 s; they finished in the same second, so all parallel workers were paused together. Their objectives are unaffected (the runs stop after a fixed number of iterations) and their run times enter no reported number.

## Environment

The results were computed on an Apple M2 (8 cores, 16 GB) with Python 3.12 and the package versions in `requirements.txt`. In environments where pandas cannot be imported alongside NumPy 2.x, `crossdock_solver/exact/cpsat.py` installs a minimal pandas stub before importing OR-Tools, and Wilcoxon tests use `experiments/k1_stats.wilcoxon_signed_rank` instead of SciPy.
