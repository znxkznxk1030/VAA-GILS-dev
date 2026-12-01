"""Why the gain of GILS-uniform over SA-RL5 peaks at delta = 1.00 (article Section 5.5).

For each due-date slack level delta of the factorial experiment (all rho levels, all three
sizes, 20 instances each, i.e. 240 instances per level):

  late trucks in VAA   share of trucks that finish after their due time in the VAA schedule.
                       VAA ignores due dates, so its schedule does not depend on delta; the
                       share tells whether only some or almost all trucks are late.
  GILS obj/H           mean GILS-uniform objective divided by the horizon estimate H.
  SA-GILS (ms, tard.)  mean difference of the SA-RL5 and GILS objectives (divided by H),
                       split into its makespan and total-tardiness parts.
  VAA tard. removed    share of the VAA total tardiness removed by SA-RL5 and by GILS
                       (ratio of the means over instances).
  gain vs SA-RL5       mean of 100 * (SA-RL5 - GILS) / GILS over instances (Eq. (22), Table 10).

Replications are averaged per instance first. The VAA schedules are rebuilt from the instance
generator (deterministic, a few seconds); everything else comes from tw_factorial.jsonl.

Usage:
    python -m experiments.tw_delta_analysis
"""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crossdock_solver.baselines.vaa import vaa_solution
from crossdock_solver.core.fast_evaluator import FastEvaluator
from experiments.tw_factorial_run import DELTAS, INDICES, RHOS, SIZES, build_instance

RESULTS = ROOT / "outputs" / "tw_factorial.jsonl"
GILS, SA, VAA = "v2-GILS-uniform-1000", "Extended-SA-RL5-1000", "VAA"


def per_instance() -> dict:
    """{(method, size, rho, delta, index): {field: replication mean / H}}"""
    runs = defaultdict(list)
    for line in RESULTS.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            runs[(r["method"], r["size_class"], r["rho"], r["delta"], r["index"])].append(r)
    return {
        key: {f: statistics.mean(r[f] for r in records) / records[0]["horizon"]
              for f in ("makespan", "total_tardiness", "objective")}
        for key, records in runs.items()
    }


def late_share(delta: float) -> list[float]:
    shares = []
    for size in SIZES:
        for index in INDICES:
            for rho in RHOS:
                instance, _ = build_instance(size, index, rho, delta)
                result = FastEvaluator(instance, tardiness_weight=1.0).evaluate(vaa_solution(instance))
                shares.append(result.tardy_count / len(instance.all_trucks))
    return shares


def main() -> None:
    data = per_instance()
    print("Gain over SA-RL5 by due-date slack delta (factorial experiment, 240 instances per level)")
    print(f"{'delta':>6}{'late trucks':>13}{'GILS obj/H':>12}{'SA-GILS ms':>12}{'SA-GILS tard.':>15}"
          f"{'VAA tard. removed SA':>22}{'GILS':>7}{'gain vs SA-RL5':>16}")
    print(f"{'':>6}{'in VAA (%)':>13}{'':>12}{'(/H)':>12}{'(/H)':>15}{'(%)':>22}{'(%)':>7}{'(%)':>16}")
    for delta in DELTAS:
        keys = [k[1:] for k in data if k[0] == GILS and k[3] == delta]
        mean = lambda method, field: statistics.mean(data[(method, *k)][field] for k in keys)
        vaa_tard = mean(VAA, "total_tardiness")
        removed = (lambda m: f"{100 * (vaa_tard - mean(m, 'total_tardiness')) / vaa_tard:.1f}") if vaa_tard > 0 \
            else (lambda m: "-")
        gain = statistics.mean(100 * (data[(SA, *k)]["objective"] - data[(GILS, *k)]["objective"])
                               / data[(GILS, *k)]["objective"] for k in keys)
        print(f"{delta:>6.2f}{100 * statistics.mean(late_share(delta)):>13.1f}{mean(GILS, 'objective'):>12.3f}"
              f"{mean(SA, 'makespan') - mean(GILS, 'makespan'):>12.3f}"
              f"{mean(SA, 'total_tardiness') - mean(GILS, 'total_tardiness'):>15.3f}"
              f"{removed(SA):>22}{removed(GILS):>7}{gain:>+16.2f}")


if __name__ == "__main__":
    main()
