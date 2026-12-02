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
- All references come from `experiments/cpsat_rerun.py`, one solver at a time: S (60 runs, 300 s) and M and L (12 runs, 600 s), results in `cpsat_rerun.jsonl` (`CPSAT-300-rerun`, `CPSAT-600-rerun`). The original runs in `k1_results.jsonl` were started two at a time by `experiments/k1_run.py` (`workers=2`) on an 8-core machine, and 18 of them stopped early because the machine was suspended; they are kept for completeness but are not used as references. Proven optimal: all 20 S-none instances, S-medium 9 and 18 and S-tight 0, 3 and 6 in the reruns, and S-medium 13 in an original run (the rerun found the same value without the proof).
- Each rerun records both perf_counter time (`runtime_sec`) and wall-clock time (`wall_sec`). A run whose wall-clock time exceeds its perf_counter time by more than 15 s was interrupted; such records stay in the file but are never used as references, and the job is repeated. Run the script under `caffeinate -i` (macOS) or an equivalent so that the machine does not sleep.
- Logs: `outputs/logs/cpsat_rerun_*.log`.

## Run times and the time-matched comparison

The original metaheuristic runs (`k1_run.py search`) ran six jobs at once. The run times in Table 4 were re-measured one job at a time by `experiments/timing_rerun.py` (1,980 runs of VAA, SA-RL5 and VAA-GILS; every objective equals the original record), and Table 5 was rerun one job at a time by `experiments/budget_fairness_sequential.py` with these VAA-GILS times as budgets. Both files also hold runs of SA-RL5 scored with the same fast evaluator as VAA-GILS (`*-fast-*`). Table 5 of the article reports the fast-evaluator runs (`*-fast-timematch`) and gives the original-evaluator results (`*-timematch`) in its caption. SA-RL5 cools per iteration (T <- 0.995 T) as in the original paper; `experiments/budget_fairness_timecool.py` repeats the comparison with time-based cooling, T(t) = T0 (0.995^1000)^(t / budget), which ends every run at the temperature of a 1,000-iteration run. This makes SA-RL5 worse on M and L (Gain +0.73% instead of +0.52% overall), so the reported setting is the more favorable one for SA-RL5. Without time constraints it reproduces the reference SA-RL5 exactly (300/300 runs); with time constraints the two evaluators agree to about 1e-12, but the rounding differences change some acceptance ties, so 327 of 600 runs follow a different search path (mean difference −0.03%, no systematic direction; `outputs/sa_rl5_evaluator_check.txt`).

## Superseded and supplementary records

Nothing was deleted from the run records; records that the article no longer uses are kept for completeness.

| Record | Status |
|---|---|
| `CPSAT-300`, `CPSAT-600` in `k1_results.jsonl` | original CP-SAT runs (two at a time); superseded by `cpsat_rerun.jsonl`. `table4_delta_bo.py` and `k1_summary.py` use a rerun whenever one that was not suspended exists |
| `runtime_sec` of the metaheuristics in `k1_results.jsonl` | measured with six jobs at once; Table 4 uses `timing_sequential.jsonl` |
| `budget_fairness.jsonl`, `logs/budget_fairness.log` | original time-matched comparison (six jobs at once); superseded by `budget_fairness_sequential.jsonl` |
| `logs/k1_results.dqn300ep.jsonl` | runs of an earlier 300-episode DQN policy, moved out of `k1_results.jsonl` when the 500-episode policy replaced it (`logs/dqn500_filter.log`) |
| `compound_ratio.jsonl`, `landscape.jsonl`, `landscape_fdc.json`, `baseline_results.csv`, `scaled_door_results.csv`, `novelty_toy_example.txt` | supplementary analyses, not reported in the article |

## Log index (`outputs/logs/`)

| Log | Content |
|---|---|
| `pipeline.log` | timeline of the main batch (start and end of each step) |
| `step1_acceptance.log` | first run of the acceptance-rule tuning (2026-09-13). It was superseded: `acceptance_tuning.jsonl` holds the rerun of 2026-09-21 with the final engine, which gives the numbers in the article (greedy better on 36 of 45 instances, p = 0.0007; `python -c "from experiments.acceptance_tuning import summarize; summarize()"`) |
| `step2_train.log`, `dqn500_train.log` | DQN training (300 and 500 episodes) |
| `step3_search.log`, `step3_budget.log`, `dqn500_search.log`, `dqn500_budget.log` | main runs of Table 4 and Table 9 (`k1_run.py search`, `budget`) |
| `cpsat_s20.log` | original CP-SAT runs for S instances 5–19 (45 runs, `k1_run.py cpsat_s20`), superseded like the other original CP-SAT runs |
| `step4_b1.log`, `step4_b2.log` | operator-set and engine-component ablations (Tables 6 and 7) |
| `step5_lambda.log`, `step5_lambda_summary.log` | tardiness-weight sensitivity (Figure 6) |
| `step7_pytest.log` | unit tests at the end of the main batch |
| `tw_factorial.log`, `tw_factorial_phase2.log` | factorial experiment (Table 10, Table A1) |
| `cpsat_rerun_S.log`, `cpsat_rerun_M.log`, `cpsat_rerun_L.log`, `cpsat_rerun_retry.log`, `cpsat_rerun_retry2.log` | full OR-Tools search log of every CP-SAT reference run; each run starts with `### START <run key>` |
| `timing_rerun.log` | run-time re-measurement (`timing_rerun.py`) |
| `budget_fairness_sequential.log` | time-matched comparison (Table 5) |
| `budget_fairness_timecool.log` | time-matched comparison with time-based SA cooling (Table 5 caption) |

## Run-time outliers

Six 200-iteration GILS runs on one L instance in `k1_results.jsonl` record about 635 s instead of about 1 s; they finished in the same second, so all parallel workers were paused together. Their objectives are unaffected (the runs stop after a fixed number of iterations) and their run times enter no reported number.

## Environment

The results were computed on an Apple M2 (8 cores, 16 GB) with Python 3.12 and the package versions in `requirements.txt`. In environments where pandas cannot be imported alongside NumPy 2.x, `crossdock_solver/exact/cpsat.py` installs a minimal pandas stub before importing OR-Tools, and Wilcoxon tests use `experiments/k1_stats.wilcoxon_signed_rank` instead of SciPy.
