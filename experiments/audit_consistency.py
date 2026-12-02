"""Consistency audit of the reported results (no new experiments, no file left changed).

Uses only the saved files under outputs/ and the existing summary scripts. Checks:

 1. summaries   every summary script reproduces its committed outputs/*.txt byte for byte
                (lambda_summary: the curve JSON must be identical; its txt may differ only in
                the trailing "wrote ..." lines)
 2. tables      every number in the paper's result tables (Table 4-10, Table A1) appears in the
                regenerated summaries; Table 4's time column is recomputed from k1_results.jsonl
 3. figures     Figure 5 and Figure 6 regenerate to the same SVG files, and Figure 5's bar values
                (written into make_figures.py) equal the operator-pool summary
 4. objectives  in every result file, objective = makespan + lambda * total tardiness (lambda = 1)
 5. runtimes    runs far slower than their group (reported, not a failure: metaheuristics stop
                after a fixed number of iterations, so a stalled machine changes only the time)
 6. budget      the time-matched comparison (Table 5) keeps its conclusion when SA-RL5 runs that
                were much slower than the other replications of the same instance are dropped
 7. cpsat       original CPSAT-600 records cut short (perf_counter time < limit, UNKNOWN), and the
                rerun file: valid records (wall-clock minus perf_counter <= 15 s) cover all 12 jobs;
                the CP-SAT times quoted in Section 5.1 are recomputed

Usage:
    python experiments/audit_consistency.py        # about 2 minutes; exit status 1 on any failure
"""
from __future__ import annotations

import collections
import json
import re
import statistics as st
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
TEX = ROOT / "paper" / "jkiie_submit_body.tex"
FIG = ROOT / "paper" / "figures"

SUMMARIES = ["k1_summary", "k1_stats", "b1_summary", "b2_summary", "b1_individual_summary",
             "tw_factorial_summary", "tw_delta_analysis", "table4_delta_bo"]
TABLE_SOURCES = {  # tex label -> regenerated summaries that hold its numbers
    "tab:main": ["table4_delta_bo", "k1_summary"],
    "tab:fair": ["budget_fairness_sequential_summary"],
    "tab:b1": ["b1_summary"],
    "tab:b2": ["b2_summary"],
    "tab:bind": ["b1_individual_summary"],
    "tab:sel": ["k1_stats", "k1_summary"],
    "tab:tweff": ["tw_factorial_summary"],
    "tab:tweff-full": ["tw_factorial_summary"],
}
OBJECTIVE_FILES = ["k1_results", "b1_guided_ablation", "b1_individual", "b2_component_ablation",
                   "budget_fairness", "tw_factorial", "acceptance_tuning", "compound_ratio",
                   "timing_sequential", "budget_fairness_sequential", "budget_fairness_timecool"]
TABLE4_METHODS = {"VAA": "VAA", "Paper-SA-RL5": "Paper-SA-RL5-1000",
                  "Extended SA-RL5": "Extended-SA-RL5-1000", "GILS-uniform": "v2-GILS-uniform-1000"}

failures: list[str] = []


def report(name: str, ok: bool, detail: str) -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    if not ok:
        failures.append(name)


def note(name: str, detail: str) -> None:
    print(f"[NOTE] {name}: {detail}")


def load(name: str) -> list[dict]:
    return [json.loads(line) for line in (OUT / f"{name}.jsonl").open() if line.strip()]


def run(args: list[str]) -> str:
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True).stdout


def numbers(s: str) -> list[str]:
    s = s.replace("{,}", "").replace(",", "").replace("$-$", "-").replace("−", "-").replace("$", "")
    return re.findall(r"\d+\.\d+|\d+", s)


