# 2026-12-23 — 「개정 따라가기」 덱 저절로 등록 · 새 세션 짓기(기본 꺼짐 · 켜는 차례)

> **지금 켜라는 글이 아니다.** 받기만 하면 전과 같다. 켜 볼 사람이 생기면 이 차례로 한다. 12-12 글 8절의 「실제 등록은 앱 창구가 착지한 뒤다」 를 대신한다.
> 결정과 까닭은 [`../cad-revision-loop/context-notes.md`](../cad-revision-loop/context-notes.md) RL-D37 · RL-D38.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 이 박스 | 그림자로 켜 보았는지(2절) | 안 켬 · 켬(상태별 수와 막힘 까닭별 수) |
| Q2 | 이 박스 | 한 줄을 눌러 등록해 보았는지(3절) | 안 함 · 등록함 · 막힘(까닭 낱말) |
| Q3 | 이 박스 | 다음 CAD 개정에서 새 세션이 섰는지(5절 — 개정이 올 때) | 아직 없음 · 섰음(볼 것 · 거절 · 새 파트 · 넣지 않은 새 파트의 수) · 막힘(까닭 낱말) |

## 1. 무엇을 하나

DynaForge 세션을 StepForge 개정에 묶어 두면, 그 세션의 해석 덱을 그 개정에 미리 등록한다. 등록돼 있어야 다음 CAD 개정이 왔을 때 StepForge 가 이월 계획을 스스로 세운다.

- **전사 공개 세션만** 등록한다(사용자 결정). 비공개 · 팀 · 부서 공개 세션은 등록하지 않고 표에 까닭을 적는다.
- 세션 주인이 포털 계정이고 StepForge 권한이 있어야 한다.
- DynaForge 세션은 고치지 않는다. StepForge 에는 덱 등록 한 건이 생기고, 같은 덱이면 새로 생기지 않는다.

## 2. 그림자로 켜기(쓰기 0)

0. (더한 날 12-24) DynaForge 를 먼저 올린다. 켠 뒤에 올리면, 그 앞에 `main_deck_ambiguous` 로 막힌 세션은 세션에 무엇인가 바뀔 때까지 다시 보지 않는다.
1. DynaForge 가 도는 노드 — `platform/.env` 의 `KOORM_AUTO_SERVICE_EMAILS` 에 게이트웨이의 DynaForge 서비스 계정 → DynaForge 재기동. 비어 있으면 0 건으로 나온다.
2. 게이트웨이 리포의 `service_tools.local.json` — `jobs.auto-pipeline.tools` 에 셋. 이미 있는 줄은 지우지 않는다.
   - `heax-kooremapper_mcp:auto_changes`
   - `heax-kooremapper_mcp:session_lineage` · `heax-step_forge:get_project_meta`(더한 날 12-23) — 앞 모델에서 파생한 세션이 공식 모델인지 설계안인지 묻는다. 빠지면 파생 세션이 나온 자리에서 읽기가 멈추고, 표 위에 어느
     도구가 막혔는지 나온다. 넣으면 그 자리부터 잇는다. 자동 파이프라인 규칙만 켤 때도 같다.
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
| `main_deck_ambiguous` | 덱 꼴 파일이 여럿인데 어느 것이 주 덱인지 모른다 | 고친 날 12-24 — DynaForge 다음 판부터는 메시를 따로 부르는 보통의 세션이면 앱이 주 덱을 일러 줘 저절로 등록된다. 그 판에서도 막히면 서로 부르지 않는 덱이 둘 이상이다. 안 쓰는 덱을 세션에서 지우면 다음 박자에 다시 본다. 수를 알려 준다 |
| `includes` · `too_big` | 인클루드가 빠졌거나 덱이 크다 | 세션에 빠진 파일을 올린다 |

## 5. 다음 개정이 오면 새 세션 짓기(더한 날 12-23)

덱이 등록된 과제에 다음 CAD 개정이 오면 StepForge 가 이월 계획을 세운다. 계획이 서면 앞 세션에서 **새 DynaForge 세션**을 짓는다. 같은 스위치 하나로 함께 켜진다.

1. 게이트웨이 `service_tools.local.json` 의 `jobs.auto-pipeline.tools` 에 더한다 — `heax-step_forge:auto_changes` · `_gateway:step_forge_carryover_to_dynaforge`(`session_lineage` 는 2절에서 넣었다 — 고친 날 12-23).
   그림자만이면 첫째 하나로 된다. 빠지면 표 위에 어느 도구가 막혔는지 나온다.
2. `click` 이면 표의 「새 세션 짓기」 줄에서 「짓기」 를 누른다. `auto` 면 저절로 짓는다 — **지금 판(current)으로 정한 개정만**이다. 초안과 대체된 옛 개정은 「막힘」 으로 남고, 필요하면 사람이 누른다.
3. 앞 세션은 바뀌지 않는다. 새 세션은 앞 세션의 주인 · 공개 범위를 물려받는다. 그래서 새 CAD 로 지은 메시를 앞 세션을 보던 사람이 모두 본다 — 그러면 안 되는 과제가 있으면 `auto` 로 올리지 않는다.
4. 「새 세션 섰음」 줄에 적힌 수를 본다 — 적용에서 거절된 줄 · 자리로 다시 이은 접촉과 구속 · 새 파트. **새 파트의 접촉은 넣지 않으니** 해석 전에 사람이 본다.
5. 「덱에 넣지 않은 새 파트」 가 있으면 **그 파트 없이 지은 덱**이다(더한 날 12-24). 닮은 옛 파트가 앞 덱에 없거나 지워져 있어 넣을 근거가 없을 때다. 새 세션은 그래도 확정으로 서므로, 넣어야 하는 파트인지 해석 전에 본다.
   DynaForge 의 다음 판부터는 이런 세션이 **초안**으로 선다(고친 날 12-24 — 앞 덱에서 일부러 지운 파트만 있으면 확정 그대로다). 초안이면 자동 해석으로 넘어가지 않으니, 넣을지 뺄지 정한 뒤 이어진다. 포털 ·
   게이트웨이를 12-24 뒤의 main 으로 받아야 이 줄이 나온다. 그 앞 판은 넣은 새 파트와 섞어 센다.

| 낱말 | 뜻 | 할 일 |
|---|---|---|
| `carryover_failed` · `carryover_blocked` | StepForge 에 쓸 계획이 없다 | StepForge 그 과제의 이월 상태를 본다 |
| `not_current` | 지금 판이 아닌 개정이다 | 그대로 두거나, 필요하면 누른다 |
| `no_source_session` | DynaForge 세션에서 온 덱이 아니다 | 사람이 직접 적용한다 |
| `deck_not_found` · `include_not_found` | 앞 세션에 그 덱이 없다 | 세션에서 파일을 지웠는지 본다 |
| `apply_failed` · `apply_stuck` | 적용이 실패했거나 하루 넘게 안 끝났다 | DynaForge 에서 새 세션을 본다 |

받을 판 — 포털 · 게이트웨이의 최신 main 이면 된다. DynaForge 는 `dist-20261222-233350Z` 뒤, StepForge 는 D-720(12-14) 뒤 판이어야 한다.

세션 · 과제 · 사람 이름과 주소는 적지 않는다. 수와 낱말만 돌려준다.
