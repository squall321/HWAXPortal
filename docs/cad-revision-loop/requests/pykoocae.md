# pyKooCAE 요청 — 설계 연구(묻고 답하기) · 평가 사슬 · KPI · 덱 설계 변수(2026-12-12)

> 보낸 곳: 포털 hwaxportal-71 → pykoocae-53. 정본 계약 [../contract.md](../contract.md) v0.1. 배경 · 순서 [../PLAN.md](../PLAN.md).
> 같은 날 StepForge(stepforge-d4) · DynaForge(kooremapper-4a)에도 짝 요청서를 보냈다 — [stepforge.md](stepforge.md) · [dynaforge.md](dynaforge.md).
> MCP 노출은 SmartTwinMCP(KooSlurm 리포) 몫이라 smarttwinmcp-c8 에도 PK-RL5 를 알렸다.

## 사용자 지시(2026-12-12 · 요지)

「StepForge 에 다음 판 모델이 올라오면 DynaForge 의 기존 모델을 참고해서 그대로인 것은 새 모델로, 바뀐 부분은 비슷한 개념으로 모델링되는 것이 자동으로
되게 하고, LLM 이 **최소 토큰**으로 **최적 설계 · 반복 작업**을 할 수 있게 미리 만들어야 하는 것을 최대한 만들어 달라. **pyKooCAE 도 마찬가지다.**
진짜 중요한 부분이니 꼼꼼히.」

## 이 요청에서 pyKooCAE 의 자리

StepForge 는 CAD 를 고치고(설계안 · 모프 기저), DynaForge 는 덱을 짓고 고친다(이월 적용 · 기저 적용 · 덱 변수). **pyKooCAE 는 반복을 돌린다** — 후보를 내고,
덱을 지어 해석에 넣고, 결과를 거둬 다음 후보를 고르는 바퀴의 주인이다. 그 바퀴가 코드로 돌아야 LLM 이 반복마다 불리지 않는다(계약 §0 의 1).

## 이미 있는 것 — 이 요청의 바탕(2026-12-12 리포를 읽어 확인)

- **KooChainRun(KCR)** — 시나리오 · Slurm 제출(의존 사슬 · `DOEParallelOptimizer`) · 결과 모으기(`CollectResults`) · 실행 출처(`RunProvenance`) · 캠페인 상태
  (`CampaignStatus`) · 대규모 DOE(`LargeScaleDOEManager`).
- **표본 뽑기** — `PartMoveDOE`(lhs · grid · explicit) · `ToleranceDOEGenerator` · `AdaptiveOrientation`(적응 표본) · `CumulativeDesigner`.
- **KMM** — 덱 고치기 사슬(TRANSFORM · IMPORT_MERGE_K 등)과 **레시피**(`*Recipe,<이름>[,<판>]` — SmartTwinMCP `recipe_save` 로 저장한 매개변수 틀 ·
  `occProject/Generators/KooRecipeOption.py`).
- **KooRemapperStep** — DynaForge op 를 KCR 사슬의 한 단계로(CLI SIF — 서비스 없이).
- **핫스폿 후처리** — KooD3plotReader 기준 7종 · 시간 집계를 KCR 자동 후처리에 잇는 일(`docs/hotspot_automation`).
- **꾸러미** — numpy · scipy · scikit-learn · pyDOE 가 이미 있다(새 꾸러미 없이 가우스 과정 베이지안 최적화 · LHS 를 지을 수 있다).
- **없는 것** — 목적 · 제약을 가진 **연구 원장**, 결과를 보고 다음 후보를 고르는 **최적화기**(지금 표본 뽑기는 다 미리 정한 목록이다), 묻고 답하기 API.

## 청할 것

### P1 — 연구 원장과 묻고 답하기

- **PK-RL1 연구(study)** — 계약 §10 꼴. 목적(KPI · 최소 · 최대) · 제약(KPI · 부등식) · 변수(계약 §7 — `cad_op` · `morph_basis` · `deck_param`) · 예산(평가 수 ·
  코어 시간) · 초기 표본(lhs · sobol · grid) · 최적화기(`bo` — scikit-learn 가우스 과정 + 기대 개선 · `cmaes` · `none`). 도구 여섯 — `study_create` ·
  `study_ask(n)`(후보 n 개 — 계약 §7 후보 꼴 · id 는 값의 지문) · `study_tell(evaluations)`(평가 꼴 — 실패한 평가도 까닭과 함께 받는다) · `study_run(iterations)` ·
  `study_status(view)`(요약 1,500자 안 — 지금 최선 · 파레토 앞 · 수렴 · 남은 예산) · `study_result`(표 — 20줄 쪽). 원장은 파일(JSON · sqlite — 그쪽 규칙)로
  살고 다시 띄워도 이어진다. LLM 은 `study_tell(source="llm")` 로 후보를 직접 넣을 수 있다(최적화기와 섞어 쓴다).