# ---------------------------------------------------------------------------------- 1. summaries
def check_summaries() -> dict[str, str]:
    text = {}
    for name in SUMMARIES:
        text[name] = run(["-m", f"experiments.{name}"])
        committed = (OUT / f"{name}.txt").read_text()
        report(f"summary {name}", text[name] == committed,
               "identical to committed file" if text[name] == committed else "differs from committed file")
    text["budget_fairness"] = run(["experiments/budget_fairness.py", "summary"])
    report("summary budget_fairness", bool(text["budget_fairness"].strip()), "regenerated (no committed txt)")
    for script, committed in (("timing_rerun", "timing_sequential_summary"),
                              ("budget_fairness_sequential", "budget_fairness_sequential_summary"),
                              ("budget_fairness_timecool", "budget_fairness_timecool_summary")):
        text[committed] = run([f"experiments/{script}.py", "summary"])
        same = text[committed] == (OUT / f"{committed}.txt").read_text()
        report(f"summary {committed}", same, "identical to committed file" if same else "differs from committed file")
    backup = {p: p.read_bytes() for p in (OUT / "lambda_curve.json", OUT / "lambda_summary.txt")}
    try:
        run(["-m", "experiments.lambda_summary"])
        same_curve = (OUT / "lambda_curve.json").read_bytes() == backup[OUT / "lambda_curve.json"]
        strip = lambda b: [ln for ln in b.decode().splitlines() if ln.strip() and not ln.startswith("wrote ")]
        same_txt = strip((OUT / "lambda_summary.txt").read_bytes()) == strip(backup[OUT / "lambda_summary.txt"])
    finally:
        for p, b in backup.items():
            p.write_bytes(b)
    report("summary lambda_summary", same_curve and same_txt,
           "curve JSON identical, table identical" if same_curve and same_txt else "curve or table differs")
    return text


# ------------------------------------------------------------------------------------- 2. tables
def check_tables(text: dict[str, str]) -> None:
    if not TEX.exists():   # public code release: the manuscript source is not included
        note("tables", f"skipped: {TEX.relative_to(ROOT)} not present (manuscript source not distributed)")
        return
    tex = TEX.read_text(encoding="utf-8")
    k1 = load("k1_results")
    for label, sources in TABLE_SOURCES.items():
        i = tex.index("\\label{%s}" % label)
        body = tex[tex.index("\\midrule", i):tex.index("\\end{tabular}", i)]
        body = re.sub(r"%.*", "", body)
        if label == "tab:main":   # drop the time column (checked below against raw records)
            body = "\\\\".join("&".join(row.split("&")[:5]) for row in body.split("\\\\"))
        body = re.sub(r"g_?\{?\d", "", body)                      # operator names g1..g4
        out = " ".join(text[s] for s in sources)
        have = set(numbers(out))
        decimals = [x for x in numbers(out) if "." in x]
        tiny_p = "0.0000" in out
        missing = []
        for tok in numbers(body):
            if tok in have or (tok == "0.0001" and tiny_p):
                continue
            if "." in tok:
                d = len(tok.split(".")[1])
                if any(abs(round(float(x), d) - float(tok)) < 1e-9 for x in decimals):
                    continue
            missing.append(tok)
        report(f"table {label}", not missing,
               f"{len(numbers(body))} numbers, all found" if not missing else f"not found: {missing[:10]}")
    # Table 4 time column from the run times re-measured one job at a time (timing_rerun.py)
    times = collections.defaultdict(list)
    for r in load("timing_sequential"):
        if r["wall_sec"] - r["runtime_sec"] <= 2.0:
            times[(r["size_class"], r["tw_tightness"] or "none", r["method"])].append(r["runtime_sec"])
    i = tex.index("\\label{tab:main}")
    body = re.sub(r"%.*", "", tex[tex.index("\\midrule", i):tex.index("\\end{tabular}", i)])
    cond, bad, n = None, [], 0
    for row in body.split("\\\\"):
        c = [x.strip() for x in row.split("&")]
        if len(c) < 6:
            continue
        if c[0].replace("\\midrule", "").strip():
            cond = c[0].replace("\\midrule", "").strip()
        size, tw = cond.split("-")
        mean = st.mean(times[(size, tw, TABLE4_METHODS[c[1]])])
        n += 1
        if abs(round(mean, 2) - float(c[5])) > 1e-9:
            bad.append((cond, c[1], c[5], round(mean, 3)))
    report("table tab:main time column", not bad, f"{n} cells match the sequential run times" if not bad else f"mismatch {bad}")
    # reproducibility: the sequential reruns of the Table 4 methods give the recorded objectives
    old = {r["key"]: r for r in k1}
    obj = lambda r: r["objective"] if r.get("objective") is not None else r["makespan"]
    rerun = [r for r in load("timing_sequential") if "-fast-" not in r["method"]]
    diff = [r["key"] for r in rerun if abs(obj(r) - obj(old[r["key"]])) > 1e-9]
    report("reproducibility of Table 4 runs", not diff, f"{len(rerun)} sequential reruns, objectives identical to k1_results"
           if not diff else f"{len(diff)} differ, e.g. {diff[:3]}")


