# HB-RL2 — 자동 개정 이월 사슬(허브 몫) 설계(2026-12-12)

> 계약 [contract.md](contract.md) v1.1 §5 의 허브 몫을 짓기 전에 굳힌 설계다. 앱 창구의 이름 · 경로가 정해지면(아래 4절) 이 설계대로 짓는다. 결정 기록 RL-D18.

## 1. 무엇을

새 CAD 개정이 오면 **사람 · LLM 호출 없이** 앞 판의 DynaForge 모델에서 새 모델(파생 세션)이 서게 한다. 그 뒤 새 세션은 DynaForge `auto_changes` 에 나와 지금
자동 파이프라인의 해석 규칙(전각도 등)이 그대로 돈다 — 그 단계는 이미 있다.

회신으로 정해진 것 — StepForge 는 새 판이 앞 판을 대체하고 파싱이 끝나면 **앞 판에 등록된 덱마다 이월을 스스로 건다**(SF-RL2 · 기본 켬). DynaForge 는 계획 묶음을
**파생 연산 한 번**으로 받아 새 세션을 짓고 적용한다(DF-RL1). 그래서 허브가 할 일은 둘뿐이다.

| 감시 | 언제 | 하는 일 |
|---|---|---|
| W1 덱 등록 | DynaForge 세션이 StepForge 개정에 묶였고(`auto_changes` 줄의 `links.step_forge` — 이미 있다) 해석에 넣을 덱이 갖춰졌다(준비 키 `deck_ready` — 파생 세션이면 `final` 도) | 그 덱(+ 인클루드)을 StepForge 의 그 개정에 덱으로 등록한다(HB-RL1b `dynaforge_deck_to_step_forge` 의 같은 셈 — 닫힘은 바이트를 끝까지 · 변형 인클루드는 `blocked` · 같은 sha256 이면 StepForge 가 reused) |
| W2 계획 넘기기 | StepForge 가 새 개정의 이월 계획을 다 지었다 | 계획 묶음을 DynaForge 파생 연산에 넘긴다(앞 세션 · 새 `linked_cad` · dev_rev) |

W1 은 미리 해 둔다 — 새 판이 오기 **전에** 덱이 등록돼 있어야 StepForge 가 스스로 이월을 건다(SF-RL2 는 등록된 덱만 본다).

## 2. 자리 — 자동 파이프라인 안의 새 감시 둘

- 포털 `backend/app/autopipe` 의 같은 박자(틱)에서 돈다. 원천을 읽는 커서(`auto_changes`) · 서비스 신원(`system:auto-pipeline`) · 그림자 모드 · 한 번 눌러 · 자동 · 기본 꺼짐 ·
  update-all 의 박자 접기(AP-26)를 그대로 쓴다. 해석 규칙(`auto_*` 단계)과 따로 둔다 — 이 사슬은 해석이 아니라 모델을 짓는 일이고, 파일을 옮기는 단계가 있어 `auto_*`
  계약(JSON 만 오간다)에 안 맞는다.
- 스위치 하나 — `AUTO_PIPELINE_REVISION_FOLLOW` = `off`(기본) | `shadow`(무엇을 할지만 원장에 · 쓰기 0) | `click`(화면의 한 번 눌러) | `auto`.
- 원장 — 자동 파이프라인 저장소에 표 하나 `revision_follow`(열쇠 = (앞 세션 id, 새 StepForge 과제 id)) — 덱 id · plan_key · 파생 세션 id · 상태 · 단계별 시각 · 마지막 까닭.

## 3. 상태

```text
W1:  would_register → queued → registered | reused(이미 같은 바이트) | blocked | failed      (12-23 지은 꼴)
W2:  waiting → would_derive → queued → applying → derived | derived_draft | failed | blocked      (12-23 지은 꼴)
```

- `blocked` — 사람이 할 일이 있을 때만(권한 · 서비스 계정 미설정 · 크기 413). review 가 남은 것은 막힘이 아니다 — DynaForge 가 초안 세션(`derived_from.state = draft`)을 세우고
  자동 파이프라인 계약 v1.2 의 `final` 키로 규칙이 기다릴지 고른다.
