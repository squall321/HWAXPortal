# DynaForge(KooRemapper) 요청 — 개정 따라가기 세션 · 자리로 다시 잇기 · 덱 레시피 · 모프 기저 · 덱 설계 변수(2026-12-12)

> 보낸 곳: 포털 hwaxportal-71 → kooremapper-4a. 정본 계약 [../contract.md](../contract.md) v0.1. 배경 · 순서 [../PLAN.md](../PLAN.md).
> 같은 날 StepForge(stepforge-d4) · pyKooCAE(pykoocae-53)에도 짝 요청서를 보냈다 — [stepforge.md](stepforge.md) · [pykoocae.md](pykoocae.md).

## 사용자 지시(2026-12-12 · 요지)

「StepForge 에 다음 판 모델이 올라오면 DynaForge 의 기존 모델을 참고해서, 그대로인 것은 새 모델로 · 바뀐 부분은 비슷한 개념으로 모델링되는 것이
**자동으로** 되게 하라. LLM 이 **최소 토큰**으로 최적 설계 · 반복 작업을 할 수 있게, 그 기능에 미리 만들어야 하는 것을 **최대한** 만들어 달라.
진짜 중요한 부분이니 꼼꼼히.」

## 이미 있는 것 — 이 요청의 바탕(2026-12-12 리포를 읽어 확인)

- **`apply_carryover_plan`**(`src/assembly/CarryoverApply.cpp` · 계획 리더 `src/parser/CarryoverPlan.cpp` · 판 2 · 인클루드 대조 · 덱 자리 대조 · 새 섹션 ·
  품질 관문 · 거절해도 보고) — 처리 keep · transform · morph · remesh · delete · add · review.
- **11-07 사용자 결정** — 나눠 쓰는 절점은 거절하고 목록 · 바꿔 넣거나 지우는 PID 를 절점 · 세그먼트 · 요소로 가리키는 접촉 · 세트는 거절하고 목록(PID 로 건
  참조는 산다).
- **세션** — `linked_cad {project_id, revision}`(어느 CAD 개정의 모델인가) · `import_session_files`(세션끼리 복사) · `run_operation`(잡) · `auto_*`
  (전각도 26 · 162 프로필 · `auto_changes`).
- **메시 변형 · 덱 연산** — bend · wrap · warpage · squeeze · indent · offset · map · meshfix · restack · elform · matdb · applyfold(강체 변환) · update ·
  `rebind_entities_after_remesh`(같은 좌표만).

그래서 이 요청은 새 흐름을 짓지 않는다. **있는 적용 위에 세션 계보 · 자동 재결속(옵트인) · 덱 레시피 · 빠른 반복 연산을 더하는 것**이다.

## 청할 것

### P1 — 개정 따라가기(사람 · LLM 없이 끝까지)

- **DF-RL1 파생 세션 · 세션 계보** — 앞 세션과 이월 계획 묶음(plan · field · fragment · section)으로 **새 세션**을 짓고 계획을 적용하는 한 연산(이름은 그쪽이 정한다).
  새 세션은 `linked_cad` = 새 CAD 개정 · `derived_from {session_id, plan_key, step_forge_project, at}`(계약 §1). 앞 세션은 그대로다(덮지 않는다).
  계획 묶음은 허브가 새 세션으로 옮겨 준다(포털 HB-RL1 — 받는 자리 · 꼴을 정해 달라). 새 세션은 `auto_changes` 에 나온다 — 그러면 포털 자동 파이프라인의
  해석 규칙(전각도)이 그대로 돈다. 세션 계보를 읽는 도구(앞뒤 세션 · 쓴 계획 열쇠).
- **DF-RL2 자리로 다시 잇기(옵트인)** — `apply_carryover_plan` 에 옵션 둘(계약 §6) — `rebind: refuse | geometric` · `shared_nodes: refuse | follow | tie`.
  **기본값은 지금 동작 그대로**(11-07 결정을 바꾸지 않는다). `geometric` 은 바꿔 넣거나 지우는 PID 를 절점 · 세그먼트 · 요소로 가리키는 세트 · 접촉 · 구속 ·
  하중 · 출력을 자리로 다시 잇는다 — 절점은 허용 거리 안의 가장 가까운 새 절점, 세그먼트는 새 겉면에 투영(법선 확인), 요소는 중심이 든 새 요소. 허용 거리
  밖인 줄만 거절하고 목록. 보고에 엔티티마다 옮긴 거리 · 못 이은 것. 자동 사슬(포털)만 `geometric` 을 켠다. `rebind_entities_after_remesh`(같은 좌표만)를
  같은 셈으로 넓히는 것이어도 된다.
- **DF-RL3 모델링 레시피 — 덱 반쪽** — 덱에서 PID 마다 섹션 · 재질 · 접촉 몫(어느 접촉의 어느 쪽 · 무엇으로 걸었나) · 연결(점용접 보 · 볼트 보 + CNRB · tie ·
  강체 · 질량 등 — 몇 개 · 어떻게 지었나)을 계약 §3 의 `deck` 반쪽으로 낸다(세션마다 · 판째). 쓰는 자리 — (가) 새 파트(add)에 접촉 · 연결 · 재질 · 섹션을
  같은 역할의 파트(StepForge 레시피 `role`)를 따라 붙인다 (나) 다시 지은 파트(remesh)의 연결을 같은 자리(옮긴 구멍이면 옮긴 자리)에 다시 짓는다. 근거 ·
  신뢰도를 보고에 싣고, 못 정하면 review. 연결 판정의 사람 확정은 판정 기억(계약 §4)에.