# ------------------------------------------------------------------------------------ 3. figures
def check_figures(text: dict[str, str]) -> None:
    backup = {p: p.read_bytes() for p in FIG.glob("*.svg")}
    try:
        run(["experiments/make_figures.py"])
        for name, fig in (("fig2_operator_pool.svg", "Figure 5"), ("fig4_lambda_tradeoff.svg", "Figure 6")):
            p = FIG / name
            same = p.read_bytes() == backup[p]
            report(f"figure {fig}", same, f"{name} regenerates identically" if same else f"{name} differs")
    finally:
        for p, b in backup.items():
            p.write_bytes(b)
        for p in FIG.glob("*.svg"):              # figures that did not exist before (e.g. in the public release)
            if p not in backup:
                p.unlink()
    src = (ROOT / "experiments" / "make_figures.py").read_text()
    bars = {k: [float(x) for x in re.search(rf'"{k}":\s*\[([^\]]*)\]', src).group(1).split(",")]
            for k in ("generic", "critical", "full")}
    cells = ["S-none", "S-medium", "S-tight", "M-none", "M-medium", "M-tight", "L-none", "L-medium", "L-tight"]
    bad = []
    for j, cell in enumerate(cells):
        m = re.search(rf"^\s*{cell}\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", text["b1_summary"], re.M)
        got = [round(float(x), 2) for x in m.groups()]
        want = [bars[k][j] for k in ("generic", "critical", "full")]
        if got != want:
            bad.append((cell, got, want))
    report("figure Figure 5 bar values", not bad, "27 bars equal b1_summary" if not bad else f"mismatch {bad}")


# --------------------------------------------------------------------------------- 4. objectives
def check_objectives() -> None:
    for name in OBJECTIVE_FILES:
        rows = [r for r in load(name) if r.get("objective") is not None and "makespan" in r]
        bad = [r for r in rows if abs(r["objective"] - (r["makespan"] + r.get("total_tardiness", 0))) > 1e-6]
        report(f"objective {name}", not bad, f"{len(rows)} runs, objective = makespan + tardiness"
               if not bad else f"{len(bad)} of {len(rows)} runs differ")
    paper = [r for r in load("k1_results") if r["method"] == "Paper-SA-RL5-1000"]
    note("objective Paper-SA-RL5", f"{len(paper)} runs store only makespan (none condition: objective = makespan)")


# ----------------------------------------------------------------------------------- 5. runtimes
def check_runtimes() -> None:
    for name in OBJECTIVE_FILES:
        groups = collections.defaultdict(list)
        for r in load(name):
            if not str(r.get("method", "")).startswith("CPSAT") and r.get("runtime_sec") is not None:
                groups[(r.get("method"), r.get("size_class"), r.get("budget_sec") is not None)].append(r)
        slow = []
        for key, rs in groups.items():
            med = st.median(r["runtime_sec"] for r in rs)
            slow += [(key, r) for r in rs if r["runtime_sec"] > max(20 * med, 5.0) and r.get("budget_sec") is None]
        if slow:
            when = sorted({round(r["finished_at"]) for _, r in slow})
            note(f"runtime {name}", f"{len(slow)} runs over 20x their group median, e.g. "
                 f"{slow[0][0][0]} {slow[0][1]['size_class']}-{slow[0][1]['tw_tightness']} "
                 f"{slow[0][1]['runtime_sec']:.0f} s; finish times {when[0]}..{when[-1]} "
                 "(objective unaffected: runs stop after a fixed number of iterations)")
        else:
            note(f"runtime {name}", "no run over 20x its group median")


