"""Does SA-RL5 pay for a slower evaluator? (evaluator-matched check, steps 1 and 2)

VAA-GILS scores candidates with FastEvaluator; SA-RL5 used the reference
`evaluate_solution`, which repeats the feasibility check and builds full result
metadata. This script

 1. times one call of each evaluator on S/M/L test instances, and the per-iteration
    cost of SA-RL5 with each evaluator (1,000 iterations, same seed);
 2. checks that SA-RL5 with FastEvaluator follows exactly the same search: same best
    objective and same best solution for every (instance, seed) pair.

Usage:
    python experiments/sa_rl5_evaluator_check.py > outputs/sa_rl5_evaluator_check.txt
Run alone: it measures wall-clock times.
"""
from __future__ import annotations

import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crossdock_solver.baselines.paper_sa_rl import NEIGHBORHOODS, PaperSARLConfig, run_paper_sa_rl
from crossdock_solver.baselines.vaa import vaa_solution
from crossdock_solver.core.evaluator import evaluate_solution
from crossdock_solver.core.fast_evaluator import FastEvaluator
from experiments.methods import _auto_weight
from experiments.protocol import BenchmarkCell, cell_instance, cell_seed

SIZES = ("S", "M", "L")
TW_LEVELS = (None, "medium", "tight")
INDICES = (0, 1)
SEEDS_PER_INSTANCE = (0, 1)


def sample_solutions(instance, n: int, seed: int):
    """VAA solution followed by a random walk of SA-RL5 moves (all feasible)."""
    rng = random.Random(seed)
    solution = vaa_solution(instance)
    out = [solution]
    moves = list(NEIGHBORHOODS.values())
    for _ in range(n - 1):
        solution = rng.choice(moves)(instance, solution, rng)
        out.append(solution)
    return out


def per_call_us(fn, solutions, repeat: int = 3) -> float:
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        for s in solutions:
            fn(s)
        best = min(best, (time.perf_counter() - start) / len(solutions))
    return best * 1e6


def main() -> None:
    print("== 1. evaluator cost per call (microseconds; best of 3 passes over 200 solutions)")
    print(f"{'size':<5}{'reference':>12}{'fast':>10}{'ratio':>8}")
    for size in SIZES:
        cell = BenchmarkCell(size_class=size, flow_pattern="uniform", tw_tightness="medium")
        instance = cell_instance("test", cell, 0)
        weight = _auto_weight(instance)
        sols = sample_solutions(instance, 200, seed=1)
        fast = FastEvaluator(instance, tardiness_weight=weight)
        ref_us = per_call_us(lambda s: evaluate_solution(instance, s), sols)
        fast_us = per_call_us(lambda s: fast.evaluate(s), sols)
        mismatch = sum(
            abs(fast.evaluate(s).objective - (r.makespan + weight * r.total_tardiness)) > 1e-9
            for s in sols for r in [evaluate_solution(instance, s)]
        )
        print(f"{size:<5}{ref_us:>12.1f}{fast_us:>10.1f}{ref_us / fast_us:>8.1f}   objective mismatches: {mismatch}/200")

    print("\n== 1-2. SA-RL5, 1,000 iterations: per-iteration time and identical search")
    print(f"{'cell':<10}{'idx':>4}{'seed':>6}{'ref ms/it':>11}{'fast ms/it':>12}{'speed-up':>10}  same result")
    rows, all_same = [], True
    for size in SIZES:
        for tw in TW_LEVELS:
            cell = BenchmarkCell(size_class=size, flow_pattern="uniform", tw_tightness=tw)
            for index in INDICES:
                instance = cell_instance("test", cell, index)
                weight = _auto_weight(instance) if tw else 0.0
                for rep in SEEDS_PER_INSTANCE:
                    seed = cell_seed("test", cell, index) * 100 + rep
                    runs = {}
                    for fast in (False, True):
                        runs[fast] = run_paper_sa_rl(instance, PaperSARLConfig(
                            max_iterations=1000, tardiness_weight=weight, seed=seed, fast_evaluation=fast))
                    ref, fst = runs[False], runs[True]
                    obj = lambda r: r.result.makespan + weight * r.result.total_tardiness
                    same = abs(obj(ref) - obj(fst)) < 1e-9 and ref.solution == fst.solution
                    all_same &= same
                    rows.append((size, ref.runtime_sec, fst.runtime_sec))
                    print(f"{size + '-' + (tw or 'none'):<10}{index:>4}{rep:>6}{ref.runtime_sec:>11.3f}"
                          f"{fst.runtime_sec:>12.3f}{ref.runtime_sec / fst.runtime_sec:>10.1f}  {same}")
    print("\nper size: mean speed-up of SA-RL5 with FastEvaluator")
    for size in SIZES:
        r = [a / b for s, a, b in rows if s == size]
        print(f"  {size}: {statistics.mean(r):.1f}x (min {min(r):.1f}, max {max(r):.1f})")
    print(f"\nidentical search (best objective and best solution) in all {len(rows)} runs: {all_same}")


if __name__ == "__main__":
    main()
