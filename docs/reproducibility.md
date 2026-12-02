# 재현 안내: 수정본(JKIIE 2026-00054)의 표, 그림, 수치

수정본의 모든 결과 표와 그림은 `outputs/`에 저장된 최종 결과 파일에서 요약 스크립트로 생성된다. 결과 파일, 요약 출력, CP-SAT 로그는 모두 git에 커밋되어 있다. 새 실험 없이 일관성을 다시 확인하려면 다음을 실행한다.

```bash
python experiments/audit_consistency.py   # 약 2분, 파일을 바꾸지 않음, 실패가 있으면 종료 코드 1
```

이 스크립트는 요약 스크립트를 다시 실행해 커밋된 요약 파일과 비교하고, 원고 표의 숫자, 그림 파일, 목적값, 실행 시간, CP-SAT 기록을 점검한다. 점검 항목과 2026-11-29 결과는 `docs/revision_drafts/data_consistency_audit.md`에 있다.

## 1. 표와 그림의 출처

| 원고 | 결과 파일 (`outputs/`) | 요약 스크립트 (`experiments/`) | 실행 스크립트 |
|---|---|---|---|
| Table 4, 5.1절 수치 | `k1_results.jsonl`, `cpsat_rerun.jsonl`, 실행 시간은 `timing_sequential.jsonl` | `table4_delta_bo.py`, `k1_summary.py`, `k1_stats.py`, `timing_rerun.py summary` | `k1_run.py`, `cpsat_rerun.py`, `timing_rerun.py` |
| Table 5 | `budget_fairness_sequential.jsonl`, 캡션의 시간 기반 냉각은 `budget_fairness_timecool.jsonl` (예산은 `timing_sequential.jsonl`의 GILS 실행 시간) | `budget_fairness_sequential.py summary`, `budget_fairness_timecool.py summary` | `budget_fairness_sequential.py`, `budget_fairness_timecool.py` |
| Table 6, Figure 5 | `b1_guided_ablation.jsonl` | `b1_summary.py` (Figure 5는 `make_figures.py`가 이 출력의 값을 사용) | `b1_run.py` |
| Table 7 | `b2_component_ablation.jsonl` | `b2_summary.py` | `b2_run.py` |
| Table 8 | `b1_individual.jsonl` (+ `b1_guided_ablation.jsonl`) | `b1_individual_summary.py` | `b1_individual_run.py` |
| Table 9, 5.3절 | `k1_results.jsonl` | `k1_stats.py`, `k1_summary.py` | `k1_run.py` |
| Table 10, Table A1, 5.5절의 δ 분석 | `tw_factorial.jsonl` | `tw_factorial_summary.py`, `tw_delta_analysis.py` | `tw_factorial_run.py` |
| Figure 6, 5.4절 | `lambda_sensitivity.jsonl` → `lambda_curve.json` | `lambda_summary.py`, `make_figures.py` | `lambda_sensitivity.py` |
| 4.3절 수락 규칙 선정 | `acceptance_tuning.jsonl` (조정 집합) | `acceptance_tuning.py` | `acceptance_tuning.py` |

원고에 쓰이지 않는 보조 결과: `compound_ratio.jsonl`(병행 트럭 비율 민감도), `landscape.jsonl`(탐색 공간 분석), `baseline_results.csv`, `scaled_door_results.csv`.

그림 파일은 `paper/figures/`에 있다. Figure 5는 `fig2_operator_pool`, Figure 6은 `fig4_lambda_tradeoff`이며 `python experiments/make_figures.py`로 SVG를 다시 만든다. Figure 1–4(문제 구조, 처리 과정, 이송 예시, 흐름도)는 draw.io 원본(`.drawio`)에서 만든 개념 그림이다.

## 2. 시드와 인스턴스

- 인스턴스 시드: `experiments/protocol.py`의 `cell_seed(pool, cell, index) = POOL_BASES[pool] + cell_index × 1,000 + index`. 집합별 기준값은 train 100,000, tuning 200,000, test 300,000이다. 방법과 파라미터는 tuning 집합에서 정하고, 원고에 보고한 결과는 모두 test 집합이다.
- 방법 시드: `instance_seed × 100 + rep`(`experiments/runner.py`). 결과 파일의 모든 실행 기록에 `instance_seed`, `method_seed`, `runtime_sec`, `finished_at`이 저장되어 있다.
- 메타휴리스틱은 정해진 반복 횟수(기본 1,000회)에서 종료하므로, 장비가 느려지거나 멈춰도 탐색량과 목적값은 달라지지 않고 실행 시간(`runtime_sec`, `time.perf_counter`)만 달라진다. 예외는 동일 실행 시간 비교(Table 5)의 SA-RL5로, GILS가 쓴 실행 시간을 예산으로 받아 시간이 다하면 종료한다.

## 3. CP-SAT 설정과 기록