# ------------------------------------------------------------------------------------- 6. budget
def check_budget() -> None:
    gils = collections.defaultdict(list)
    for r in load("k1_results"):
        if r["method"] == "v2-GILS-uniform-1000":
            gils[(r["size_class"], r["tw_tightness"], r["index"])].append(r["objective"])
    inst = collections.defaultdict(list)
    for r in load("budget_fairness_sequential"):
        if "-fast-" not in r["method"] and r["wall_sec"] - r["runtime_sec"] <= 2.0:
            inst[(r["size_class"], r["tw_tightness"], r["index"])].append(r)
    objective = lambda r: r["objective"] if r.get("objective") is not None else r["makespan"]
    over = sum(r["runtime_sec"] > 1.5 * r["budget_sec"] + 0.05 for rs in inst.values() for r in rs)
    report("budget runs within budget", over == 0, f"{over} SA-RL5 runs exceed 1.5x their time budget")
    for threshold in (0.0, 0.7):
        gains, wins, dropped = [], 0, 0
        for key, rs in inst.items():
            rates = [r["iterations"] / r["budget_sec"] for r in rs]
            med = st.median(rates)
            keep = [r for r, x in zip(rs, rates) if x >= threshold * med]
            dropped += len(rs) - len(keep)
            sa, g = st.mean(objective(r) for r in keep), st.mean(gils[key])
            gains.append(100 * (sa - g) / g)
            wins += sa < g
        report(f"budget robustness (drop reps < {threshold:.0%} of instance median rate)", wins == 0,
               f"dropped {dropped} runs, Gain {st.mean(gains):+.2f}%, SA-RL5 wins {wins}/{len(inst)}")


# -------------------------------------------------------------------------------------- 7. cpsat
SUSPEND_TOLERANCE = 15.0   # wall-clock minus perf_counter seconds; same rule as experiments/cpsat_rerun.py
QUOTED_CPSAT_TIMES = {("S", "none"): 20, ("S", "medium"): 293, ("S", "tight"): 288,   # Section 5.1, seconds
                      ("M", "none"): 603, ("M", "medium"): 603, ("M", "tight"): 604}


def check_cpsat() -> None:
    k1 = load("k1_results")
    rerun = load("cpsat_rerun")
    valid = {}
    for r in rerun:
        if r["wall_sec"] - r["runtime_sec"] <= SUSPEND_TOLERANCE:
            valid[(r["size_class"], r["tw_tightness"] or "none", r["index"])] = r
    rng = lambda rs: f"{min(r['runtime_sec'] for r in rs):.1f}-{max(r['runtime_sec'] for r in rs):.1f} s"
    original = [r for r in k1 if r["method"] in ("CPSAT-300", "CPSAT-600")]
    cut = [r for r in original if not r.get("proven_optimal")
           and r["runtime_sec"] < 0.9 * float(r["method"].split("-")[1])]
    by_cell = collections.Counter(f"{r['size_class']}-{r['tw_tightness'] or 'none'}" for r in cut)
    note("cpsat original records cut short", f"{len(cut)} of {len(original)} (not proven optimal, perf_counter time "
         f"under 90% of the limit): {dict(by_cell)}, {rng(cut)}")
    missing = [f"{r['size_class']}-{r['tw_tightness'] or 'none'}-{r['index']}" for r in cut
               if (r["size_class"], r["tw_tightness"] or "none", r["index"]) not in valid]
    report("cpsat every cut-short record has a valid rerun", not missing,
           f"{len(valid)} valid rerun records ({len(rerun) - len(valid)} suspended attempts excluded); "
           f"runtime {rng(list(valid.values()))}" if not missing else f"no valid rerun for {missing}")
    # references used in the paper: valid rerun where it exists, otherwise the original 300 s run (S)
    times = collections.defaultdict(list)
    for r in k1:
        key = (r["size_class"], r["tw_tightness"] or "none", r["index"])
        if r["method"] == "CPSAT-300" and key not in valid:
            times[key[:2]].append(r["runtime_sec"])
    for key, r in valid.items():
        if r.get("objective") is not None:
            times[key[:2]].append(r["runtime_sec"])
    got = {k: round(st.mean(v)) for k, v in times.items() if k in QUOTED_CPSAT_TIMES}
    report("cpsat times quoted in 5.1", got == QUOTED_CPSAT_TIMES, f"{dict(sorted(got.items()))}")


def main() -> int:
    text = check_summaries()
    check_tables(text)
    check_figures(text)
    check_objectives()
    check_runtimes()
    check_budget()
    check_cpsat()
    print(f"\n{'ALL CHECKS PASSED' if not failures else 'FAILED: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
