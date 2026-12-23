# 2026-12-23 — 「개정 따라가기」 덱 저절로 등록(기본 꺼짐 · 켜는 차례)

> **지금 켜라는 글이 아니다.** 받기만 하면 전과 같다. 켜 볼 사람이 생기면 이 차례로 한다. 12-12 글 8절의 「실제 등록은 앱 창구가 착지한 뒤다」 를 대신한다.
> 결정과 까닭은 [`../cad-revision-loop/context-notes.md`](../cad-revision-loop/context-notes.md) RL-D37.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 이 박스 | 그림자로 켜 보았는지(2절) | 안 켬 · 켬(상태별 수와 막힘 까닭별 수) |
| Q2 | 이 박스 | 한 줄을 눌러 등록해 보았는지(3절) | 안 함 · 등록함 · 막힘(까닭 낱말) |

## 1. 무엇을 하나

DynaForge 세션을 StepForge 개정에 묶어 두면, 그 세션의 해석 덱을 그 개정에 미리 등록한다. 등록돼 있어야 다음 CAD 개정이 왔을 때 StepForge 가 이월 계획을 스스로 세운다.

- **전사 공개 세션만** 등록한다(사용자 결정). 비공개 · 팀 · 부서 공개 세션은 등록하지 않고 표에 까닭을 적는다.
- 세션 주인이 포털 계정이고 StepForge 권한이 있어야 한다.
- DynaForge 세션은 고치지 않는다. StepForge 에는 덱 등록 한 건이 생기고, 같은 덱이면 새로 생기지 않는다.

## 2. 그림자로 켜기(쓰기 0)

1. DynaForge 가 도는 노드 — `platform/.env` 의 `KOORM_AUTO_SERVICE_EMAILS` 에 게이트웨이의 DynaForge 서비스 계정 → DynaForge 재기동. 비어 있으면 0 건으로 나온다.
2. 게이트웨이 리포의 `service_tools.local.json` — `jobs.auto-pipeline.tools` 에 `heax-kooremapper_mcp:auto_changes`. 이미 있는 줄은 지우지 않는다.
3. 포털 `infra/.env` — `AUTO_PIPELINE_ENABLED=1` · `AUTO_PIPELINE_REVISION_FOLLOW=shadow` → 포털 재기동.
4. 포털 절차 › 자동 「개정 따라가기」 표 — 「등록할 수 있음」 과 「막힘」 의 수를 본다. 이 화면은 `feat:auto-pipeline` 권한이 있는 사람만 본다.

`AUTO_PIPELINE_ENABLED=1` 은 자동 파이프라인 엔진 전체를 켠다. 켜 둔 규칙이 있으면 그 규칙도 함께 돈다 — 먼저 규칙 목록을 본다.

## 3. 한 줄 눌러 보기, 그다음 저절로

1. 2절의 `tools` 에 `_gateway:dynaforge_deck_to_step_forge` 를 더한다. 이것이 없으면 표 위에 「덱 등록이 이 박스의 설정에서 막혔다」 가 나온다.
2. 게이트웨이의 StepForge 단언(`STEPFORGE_SSO_SECRET`)은 11-09 core-link 에서 넣은 그 값을 쓴다. 새로 넣을 것은 없다.
3. 스위치를 `click` 으로 바꾸고 포털을 재기동한 뒤, 표에서 전사 공개 세션 한 줄의 「등록」 을 누른다. 다음 박자에 「등록함」 이 된다.
4. StepForge 그 과제의 덱 목록에 그 덱이 있는지 본다. 맞으면 `auto` 로 바꾼다.

끄기 — `AUTO_PIPELINE_REVISION_FOLLOW=off` 와 포털 재기동. 이미 등록한 덱은 그대로 남는다.

## 4. 막힘 까닭

| 낱말 | 뜻 | 할 일 |
|---|---|---|
| `private_session` · `not_company_wide` | 전사 공개가 아니다 | 그대로 둔다. 필요하면 주인이 직접 등록한다 |
| `owner_unknown` | 세션 주인을 못 읽었다 | 2절 1번을 본다 |
| `owner_not_in_portal` · `owner_no_step_forge` | 주인이 포털 계정이 아니거나 StepForge 권한이 없다 | 권한을 주면 여섯 시간 안에 다시 본다(`auto`) |
| `main_deck_ambiguous` | 덱 꼴 파일이 여럿이라 주 덱을 모른다 | 수만 알려 준다 — 많으면 dev 가 앱에 청한다 |
| `includes` · `too_big` | 인클루드가 빠졌거나 덱이 크다 | 세션에 빠진 파일을 올린다 |

세션 · 과제 · 사람 이름과 주소는 적지 않는다. 수와 낱말만 돌려준다.