- OR-Tools 9.15.6755, 8개 스레드(`num_search_workers = 8`), 시드는 지정하지 않음. 다중 스레드 탐색이어서 같은 설정으로도 실행마다 기준해가 달라질 수 있다(원고 4.3절).
- 원고의 CP-SAT 기준해는 모두 `experiments/cpsat_rerun.py`로 한 건씩 순차 실행한 결과다(`cpsat_rerun.jsonl`): S 60건(300초, 조건당 20개, `CPSAT-300-rerun`), M과 L 12건(600초, 조건당 2개, `CPSAT-600-rerun`). 보고하는 계산 시간은 모형 구성을 포함한 실제 경과 시간이다.
- 최적성 증명: S-none 20개 전부(최장 57초), S-medium 9, 18, S-tight 0, 3, 6(재실행), S-medium 13(이전 실행에서 증명, 재실행도 같은 값 4,728.53을 찾았으나 증명하지 못함).
- 실행 로그: `outputs/logs/cpsat_rerun_S.log`, `cpsat_rerun_M.log`, `cpsat_rerun_L.log`, `cpsat_rerun_retry.log`, `cpsat_rerun_retry2.log`, `cpsat_s20.log`.

**원래 기록과 재실행.** `k1_results.jsonl`의 원래 CP-SAT 기록(`CPSAT-300`, `CPSAT-600`)은 `k1_run.py`가 두 건씩 동시에 실행한 것이고(`workers=2`), 그중 18건(S-medium 5, S-tight 5, M 4, L 4)은 장비가 멈춘 동안 제한시간만 흘러 계산 시간 21–355초에 증명 없이 끝났다. 이 기록은 남겨 두되 기준해로 쓰지 않는다(`table4_delta_bo.py`와 `k1_summary.py`는 중단되지 않은 재실행 기록이 있으면 그것을 기준해로 쓴다). 재실행은 절전을 막은 상태(`caffeinate -i`)에서 한 건씩 수행했고, 실제 경과 시간(`wall_sec`)과 계산 시간(`runtime_sec`)의 차가 15초를 넘는 실행은 결과로 쓰지 않고 다시 실행했다(S 재실행 중 10건, M과 L 재실행 중 12건이 이렇게 제외됨). S 시간 제약 기준해 40개 가운데 36개는 원래 기록과 같았고 4개는 0.1% 이내로 달랐으며, Table 4의 값은 바뀌지 않았다. 답변서의 저자 자체 수정 사항 A1에 해당한다.

**실행 시간과 동일 실행 시간 비교.** 원래 메타휴리스틱 실행(`k1_run.py search`)은 6개 작업을 동시에 실행했다. Table 4의 실행 시간은 `experiments/timing_rerun.py`로 VAA, SA-RL5, GILS-uniform의 1,980회를 한 건씩 다시 실행해 잰 값이며(`timing_sequential.jsonl`), 목적값은 원래 기록과 모두 같다. Table 5는 이 GILS 실행 시간을 예산으로 `experiments/budget_fairness_sequential.py`가 SA-RL5를 한 건씩 다시 실행한 결과다. 원고의 Table 5 주 결과는 SA-RL5에도 VAA-GILS와 같은 고속 평가기를 적용한 실행(`*-fast-timematch`)이고, 원래 평가기 결과(`*-timematch`)는 캡션에 적었다. SA-RL5의 냉각은 원 논문처럼 반복마다 적용한다(T ← 0.995T). `experiments/budget_fairness_timecool.py`는 냉각을 실행 시간에 맞춘 경우(T(t) = T₀(0.995¹⁰⁰⁰)^(t/예산))를 다시 실행하며, 이때 격차가 +0.52%에서 +0.73%로 커져 보고한 설정이 SA-RL5에 더 유리하다(Table 5 캡션). 4.3절의 평가기 동등성(600개 해에서 같은 목적값, 반복 1,000회에서 시간 제약 조건 평균 −0.03%, p = 0.31)은 `timing_rerun.py summary`와 `outputs/sa_rl5_evaluator_check.txt`에서 재현된다.

**수락 규칙 조정 로그.** `outputs/logs/step1_acceptance.log`는 2026-09-13의 첫 실행 기록이며, `acceptance_tuning.jsonl`은 최종 엔진으로 2026-09-21에 다시 실행한 결과다(원고의 "45개 중 36개, p = 0.0007"은 이 파일에서 재현된다).

**그 밖의 실행 시간 이상값.** `k1_results.jsonl`의 반복 200회 GILS 실행 6건(L-tight 인스턴스 2)은 같은 순간에 함께 약 635초로 기록되었다. 반복 횟수로 종료되므로 목적값은 영향을 받지 않았고, 이 실행 시간은 원고에 쓰이지 않는다(원고의 실행 시간은 반복 1,000회 실행과 CP-SAT 기록에서만 나온다).

## 4. 실행 환경

- Python 3.12(`/opt/anaconda3`). 이 환경은 pandas와 pyarrow가 NumPy 2.x와 맞지 않아, CP-SAT를 쓰는 코드는 `crossdock_solver/exact/cpsat.py`의 pandas 스텁을 먼저 불러온다. scipy.stats도 쓸 수 없어 Wilcoxon 검정은 `experiments/k1_stats.py`의 `wilcoxon_signed_rank`를 사용한다.
- 요약 스크립트의 경고 출력은 `2>/dev/null`로 숨겨도 된다.
