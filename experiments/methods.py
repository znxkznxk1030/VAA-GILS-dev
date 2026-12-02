"""Method registry for the experiment runner.

All methods must be defined at module import time so multiprocessing workers
(spawn start method on macOS) can resolve them after re-import. A method is a
callable `(instance, seed, budget_sec) -> dict` returning at least `makespan`
and `runtime_sec`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from crossdock_solver.baselines.paper_sa_rl import (
    NEIGHBORHOODS,
    PaperSARLConfig,
    run_paper_sa_rl,
)
from crossdock_solver.baselines.vaa import run_vaa
from crossdock_solver.baselines.vaa_qrl import ACTIONS, ACTIONS_TW, VaaQRLConfig, run_vaa_qrl
from crossdock_solver.data.instance import CrossDockInstance


# Operator pools for the guided-operator ablation (Phase B1). The selection
# policy is held fixed (uniform random) so that only the pool changes:
#   generic  = the 7 paper neighborhoods, no guidance;
#   critical = generic + g1/g2 (bottleneck-guided moves on the makespan-critical
#              door/truck);
#   full     = critical + g3/g4 (tardiness-guided moves), == ACTIONS_TW.
GENERIC_ACTIONS: tuple[str, ...] = tuple(NEIGHBORHOODS)
OPERATOR_POOLS: dict[str, tuple[str, ...]] = {
    "generic": GENERIC_ACTIONS,
    "critical": ACTIONS,
    "full": ACTIONS_TW,
}

# Individual guided-operator ablation (article Table 8). Two directions:
#   add-gN  = generic + one guided operator (stand-alone effect vs generic);
#   drop-gN = full minus one guided operator (marginal effect vs full).
# Note: g3/g4 fall back to g1/g2 when no truck is tardy, so on cells without
# time windows add-g3 behaves like add-g1 and add-g4 like add-g2.
GUIDED_BY_TAG: dict[str, str] = {
    "g1": "g1_critical_outbound_relocate",
    "g2": "g2_critical_destination_swap",
    "g3": "g3_tardy_truck_relocate",
    "g4": "g4_tardy_destination_swap",
}
for _tag, _action in GUIDED_BY_TAG.items():
    OPERATOR_POOLS[f"add-{_tag}"] = (*GENERIC_ACTIONS, _action)
    OPERATOR_POOLS[f"drop-{_tag}"] = tuple(a for a in ACTIONS_TW if a != _action)
INDIVIDUAL_POOLS: tuple[str, ...] = tuple(
    f"{kind}-{tag}" for kind in ("add", "drop") for tag in GUIDED_BY_TAG
)


MethodFn = Callable[[CrossDockInstance, int, float | None], dict]

ROOT = Path(__file__).resolve().parents[1]
DQN_CHECKPOINT = ROOT / "outputs" / "models" / "gvaa_dqn.pt"

_dqn_agent_cache = None


def _auto_weight(instance: CrossDockInstance) -> float:
    """Tardiness weight 1.0 on time-window instances, 0.0 otherwise."""

    return 1.0 if any(d != float("inf") for d in instance.due_time.values()) else 0.0


def _dqn_agent():
    global _dqn_agent_cache
    if _dqn_agent_cache is None:
        from crossdock_solver.rl.dqn import DQNAgent

        _dqn_agent_cache = DQNAgent.load(DQN_CHECKPOINT)
    return _dqn_agent_cache


def _vaa(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
    run = run_vaa(instance)
    weight = _auto_weight(instance)
    return {
        "makespan": run.result.makespan,
        "total_tardiness": run.result.total_tardiness,
        "objective": run.result.makespan + weight * run.result.total_tardiness,
        "runtime_sec": run.runtime_sec,
    }


def _paper_sa_rl(iterations: int, fast: bool = False) -> MethodFn:
    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        run = run_paper_sa_rl(
            instance,
            PaperSARLConfig(max_iterations=iterations, seed=seed, fast_evaluation=fast),
        )
        return {"makespan": run.result.makespan, "runtime_sec": run.runtime_sec}

    return method


def _extended_sa_rl(iterations: int, fast: bool = False) -> MethodFn:
    """Paper-SA-RL5 search unchanged; score is makespan + lambda * tardiness."""

    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        weight = _auto_weight(instance)
        run = run_paper_sa_rl(
            instance,
            PaperSARLConfig(
                max_iterations=iterations,
                tardiness_weight=weight,
                seed=seed,
                name="Extended-SA-RL5",
                fast_evaluation=fast,
            ),
        )
        return {
            "makespan": run.result.makespan,
            "total_tardiness": run.result.total_tardiness,
            "objective": run.result.makespan + weight * run.result.total_tardiness,
            "runtime_sec": run.runtime_sec,
        }

    return method


def _sa_rl_timematch(extended: bool, fast: bool = False, time_cooling: bool = False) -> MethodFn:
    """SA-RL5 given a wall-clock budget instead of an iteration count.

    Budget-fairness check: `budget_sec` is the runtime that v2-GILS-uniform-1000
    used on the same (instance, rep), so the baseline runs for as many
    iterations as fit in that time.
    """

    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        if budget_sec is None:
            raise ValueError("time-matched SA-RL5 needs budget_sec")
        weight = _auto_weight(instance) if extended else 0.0
        run = run_paper_sa_rl(
            instance,
            PaperSARLConfig(
                max_iterations=10**9,
                time_budget_sec=budget_sec,
                tardiness_weight=weight,
                seed=seed,
                name="Extended-SA-RL5" if extended else "Paper-SA-RL5",
                fast_evaluation=fast,
                # time-based cooling ends at the temperature of a 1,000-iteration run (0.995 ** 1000)
                final_temperature_ratio=0.995 ** 1000 if time_cooling else None,
            ),
        )
        return {
            "makespan": run.result.makespan,
            "total_tardiness": run.result.total_tardiness,
            "objective": run.result.makespan + weight * run.result.total_tardiness,
            "runtime_sec": run.runtime_sec,
            "iterations": run.samples,
        }

    return method


def _vaa_qrl(iterations: int, tardiness_weight: float = 0.0) -> MethodFn:
    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        run = run_vaa_qrl(
            instance,
            VaaQRLConfig(
                max_iterations=iterations,
                time_budget_sec=budget_sec,
                tardiness_weight=tardiness_weight,
                seed=seed,
            ),
        )
        return {
            "makespan": run.result.makespan,
            "total_tardiness": run.result.total_tardiness,
            "objective": run.result.makespan + tardiness_weight * run.result.total_tardiness,
            "runtime_sec": run.runtime_sec,
        }

    return method


def _gils(iterations: int, selector_name: str = "tabular") -> MethodFn:
    """Guided ILS with automatic tardiness weight and pluggable selector."""

    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        weight = _auto_weight(instance)
        selector = None
        if selector_name == "uniform":
            from crossdock_solver.rl.selectors import UniformSelector

            selector = UniformSelector(ACTIONS_TW)
        elif selector_name == "dqn":
            from crossdock_solver.rl.selectors import DQNSelector

            selector = DQNSelector(_dqn_agent(), ACTIONS_TW, epsilon=0.0, train=False)

        run = run_vaa_qrl(
            instance,
            VaaQRLConfig(
                max_iterations=iterations,
                time_budget_sec=budget_sec,
                tardiness_weight=weight,
                seed=seed,
                use_sa_acceptance=False,
            ),
            selector=selector,
        )
        return {
            "makespan": run.result.makespan,
            "total_tardiness": run.result.total_tardiness,
            "objective": run.result.makespan + weight * run.result.total_tardiness,
            "runtime_sec": run.runtime_sec,
        }

    return method


def _gils_pool(iterations: int, pool: str) -> MethodFn:
    """GILS with uniform selection over a restricted operator pool.

    Guided-operator ablation (Phase B1): selection policy is fixed to uniform
    random, and only the operator pool varies (generic / critical / full). This
    isolates the contribution of the bottleneck- and tardiness-guided operators,
    which the selector ablation cannot show.
    """

    actions = OPERATOR_POOLS[pool]

    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        from crossdock_solver.rl.selectors import UniformSelector

        weight = _auto_weight(instance)
        run = run_vaa_qrl(
            instance,
            VaaQRLConfig(
                max_iterations=iterations,
                time_budget_sec=budget_sec,
                tardiness_weight=weight,
                seed=seed,
                use_sa_acceptance=False,
            ),
            selector=UniformSelector(actions),
        )
        return {
            "makespan": run.result.makespan,
            "total_tardiness": run.result.total_tardiness,
            "objective": run.result.makespan + weight * run.result.total_tardiness,
            "runtime_sec": run.runtime_sec,
        }

    return method


def _gils_ablate(iterations: int, drop: str) -> MethodFn:
    """Final GILS engine (uniform selector, full pool, greedy) with one change.

    Component ablation (Phase B2). `drop` in:
      none    -> final engine (reference, == v2-GILS-uniform);
      init    -> VAA construction replaced by a random feasible start;
      descent -> best-improvement descent removed;
      restart -> kick-restart on stagnation removed;
      addsa   -> SA acceptance with reheating added back.
    """

    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        import random

        from crossdock_solver.rl.selectors import UniformSelector

        weight = _auto_weight(instance)
        initial = None
        if drop == "init":
            from crossdock_solver.initial.random_init import random_feasible_solution

            initial = random_feasible_solution(instance, random.Random(seed))

        run = run_vaa_qrl(
            instance,
            VaaQRLConfig(
                max_iterations=iterations,
                time_budget_sec=budget_sec,
                tardiness_weight=weight,
                seed=seed,
                use_descent=(drop != "descent"),
                use_sa_acceptance=(drop == "addsa"),
                use_restart=(drop != "restart"),
            ),
            initial_solution=initial,
            selector=UniformSelector(ACTIONS_TW),
        )
        return {
            "makespan": run.result.makespan,
            "total_tardiness": run.result.total_tardiness,
            "objective": run.result.makespan + weight * run.result.total_tardiness,
            "runtime_sec": run.runtime_sec,
        }

    return method


def _cpsat(time_limit_sec: float) -> MethodFn:
    def method(instance: CrossDockInstance, seed: int, budget_sec: float | None) -> dict:
        from crossdock_solver.exact.cpsat import ExactCPSATConfig, solve_exact_cpsat

        weight = _auto_weight(instance)
        result = solve_exact_cpsat(
            instance,
            ExactCPSATConfig(
                time_limit_sec=time_limit_sec,
                workers=8,
                tardiness_weight=weight,
            ),
        )
        record = {
            "status": result.status,
            "proven_optimal": result.proven_optimal,
            "lower_bound": result.lower_bound,
            "runtime_sec": result.runtime_sec,
            "objective": result.objective_value,
        }
        if result.run is not None:
            record["makespan"] = result.run.result.makespan
            record["total_tardiness"] = result.run.result.total_tardiness
        return record

    return method


METHOD_REGISTRY: dict[str, MethodFn] = {
    "VAA": _vaa,
    "Paper-SA-RL5-300": _paper_sa_rl(300),
    "Paper-SA-RL5-1000": _paper_sa_rl(1000),
    "Extended-SA-RL5-1000": _extended_sa_rl(1000),
    "Paper-SA-RL5-timematch": _sa_rl_timematch(extended=False),
    "Extended-SA-RL5-timematch": _sa_rl_timematch(extended=True),
    # SA-RL5 scored with the same FastEvaluator as VAA-GILS (evaluator-matched check)
    "Paper-SA-RL5-fast-1000": _paper_sa_rl(1000, fast=True),
    "Extended-SA-RL5-fast-1000": _extended_sa_rl(1000, fast=True),
    "Paper-SA-RL5-fast-timematch": _sa_rl_timematch(extended=False, fast=True),
    "Extended-SA-RL5-fast-timematch": _sa_rl_timematch(extended=True, fast=True),
    "Paper-SA-RL5-fast-timecool-timematch": _sa_rl_timematch(extended=False, fast=True, time_cooling=True),
    "Extended-SA-RL5-fast-timecool-timematch": _sa_rl_timematch(extended=True, fast=True, time_cooling=True),
    "VAA-QRL-50": _vaa_qrl(50),
    "VAA-QRL-300": _vaa_qrl(300),
    "VAA-QRL-1000": _vaa_qrl(1000),
    "VAA-QRL-300-tw1": _vaa_qrl(300, tardiness_weight=1.0),
    "VAA-QRL-1000-tw1": _vaa_qrl(1000, tardiness_weight=1.0),
    # v2- = final greedy-acceptance engine; legacy SA-engine records keep the old
    # GILS- names in the result files and are ignored by the summaries.
    "v2-GILS-1000": _gils(1000, "tabular"),
    "v2-GILS-uniform-1000": _gils(1000, "uniform"),
    "v2-GILS-dqn-1000": _gils(1000, "dqn"),
    "v2-GILS-50": _gils(50, "tabular"),
    "v2-GILS-uniform-50": _gils(50, "uniform"),
    "v2-GILS-dqn-50": _gils(50, "dqn"),
    "v2-GILS-200": _gils(200, "tabular"),
    "v2-GILS-uniform-200": _gils(200, "uniform"),
    "v2-GILS-dqn-200": _gils(200, "dqn"),
    "v2-GILS-3000": _gils(3000, "tabular"),
    "v2-GILS-uniform-3000": _gils(3000, "uniform"),
    "v2-GILS-dqn-3000": _gils(3000, "dqn"),
    "v2-GILS-generic-1000": _gils_pool(1000, "generic"),
    "v2-GILS-critical-1000": _gils_pool(1000, "critical"),
    "v2-GILS-full-1000": _gils_pool(1000, "full"),
    **{f"v2-GILS-{pool}-1000": _gils_pool(1000, pool) for pool in INDIVIDUAL_POOLS},
    "v2-GILS-ablate-none-1000": _gils_ablate(1000, "none"),
    "v2-GILS-ablate-init-1000": _gils_ablate(1000, "init"),
    "v2-GILS-ablate-descent-1000": _gils_ablate(1000, "descent"),
    "v2-GILS-ablate-restart-1000": _gils_ablate(1000, "restart"),
    "v2-GILS-ablate-addsa-1000": _gils_ablate(1000, "addsa"),
    "CPSAT-300": _cpsat(300.0),
    "CPSAT-600": _cpsat(600.0),
}