- **DF-RL7 요약과 한 번 부르기** — 적용 보고를 계약 §2 의 요약 꼴(1,500자 안 — 처리 수 · 재결속 수 · 거절 목록 앞 20 · 품질)로도 낸다. 파생 세션 연산은 잡
  하나 + 상태 한 번으로 끝난다(§11).

### P2 — 빠른 반복(메시 번호 그대로)

- **DF-RL4 모프 기저 적용** — 계약 §8 의 기저 여럿과 변수 값으로 덱 절점을 옮기는 연산(이진은 이월 변위장 꼴 그대로 · 머리 JSON). 값이 `valid` 밖이면 거절 ·
  품질 관문은 이월 적용과 같다. **일괄** — 값 묶음 N 개로 덱 N 개를 한 잡에(세션 안 파일 또는 자식 세션 — 그쪽이 정한다). 덱 이름은 값의 지문.
- **DF-RL5 덱 설계 변수 · 일괄 덱** — 계약 §7 의 `deck_param` — 셸 섹션 두께(PID) · 재질 바꾸기(matdb) · 파트 옮기기 · 돌리기(applyfold) · 접촉 마찰 · 질량 더하기,
  그리고 지금 메시 변형 연산(offset 두께 · warpage 진폭 · bend 각 · squeeze · indent)의 칸 하나를 변수로 — 인자 스키마(단위 · 범위 — 공통 계약 C2 · C4)와 함께.
  값 묶음 N 개로 덱 N 개를 한 잡에. 무엇을 변수로 받을 수 있는지 목록을 회신에.
- **DF-RL6 평가 제출 · KPI 봉투** — 덱 묶음을 해석에 넣고(전각도 프로필 또는 그쪽이 정한 단일 낙하 · 자세 프로필) 결과를 계약 §7 의 KPI 꼴로(이름 · 단위 · 값 ·
  기준 · 판정) — 지금 `auto_result` 결과 봉투와 같은 낱말. pyKooCAE 연구(PK-RL2)가 이 길이나 KooChainRun 시나리오 가운데 무엇으로 평가할지는 둘이 정해 달라
  (겹치게 짓지 않는다).

### P3 — 결과 → 수정안의 재료

- **DF-RL8 핫스폿을 덱 번호로** — 리포트(sphere · deep)의 핫스폿을 계약 §9 꼴(덱 PID · 요소 · 자리 · 양 · 시각 · 잡 ref — 앞 N 개)로 낸다. StepForge 가 이것을 CAD
  피처에 잇고 수정안을 낸다(SF-RL10). KooD3plotReader 후처리 쪽(pyKooCAE PK-RL3)과 같은 꼴이어야 한다.

## 시험으로 보일 것

- **K1 파생** — StepForge 진리값 판(`fixtures/carryover`)의 계획 묶음으로 새 세션 — `linked_cad` · `derived_from` · 앞 세션 바이트 그대로 · `auto_changes` 에
  새 세션 한 줄.
- **K2 다시 잇기** — remesh PID 를 세그먼트 세트 · 절점 세트 · CNRB 가 가리키는 덱 — `refuse` 는 지금처럼 거절 · `geometric` 은 이어지고 보고에 거리 · 못 이은 것
  0. 허용 거리를 일부러 넘긴 줄만 거절.
- **K3 레시피** — 볼트 넷(보 + CNRB) · 접촉 둘인 덱의 덱 반쪽 레시피 · 새 볼트 파트(add)에 같은 연결이 붙는다.
- **K4 기저 · 일괄** — 기저 하나 × 다섯 값 → 덱 다섯 · 절점 번호 같음 · 뒤집힘 0 · `valid` 밖 값은 거절. 같은 값 다시 부르면 새로 0.
- **K5 토큰** — 파생 세션의 요약이 1,500자 안(실측 글자 수를 회신에).

## 순서 · 올리기

P1 먼저다(StepForge SF-RL1 · SF-RL2 와 포털 HB-RL1 · HB-RL2 와 맞물린다). DF-RL4 는 StepForge SF-RL9(기저 파일)와 꼴을 함께 정한다. 가지 · main · Drive 는 그쪽
규칙대로, 운영 반영은 다음 운영 회차에 맞춘다. 꼴을 정하면(회신) 포털이 계약을 v1 로 올린다.

## 묻는 것

1. **파생 세션의 계획 묶음 받는 자리** — 허브가 넣을 세션 파일 자리 · 이름 규칙 · 크기 상한(변위장이 크면).
2. **`geometric` 허용 거리의 기본** — 요소 크기에 대한 몫으로 할지 절대 mm 로 할지.
3. **덱 레시피의 연결 낱말** — 계약 §3 `connections[].type` 의 닫힌 집합.
4. **일괄 덱을 세션 안 파일로 둘지 자식 세션으로 둘지** — 연구 한 번에 수십 개가 생긴다.
5. **평가 길** — DF-RL6 과 pyKooCAE PK-RL2 가운데 어느 쪽이 해석 제출의 주인인지(지금 전각도는 DynaForge 사슬 · 누적 · DOE 는 KooChainRun).
