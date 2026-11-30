"""Time-matched comparison with an evaluator-matched SA-RL5 (step 3 of the evaluator check).

Same jobs as experiments/budget_fairness.py (every test run of the main batch: S/M/L x
none/medium/tight, instances 0-19, replications 0-4; the SA-RL5 baseline receives exactly
the run time that v2-GILS-uniform-1000 used on that instance and replication), but
SA-RL5 scores candidates with the same FastEvaluator as VAA-GILS
(`*-SA-RL5-fast-timematch`). Results go to outputs/budget_fairness_fast.jsonl; the
original outputs/budget_fairness.jsonl (reference evaluator) is not touched.

Usage:
    python experiments/budget_fairness_fast.py          # run missing jobs, then summarize
    python experiments/budget_fairness_fast.py summary  # summarize only
Run alone (no other experiments in parallel): the budgets are wall-clock times. Like the
original comparison it runs 6 jobs at once, the setting in which the GILS budgets were measured.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.budget_fairness import GILS, K1, SIZES, _load, _objective, fairness_jobs
from experiments.k1_stats import wilcoxon_signed_rank
from experiments.runner import Job, run_jobs

ORIGINAL = ROOT / "outputs" / "budget_fairness.jsonl"
OUTPUT = ROOT / "outputs" / "budget_fairness_fast.jsonl"
FAST = {"Paper-SA-RL5-timematch": "Paper-SA-RL5-fast-timematch",
        "Extended-SA-RL5-timematch": "Extended-SA-RL5-fast-timematch"}


def fast_jobs() -> list[Job]:
    return [replace(job, method=FAST[job.method]) for job in fairness_jobs()]


def summarize() -> None:
    runs: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in _load(K1) + _load(ORIGINAL) + _load(OUTPUT):
        if r["pool"] != "test" or r["index"] >= 20:
            continue
        runs[(r["size_class"], r["tw_tightness"], r["index"], r["rep"])][r["method"]] = r

    def base(tw, fast):
        name = "Paper-SA-RL5-timematch" if tw is None else "Extended-SA-RL5-timematch"
        return FAST[name] if fast else name

    def diffs(sizes, fast):
        per = defaultdict(lambda: defaultdict(list))
        for (size, tw, index, rep), m in runs.items():
            b = base(tw, fast)
            if size in sizes and GILS in m and b in m:
                per[(size, tw, index)]["g"].append(_objective(m[GILS]))
                per[(size, tw, index)]["b"].append(_objective(m[b]))
        return [100.0 * (statistics.mean(v["b"]) - statistics.mean(v["g"])) / statistics.mean(v["g"])
                for v in per.values()]

    def mean_field(sizes, fast, field):
        vals = [m[base(tw, fast)][field] for (size, tw, i, r), m in runs.items()
                if size in sizes and base(tw, fast) in m and field in m[base(tw, fast)]]
        return statistics.mean(vals) if vals else float("nan")

    print("GILS-uniform-1000 vs time-matched SA-RL5 (positive = GILS better; instance-level Wilcoxon)")
    print(f"{'size':<5}{'n':>4}{'reference eval.':>17}{'p':>9}{'fast eval.':>12}{'p':>9}"
          f"{'SA it. (ref)':>14}{'SA it. (fast)':>15}{'SA wins (fast)':>16}")
    for label, sizes in (("S", {"S"}), ("M", {"M"}), ("L", {"L"}), ("all", set(SIZES))):
        d_ref, d_fast = diffs(sizes, False), diffs(sizes, True)
        if not d_fast:
            continue
        p_ref, _ = wilcoxon_signed_rank(d_ref)
        p_fast, n = wilcoxon_signed_rank(d_fast)
        print(f"{label:<5}{n:>4}{statistics.mean(d_ref):>+17.3f}{p_ref:>9.2g}{statistics.mean(d_fast):>+12.3f}"
              f"{p_fast:>9.2g}{mean_field(sizes, False, 'iterations'):>14.0f}{mean_field(sizes, True, 'iterations'):>15.0f}"
              f"{sum(d < 0 for d in d_fast):>16}")


def main() -> None:
    if sys.argv[1:] != ["summary"]:
        executed = run_jobs(fast_jobs(), OUTPUT, workers=6)
        print(f"budget fairness (fast evaluator): executed {executed} new jobs -> {OUTPUT}")
    summarize()


if __name__ == "__main__":
    main()
