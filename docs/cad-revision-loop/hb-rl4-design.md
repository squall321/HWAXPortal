# HB-RL4 설계 — 후보 → 설계안 → 이월 → DynaForge 덱 → 해석 → 연구 원장

2026-12-23. 결정 RL-D41 · RL-D42. **지음 12-23** — 게이트웨이 `design_chain.py`(장부 · 걸음)와 `gateway.py`(도구 둘 · 배선)(`e04cdae` · `fb38c0f`), 에이전트 서버 확인 카드(`a5310f7`),
포털 `backend/app/autopipe/engine.py`(설계안 막이, `60e8e4de`). 실제 앱 셋을 이은 한 바퀴는 12-24 에 dev 사본으로 돌렸다(합성 CAD · 해석 제출만 흉내 — RL-D43 · 게이트웨이 `d4d8906` · `1604066`).

## 1. 왜

연구(pyKooCAE)가 후보 값을 내고, StepForge 가 그 값으로 CAD 를 고쳐 설계안을 짓고 이월을 걸고, DynaForge 가 이월을 적용해 덱을 짓는다. 세 앱 사이를 잇는 자리가 비어 있다. LLM 이 손으로 이으면
후보 하나에 도구를 여섯 번 넘게 부르고, 스무 후보면 id 를 옮겨 적다 틀린다. 허브가 표 하나로 잇는다.

pyKooCAE 의 평가기 둘(`dynaforge_kcr` · `kmm_recipe_kcr`)은 `morph_basis` · `deck_param` 만 받는다. 평가기 없는 연구는 `cad_op` 변수도 받으므로, 허브가 ask 와 tell 사이를 맡으면 **지금 있는 부품만으로** 돈다.

## 2. 도구 둘 (사람 신원만)

| 도구 | 하는 일 | 판정 |
|---|---|---|
| `design_candidates_to_decks` | 후보 → 설계안 과제(StepForge `variant_batch`) → 이월 계획 → DynaForge 파생 세션 → (덱 변수가 있으면 `deck_variants` · `promote_variant`) | 쓰기 · 여러 번 불러도 같다 |
| `design_decks_evaluate` | 지은 덱을 전각도 낙하로 내고(`auto_check` · `auto_submit`) KPI 를 거둬 연구 원장에 적는다(`study_tell`) | 쓰기 |

- 웹 챗은 두 도구 모두 **시작할 때** 확인 카드를 낸다. `chain_id` 와 보기 칸(`view` · `cursor` · `wait_s`)만 준 부름은 진행 보기라 카드가 없다. 연구의 걸음 `study_tick` 도 잡을 내므로 카드 대상이다.
- 읽기 전용 토큰은 부르지 못한다. 이 판정을 짓다가 서버끼리 옮기는 다른 로컬 쓰기 도구도 읽기 전용 토큰에 열려 있던 것을 함께 막았다(`fb38c0f`).

- 서비스 신원은 받지 않는다. 설계안 파생은 앞 세션 주인의 일이고, 자동 사슬(W1 · W2)은 개정만 따라간다.
- 이름은 심의 좌석의 자유 조회 접두에 걸리지 않는다(D-18).

### 2.1 시작하는 법 셋

1. `project_id` · `space` · `candidates[{values, id?}]` — 사람이나 LLM 이 고른 값.
2. `project_id` · `space` · `study_dir` · `n` — `study_ask` 로 받은 후보. 연구의 `cad_op` 변수는 이름이 설계 공간의 변수와 같아야 한다. `deck_param` 변수는 그 정의 그대로 DynaForge 가 짓는다.
3. `project_id` · `space` · `study_dir` · `confirm`(`best` 나 후보 id) — 모프 기저로 고른 값을 CAD 로 한 번 다시 지어 확인한다. 기저의 비선형도를 막는 자리가 없으므로(계약 §8) 이 확인이 마지막 문이다.
   다시 지은 덱의 sha256 이 연구가 푼 덱(`study_result` 의 `deck_sha256`)과 같으면 `same_deck: true` 이고 해석을 다시 권하지 않는다 — 연구의 KPI 가 곧 그 CAD 의 값이다. 다르면 풀어서 견준다. 연구가 지문을 남기지 않았으면 칸이 없다(RL-D44).

그 뒤로는 `chain_id` 하나로 잇는다. 같은 인자로 다시 시작하면 같은 사슬을 돌려준다(사슬 id 는 주인 · 과제 · 공간 판 · 덱 · 후보의 지문).

### 2.2 짓기 전에 막는 것

은퇴한 공간 · 산 덱이 둘 이상인데 고르지 않음 · 공간이 정한 덱과 다른 `deck_id` · DynaForge 세션에서 오지 않은 덱 · 부르는 사람이 앞 세션의 주인이 아님 · 평가기가 있는 연구(`study_tick` 이 돌린다) ·
ask 길의 `morph_basis` · KMM 레시피 변수(owner `pykoocae`) · 후보 50 넘음 · 범위 밖 값. 하나라도 걸리면 설계안을 하나도 짓지 않는다.

