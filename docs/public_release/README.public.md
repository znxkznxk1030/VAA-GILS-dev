# VAA-GILS: 도착 시각과 연성 납기를 고려한 입출고 병행 트럭 크로스도킹 스케줄링

논문 *「도착 시각(release time)과 연성 납기(soft due date)를 고려한 입출고 병행 트럭 크로스도킹 스케줄링: 병목 유도 반복 지역탐색」*(국문, 영문 초록)의 코드와 실험 자료이다. 인용 정보는 게재 후 추가한다.

입출고 병행 트럭(compound truck)은 여러 목적지의 화물을 싣고 도착하여, 유지할 목적지 하나의 화물만 남기고 나머지를 부분 하역한다. 그 뒤 다른 트럭에서 이송되는 유지 목적지 화물을 적재하고 그 목적지의 운송 트럭으로 출발한다. 트럭마다 도착 시각과 연성 납기가 있으면, 한 트럭의 도착이 늦어질 때 그 화물을 기다리는 모든 운송 트럭이 함께 늦어져 지연이 목적지를 따라 전파된다. 이 저장소에는 다음이 들어 있다.

- 문제의 혼합정수선형계획(MILP) 모형(PuLP/CBC)과 CP-SAT 모형(Google OR-Tools)
- **VAA-GILS**: Vogel 근사 알고리즘(VAA)으로 초기해를 만들고, 병목 유도 연산자, 최선개선 하강 탐색, 섭동 재시작으로 개선하는 유도 반복 지역탐색
- 비교 방법: VAA, Shahmardan과 Sajadieh(2020)의 SA-RL5 재구현과 시간 제약 목적식으로의 확장, 학습 기반 연산자 선택 변형
- 인스턴스 생성기, 실험 스크립트와 요약 스크립트, 논문의 모든 표와 그림의 원자료
- 모든 CP-SAT 기준해 실행의 솔버 로그와 실험 배치의 로그

## 저장소 구성에 대하여

이 저장소는 논문의 코드 공개를 위해, 연구를 진행한 개발 저장소에서 결과 재현에 필요한 파일만 가져와 편집한 것이다.

- **포함한 것**: 해법과 비교 방법의 코드, 인스턴스 생성 규칙과 시드, 실험과 요약 스크립트, 실행 기록(`outputs/*.jsonl`), 요약 출력, 로그, 학습된 DQN 가중치, 논문의 Figure 5와 6
- **포함하지 않은 것**: 원고와 그 초안, 심사 관련 문서, 참고문헌 PDF, 발표 자료, 원고 작성용 도구
- **편집한 것**: 로그와 텍스트 파일의 로컬 절대 경로를 저장소 기준 상대 경로로 바꾸었다. README, 라이선스, 패키지 목록, 인용 정보, 재현 안내(`docs/REPRODUCIBILITY.md`)는 공개용으로 따로 작성하였다.

따라서 이 저장소의 커밋 기록은 공개 준비 시점부터 시작하며, 개발 과정의 기록은 포함하지 않는다. 실행 기록, 요약, 로그는 개발 저장소의 최종 결과 파일에서 경로 표기만 바꾼 것이다.

## 주요 결과

시험 집합: 규모 3종(S, M, L) × 시간 제약 수준 3종(none, medium, tight) × 인스턴스 20개, 인스턴스당 5회 반복, 실행당 1,000회 반복, Apple M2, 한 번에 한 작업씩 실행. 목적함수: 총 작업완료시간(makespan) + 총 납기지연(total tardiness), 최소화.

| 구분 | 결과 |
|---|---|
| S, 시간 제약 없음 | CP-SAT가 20개 인스턴스 모두에서 최적성을 증명하였고, VAA-GILS는 최적값보다 평균 0.23% 높다 |
| S(세 수준 모두)와 M 시간 제약 없음 | VAA-GILS는 CP-SAT 기준해보다 평균 0.11–0.23% 높다 |
| M, 시간 제약 있음 | CP-SAT는 600초 안에 실행 가능해를 찾지만 최적성은 증명하지 못하며, VAA-GILS는 그 해보다 평균 0.12–0.26% 낮다 |
| L | CP-SAT는 600초 안에 실행 가능해를 찾지 못하고, VAA-GILS는 약 1.4초가 걸린다 |
| VAA-GILS 평균 실행 시간 | S 0.06초, M 0.30초, L 1.37초 |
| SA-RL5에 VAA-GILS와 같은 실행 시간과 같은 고속 평가기를 준 비교 | SA-RL5의 목적값이 평균 0.52% 높고, 180개 인스턴스 중 1개에서 SA-RL5가 더 좋다(원 평가기에서는 1.31%와 0/180, 냉각을 실행 시간에 맞추면 0.73%와 3/180) |