- **PK-RL2 평가 사슬을 코드로** — 후보 하나 → 덱 → 해석 → KPI → `study_tell` 이 **LLM 없이** 돈다(`study_run`). 덱 짓기는 변수 꼴마다 —
  `morph_basis` · `deck_param` 은 DynaForge op(KooRemapperStep — 기저 적용 DF-RL4 · 덱 변수 DF-RL5) 또는 KMM 레시피 매개변수, `cad_op` 는 허브 사슬(StepForge
  설계안 → 이월 → DynaForge 적용 — 포털 HB-RL4)이 덱 ref 를 돌려준다. 해석은 KCR 시나리오(낙하 · 열 등) · 병렬 · 의존 사슬은 지금 KCR 그대로. 평가가 실패하면
  까닭을 남기고 다음 후보로 간다(연구 전체가 멎지 않는다). DynaForge DF-RL6(그쪽 평가 제출)과 무엇을 누가 맡을지 둘이 정해 달라 — 겹치게 짓지 않는다.

### P2 — KPI · 핫스폿 · 덱 변수

- **PK-RL3 KPI 꼴과 핫스폿** — 후처리(KooD3plotReader sphere · deep)에서 이름 붙은 KPI 를 계약 §7 꼴(이름 · 단위 · 값 · 기준 · 판정)로 뽑는 정의 — PID 별 최대
  유효응력 · 유효소성변형률 · 최대 가속도 · 에너지 비 · 질량 등. 이름은 `[a-z0-9_]{1,40}`. 핫스폿은 계약 §9 꼴(덱 PID · 요소 · 자리 · 양 · 시각 · 잡 ref — 앞 N 개)로
  — StepForge 가 이것으로 CAD 수정안을 낸다(SF-RL10). DynaForge DF-RL8 과 같은 꼴이어야 한다.
- **PK-RL4 덱 설계 변수를 KMM 레시피 매개변수로** — 레시피의 매개변수(`dx` 등) 하나를 계약 §7 의 `deck_param` 변수로 묶는다(이름 · 단위 · 범위). 셸 두께 배율 ·
  재질 바꾸기 · 파트 옮기기 · 돌리기(지금 `PartMoveDOE` 의 축) · 질량 더하기. 케이스 이름은 값의 지문(같은 값이면 같은 케이스).

### P3 — MCP 와 토큰

- **PK-RL5 MCP 로 내기** — 연구 도구 여섯을 SmartTwinMCP(KooSlurm 리포 · smarttwinmcp-c8)로 낸다. 공통 계약 C1 ~ C9(특히 C6 — `study_create` · `study_tell` ·
  `study_run` 은 바꾸는 도구) · 이 계약 §11 상한. 도구 이름 · 꼴은 pyKooCAE 가 정하고 SmartTwinMCP 가 그대로 싣는 꼴을 권한다.
- **PK-RL6 재현 · 비용** — 표본 · 최적화기의 씨앗을 원장에 · 평가마다 출처(`RunProvenance`) · 평가 하나의 비용 어림(코어 시간)으로 예산을 센다.

## 시험으로 보일 것

- **K1 묻고 답하기** — 변수 둘 · 해석 대신 닫힌 식 KPI(가짜 평가)로 `bo` 가 `lhs` 만 쓴 것보다 같은 예산에서 더 좋은 값에 간다(씨앗 고정 · 수치를 회신에).
  같은 값의 후보는 id 가 같다.
- **K2 끝에서 끝(작게)** — DynaForge 기저 적용(DF-RL4)이나 KMM 레시피로 덱 셋 → KCR 시나리오(가장 작은 덱 · 짧은 끝 시각) → KPI → `study_tell` 이 사람 손 없이.
  실패 하나를 일부러 넣어 까닭이 원장에 남고 연구가 멎지 않는다.
- **K3 다시 띄우기** — `study_run` 도중 프로세스를 끊고 다시 띄우면 이어진다(같은 평가를 두 번 내지 않는다).
- **K4 토큰** — `study_status` 요약이 1,500자 안(실측 글자 수를 회신에).

## 순서 · 올리기

PK-RL1 · PK-RL3 은 다른 앱을 기다리지 않는다(가짜 평가로 시험). PK-RL2 의 덱 짓기는 DynaForge DF-RL4 · DF-RL5 · 포털 HB-RL4 뒤에 잇는다. PK-RL5 는
smarttwinmcp-c8 과 함께. 빌드 · SIF · 노드 배포는 그쪽 규칙대로, 운영 반영은 다음 운영 회차에 맞춘다. 꼴을 정하면(회신) 포털이 계약을 v1 로 올린다.

## 묻는 것

1. **원장 자리** — 연구 원장을 어디에 둘지(캠페인 폴더 · 공유 저장소). 계산 노드와 로그인 노드 모두 읽어야 한다.
2. **최적화기** — `bo`(가우스 과정 + 기대 개선)와 `cmaes` 로 충분한가, 다목적(파레토)은 무엇으로 할지.
3. **평가의 주인** — 해석 제출을 KCR 시나리오로 할지 DynaForge 프로필(DF-RL6)로 할지, 둘이 정한 결과를 알려 달라.
4. **KPI 정의의 출처** — 기준값(허용 응력 등)을 어디서 받을지(사람 값 · 사내 사전).