## 3. 표

후보 id 는 모든 변수의 지문, 설계안 id 는 `cad_op` 변수만의 지문이다(계약 §7). 덱 변수만 다른 후보들은 설계안 하나를 나눠 쓴다.

```
사슬 ── 후보(id · 값 · 설계안 id · 덱) ──┐
     └─ 설계안(id · 과제 · plan_key · 세션 · 덱 sha256 · 질량 차) ◄┘
     └─ 해석(덱 · profile · 캠페인 · run_ref · KPI)
```

설계안 상태 — `queued`(짓기를 기다림) → `carry`(이월을 기다림) → `planned`(계획이 섬) → `applying`(DynaForge 가 적용 중) → `ready` · `draft`(사람이 볼 줄이 남음) · `failed`.
후보는 덱 변수가 있으면 `sweep`(후보 덱 짓기) → `flatten`(펼치기)을 더 지난다.

`failed` 에는 까닭 갈래가 붙는다 — `design`(그 값으로 형상이나 덱이 서지 않음) · `system`(디스크 · 연결 · 권한). **`design` 만 연구에 실패로 적는다.** 체계 고장을 적으면 최적화기가 멀쩡한 값을 피한다.

## 4. 걸음

- 한 번 부르면 할 수 있는 데까지 민다. 파생은 한 번에 둘 · 동시에 넷까지다(묶음 바이트를 게이트웨이가 옮긴다).
- 긴 걸음은 뒤에서 돈다. 부른 쪽은 `wait_s`(기본 20 · 위끝 50초)만 기다리고 지금 표를 받는다. 다 되면 먼저 답한다. 걸음마다 표를 저장하므로 게이트웨이가 재기동해도 다음 부름이 잇는다. 뒤에서 도는 걸음은
  한 번에 끝난다 — 아무도 부르지 않으면 다음 걸음은 가지 않는다. 걸음이 통째로 멈추면 까닭이 답의 `stopped` 에 남는다.
- 파생은 W2 와 같은 함수다 — 계획 묶음을 받아 지문을 맞추고 `POST /sessions/{앞}/derive`(`rebind=geometric`, `linked_cad` 는 설계안 과제). 신원만 사람이다.
- 덱의 변수 짓기는 잡이 실패(rc 1)여도 후보마다의 `state` 를 읽는다(계약 §8).
- **실패의 갈래** — StepForge `variant_batch_result` 의 줄에 `fault` 칸이 있으면 그것을 쓴다. 없으면 `refused` · `disk_low` · `baseline_mismatch` 는 `system`, `failed` 는 까닭 글이 형상이 안 섰다는 꼴일 때만 `design` 이고(왕복 확인이 어긋난 것은 `system` — StepForge D-736 의 뜻) 모르면
  `system` 이다. 모르는 실패를 저절로 원장에 적지 않으려는 것이다. 사람은 `tell_failed` 로 적을 수 있다.
- **SmartTwin 의 답은 한 겹 더 싸여 있다** — `{tool, ok, exit_code, stdout, stderr, result: <그 도구의 JSON>, …}` 이고 실패도 오류 표지 없이 온다. 안쪽 `result` 를 꺼내 읽고, 시간 초과 · ssh 끊김(255)은 결과를 모르는 실패로, 나머지는 거절로 본다.
- 결과를 모르는 실패(연결 · 5xx)는 줄을 고치지 않고 다음 부름에 다시 한다. 같은 자리에서 다섯 번이면 `system` 실패다. 사람은 `retry_failed` 로 다시 연다.

## 5. 해석과 원장

- `design_decks_evaluate` 는 처음에 `profile` 이 필요하다. `profile` 없이 부르면 새로 내지 않고 이미 낸 것만 거둔다. 한 번에 낼 해석 수는 기본 4 · 위끝 20 이다 — 후보 하나가 26 이나 162 방향의 해석이다. 남은 수를 답이 말한다.
- 같은 덱 · profile · 캠페인은 한 번만 낸다. `draft` 덱은 `include_draft` 를 줄 때만 낸다.
- (12-26) `auto_check` 의 막힘이 `human_input` 뿐인 후보는 `wait_person`(후보 · 세션 · 까닭, 앞 10 · 전체 수 `wait_person_total`)에 남기고 다음 후보를 낸다. 한도와 `left` 에 세지 않는다. 다른 막힘(박스 · 권한)이 하나라도 있으면 거기서 멈춘다. DynaForge 12-26 저녁 판의 부착 검토가 후보마다 다르게 걸리기 때문이다(RL-D48).
- KPI 는 `auto_result.kpis`(캠페인 기준을 준 실행만)에 StepForge 의 질량 차를 `mass_delta_g` 로 더한 것이다. 캠페인이 없으면 KPI 가 비므로 연구에 적지 않고 그렇다고 말한다.
- 코어 시간은 DynaForge 가 주지 않는다 — `core_h_from: unknown` 으로 적는다(0 이 아니라 모름).
- `study_tell` 한 번의 인자는 90,000바이트에서 나눈다. SmartTwin MCP 가 인자를 환경변수로도 넘겨 128 KiB 를 넘으면 서버 오류로 끝난다.
- 확인 길(`confirm`)은 원장에 적지 않는다. 같은 후보 id 의 끝난 평가가 이미 있다. 대신 두 값을 나란히 보인다.