CP-SAT 기준해: S는 수준별 20개 인스턴스 모두 300초, M과 L은 수준별 2개 인스턴스에 600초.

절 번호와 표 번호는 논문을 따른다. 모든 수치는 `outputs/*_summary.txt`와 아래의 요약 스크립트에서 확인할 수 있다.

## 설치

Python 3.12에서 시험하였다.

```bash
pip install -r requirements.txt
python -m pytest -q            # 단위 시험
python examples/run_mvp.py     # 작은 전체 실행 예제
```

PyTorch는 학습 기반(DQN) 선택 변형에만, PuLP는 MILP 모형에만 필요하다.

## 논문 결과 재현

모든 실행 기록은 `outputs/`에 있다(JSON Lines, 실행 하나당 한 줄, 인스턴스 시드, 방법 시드, 실행 시간 포함). 요약 스크립트는 이 파일만 읽으므로, 실험을 다시 돌리지 않고도 모든 표를 다시 만들 수 있다.

```bash
python experiments/audit_consistency.py   # 모든 요약을 다시 만들고 확인한다(약 2분)
```

| 논문의 결과 | 실행 기록(`outputs/`) | 요약 | 실험 |
|---|---|---|---|
| Table 4, 5.1절 | `k1_results.jsonl`, `cpsat_rerun.jsonl`, `timing_sequential.jsonl`(실행 시간) | `table4_delta_bo.py`, `k1_summary.py`, `k1_stats.py`, `timing_rerun.py summary` | `k1_run.py`, `cpsat_rerun.py`, `timing_rerun.py` |
| Table 5(동일 실행 시간 비교) | `budget_fairness_sequential.jsonl`, `budget_fairness_timecool.jsonl`(캡션: 시간 기반 냉각) | `budget_fairness_sequential.py summary`, `budget_fairness_timecool.py summary` | `budget_fairness_sequential.py`, `budget_fairness_timecool.py` |
| Table 6, Figure 5(연산자 구성) | `b1_guided_ablation.jsonl` | `b1_summary.py`, `make_figures.py` | `b1_run.py` |
| Table 7(엔진 구성 요소) | `b2_component_ablation.jsonl` | `b2_summary.py` | `b2_run.py` |
| Table 8(개별 연산자) | `b1_individual.jsonl` | `b1_individual_summary.py` | `b1_individual_run.py` |
| Table 9(선택 정책) | `k1_results.jsonl` | `k1_stats.py`, `k1_summary.py` | `k1_run.py` |
| Table 10, Table A1, 5.5절(도착 분산과 납기 여유) | `tw_factorial.jsonl` | `tw_factorial_summary.py`, `tw_delta_analysis.py` | `tw_factorial_run.py` |
| Figure 6(납기지연 가중치) | `lambda_sensitivity.jsonl` | `lambda_summary.py`, `make_figures.py` | `lambda_sensitivity.py` |
| 수락 규칙(조정 집합) | `acceptance_tuning.jsonl` | `acceptance_tuning.py` | `acceptance_tuning.py` |

모든 스크립트는 저장소 최상위에서 실행한다(예: `python -m experiments.k1_summary`). 실험 스크립트는 `outputs/*.jsonl`에 결과를 이어 쓰며, 이미 기록된 작업은 건너뛴다. 시드, CP-SAT 설정, CP-SAT 기준해 실행을 검증한 방법, 로그 목록, 대체된 기록은 [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md)에 정리하였다.

## 실행 기록과 로그