- 같은 (앞 세션, plan_key)는 한 번만 넘긴다 — 파생 연산이 같은 열쇠면 앞 결과를 돌려주게 청한다(4절). 같은 계획을 다시 지어 plan_key 가 바뀌면 새로 넘긴다.
  plan_key 는 StepForge 빌드에 딸린다(계약 v1.3) — StepForge 자동 걸기는 사건(파싱 끝 · set_revision · 덱 등록)에서만 걸어 **재배포만으로는 다시 걸리지 않는다**(12-12 답).
  재배포 뒤 새 사건이 같은 개정을 다시 걸 때만 새 plan_key 가 서고, 그때는 한 번 더 넘겨 파생 세션이 둘 선다(계보의 머리가 원천 · RL-D20 · RL-D21).
- 실패 — 연결 · 5xx · 시간 초과는 박자마다 다시(간격을 늘려 다섯 번까지), 4xx 는 다시 하지 않고 까닭을 원장에. 까닭은 앱 낱말 그대로(자동 파이프라인 §0.3 의 머리 떼기).

## 4. 앱에 더 청할 창구(설계로 드러난 것)

| 앱 | 창구 | 왜 |
|---|---|---|
| StepForge | 덱 등록에 허브가 바이트를 넣는 REST(multipart · 주 덱 + 인클루드 상대 경로 · 단언 머리로 주체) | W1. **착지 12-14(D-720 · main `42a72dc1`) — 사람 · 서비스 단언 둘 다 처음 등록과 같은 바이트의 되살림을 받는다**(서비스로 못 하는 것은 거두기 · 목록 GET — RL-D24). 그 앞 기록 — StepForge D-720(12-12 SF-RL P1 계획)이 이 꼴 그대로 받기로 정함 — 사람 · **서비스 단언 둘 다**(D2 · `SERVICE_WORK` 에 일 하나) · OpenAPI 에 남김 · 덱 등록도 이월 걸기 자리. 허브 도구 HB-RL1b(`a090ba6` · 닫힘 규칙 `1a369f7`) — 착지 값은 SF-RL1 뒤 대조 |
| StepForge | 이월 계획이 서면 그 과제가 `auto_changes` 에 다시 나오고, 줄에 덱마다 `{deck_id, plan_key, state, review}` 를 싣기(또는 준비 키) | W2 — 과제마다 이월 상태를 박자마다 묻지 않고 지금 커서 하나로 받는다. **착지 12-14 — 칸 확정(`inputs` · `ready` 밖 · 등록 덱만 · 네 키 늘 · 끝나기 전 null — 계약 v1.4 §5)**. **StepForge 받음(12-12 답)** — 새 판 과제의 이월 계획 상태가 바뀌면 그 과제가 다시 나오고 줄에 `carryover: [{deck_id, plan_key, state, review}]`(state queued · running · done · failed · blocked)를 싣는다 · `inputs` 밖이라 입력 지문은 안 바뀐다 · 칸 자리 · 상한은 SF-RL2 착지 때. `carryover_state`(≤ 300자)는 LLM 용으로 따로 남는다 |
| DynaForge | 파생 연산의 REST 경로 · 요청 꼴 · 답 칸 | W2. 12-12 청함 · **이름 · 경로 확정 12-16** — `derive_session_from_carryover`(`POST /sessions/{id}/derive`) · 계보 읽기 `session_lineage`(`GET /sessions/{id}/lineage`). **착지 12-20** — 요청 꼴 · 거절 낱말 · 멱등은 계약 v1.8 §5 |
| DynaForge | 서비스 계정으로 부를 때의 허락(그 연산에 한해 모든 세션을 읽고 파생 · 주인은 앞 세션 그대로) **+ W1 — StepForge 개정에 묶인 세션(`links.step_forge`)의 덱 · 인클루드 파일을 서비스 신원으로 내려받기** | 자동 사슬은 서비스 신원이다. 파생은 12-12 청함 · 내려받기는 12-12 더 청함(W1 은 사람 명의 도구 HB-RL1b 와 같은 셈을 서비스 신원으로 한다 — 앱 시야 규칙은 DynaForge 가 정한다). **착지 12-20** — 둘 다 `linked_cad.project_id` 가 있는 세션에서만 |
| DynaForge | ~~`auto_changes` 줄의 `refs` 에 묶인 StepForge 과제~~ — **이미 있다**: 줄의 `links.step_forge`(= `linked_cad.project_id` — `modules/auto/services.py` `links()` · AP-28) · 준비 키 `deck_ready`(세션 입력 덱이 하나) | W1 감지는 지금 꼴로 된다(포털은 지금 `links` 를 읽지 않고 버린다 — HB-RL2 가 읽는다) |
| DynaForge | 파생 연산의 멱등 — 같은 (앞 세션, plan_key)면 앞 파생 세션을 돌려준다 | W2 를 다시 돌려도 세션이 늘지 않게. **착지 12-20** — 열쇠에 옵션 셋도 든다. 적용이 실패한 파생도 `created: false` 로 돌려주므로 성패는 `job_state` 로 읽는다 |