## 6. 설계안이 공식 모델을 덮지 않게 — 포털

파생된 설계안 세션은 앞 세션의 `task_key` · `dev_rev` 를 물려받아 DynaForge `auto_changes` 에 오른다. 자동 파이프라인이 켜져 있으면 설계안 덱이 그 (과제, 차수)의 공식 입력을 덮고 해석을 낸다.
그래서 포털은 `lineage` 가 있는 세션(파생)마다 공식 모델인지 묻고, 아니면 넘기지 않는다. 규칙(과제 · 차수의 입력)과 「개정 따라가기」 의 덱 등록 둘 다 같은 막이를 지난다 — 등록까지 막지 않으면 설계안 덱이
공식 CAD 개정에 등록된다.

| 까닭 | 어떻게 아나 |
|---|---|
| `deck_variant` | DynaForge `session_lineage` 의 `summary` 가 없다 — 이월 적용이 아니라 덱만 바꾼 일괄 후보를 올린 세션이다 |
| `cad_variant` | 묶인 CAD 과제의 StepForge `get_project_meta` 에 `variant.variant_of` 가 있고, 개정으로 올리지(`revision.decided`) 않았다 |
| `no_cad` | 묶인 CAD 가 없다 |
| `session_unreadable` · `cad_unreadable` | 앱이 그 세션 · 과제를 모른다(지웠다) |

- 개정으로 올린 설계안(`set_revision`)은 공식 모델이라 넘긴다. 다만 **설계안으로 걸러진 뒤에 올리면** DynaForge 세션이 다시 바뀔 때에야 넘어간다 — 올린 뒤 그 세션을 한 번 저장하면 된다.
- 묻지 못하면 짐작하지 않는다. 연결 · 권한 · 허용 목록 · 도구 없음은 모두 **커서를 멈추고** 원천 앱 줄에 까닭을 적는다. 다음 박자가 같은 자리부터 다시 묻는다. 그래서 파생 세션이 하나라도 있는 박스는 허용 목록에
  `heax-kooremapper_mcp:session_lineage` 와 `heax-step_forge:get_project_meta` 가 있어야 한다(받은 편지함 2026-12-23-revision-follow 2절).
- 덱만 바꾼 후보인지는 DynaForge `auto_changes` 의 `lineage.kind`(`carryover` · `variant`)로 가른다. 칸이 없는 옛 파생은 「이월 요약이 없다」 로 가른다(12-24 · RL-D44).

## 7. 남는 것

밖에서 지은 덱을 받는 연구를 잇는 일이 남았다. pyKooCAE 의 평가기 `ready_deck_kcr` 는 섰다(전처리 v146 부터 · dev 헤드와 Drive 에 12-24 — 예는 그 리포 `docs/design_study_20261212/ready_deck_example.md`). 이으면 전각도가 아닌 시나리오도
클러스터에서 연구가 직접 돌린다. 허브의 차례는 `study_tick` → `study_status(view=full)` 의 `waiting.candidates` → 덱 짓기(지금 사슬 그대로) → 클러스터에 놓기 → `study deck` → `study_tick` 이다.

덱 바이트를 클러스터로 옮기는 길은 섰다(12-24 — 게이트웨이 `artifact_to_cluster_input` 의 안쪽 함수를 그대로 쓴다 · RL-D46). 남은 것은 MCP 도구 `study_deck` 하나다(전처리 v146 은 12-24 에 배포됐다 — 운영 설치는 사람 몫).

허브가 지킬 것 —
- 답의 `skipped` 를 본다. 틀린 줄이 있어도 끝 코드는 0 이다.
- `failed` 는 그 값으로 형상 · 덱이 서지 않을 때만 보낸다. 평가 예산 한 칸을 쓴다. `system` 실패는 보내지 않는다(4절의 갈래 그대로).
- 덱은 인클루드를 펼쳐서 주고, 그 후보의 평가가 원장에 들 때까지 고치거나 지우지 않는다.
- 후보와 덱의 짝은 허브 책임이다. 그쪽은 sha256 만 견준다.
- 질량 목적 · 제약은 `mass_g` 나 `mass_g_part<N>` 이다. `mass_delta_g`(StepForge 값)는 이 평가기의 KPI 이름이 아니라 연구 만들기에서 거절된다.
