"""Time-matched comparison (Table 5) repeated one job at a time.

Same design as experiments/budget_fairness.py: for every test run of the main batch
(S/M/L x none/medium/tight, instances 0-19, replications 0-4) the SA-RL5 baseline
(Paper-SA-RL5 on none, Extended-SA-RL5 on medium/tight, unchanged implementation)
receives exactly the run time that v2-GILS-uniform-1000 used on that instance and
replication and iterates until the time is spent. Two SA-RL5 implementations get the
same budgets: the reference one (candidates scored by `evaluate_solution`, as in the
original Table 5) and the evaluator-matched one (`*-fast-timematch`, scored by the same
FastEvaluator as VAA-GILS; same search, only faster). The budgets are the run times
re-measured one job at a time by experiments/timing_rerun.py, and the SA-RL5 jobs
are also run one at a time. Wall-clock time is recorded so that interrupted jobs
(machine asleep) are detected, excluded and repeated.

Usage (run alone, under caffeinate on macOS, after timing_rerun.py has finished):
    caffeinate -i python experiments/budget_fairness_sequential.py          # run, then summarize
    python experiments/budget_fairness_sequential.py summary                # summarize only
"""
from __future__ import annotations

from collections import defaultdict
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.k1_stats import wilcoxon_signed_rank
from experiments.runner import Job, _execute
from experiments.timing_rerun import GILS, INDICES, REPS, SIZES, TW_LEVELS
from experiments.timing_rerun import OUTPUT as TIMING
from experiments.timing_rerun import load, objective, valid

K1 = ROOT / "outputs" / "k1_results.jsonl"
OUTPUT = ROOT / "outputs" / "budget_fairness_sequential.jsonl"


def baselines(tw):
    """(iteration-matched, time-matched, time-matched with FastEvaluator) SA-RL5 for a time-window level."""
    return ("Paper-SA-RL5-1000", "Paper-SA-RL5-timematch", "Paper-SA-RL5-fast-timematch") if tw is None else \
           ("Extended-SA-RL5-1000", "Extended-SA-RL5-timematch", "Extended-SA-RL5-fast-timematch")


def gils_times() -> dict[tuple, float]:
    return {(r["size_class"], r["tw_tightness"], r["index"], r["rep"]): r["runtime_sec"]
            for r in load(TIMING) if r["method"] == GILS and valid(r)}


def jobs() -> list[Job]:
    budget = gils_times()
    out = []
    for size in SIZES:
        for tw in TW_LEVELS:
            for index in INDICES:
                for rep in REPS:
                    for method in baselines(tw)[1:]:
                        out.append(Job(method=method, pool="test", size_class=size, flow_pattern="uniform",
                                       tw_tightness=tw, index=index, rep=rep, budget_sec=budget[(size, tw, index, rep)]))
    return out


def run() -> int:
    done = {r["key"] for r in load(OUTPUT) if valid(r)}
    pending = [job for job in jobs() if job.key not in done]
    with OUTPUT.open("a", encoding="utf-8") as sink:
        for job in pending:
            start = time.time()
            record = _execute(job)
            record["wall_sec"] = time.time() - start
            sink.write(json.dumps(record) + "\n")
            sink.flush()
    return len(pending)


def summarize() -> None:
    runs: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in load(K1):
        if r["pool"] == "test" and r["index"] < 20 and r["method"] in (GILS, "Paper-SA-RL5-1000", "Extended-SA-RL5-1000"):
            runs[(r["size_class"], r["tw_tightness"], r["index"], r["rep"])][r["method"]] = r
    timing = {(r["size_class"], r["tw_tightness"], r["index"], r["rep"]): r for r in load(TIMING)
              if r["method"] == GILS and valid(r)}
    for r in load(OUTPUT):
        if valid(r):
            runs[(r["size_class"], r["tw_tightness"], r["index"], r["rep"])][r["method"]] = r

    def diffs(sizes, which):
        per = defaultdict(lambda: defaultdict(list))
        for (size, tw, index, rep), m in runs.items():
            b = baselines(tw)[which]
            if size in sizes and GILS in m and b in m:
                per[(size, tw, index)]["g"].append(objective(m[GILS]))
                per[(size, tw, index)]["b"].append(objective(m[b]))
        return [100.0 * (statistics.mean(v["b"]) - statistics.mean(v["g"])) / statistics.mean(v["g"])
                for v in per.values()]

    def mean_of(sizes, fn):
        vals = [fn(key, m) for key, m in runs.items() if key[0] in sizes]
        vals = [v for v in vals if v is not None]
        return statistics.mean(vals) if vals else float("nan")

    print("GILS-uniform-1000 vs SA-RL5 (positive = GILS better; instance-level Wilcoxon), one job at a time")
    print("ref = SA-RL5 scored by the reference evaluator; fast = scored by the same FastEvaluator as VAA-GILS")
    print(f"{'size':<5}{'n':>4}{'GILS s':>8}{'vs 1000 it.':>12}{'SA it. ref':>11}{'vs time ref':>12}{'p':>9}{'wins':>5}"
          f"{'SA it. fast':>12}{'vs time fast':>13}{'p':>9}{'wins':>5}")
    for label, sizes in (("S", {"S"}), ("M", {"M"}), ("L", {"L"}), ("All", set(SIZES))):
        d_it, d_ref, d_fast = diffs(sizes, 0), diffs(sizes, 1), diffs(sizes, 2)
        if not d_ref:
            continue
        p_ref, n = wilcoxon_signed_rank(d_ref)
        p_fast, _ = wilcoxon_signed_rank(d_fast) if d_fast else (float("nan"), 0)
        g_time = mean_of(sizes, lambda key, m: timing[key]["runtime_sec"] if key in timing else None)
        it = lambda which: mean_of(sizes, lambda key, m: m[baselines(key[1])[which]].get("iterations")
                                   if baselines(key[1])[which] in m else None)
        print(f"{label:<5}{n:>4}{g_time:>8.2f}{statistics.mean(d_it):>+12.2f}{it(1):>11.0f}{statistics.mean(d_ref):>+12.2f}"
              f"{p_ref:>9.2g}{sum(d < 0 for d in d_ref):>5}{it(2):>12.0f}"
              f"{(statistics.mean(d_fast) if d_fast else float('nan')):>+13.2f}{p_fast:>9.2g}{sum(d < 0 for d in d_fast):>5}")


def main() -> None:
    if sys.argv[1:] != ["summary"]:
        executed = run()
        print(f"budget fairness (sequential): executed {executed} jobs -> {OUTPUT}")
    summarize()


if __name__ == "__main__":
    main()
