"""Re-measure the run times of Table 4 one job at a time.

The main batch (k1_run.py search) ran six jobs at once (workers=6), so the run times
in k1_results.jsonl include contention between jobs. This script repeats every run
reported in Table 4 (VAA, Paper-SA-RL5-1000 on none, Extended-SA-RL5-1000 on
medium/tight, v2-GILS-uniform-1000; S/M/L x none/medium/tight, instances 0-19,
replications 0-4) in a single process, one job at a time, and records both
perf_counter time (`runtime_sec`) and wall-clock time (`wall_sec`). The methods stop
after a fixed number of iterations and use the same seeds, so every objective must
equal the one recorded in k1_results.jsonl; the summary checks this.

Supplementary (not reported in the article): SA-RL5 scored with the same FastEvaluator
as VAA-GILS (`*-SA-RL5-fast-1000`). Without time constraints it reproduces the reference
SA-RL5 exactly; with time constraints the two evaluators agree to about 1e-12, but the
rounding differences change some acceptance ties, so the search paths can diverge. The
summary reports this separately (see outputs/sa_rl5_evaluator_check.txt).

A job whose wall-clock time exceeds its perf_counter time by more than
SUSPEND_TOLERANCE seconds was interrupted (machine asleep); such records are kept
but repeated on the next invocation and never used.

Usage (run alone, under caffeinate on macOS):
    caffeinate -i python experiments/timing_rerun.py          # run missing jobs, then summarize
    python experiments/timing_rerun.py summary                # summarize only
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

from experiments.runner import Job, _execute

K1 = ROOT / "outputs" / "k1_results.jsonl"
OUTPUT = ROOT / "outputs" / "timing_sequential.jsonl"
SIZES = ("S", "M", "L")
TW_LEVELS = (None, "medium", "tight")
INDICES = tuple(range(20))
REPS = tuple(range(5))
GILS = "v2-GILS-uniform-1000"
SUSPEND_TOLERANCE = 2.0  # seconds


def jobs() -> list[Job]:
    out = []
    for size in SIZES:
        for tw in TW_LEVELS:
            sa = "Paper-SA-RL5-1000" if tw is None else "Extended-SA-RL5-1000"
            sa_fast = sa.replace("-1000", "-fast-1000")
            for index in INDICES:
                common = dict(pool="test", size_class=size, flow_pattern="uniform", tw_tightness=tw, index=index)
                out.append(Job(method="VAA", rep=0, **common))
                for rep in REPS:
                    out.append(Job(method=GILS, rep=rep, **common))
                    out.append(Job(method=sa, rep=rep, **common))
                    out.append(Job(method=sa_fast, rep=rep, **common))
    return out


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def valid(record: dict) -> bool:
    return record["wall_sec"] - record["runtime_sec"] <= SUSPEND_TOLERANCE


def objective(record: dict) -> float:
    return record["objective"] if record.get("objective") is not None else record["makespan"]


def run() -> int:
    done = {r["key"] for r in load(OUTPUT) if valid(r)}
    pending = [job for job in jobs() if job.key not in done]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("a", encoding="utf-8") as sink:
        for job in pending:
            start = time.time()
            record = _execute(job)
            record["wall_sec"] = time.time() - start
            sink.write(json.dumps(record) + "\n")
            sink.flush()
    return len(pending)


def summarize() -> None:
    old = {r["key"]: r for r in load(K1)}
    new = {}
    for r in load(OUTPUT):
        if valid(r):
            new[r["key"]] = r
    expected = {job.key for job in jobs()}
    reference_key = lambda k: k.replace("-fast-1000", "-1000")   # the reference run of a fast SA-RL5 job
    differs = lambda k: abs(objective(new[k]) - objective(old[reference_key(k)])) > 1e-9
    mismatched = [k for k in new if "-fast-" not in k and differs(k)]
    print(f"valid records {len(set(new) & expected)}/{len(expected)}; "
          f"suspended attempts {sum(not valid(r) for r in load(OUTPUT))}")
    print(f"Table 4 methods: {sum('-fast-' not in k for k in new)} reruns, objective differs from k1_results: {len(mismatched)}")
    for k in mismatched[:10]:
        print("  mismatch:", k, objective(old[reference_key(k)]), objective(new[k]))
    for prefix in ("Paper-SA-RL5-fast-1000", "Extended-SA-RL5-fast-1000"):
        keys = [k for k in new if k.startswith(prefix + "|")]
        print(f"{prefix}: same objective as the reference SA-RL5 in "
              f"{sum(not differs(k) for k in keys)}/{len(keys)} runs")
    # instance level (replication means): fast vs reference SA-RL5 with time constraints (article Section 4.3)
    by_inst = defaultdict(lambda: defaultdict(list))
    for k, r in new.items():
        if r["method"] in ("Extended-SA-RL5-fast-1000", "Extended-SA-RL5-1000"):
            by_inst[(r["size_class"], r["tw_tightness"], r["index"])][r["method"]].append(objective(r))
    diffs = [100 * (statistics.mean(m["Extended-SA-RL5-fast-1000"]) - statistics.mean(m["Extended-SA-RL5-1000"]))
             / statistics.mean(m["Extended-SA-RL5-1000"]) for m in by_inst.values() if len(m) == 2]
    if diffs:
        from experiments.k1_stats import wilcoxon_signed_rank
        p, _ = wilcoxon_signed_rank(diffs)
        print(f"Extended SA-RL5 fast vs reference, instance level: n={len(diffs)}, mean {statistics.mean(diffs):+.3f}%, "
              f"two-sided Wilcoxon p={p:.2f}")
    times = defaultdict(list)
    old_times = defaultdict(list)
    for k, r in new.items():
        cell = (r["size_class"], r["tw_tightness"] or "none", r["method"])
        times[cell].append(r["runtime_sec"])
        old_times[cell].append(old[reference_key(k)]["runtime_sec"] if "-fast-" not in k else float("nan"))
    complete = set(new) >= expected and not mismatched
    print("ALL VALID" if complete else "INCOMPLETE")
    print(f"{'size':<5}{'tw':<8}{'method':<27}{'sequential s':>13}{'main batch s':>14}")
    for (size, tw, method) in sorted(times):
        print(f"{size:<5}{tw:<8}{method:<27}{statistics.mean(times[(size, tw, method)]):>13.2f}"
              f"{statistics.mean(old_times[(size, tw, method)]):>14.2f}")


def main() -> None:
    if sys.argv[1:] != ["summary"]:
        executed = run()
        print(f"timing rerun: executed {executed} jobs -> {OUTPUT}")
    summarize()


if __name__ == "__main__":
    main()