## 5. 신원 · 권한

- 서비스 신원 `system:auto-pipeline` 으로 부른다. 게이트웨이 박스 파일 `service_tools.local.json` 의 `jobs.auto-pipeline.tools` 에 새 도구를, StepForge `write_paths` 에 덱 등록
  경로를 더한다(단언의 주체 `s` = 그 작업). 사람 명의 경로(챗 · 개인 Claude)는 HB-RL1a 처럼 그 사람의 세션 · 과제만 닿는다.
- 쓰기는 앱이 판정한다 — 허브는 서비스 계정이 무엇을 볼 수 있는지 넓히지 않는다(앱의 서비스 계정 시야 규칙 — 자동 파이프라인 §0.2).

## 6. 화면 · 토큰

- 관리 › 자동 파이프라인 탭에 「개정 따라가기」 표 하나 — 앞 세션 · 새 개정 · 상태 · 파생 세션 · 까닭(20 줄 쪽). 그림자 모드에서는 「무엇을 했을지」.
- LLM 호출 0. 사람이 보는 알림은 상태가 `derived` · `failed` · `blocked` 로 바뀔 때만.

## 7. 받아들이기

- 가짜 앱 셋(StepForge 덱 등록 · auto_changes, DynaForge auto_changes · 파생 연산)으로 — W1 이 덱을 한 번만 등록(같은 sha256 다시 오면 건너뜀) · W2 가 계획이 서자 한 번 넘김(다시 돌려도
  세션이 안 늚) · 413 은 `blocked` · 5xx 는 다섯 번 다시 · 그림자는 쓰기 0 · 스위치 off 면 원천도 안 읽음.
- 실물 — 앱 셋이 착지한 뒤 dev 에서 E2E-1(계획 PLAN.md 5절 — 사람 · LLM 없이 새 세션 · LLM 이 보는 것 0).

## 8. 지은 것(12-12 — W1 그림자, 사용자 결정 「그림자만 미리 짓기」)

- 포털 `backend/app/autopipe/revision.py` + 엔진 `_follow_tick` — DynaForge 원천을 **따로 둔 커서**(`follow:<백엔드>`)로 읽어 W1 만 본다. 묶인 세션(`links.step_forge`)의
  덱 꼴 입력이 하나(`deck_ready`)면 `would_register`, 덱 꼴 입력이 0 이거나 여럿이면 `blocked`(`no_deck` · `main_deck_ambiguous` — 주 덱을 짐작하지 않는다). 덱이 바뀌면
  같은 줄을 고치고 사건 `deck_changed`. 쓰기 0 · LLM 0 · 원천 읽기만.
- 원장 `revision_follow`(절차 저장소 파일의 새 표 — 열쇠 (watch, session_id, sf_project)) · 창구 `GET /autopipe-api/revision-follow` · 상태 창구 `revision_follow` 칸 ·
  화면 절차 › 자동 「개정 따라가기」 표(20 줄 쪽).
- 스위치 `AUTO_PIPELINE_REVISION_FOLLOW` = off(기본) | shadow | click | auto — click · auto 는 12-23 에 W1 까지 지었다(9절).
- W1 실제 등록은 9절(12-23 · RL-D37), W2 는 10절(12-23 · RL-D38)에 지었다.
  - W1 이 믿는 `linked_cad` 는 세션 주인이 손으로도 적는 칸이다. 서비스 신원으로 그 과제에 덱을 등록하기 전에, 그 주인이 StepForge 를 쓸 수 있는 사람인지 보는 걸음을 둔다
    (StepForge 는 과제마다의 시야가 없고 앱 단위 권한이라, 막지 않으면 권한 없는 사람이 남의 과제에 덱을 넣는 길이 된다). 주인은 `GET /sessions/{id}/owner` 로 읽는다(DynaForge 12-22 판부터 · RL-D31).