- **실행 기록**(`outputs/*.jsonl`): 실행마다 JSON 한 줄로 방법, 인스턴스(집합, 규모, 시간 제약 수준, 번호), 인스턴스 시드, 방법 시드, 목적값, 작업완료시간, 총 납기지연, 실행 시간을 기록한다. CP-SAT 재실행은 솔버 상태, 하한, 경과 시간을 함께 저장하고, 순차 재실행은 중단된 실행을 가려낼 수 있도록 시스템 시계의 경과 시간을 함께 저장한다.
- **요약**(`outputs/*_summary.txt`, `k1_summary.txt`, `k1_stats.txt`, `table4_delta_bo.txt`): 요약 스크립트의 출력 그대로이며, `audit_consistency.py`가 바이트 단위로 대조한다.
- **로그**(`outputs/logs/`): 모든 CP-SAT 기준해 실행의 OR-Tools 탐색 로그 전체(`cpsat_rerun_*.log`), 주 실험 배치의 진행 기록(`pipeline.log`, `step*.log`), DQN 학습, 요인실험, 실행 시간 재측정, 동일 실행 시간 비교의 로그
- **학습된 정책**(`outputs/models/`): 학습 기반 선택 변형이 사용하는 DQN 가중치와 학습 기록
- 로그의 로컬 절대 경로는 저장소 기준 상대 경로로 바꾸었다.

## 방법 이름(코드와 논문)

| 코드(`experiments/methods.py`) | 논문 |
|---|---|
| `VAA` | VAA |
| `Paper-SA-RL5-1000` | Paper-SA-RL5(시간 제약 없음) |
| `Extended-SA-RL5-1000` | Extended SA-RL5(medium, tight 시간 제약) |
| `*-SA-RL5-timematch` | 동일 실행 시간 비교(Table 5) |
| `*-SA-RL5-fast-1000`, `*-SA-RL5-fast-timematch` | VAA-GILS의 고속 평가기로 평가하는 SA-RL5(Table 5. `*-fast-1000`은 두 평가기가 같은 결과를 내는지 확인용) |
| `*-SA-RL5-fast-timecool-timematch` | `*-fast-timematch`와 같되 온도를 실행 시간에 맞춰 낮춤(Table 5 캡션) |
| `v2-GILS-uniform-1000` | **균등 선택을 사용하는 VAA-GILS(제안 방법의 기본 설정)** |
| `v2-GILS-1000`, `v2-GILS-dqn-1000` | tabular Q-learning과 DQN 선택(제거 실험) |
| `v2-GILS-{generic,critical,full}-1000` | 연산자 구성 제거 실험(Table 6) |
| `v2-GILS-ablate-{none,init,descent,restart,addsa}-1000` | 엔진 구성 요소 제거 실험(Table 7) |
| `CPSAT-300`, `CPSAT-600`, `CPSAT-*-rerun` | CP-SAT 기준해 |

`v2-` 접두어는 탐욕적(greedy) 수락을 사용하는 최종 엔진을 뜻한다.

## 코드 구성

| 경로 | 내용 |
|---|---|
| `crossdock_solver/data/` | 인스턴스 자료 구조와 벤치마크 생성기 |
| `crossdock_solver/core/` | 실행 가능성 검사, 기준 일정 평가기, 고속 평가기 |
| `crossdock_solver/baselines/vaa.py` | VAA 구성 휴리스틱 |
| `crossdock_solver/baselines/vaa_qrl.py` | VAA-GILS 엔진과 유도 연산자 |
| `crossdock_solver/baselines/paper_sa_rl.py` | SA-RL5(원 방법과 확장) |
| `crossdock_solver/rl/` | tabular, DQN 선택 정책 |
| `crossdock_solver/exact/` | MILP(PuLP/CBC), CP-SAT, 조합적 하한 |
| `experiments/` | 시드 규칙, 방법 목록, 실험과 요약 스크립트 |
| `outputs/` | 실행 기록(`*.jsonl`), 요약(`*.txt`), 로그(`logs/`), 학습된 DQN 가중치(`models/`) |
| `paper/figures/` | `experiments/make_figures.py`가 만든 Figure 5와 6 |
| `docs/REPRODUCIBILITY.md` | 시드, CP-SAT 설정과 재실행, 실행 시간 측정, 로그 목록, 대체된 기록 |

## 참고 사항

- CP-SAT는 스레드 8개를 사용하므로, 같은 제한시간에서도 실행마다 결과가 다를 수 있다.
- 그림은 matplotlib 없이 SVG로 생성한다. `crossdock_solver/exact/cpsat.py`에는 NumPy 2.x 환경에서 pandas를 불러올 수 없을 때를 위한 작은 pandas 대체 코드가 있으며, 정상적인 환경에서는 필요하지 않다.

## 라이선스

코드: MIT License(`LICENSE` 참조). `outputs/`의 실험 자료: CC BY 4.0.
