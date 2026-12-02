"""Time-matched comparison with time-based SA cooling (check of Table 5).

Same budgets and the same one-job-at-a-time procedure as experiments/budget_fairness_sequential.py:
every test run (S/M/L x none/medium/tight, instances 0-19, replications 0-4) gives SA-RL5 the run time
that v2-GILS-uniform-1000 used on that instance and replication (re-measured by timing_rerun.py).
SA-RL5 scores candidates with the same FastEvaluator as VAA-GILS, as in `*-fast-timematch`, but its
temperature follows the budget instead of the iteration count:

    T(t) = T0 * (Tend / T0) ** (t / budget),   Tend = 0.995 ** 1000 * T0,

so every run ends at the temperature a 1,000-iteration run ends at, however many iterations fit in
the budget (`*-fast-timecool-timematch`). With iteration-based cooling (T <- 0.995 T) the extra
iterations of the fast evaluator are spent at a temperature near zero.

The summary compares, per size, the Gain of GILS-uniform over the three time-matched SA-RL5 variants:
reference evaluator (original Table 5), fast evaluator with iteration-based cooling, and fast
evaluator with time-based cooling.

Usage (run alone, under caffeinate on macOS):
    caffeinate -i python experiments/budget_fairness_timecool.py          # run missing jobs, then summarize
    python experiments/budget_fairness_timecool.py summary                # summarize only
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

from experiments.budget_fairness_sequential import OUTPUT as SEQUENTIAL
from experiments.budget_fairness_sequential import gils_times
from experiments.k1_stats import wilcoxon_signed_rank
from experiments.runner import Job, _execute
from experiments.timing_rerun import GILS, INDICES, REPS, SIZES, TW_LEVELS
from experiments.timing_rerun import OUTPUT as TIMING
from experiments.timing_rerun import load, objective, valid

OUTPUT = ROOT / "outputs" / "budget_fairness_timecool.jsonl"


def variants(tw) -> dict[str, str]:
    prefix = "Paper" if tw is None else "Extended"
    return {"ref": f"{prefix}-SA-RL5-timematch",
            "fast": f"{prefix}-SA-RL5-fast-timematch",
            "timecool": f"{prefix}-SA-RL5-fast-timecool-timematch"}


def jobs() -> list[Job]:
    budget = gils_times()
    return [Job(method=variants(tw)["timecool"], pool="test", size_class=size, flow_pattern="uniform",
                tw_tightness=tw, index=index, rep=rep, budget_sec=budget[(size, tw, index, rep)])
            for size in SIZES for tw in TW_LEVELS for index in INDICES for rep in REPS]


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
    for r in load(TIMING):
        if r["method"] == GILS and valid(r):
            runs[(r["size_class"], r["tw_tightness"], r["index"], r["rep"])][GILS] = r
    for path in (SEQUENTIAL, OUTPUT):
        for r in load(path):
            if valid(r):
                runs[(r["size_class"], r["tw_tightness"], r["index"], r["rep"])][r["method"]] = r
    gils_from_k1 = {}
    for r in load(ROOT / "outputs" / "k1_results.jsonl"):
        if r["method"] == GILS and r["pool"] == "test":
            gils_from_k1[(r["size_class"], r["tw_tightness"], r["index"], r["rep"])] = r
    for key, r in gils_from_k1.items():   # objectives of the sequential reruns equal k1_results (timing_rerun.py)
        runs[key].setdefault(GILS, r)

    expected = {job.key for job in jobs()}
    have = {r["key"] for r in load(OUTPUT) if valid(r)}
    print(f"time-based cooling runs: {len(have & expected)}/{len(expected)} valid; "
          f"suspended attempts {sum(not valid(r) for r in load(OUTPUT))}")
    print("Gain of GILS-uniform-1000 over time-matched SA-RL5 (%, positive = GILS better; instance-level Wilcoxon)")
    print("ref = reference evaluator, iteration cooling (original Table 5); fast = fast evaluator, iteration cooling;")
    print("timecool = fast evaluator, time-based cooling ending at 0.995**1000 T0")
    header = f"{'size':<5}{'n':>4}{'GILS s':>8}"
    for v in ("ref", "fast", "timecool"):
        header += f"{'it. ' + v:>14}{'Gain ' + v:>15}{'p':>9}{'wins':>5}"
    print(header)
    for label, sizes in (("S", {"S"}), ("M", {"M"}), ("L", {"L"}), ("All", set(SIZES))):
        line, n_row = "", 0
        for v in ("ref", "fast", "timecool"):
            per = defaultdict(lambda: defaultdict(list))
            its = []
            for (size, tw, index, rep), m in runs.items():
                b = variants(tw)[v]
                if size in sizes and GILS in m and b in m:
                    per[(size, tw, index)]["g"].append(objective(m[GILS]))
                    per[(size, tw, index)]["b"].append(objective(m[b]))
                    if m[b].get("iterations") is not None:
                        its.append(m[b]["iterations"])
            d = [100.0 * (statistics.mean(x["b"]) - statistics.mean(x["g"])) / statistics.mean(x["g"])
                 for x in per.values()]
            if not d:
                line += f"{'-':>14}{'-':>15}{'-':>9}{'-':>5}"
                continue
            p, n = wilcoxon_signed_rank(d)
            n_row = max(n_row, len(d))
            line += f"{statistics.mean(its):>14.0f}{statistics.mean(d):>+15.2f}{p:>9.2g}{sum(x < 0 for x in d):>5}"
        g_time = statistics.mean(m[GILS]["runtime_sec"] for k, m in runs.items()
                                 if k[0] in sizes and GILS in m and "wall_sec" in m[GILS])
        print(f"{label:<5}{n_row:>4}{g_time:>8.2f}" + line)


def main() -> None:
    if sys.argv[1:] != ["summary"]:
        executed = run()
        print(f"budget fairness (time-based cooling): executed {executed} jobs -> {OUTPUT}")
    summarize()


if __name__ == "__main__":
    main()