- 그림자에서 드러날 것 — 인클루드가 `.k` 인 세션은 덱 꼴 입력이 여럿이라 `main_deck_ambiguous` 로 막힌다. 많으면 DynaForge 에 `auto_changes` 의 주 덱 표지(예 `ready.main_deck`
  또는 입력의 `main: true`)를 청한다 — cae00 그림자의 수를 보고 정한다(RL-D22). **12-24 에 풀렸다** — DynaForge 가 `ready.main_deck` 을 지었고(12-24 판 `2c5e0b45` 부터) W1 이 그 덱을
  등록한다(RL-D45). 칸이 없으면 전과 같이 막는다.
- 옛 초안(12-24 · RL-D44) — 사람이 판정해 같은 앞 세션에서 새 세션이 확정으로 서면, 남은 `derived_draft` 줄과 그 초안 세션의 `draft_session` 줄에 `superseded_by`(새 세션)를 읽을 때 붙인다. 원장은 고치지 않는다. 표는 「새 세션이 이음」 이다.

## 9. 지은 것(12-23 — W1 실제 등록, 사용자 결정 「전사 공개만」)

- 박자 끝에 `_follow_register` 가 원장에서 등록할 줄을 셋까지 집어 게이트웨이 도구 `dynaforge_deck_to_step_forge` 를 서비스 신원으로 부른다. click 은 화면에서 누른 줄만, auto 는 `would_register` 도 집는다.
- 넣어도 되는 세션인지는 게이트웨이가 본다(`_deck_service_gate` — 받기 전 · 넣기 바로 앞). 답의 `code` 낱말만 원장에 적는다 — 글로 판정하지 않는다.
- 막힘 낱말 — `private_session` · `not_company_wide` · `link_changed` · `draft_session` · `owner_unknown` · `owner_not_in_portal` · `owner_no_step_forge` · `deck_missing` · `includes` · `too_big` ·
  `service_refused` · `no_deck` · `main_deck_ambiguous`. 다시 하기 간격과 다시 보기는 RL-D37.
- 창구 `POST /autopipe-api/revision-follow/register` · 화면 절차 › 자동 「개정 따라가기」 표의 「등록」 · 「다시」.

## 10. 지은 것(12-23 — W2 새 세션 짓기 · RL-D38)

- 엔진 `_follow_plans_tick` 이 StepForge 원천을 따로 둔 커서(`follow:<백엔드>`)로 읽는다. 줄의 열쇠는 (`deck:<앞 판의 덱 등록 id>`, 새 개정의 과제)다. 앞 세션 id 는 넘길 때 게이트웨이가 알려 준다.
- 박자 끝 `_follow_derive` — 한 박자에 둘까지 `step_forge_carryover_to_dynaforge` 로 넘기고, 적용을 기다리는 새 세션을 열까지 `session_lineage` 로 본다. 다시 하기 간격과 다시 보기는 W1 과 같다.
- 넘기기 전의 막힘 — `carryover_failed` · `carryover_blocked`(누를 수 없음) · `not_current`(누를 수 있음) · `deck_off_place`(누를 수 있음 · 12-25 · RL-D49 — 덱이 앞 판 CAD 의 제자리에서 밀려 있다. 게이트웨이가 넘기기 바로 앞에 본다).
  `deck_off_place` 줄을 사람이 누르면 `accept_off_place` 를 싣는다. 줄의 칸 `extra.off_place` 가 그 표지이고, 새 계획이 서면 지워져 다시 묻는다.
- 넘긴 뒤의 막힘 — `plan_changed` · `no_source_session` · `link_changed` · `owner_*` 와 DynaForge 의 거절 낱말(계약 §5) 그대로. 실패 — `apply_failed` · `apply_stuck` · `derived_unreadable` · `refused`.
- 칸 `extra` — `review` · `dev_rev` · `prior_session` · `new_parts`(덱에 넣은 새 파트) · `left_out` · `left_out_names`(덱에 넣지 않은 새 파트의 수와 이름 셋까지 — 12-24 · RL-D43) · `off_place`(제자리에서 밀린 덱 파트 수 — 12-25 · RL-D49) · `applying_since` · `refused`(거절 줄) · `rebound`(자리로 다시 이은 엔티티) · `rebind_refused`.
- 게이트웨이 허용 목록에 더할 것 — `heax-step_forge:auto_changes` · `_gateway:step_forge_carryover_to_dynaforge` · `heax-kooremapper_mcp:session_lineage`.
