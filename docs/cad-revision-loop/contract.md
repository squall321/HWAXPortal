# CAD 개정 이월 · 설계 반복 — 리포 사이 계약(v1.9 · 2027-01-02)

> 정본은 이 파일이다. StepForge · DynaForge(KooRemapper) · pyKooCAE(KooChainRun · KMM) · 허브(포털 · 게이트웨이)가 같은 낱말과 꼴을 쓴다.
> 이미 있는 계약은 그대로 두고 그 위에 더한다 — StepForge `docs/REQUEST-2026-11-06-carryover.md` §10(이월 계획 판 2 — 그 꼴의 정본은 StepForge) ·
> StepForge `docs/BOUNDARY-DYNAFORGE.md`(경계 — 두 앱은 파일로만) · 포털 [../auto-pipeline/contract.md](../auto-pipeline/contract.md) v1.1 ·
> [../mcp-modernize/contract.md](../mcp-modernize/contract.md) §2(도구 계약 아홉 항목).
> 아래 꼴은 **제안**이다. 각 앱 회신으로 정하고 판(`version`)을 올린다. 배경 · 순서는 [PLAN.md](PLAN.md).
> **v1(12-12)** — 세 앱 회신을 모두 실었다 — DynaForge(kooremapper-4a · 그쪽 사용자 확인) · pyKooCAE(pykoocae-53 · 평가 주인 두 세션 합의) · StepForge(stepforge-d4 ·
> 묻는 것 여섯 + 둘째 글의 넷). 숫자 · 낱말은 각 앱의 착수 실측으로 바뀌면 다시 알리고 판을 올린다(맨 아래 판 이력).

## 0. 원칙 — 토큰을 아끼는 다섯 규칙

1. **정해진 일은 코드가 한다.** 대응 · 판정 · 메시 · 재결속 · 표본 뽑기 · 실행 · 결과 거두기는 앱 코드다. LLM 은 셋만 한다 — (가) 목표와 설계 공간을 정하고
   (나) 코드가 못 가른 판정(review)에 답하고 (다) 결과를 읽어 다음 방향을 고른다. 반복 한 바퀴마다 LLM 을 부르지 않는다.
2. **LLM 에게는 요약과 손잡이만 준다.** 요약 보기(`view="summary"`)는 1,500자 안, 목록은 한 쪽 20줄과 `next_cursor`, 파일 바이트(base64 포함)는 LLM 응답에
   싣지 않고 ref · sha256 · bytes 만 준다. 앱 사이 파일 이동은 허브가 한다(§5).
3. **자주 잇는 사슬은 한 번에 부른다.** 개정 따라가기 · 설계안 한 묶음 · 연구 한 바퀴는 도구 한 번(잡 시작)과 상태 한 번으로 끝난다.
4. **한 번 정한 것은 다시 묻지 않는다.** 사람 · LLM 의 판정을 판정 기억(§4)에 남겨, 다음 판에서 같은 상황이면 코드가 그대로 쓴다.
5. **같은 입력이면 같은 결과다.** 열쇠는 내용 지문(덱 sha256 · 형상 키 · 변수 값)이다. 같은 열쇠는 다시 계산하지 않고 앞 결과를 돌려준다(idempotent).

공통 계약 C1 ~ C9 를 지킨다. 특히 C6(읽기 · 쓰기 표지 — 바꾸는 도구는 `destructiveHint`) · C7(구조 결과 + 요약 · 큰 결과는 handle) · C8(잘랐으면 잘랐다고)이다.

## 1. 정체성과 계보

| 무엇 | 자리 | 상태 |
|---|---|---|
| CAD 개정 | StepForge 과제 하나. 앞 판은 `set_revision(supersedes=…)` | 있다 |
| 파트 계보 | StepForge `part_lineage`(신뢰 1.0 짝) · `part_history` | 있다 |
| 해석 모델 | DynaForge 세션 하나. 어느 CAD 개정의 모델인지는 `linked_cad {project_id, revision}` | 있다 |
| 세션 계보 | `derived_from {session_id, plan_key, step_forge_project, at, state}` — 이월로 지은 세션이 어느 세션에서 왔나 · `final` \| `draft`(review 가 남음) — 읽기 `session_lineage`(`GET /sessions/{id}/lineage` — 아래 v1.8) | 있다(DF-RL1 — DynaForge 12-20 판) |
| 덱 등록 | StepForge 과제(개정)마다 그 개정의 해석 덱 — `{deck_id, source: {kind: "dynaforge_session" \| "step_forge_mesh" \| "upload", session_id?, file?}, sha256, includes[], registered_at}`. 덱(주 덱 + 인클루드 닫힘)은 그 과제 폴더의 `decks/<deck_id>/`(raw/ 밖 형제 — StepForge D-720 D1 · raw/ 를 훑는 자리가 여럿이라)에 주 덱 이름 · 인클루드 상대 자리 그대로 둔다 · 같은 닫힘 지문은 한 번(다시 오면 그 등록을 돌려준다 · `reused`) · 등록 줄은 덧붙이기와 은퇴(지우기는 `destructiveHint`) · 이월 잡의 `deck` 은 raw/ 상대경로나 `deck_id` | 있다(SF-RL1 — StepForge D-720 · main `42a72dc1` · 12-14) |

- 덱 등록 REST(v1.4 — 착지 꼴) — `POST /api/projects/{project_id}/decks` multipart(`main` · `includes` · `include_paths` · `source_kind` · `session_id`) → 201 새로 ·
  200 같은 닫힘 지문(`reused`) · 400 `name_problems` · 413 `too_large`(파일마다 512 MB · 합 2 GB · 인클루드 10,000 개 — 넘으면 `include_count_at_least` · `include_limit`).
  답 `{deck_id, sha256(닫힘 지문), main_name, includes[{relpath, sha256, bytes}](닫힘 차례), bytes, registered_at, source, reused, carryover_jobs[{state, job_id?, plan_key?,
  trigger, why}]}` · 같은 경로 GET = 목록 · OpenAPI 에 보인다. 단언 머리 `X-Heax-Sso-Assertion` 하나 — 사람(클레임 e)은 쓰기 경로로, **서비스(클레임 s ·
  `system:auto-pipeline`)도 등록과 같은 바이트의 되살림을 받는다**(StepForge `deck_register:register_or_restore` — 받은 바이트의 닫힘 검사는 사람과 같다). 서비스로
  못 하는 것은 거두기 `retire_deck`(보통 쓰기 — 그 경로의 서비스 단언은 문이 거절)과 목록 GET(403)이다. 허브 몫의 인클루드 위끝은 256(게이트웨이가 받은
  파일을 넣는 요청까지 열어 둔다 — StepForge 위끝보다 낮다).
- 덱 열쇠 = **닫힘 지문**(v1.3 — StepForge D-720 SF-RL1) = sha256(JSON `{"main": {"name", "sha256"}, "includes": [{"relpath", "sha256"}…]}` — 키 차례 · 빈칸 없음 ·
  includes 는 LS-DYNA 가 읽는 차례), `deck_id` = 그 앞 12 자. 이월 계획 판 2 의 `deck.sha256`(주 덱) · `deck.includes`(목록)와 같은 재료다. CAD 열쇠 = StepForge 형상 키.
  이월 열쇠 = `report_key`(있다).
- **`plan_key` = plan.json 바이트 sha256 의 앞 12 자**(DynaForge 제안 · StepForge 받음 — plan.json 에는 시각 칸이 없고 같은 보고서 열쇠 · 판 · 빌드면 다시 짓지 않아 바이트가
  같다 · 이월 상태 · 요약 · 묶음 머리에 싣고 plan.json 안에는 싣지 않는다). StepForge 산출물 ref 의
  `<열쇠 12>`(잡 결과 폴더 열쇠)와 다르다 — 같은 열쇠로 계획을 다시 지으면 plan_key 가 바뀐다. **빌드가 plan.json(`code_build`)과 이월 열쇠에 들어 있어 StepForge 배포가
  바뀌면 같은 입력이어도 plan_key 가 바뀐다**(v1.3 — StepForge D-720 바로잡음 · 회신의 「다른 빌드가 지어도 같은 열쇠」 는 틀렸다). StepForge 자동 걸기는 사건(파싱 끝 ·
  set_revision · 덱 등록)에서만 걸어 재배포만으로는 다시 걸리지 않는다 — 재배포 뒤 새 사건이 같은 개정을 다시 걸 때만 새 plan_key 가 서고, 허브는 그것을 새 계획으로 넘긴다
  (같은 개정에 파생 세션이 둘이면 계보의 머리가 원천 — 아래). 세션 안 묶음 자리는 `carryover/<plan_key>/` 다(DynaForge 파생 연산 ·
  게이트웨이 `artifact_to_dynaforge_session` 이 같은 이름을 쓴다).
- 파생 세션의 꼴(DynaForge 결정) — 주인 · 보이기는 앞 세션 그대로(서비스 계정이 지어도 — 지은 신원은 DynaForge DB 에만 남는다) · task_key 는 앞 세션 것 · dev_rev 는 허브가 준 값
  (없으면 앞 세션 것) · 인클루드 덱은 적용 뒤 펼친 한 파일이 입력 덱(자동 낙하가 `*INCLUDE` 를 막는다)이고 원래 닫힘은 carryover 종류로 남긴다 · 같은 개정에 파생이
  여럿이면 계보의 머리(가장 늦은 `final`)가 다음 판의 원천이다.
- **계보 읽기**(v1.8 — 착지 꼴) — `session_lineage(session_id, view)` · `view` = `summary`(1,500 자 안) · `refusals` · `children`(20 줄 쪽). `head_session_id` 가 계보의 머리(가장
  늦은 `final` — 볼 수 없으면 null)이고 **다음 판의 원천은 이것으로 고른다**. 읽기 표지지만 놓친 펼침 잡이 있으면 주인 이름으로 하나 건다(멱등 · DynaForge 가 글로 밝힌 부작용).
- 사람 이메일은 앱 안에만 둔다. 계약 꼴(요약 · 봉투)에는 싣지 않는다. DynaForge 12-22 판부터 계보 응답(REST · MCP · 콘솔)에 `derived_from.by`(이메일)가 없다. 앞 판에는 있으니
  허브는 그 칸이 와도 원장 · 봉투 · 화면에 옮기지 않는다.

## 2. 바뀐 것 요약 — StepForge 가 내고 누구나 읽는다

이미 있는 이월 보고서 · 계획 판 2 를 LLM 이 읽을 크기로 접은 꼴이다(SF-RL3).

```json
{"format": "hwax-change-summary", "version": 1,
 "cad": {"old": "<과제 id>", "new": "<과제 id>"}, "deck": "<deck_id>", "plan_key": "<열쇠 12>",
 "counts": {"keep": 6, "transform": 1, "morph": 1, "remesh": 2, "delete": 1, "add": 1, "review": 1, "remembered": 0},
 "changes": [{"pid": 2, "title": "<*PART 제목>", "action": "morph", "what": "rib#1 두께 1.0 → 1.4 mm", "magnitude_mm": 0.2}],
 "review": [{"pid": 5, "why": "<한 줄>", "options": [{"action": "remesh", "evidence": "<수치 한 줄>"}, {"action": "keep", "evidence": "<수치 한 줄>"}]}],
 "quality": {"ok": true, "inverted": 0, "min_ratio": 0.8},
 "truncated": false, "next_cursor": null}
```

- `changes[].what` 은 피처 낱말(hole · fillet · chamfer · rib · boss · wall · part)과 수치로 쓴다. 면 번호 나열이 아니다. 줄은 변위가 큰 차례로 20개까지다.
- 모프 줄의 면 짝은 섰는데 옮긴 요소가 품질 관문을 못 지나면 StepForge 가 같은 레시피로 다시 지어 `remesh` 로 낸다. 그 조각도 못 지나야 `review` 다(D-728 — 앞 판은 곧바로 `review`). 면 짝이 안 선 줄은
  그대로 `review` 이고, 판정 기억(§4)이 있는 PID 는 그 판정이 앞선다.
- `review[].options` 는 3개까지, 근거는 수치 한 줄이다. `remembered` 는 판정 기억(§4)으로 정한 줄 수다.
- **거절 · 문제 목록은 낱말로 접는다** — `{낱말: {count, pids: [앞 다섯]}}`. 줄 목록은 `view="refusals"`(또는 그 앱의 상세 보기) 쪽으로 따로 준다(20 줄 + `next_cursor` ·
  한 줄 120 자). DynaForge 실측 — 거절 앞 20 줄이 1,995 자(까닭까지 3,395 자)라 1,500 자에 안 들고 접으면 893 자였다. StepForge SF-RL3 도 같은 접기를 쓰고, `changes` 가
  1,500 자를 넘으면 변위가 큰 차례로 자르고 `truncated` · 나머지 수를 단다.

## 3. 모델링 레시피 — 「같은 개념으로 다시 짓기」의 재료

레시피는 덱 PID 마다 그 파트를 **어떻게** 모델링했는가다. 두 쪽이 반씩 짓고 PID 로 합친다. CAD 반쪽(간소화 · 메시)은 StepForge(SF-RL5),
덱 반쪽(섹션 · 재질 · 접촉 · 연결)은 DynaForge(DF-RL3)가 짓는다.

```json
{"format": "hwax-modeling-recipe", "version": 1, "deck_sha256": "<64>",
 "parts": [{"pid": 4, "title": "<*PART 제목>", "role": "frame",
   "cad": {"members": ["<StepForge 경로>"], "merged": false, "deleted_class": null,
     "mesh": {"kind": "shell", "elform": 16, "size_p50_mm": 1.2, "size_range_mm": [0.8, 2.0], "layers": null, "midsurface": true, "thickness_from": "cad"},
     "simplify": {"holes_filled_below_r_mm": 0.5, "holes_kept_above_r_mm": 1.5, "fillets_squared_below_r_mm": 0.8,
                  "bosses_removed_below_h_mm": 1.0, "chamfers_removed": true, "approx": null}},
   "deck": {"secid": 4, "section": "shell", "t_mm": 0.4, "mid": 4, "mat": "MAT_024",
     "contacts": [{"id": 3, "type": "AUTOMATIC_SURFACE_TO_SURFACE", "side": "slave", "via": "part_set", "set": 10}],
     "connections": [{"type": "bolt_beam_cnrb", "count": 4, "rule": "<어떻게 지었나 한 줄>"}]}}],
 "conventions": {"pid_bands": null, "id_floor": null},
 "source": {"cad_by": "step_forge@<판>", "deck_by": "dynaforge@<판>"}}
```

- `role` — StepForge 기능 온톨로지의 역할 열일곱 + `unknown`(정본 StepForge `core/data/part_ontology.yaml` — 넓히면 판이 오르고 알린다) — `glass` · `display_panel` ·
  `frame` · `bracket` · `pcb` · `shield_can` · `tim` · `battery` · `fastener` · `cushion_adhesive` · `connector` · `ic_package` · `passive_chip` · `antenna` · `camera` ·
  `speaker_mic` · `analysis_aid` · `unknown`. 역할이 서기 전에는 DynaForge 가 새 파트 줄의 `suggestion.deck_pid`(닮은 옛 파트)를 근거로 쓰고 신뢰도와 함께 싣는다(StepForge 는
  그 칸을 그대로 둔다) — 둘 다 없으면 review.
- `mesh.kind` — `shell` · `solid` · `tshell` · `beam` · `mass` · `rigid` · `approx`. `simplify.approx` — `null` · `"box"` · `"voxel"` · 그 밖(회신으로 정한다).
- `connections[].type` — 덱 키워드 족으로 가른 열한 낱말 + `other`(DynaForge 확정) — `spotweld_beam` · `spotweld_solid` · `spotweld_constraint` · `bolt_beam_cnrb` ·
  `cnrb` · `rigid_merge` · `extra_nodes` · `tie` · `mass` · `adhesive` · `discrete` · `other`.
- 레시피는 **판째** 산다(StepForge `core/editions.py` 꼴 — 저장은 늘 새 판 · 사람이 고친 판이 정본). 새 개정은 앞 판의 레시피를 이어받고 바뀐 줄만 다시 짓는다.
- 쓰는 자리 — remesh · add 조각(StepForge) · 다시 지은 파트와 새 파트의 접촉 · 연결 붙이기(DynaForge) · 새 파트의 레시피 고르기(닮은 파트 · 같은 역할 — 근거와 신뢰도를 함께).

## 4. 판정 기억 — 한 번 정한 것은 다시 묻지 않는다

```json
{"key": {"lineage": "<StepForge 파트 계보 열쇠>", "deck_pid": 5},
 "situation": {"mapping": "1:1", "change": "faces_changed", "bucket": "<크기 구간>"},
 "decision": {"action": "remesh", "params": {}},
 "by": "human", "reason": "<한 줄>", "at": "<ISO>", "reused": 0}
```

- 다음 판에서 같은 열쇠 · 같은 상황이면 코드가 그 판정을 쓰고 요약의 `remembered` 에 센다. 상황이 다르면 다시 review 다.
- **상황 서명**(StepForge 정의) — `mapping`(`1:1` · `merged` · `split` · `new` · `gone`) × `change`(이월 처리 근거 낱말 — `identical` · `rigid` · `morph` · `faces_changed` ·
  `feature_removed` · `approx` · 파트 짝의 사람 확정은 `pair`) × `bucket`(바뀐 크기 ÷ 파트 대각선 — `<0.5%` · `0.5–2%` · `2–10%` · `≥10%` · 강체면 옮김 크기로 같은 셈).
  셋이 다 같아야 그 판정을 쓴다. 판정마다 그때의 이월 열쇠 · `by` · `reused` 를 남긴다.
- **나눈 반쪽의 힌트 `split_from`**(12-22 — StepForge D-726) — 설계안의 `split_body` 가 낳은 새 반쪽에 원래 파트의 노드 경로를 싣는다(`match_parts_across` 의 `only_b[]` · `part_history` 의
  `links[]` · `carryover_report` 의 `added[]` · 요약 글 「new part · split from <파트>」). **짝이 아니라 힌트다** — 새 반쪽은 그대로 `add` 줄이고 남은 반쪽이 원래 파트와 짝이다.
  `plan.json` 에는 없어 DynaForge 는 받지 않는다. 반쪽이 없으면 칸도 없다. 앞서 지은 이월 보고서에는 생기지 않는다(설계안을 다시 짓고 이월 잡을 다시 돌린다).
- **기억은 경로가 아니라 파트를 따른다**(StepForge D-736) — 다음 판에서 파트가 트리의 다른 자리로 옮겨 가도 그 판정을 찾아 쓴다. 후보가 여럿이거나 없으면 쓰지 않고 까닭을 말한다. 새 파트를 빼는 판정
  (`leave_out` · §6)의 상황은 `mapping: new` · `change: added` 이고 **그 두 개정 사이에만** 산다.
- `by` — `human` · `llm` · `rule`. 누가 했는지(이메일)는 앱 안의 감사 칸에만 둔다.
- 주인 — 이월 판정은 StepForge(SF-RL4), 재결속 · 연결 판정은 DynaForge(DF-RL2 · DF-RL3 — DynaForge DB 표 하나 · 판째 · 지우지 않고 은퇴 · 열쇠 = StepForge 계보
  열쇠 + 덱 PID + 상황 서명). 사람이 고치거나 은퇴시킬 수 있다.
- 경계 3-5 의 「자동으로 못 푼 쌍은 수동 확정 후 재사용(감사 흔적 포함)」 — 파트 짝 확정도 같은 기억에 든다.

## 5. 자동 개정 이월 사슬

방아쇠 — StepForge 새 과제가 앞 판을 `supersedes` 하고 파싱이 끝났다(`auto_changes` 의 `ready.parsed`). 앞 판은 `get_project_meta.revision.supersedes` 로 본다 —
v1.3 까지 적은 `refs.step_forge_supersedes` 칸은 없다(StepForge D-711 · v1.4 바로잡음).
`ready.parsed` 의 뜻(v1.4 — StepForge D-720 착지로 v1.3 의 바로잡을 것 3 해결) — 「지금 올린 STEP 으로 트리가 섰다」: pipeline 잡 · 다른 잡 안의 파싱도 참이고, 새 STEP 을
올리면 다시 파싱할 때까지 거짓이다. 준비 키는 그대로 둘(`parsed` · `current`).
StepForge 는 걸기 자리를 셋 둔다(SF-RL2 — 새 판 파싱 끝 · `set_revision` supersedes · 덱 등록) — 어느 차례로 와도 잡 하나 · 같은 입력이면 `same_input` · 앞 판을 바꾸거나
지우면 옛 자동 잡을 취소한다(`set_revision` · `delete_project` 답의 `carryover_cancelled`).

| 단계 | 하는 일 | 주인 |
|---|---|---|
| 1 | 앞 판에 묶인 DynaForge 세션을 찾는다(`linked_cad.project_id` = 앞 판) | 허브(HB-RL2) |
| 2 | 그 세션의 덱(+ 인클루드)을 StepForge 덱 등록에 옮긴다 — 같은 sha256 이 이미 있으면 건너뛴다 | 허브(HB-RL1) · StepForge(SF-RL1) |
| 3 | StepForge 이월 잡을 `build=true` 로 건다 — 덱 등록 · 판정 기억 · 레시피를 쓴다 | StepForge(SF-RL2) |
| 4 | 계획 묶음(plan · field · fragment · section)을 DynaForge **파생 연산** 한 번에 넘긴다 — REST multipart 한 요청(파일마다 512 MB · 묶음 합 2 GB, 넘으면 413 + 넘은 파일 목록). 연산 `derive_session_from_carryover`(`POST /sessions/{id}/derive` — 착지 꼴은 아래 v1.8) | 허브(HB-RL1) |
| 5 | DynaForge 가 그 자리에서 새 세션을 짓고 묶음을 `carryover/<plan_key>/`(새 파일 종류 carryover — 입력 덱으로 세지 않는다)에 흘려 두고 계획 files 로 대조한 뒤 적용 잡을 건다 — `linked_cad` = 새 판 · `derived_from` = 앞 세션 · 재결속 `geometric`(§6) | DynaForge(DF-RL1) |
| 6 | 새 세션이 DynaForge `auto_changes` 에 나오고, 포털 자동 파이프라인의 해석 규칙(전각도 등)이 그대로 돈다 | 있다(포털 · DynaForge) |

- **출력** — 바뀐 것 요약(§2) 하나와 새 세션 id 다.
- **review 가 남으면** 그 파트는 옛 메시 그대로(keep 처럼) 두고 표시한 **초안 세션**(`derived_from.state = draft`)이 선다. 사람(또는 LLM)이 판정하면 판정 기억에 남고, 그
  판정으로 다시 적용한 세션이 선다. 앞 세션은 덮지 않는다. 초안은 `auto_changes` 줄에 실리고 자동 해석 규칙을 돌릴지는 포털이 정한다 — 줄의 계보 · 초안 칸은
  자동 파이프라인 계약 v1.2 거리다.
- 덱 → StepForge 방향(단계 2)은 덱 바이트와 인클루드 상대 경로를 **글자 그대로** 옮긴다 — 적용 op 이 덱 sha256 과 relpath 글자 일치를 본다.
- **인클루드 닫힘(v1.3 — v1.2 를 바로잡음)** — 정본 규칙은 DynaForge `include_closure::read`(KooRemapper `src/parser/IncludeClosure.cpp` · `include/parser/DeckScan.h`)이고
  StepForge `core/kfile.include_closure` 가 같은 규칙으로 읽는다(두 앱이 같은 파일 목록을 보아야 계획의 `deck.includes` 대조가 선다 · LS-DYNA R16 Vol I *INCLUDE). 허브도 같다.
  - 키워드 줄은 **1열 `*` + 글자**다 — 들여 쓴 `*` 줄 · `*` 뒤가 글자가 아닌 줄은 앞 블록의 자료다(DynaForge 11-08 · 11-23 `723f6f38`).
  - 맨 `*INCLUDE` 는 이름 카드를 여러 장 받고 다음 키워드 줄이 끝낸다 · 이름은 ` +` 로 세 줄까지 잇는다(78 + 78 + 80) · 빈 줄 · `$` 주석은 건너뛴다.
  - 파일마다 첫 `*END` 에서 그 파일이 끝난다(주 덱이면 덱이 끝난다).
  - 찾기 — 주 덱 폴더 먼저(**중첩된 인클루드도 끌어온 파일의 폴더가 아니라 주 덱 폴더**), 못 찾고 이름에 경로(`/` · `\`)가 없으면 `*INCLUDE_PATH`(· `_RELATIVE`) 폴더를
    읽은 차례로(상대는 주 덱 폴더 기준). 깊이 먼저(LS-DYNA 가 읽는 차례).
  - **불완전**(두 앱 모두 거절) — 못 찾거나 못 연 이름 · 같은 파일을 다시 끌어옴(순환 · 두 번 · 주 덱 자신 — LS-DYNA 는 두 번 읽어 번호가 겹친다) · 깊이 16 위끝 ·
    맨 `*INCLUDE` 와 `*INCLUDE_PATH` 밖의 인클루드 카드(`_TRANSFORM` · `_BINARY` · `_STAMPED_*` … — 오프셋을 모른 채 읽으면 번호가 그럴듯하게 틀린다).
  - 옮기는 덱의 경로는 주 덱 폴더 기준 상대 경로이고 `..` · 절대 경로는 받지 않는다(StepForge 는 받은 덱을 주 덱 폴더를 뿌리로 다시 걸어, 받은 파일 집합이 제 닫힘과 같을
    때만 받는다).
  - 키워드 낱말은 빈칸 · 탭 · CR · LF 에서만 끊는다(DynaForge `keywordToken` — `\x0b` · `\x0c` 는 낱말 안이라 `*INCLUDE\x0b…` 는 따라가지 않는 카드다) · 파일마다
    첫 줄의 UTF-8 BOM 은 1열 판정 전에 뗀다.
  - 12-12 StepForge main 은 들여 쓴 `*` 줄도 키워드로 읽어 DynaForge 와 갈렸다. StepForge D-720(main `42a72dc1` · 12-14)이 1열 규칙 · 낱말 끊기 · BOM 을 맞춰 세 구현
    (DynaForge · StepForge · 허브)이 같아졌고, 허브는 그런 덱의 거절을 걷었다(게이트웨이 `7ad3f76` · RL-D23).
  - **닫힘은 바이트를 끝까지 훑어 센다** — DynaForge `session_files.meta.includes` 는 콘솔의 Python 훑기(`kfile_inspect`)가 앞 8,000,000 바이트만 본 값(`truncated_scan`)이고
    첫 이름만 · ` +` 이음 · `*END` 를 모른다. 닫힘으로 쓰지 않는다(허브 HB-RL1b 는 받은 바이트를 위 규칙으로 걷는다 · DynaForge 파생 연산은 C++ 닫힘으로 센다).
    v1.5 — DynaForge 12-14 큰 판(`dist-20261214-115835Z` · 그쪽 §1-25)부터 업로드 때 도는 C++ 닫힘(modelmeta `model.include_closure`)이 `meta.includes` 의 정본이고,
    출처를 `meta.includes_source` 가 말한다(`modelmeta` · 옛 바이너리이거나 modelmeta 가 실패하면 앞 8 MB 훑기 `scan`). 찾았나 · 따라가지 않은 카드는
    `meta.modelmeta.include_closure`(`names[]` — name · file · line · found · what · why · `not_followed[]` · `complete` · `depth_cut`)에 있다. 허브는 그대로 받은 바이트를
    걷는다 — `scan` 이 남는 세션 · 박스가 있고, 받은 바이트로 세면 meta 와 상관없이 받는 쪽(StepForge) 닫힘과 같은 셈이 선다.
- **상태 낱말** — `queued` · `running` · `done` · `failed` · `blocked`(사람 입력 · 권한 · 박스 문제). 실패는 단계 번호와 한 줄 까닭이다.
- 단계 2 · 4 의 파일은 LLM 을 거치지 않는다. 허브가 그 사람 신원(챗 · 개인 Claude) 또는 서비스 신원(자동 파이프라인)으로 옮긴다.
- 단계 3 의 자동 걸기(StepForge SF-RL2) — 앞 판 lineage match 와 같은 자리 · 같은 「두 번 걸지 않기」 · 기본 켬 · 끄는 배포 설정 `STEPFORGE_CORE_LINK=off`. 이월 상태 읽기
  도구(`carryover_state`)는 300 자 안.
- **간소화 CAD 를 사이에 둔 개정**(StepForge D-728 · `5316f4cb`) — 해석 덱의 바탕이 상세 CAD(A)가 아니라 그것을 간소화한 CAD(S)인 과제다. 사람이 `link_simplified_cad` 로 S 를 A 에 한 번 이어 두면, A 의 다음
  개정 B 가 설 때 StepForge 가 앞 간소화에서 읽은 규칙으로 새 간소화 CAD(S′)를 짓고, S′ 를 S 의 다음 개정으로 올린다. 그다음은 위의 자동 걸기 그대로다.
  - 덱 등록도 DynaForge `linked_cad` 도 **S 에** 둔다(A 가 아니다). 이월 줄은 S′ 과제에 나온다 — 허브 사슬(HB-RL2)은 달라지지 않는다.
  - 그다음 상세 개정 C 가 오면 앞 간소화 CAD 는 S′ 이고, 이월은 **S′ 에 등록된 덱**에서 걸린다. 허브 사슬은 새 세션의 `linked_cad` 를 S′ 로 두므로 그대로 이어진다. 손으로 등록하는 박스는 새 덱을 S′ 에 등록한다.
  - 이월 잡 · 보고서 · 계획 파일은 앞 판인 S 에 있다 — `carryover_report(S, other_project_id=S′)`(지금까지의 이월과 같은 자리).
  - 상태는 `get_project_meta(B).simplified.auto[]` 의 `state` — `queued` · `running` · `done` · `held` · `failed` · `blocked`. `held` 는 지었지만 사람이 볼 것이 있어 잇지 않은 판이라 이월이 안 걸린다. 허브는
    스스로 받아들이지 않는다(`link_simplified_cad` 는 사람의 결정이다). `done` 이어도 `revision.linked` 가 false 면 이월이 안 걸린다.
- 이월 상태의 기계 길(v1.3 · StepForge 12-12 답) — 새 판 과제의 이월 계획 상태가 바뀌면 그 과제가 StepForge `auto_changes` 에 다시 나오고 줄에
  `carryover: [{deck_id, plan_key, state, review}]`(state 는 위 상태 낱말)를 싣는다. `inputs` 밖이라 입력 지문은 안 바뀐다 — 허브 HB-RL2 W2 가 커서 하나로 받는다.
  확정(v1.4 — D-720 착지) — `inputs` · `ready` 밖 · 지금 supersedes 의 **등록 덱만** · 네 키는 늘 있고 끝나기 전에는 `plan_key` · `review` 가 null · state 는
  `queued` · `running` · `done` · `failed` · `blocked` · 이월 상태가 바뀌면 그 줄이 다시 나온다. `carryover_state` 의 막힘 까닭 낱말은 `not_parsed` · `refused` · `switch_off` ·
  `no_trigger` · `stale`. 묶인 StepForge 과제는 DynaForge `auto_changes` 줄의 `links.step_forge`(= `linked_cad.project_id`)로 이미 온다(W1).
- **덱이 앞 개정을 안 따라온 채 다음 개정이 온 때**(StepForge D-736 · `176fda66`) — 두 꼴이고 하는 일이 다르다.
  - 앞 이월의 근거가 있다 — 덱 파트 줄에 `left_behind`(얼마가 남았는지)가 서고, StepForge 가 남은 옮김까지 더한 처리를 낸다. 계획을 그대로 넘기면 된다. 더하라고 했던 새 파트가 덱에 없으면 `added[].left_behind` 로 다시 권하고,
    이미 덱에 있는 겉면이면 새 파트로 세지 않고 `already_in_deck` 이 그 덱 PID 를 댄다. 앞 이월이 늦게 끝나 근거의 내용이 바뀌면 다음 이월을 스스로 다시 건다(방아쇠 `carryover_done` — `plan_key` 가 바뀐다).
  - 근거가 없다 — 덱의 파트가 앞 판 CAD 의 그 파트를 통째로 민 자리에 있으면 `off_place` 다. **StepForge 는 말만 하고 처리는 그대로 낸다**(일부러 민 덱인지 이 판만으로는 모른다). 수는 보고서 `summary.off_place`, 요약
    (`view=summary`)은 `refusals.off_place{count, pids}`, 줄의 `why` 가 얼마나 밀렸는지 적는다. `plan.json` 에는 없다.
  - 허브 — 자동 사슬은 `off_place` 가 있으면 **넘기지 않고 `deck_off_place` 로 멈춘다**(RL-D49). 넘기면 새 CAD 와 어긋난 모델이 확정으로 선다. 사람이 보고 누르면 그대로 넘긴다. 사람이 부른 설계안 사슬은 막지 않고 답에 적는다.
- **서비스 신원으로 등록한다**(v1.4 — §1 의 단언 규칙) — 단계 2(세션 덱 → StepForge 덱 등록)는 자동 사슬이 서비스 단언으로 한다. StepForge 착지 전 허브 사슬 받아들이기
  시험이 서비스 단언으로 새 덱 201 · 자동 이월 잡 하나(행위자 `system:auto-pipeline`) · 같은 바이트 다시 200 `reused` · `same_input` 까지 봤다(RL-D24 — RL-D23 의 「처음 등록은 사람만」 을 바로잡음).
  남아 있던 DynaForge 쪽 허락은 v1.8 에서 섰다 — **서비스 계정은 `linked_cad.project_id` 가 있는 세션의 파일 목록 · 파일 하나 · inspect · 내려받기 넷을 공개 범위와
  상관없이 읽는다**(그쪽 사용자 결정 12-19). 세션 보기 · 쓰기 · 표면 · 단면은 넓히지 않았다. 묶이지 않은 세션은 그대로 안 보인다.
- **세션 주인 읽기**(DynaForge 12-22 판 `b15ca99e` · 그쪽 사용자 결정 「좁게 연다」 — 앞 판은 404 다) — `GET /api/v1/sessions/{id}/owner` → 봉투 `data` 에
  `{"session_id", "owner": {"email"}, "visibility": "company|department|team|private"}`. 자동 서비스 계정이 `linked_cad.project_id` 가 있는 세션을 읽을 때만 200 이고 그 밖은 까닭을 가르지 않는 404 다(주인 자신도). MCP · 목록 ·
  계보 · `auto_changes` 에는 없다. 허브는 **주인이 StepForge 를 쓸 수 있는지 판정하는 데만** 쓰고 이메일은 원장 · 봉투 · 화면 · 로그에 남기지 않는다. 404 는 「주인 모름」 이고 닫힌
  쪽이다(등록 · 파생하지 않는다). `visibility` 는 부른 때의 값이다(그쪽 사용자 결정). **허브는 전사 공개(`company`) 세션만 저절로 등록한다** — 비공개 · 팀 · 부서 공개와 칸이 없거나 비었거나 모르는 값인 답은 등록하지 않는다(사용자 결정 12-22 · 12-23 · RL-D32 · RL-D37). 읽을 때마다 DynaForge 가 부른 계정과 세션 id 를 로그에 남긴다.
- **파생 연산의 착지 꼴**(v1.8 — DynaForge 12-20 판 · 단계 4)
  - 꼴 둘 — ① multipart(`plan` · `files[]` · `linked_cad` JSON 글 · `dev_rev` · `name` · `rebind` · `rebind_tol` · `shared_nodes` · `new_part_contacts`) ② JSON `{bundle_session_id, bundle_file_ids, …}` —
    묶음이 이미 올라간 세션 파일을 id 로 가리킨다. MCP 도구는 ②다. 게이트웨이 `artifact_to_dynaforge_session` 의 답이 `file_ids` 와 다음 부름(`next`)을 ② 꼴로 낸다(`ce869c2`).
  - 허락 — 앞 세션의 주인, 그리고 서비스 계정은 앞 세션이 StepForge 에 묶였을 때만. 그 밖에는 404.
  - 멱등 — 열쇠는 (앞 세션, plan.json sha256, 옵션 다섯 — 12-22 판부터 `new_part_contacts` · 12-24 판부터 `new_part_velocity` 도)이다. 안 준 옵션은 기본값과 같은 열쇠다. 같으면 201 대신 200 · `created: false` 로 처음 세션을 돌려준다. **적용이 실패한 파생도 그 세션을 돌려주므로**
    허브는 `created` 가 아니라 `job_state` · 계보의 상태로 성패를 읽는다.
  - 거절 낱말 — `plan_unreadable` · `bundle_mismatch` · `bad_args` · `bad_dev_rev` · `bad_linked_cad` · `deck_include`(판 1 계획 + 인클루드 덱) · `deck_not_found` ·
    `include_not_found` · `too_large`(413 — 넘은 파일 목록) · `not_found`.
  - `linked_cad` 를 비우면 계획의 `cad.new.project_id` 로 묶는다. 허브 자동 사슬은 그래도 **늘 준다** — 묶이지 않은 새 세션은 서비스 계정이 못 읽어 다음 개정에서 끊긴다.

## 6. 재결속 정책 — DynaForge

`apply_carryover_plan` 에 옵션 넷을 더한다(DF-RL2 둘 · DF-RL3 (e) 하나 · 12-24 판 하나). 기본값은 지금 동작 그대로다(11-07 사용자 결정 — 거절하고 목록). 자동 사슬만 `geometric` 을 켠다. v1.8 — 앞의 둘은 12-20 판 · `new_part_contacts` 는 12-22 판, `new_part_velocity` 는 12-24 판에 착지했다.

| 옵션 | 값 | 뜻 |
|---|---|---|
| `rebind` | `refuse`(기본) \| `geometric` | `geometric` — 바꿔 넣거나 지우는 PID 를 가리키는 세트 · 접촉 · 구속 · 하중 · 출력을 **자리로** 다시 잇는다. 세트(세그먼트 · 요소)는 **영역 덮기** — 옛 멤버가 덮던 겉면 · 부피 안에 중심이 드는 새 멤버를 모두(개수가 바뀐다 · 겉면 투영 · 중심 거리 ≤ max(0.05 mm, 새 변 길이 p50 × 0.1) · 법선 45° 안). 절점 하나를 가리키는 카드(SPC · CNRB 대표 절점 · 이력 절점)는 새 변 길이 p50 × 1.0 안의 가장 가까운 새 절점 하나. `rebind_tol` 은 **두 기본 거리에 함께 곱하는 배수**(> 0 · 1 이 기본 — mm 값이 아니다 · v1.8 바로잡음)이고 넘은 줄만 거절하고 목록. 새로 지은 요소의 `*INITIAL_STRESS_*` 는 geometric 에서도 거절 · 목록 |
| `shared_nodes` | `refuse`(기본) \| `follow` | `follow` — transform · morph 줄에서 나눠 쓴 절점을 움직이는 쪽으로 옮기고 이웃 요소에 품질 관문(새로 뒤집힘 · `min_ratio` < 0.2 — 모서리 사면체 부피의 뒤 ÷ 앞 최솟값 · v1.8. 하나라도 걸리면 그 줄을 거절한다). remesh · delete 줄은 여전히 거절. `tie` 는 조사 뒤(P3 이후)로 미룬다 |
| `new_part_contacts` | `report`(기본) \| `inherit` | 새 파트(`added[]`)가 어느 접촉에도 안 든 채 들어가는 것을 다룬다. `report` 는 덱을 그대로 두고 물려받을 수 있는 접촉과 사람이 볼 것을 적기만 한다. `inherit` 는 닮은 옛 파트(계획 `added[].suggestion.deck_pid`)의 접촉을 새 파트에 물려준다. **닮은 옛 파트는 후보라 자동 사슬은 `inherit` 를 켜지 않는다** — 사람이 고른 뒤에만 켠다 |
| `new_part_velocity` | `report`(기본) \| `inherit` | 새 파트가 초기 속도 카드에 들지 않으면 낙하 해석에서 그 파트만 멈춘 채 풀린다. `report` 는 경고(`new_part_no_initial_velocity`)만 한다. `inherit` 는 **맞닿은 이웃 파트**(닮은 옛 파트가 아니다)의 초기 속도를 새 카드로 건다. 이웃들의 속도가 다르거나 모르면 걸지 않고 까닭을 적는다. 자동 사슬은 이것도 켜지 않는다 — 넘긴 답과 표에서 「새 파트의 접촉과 초기 속도는 사람이 확인」 이라고 말한다 |

보고에는 엔티티마다 옮긴 거리 · 못 이은 것 · 쓴 정책을 싣는다. 근거 실측(DynaForge) — 이월 예제의 다시 지은 파트에서 가장 가까운 새 절점 p95 0.42 ~ 0.69 mm(변의
0.6 ~ 0.7 배) · 겉면 투영 p50 0(형상이 바뀐 자리 1 ~ 12 % 만 0.05 mm 초과).

- **새 파트의 접촉 보고**(DynaForge 12-22 판 · 정본은 그쪽 설명서 §52.11) — `added[].contacts{like_pid, distance, covered_by_all, inherited[], inheritable[], review[{what, id, line, file,
  other, keyword, why}]}`. `report` 이거나 계획이 거절되면 `inherited` 가 비고 목록이 `inheritable` 에 있다. 조각이 없는 새 파트 줄에는 칸이 없다. 쓴 값은 `policy.new_part_contacts` 다.
  - **조각이 없는 새 파트**(계획 `added[].fragment: null` — 닮은 옛 파트가 덱에 없음 · 지워짐 · 대응을 못 가름)는 덱에 들지 않는다. 보고의 그 줄은 `result: skipped` 이고 거절로 세지 않는다. 상태는 DynaForge 12-24 판(`2c5e0b45`)부터 `draft` 다(앞 판은 `final`) — 그런 줄이 모두 앞 덱이 지운 꼴(`suggestion.removed_in_deck`)일 때만 `final` 이고 수는 `summary.left_out` 이다(그쪽 12-23 결정 · `6ab28b8b`). 까닭은
    계획 `added[].why`, 앞 덱이 지운 꼴인지는 `added[].suggestion.removed_in_deck` 이다. 허브의 답은 `new_parts`(넣은 수)와 `left_out` · `left_out_parts[{name, why}]` 로 가른다(RL-D43).
  - **빼기로 정한 새 파트**(StepForge D-736 착지 — `176fda66`) — 계획 `added[].suggestion.decided = {"action": "leave_out", "by": "human" | "llm" | "rule", "reason"}`, `fragment` 는 null 그대로이고 계획 판은 올리지 않는다. 거는 길은 `resolve_carryover_review` 에 PID 대신
    `path`(그 줄의 `added[].path`)와 `leave_out` 이다(REST 도 같다). 남기면 StepForge 가 계획을 다시 지어 `plan_key` 가 바뀐다. `decided` 는 **계획에만** 있고 보고서의 그 줄에는 `remembered{memory_id, by, action}` 가 선다(12-25 이어 봄). **`suggestion` 안에 둔다** — DynaForge 의
    계획 읽기는 `added[]` 줄의 모르는 칸을 거절해 계획 전체가 서지 않는다. DynaForge 가 확정으로 세는 것은 `by: human` 뿐이고 나머지는 `draft` 로 남는다(12-24 판). `left_out` 수에는 모두 든다.
    허브의 답은 `left_out_open`(사람이 아직 정해야 하는 수) · `left_out_proposed`(LLM · 규칙이 빼자고 한 수)를 더하고, `left_out_parts` 의 줄에 `by`(`human` · `deck` · `llm` · `rule`)를 단다 — 정할 줄이 먼저다(게이트웨이 `28d7f94`).
  - 파생 요약과 `session_lineage` 에는 새 파트가 있을 때 `contacts{inherited, review}` 수만 있다. **`report` 에서는 `inherited` 가 늘 0 이라, 물려받을 수 있는 접촉이 있는지는 보고 JSON 의
    `inheritable` 로만 안다.** 요약이 글자 상한을 넘으면 이 칸이 먼저 빠진다(`truncated`).
  - `review` 에는 접촉 밖의 것도 든다 — 닮은 옛 파트가 든 초기 속도 · 중력 · 구속 카드에 새 파트가 빠졌으면 `missing_in_card` 다. 낙하 덱이면 새 파트만 멈춰 있을 수 있다.
  - `new_part_velocity` 를 `inherit` 로 주면 보고에 `added[].velocity{inherited, from[], keyword, set, why}` 와 `policy.new_part_velocity` 가 붙는다. `report` 면 `velocity` 칸이 없고 요약 `warnings` 의 `new_part_no_initial_velocity` 로 안다.

## 7. 설계 변수 · 후보 · 평가 — 세 앱이 같은 꼴

```json
{"name": "rib_t", "owner": "step_forge", "kind": "cad_op", "target": "rib#1", "part": "<노드 경로>", "address": "<면 서명 주소>",
 "param": "thickness", "unit": "mm", "bounds": [0.8, 2.0], "baseline": 1.0, "integer": false}
```

| `kind` | 뜻 | 빠르기 |
|---|---|---|
| `cad_op` | StepForge 편집 연산의 인자 하나 — 설계안 과제로 짓고 이월로 덱에 옮긴다. 인식한 피처 칸 하나 = 설계 변수 하나 | 느리다 · 형상이 정확하다 |
| `morph_basis` | 그 `cad_op` 를 모프 기저(§8)로 바꾼 것 — 덱 절점만 옮긴다 | 빠르다 · 메시 번호 그대로 · 유효 범위 안에서만 |
| `deck_param` | 덱 칸 하나 — 셸 두께 · 재질 · 파트 옮김 · 마찰 · 질량 등(DynaForge op 또는 KMM 레시피 매개변수) | 빠르다 |

- **`owner` 낱말**(v1.8) — 그 값을 실제로 적용하는 앱이다. `step_forge`(`cad_op`) · `dynaforge`(`morph_basis` · DynaForge 가 고치는 `deck_param` — 비우면 이것) ·
  `pykoocae`(KMM 레시피 매개변수인 `deck_param` — PK-RL4). 한 덱 칸을 두 owner 가 고치는 정의는 만들지 않는다.
  - **`pykoocae` 변수의 평가기 `kmm_recipe_kcr`**(12-23 착지 · pyKooCAE `d80bd386` · Pre v145 부터) — 변수 하나가 등록된 KMM 레시피의 매개변수 하나다. 정의에 레시피 이름과 **판 번호를 꼭 적는다**
    (판 파일의 저장 해시가 다르면 거절). 변수로 쓸 수 있는 자리는 `PART_TRANSLATE` · `TRANSFORM` · `PART_EXCHANGE` · `MATERIAL_EXCHANGE` 이고, 다른 모드의 매개변수는 고정 값으로만 쓴다.
  - `dynaforge` 변수와 한 연구에 섞을 수 있다. 거는 차례는 기준 덱 → DynaForge `deck_variants` → KMM 레시피 → KCR 이다. 섞을 때 `friction` · `op` 는 연구를 만들 때 거절한다(KMM 이 덱을 다시 쓴 뒤
    값이 남았는지 확인할 자리가 없다). 두 쪽이 같은 PID 의 절점 자리 · 단면 · 재질을 고치는 정의도 그때 거절한다.

- 대상 지목 `target` 의 꼴 — 피처 주소(StepForge — `F12` · `hole#2` · `rib#1`) · `pid:<n>` · `pids:<n,…>` · `contact:id:<n>` · `contact:title:<글>` · `section:id:<n>`
  (접촉은 순번이 아니라 ID · 제목으로 — DynaForge 바로잡음).
- **v1.6 — `cad_op` 변수의 신원은 `part` + `address` 다**(StepForge D-723 · SF-RL7). `part` 는 그 파트의 노드 경로, `address` 는 면 서명 주소(StepForge
  `faceaddr.feature_address` 꼴 — 받는 쪽은 글자 그대로 넘긴다)다. `target` 의 `rib#1` · `hole#2` · `F12` 는 **보이는 이름표**라 개정을 건너면 번호가 바뀐다 — 다시 찾는 것은
  주소다. pyKooCAE 는 모르는 변수 키를 그대로 넘기므로 칸을 더해도 된다. 고르기 변수(재질 등)는 `bounds` 대신 `choices: [..]`. **`bounds` 는 안쪽으로 접어 유효숫자 6 자리로 적는다**(01-02 —
  값을 6 자리로 자른 뒤 경계와 견주므로 `-41.2345678` 같은 경계는 그 경계 값 자체가 거절된다. 최적이 경계에 있으면 `bo` 가 거기서 멈추고 다시 불러도 같은 자리다 — 포털이 가짜 평가로 돌려 확인. 받는 쪽의 고침은 아래 「경계 값 접기」). `baseline` 을 모르면 null 이 아니라 칸을 뺀다(null 은 거절). 인자 스키마에는 `unit` · `minimum` · `maximum` 을 싣는다
  (공통 계약 C2 · C4).
- 메시 번호가 바뀌는 연산(restack 층 두께 · 차수가 바뀌는 elform · map · meshfix · tetremesh · refine · convert · cnrb2solid · cnrb2spring · disconnect)은 반복 변수로 쓰지 않는다
  (DynaForge 목록).
- **CAD 편집 연산의 갈래와 차례**(StepForge 회신 — 지금 편집 연산 일곱의 장부 · 검사 열하나 · 실패 사전 · 미리 보기를 그대로 쓰고, 해석 참값 판 · 거절이 맞는 판 · 안 건드린 면
  검사로 받치지 못하면 넣지 않는다) — ① 치수로 고치기(구멍 지름 · 깊이 · 자리 · 카운터싱크 · 필렛 반경 · 모따기 크기 · 벽 · 판금 · 리브 두께 · 보스 높이 · 슬롯 길이 · 폭 ·
  구배각 — 평면 · 원통 면만 · v1.6 — 아래 `dimension` 한 종류) ② 피처 더하기(구멍 — 관통 · 막힘 · 선형 · 원형 패턴 · 경량 · 창 · 패드 — 기준 면 주소 + 그 면 평면 좌표 · 리브 · 보스 · 거싯. 비드 · 엠보싱은 조사
  뒤 될 때만) ③ 몸체 · 조립(합 · 차 · 나누기 · 대칭 · 패턴 · 파트 바꾸기 · 간격 목표로 옮기기 · 맞대 놓기 · 두께 주기 · 속 비우기는 검사로 받치는 만큼만 · 축마다 다른 축척은
  받되 「면 구성 바뀜」 으로 표시해 이월 · 기저에서는 remesh 쪽) ④ **자유 변형(FFD · RBF)은 하지 않는다** — OCC 에 기능이 없고 이웃 면 틈 · 꿰맴 실패 · 자기 교차를 검사로
  받칠 수단이 약하다. 그 몫은 메시 쪽 모프(변위장 · 모프 기저 · DynaForge 메시 변형)가 맡는다.
- **치수 연산은 한 종류 `dimension`**(v1.6 — StepForge D-723 · SF-RL7 ①) — 피처 주소(또는 면) + `param` 고르기 + `value_mm` 절대값. 지금 값은 적용 때 잰다 · 장부는 절대값이라
  같은 값이면 같은 지문이다. 변수의 `baseline` 이 잰 값과 다르면 **거절하고 잰 값을 말한다**, 비우면 잰 값으로 채우고 **그렇다고 말한다**(말없이 채우지 않는다).
  여러 인스턴스가 쓰는 정의를 고치면 그 정의를 쓰는 인스턴스가 **전부** 바뀐다(응답이 인스턴스 수를 말한다). 리브 두께는 **양쪽 대칭이 기본**(가운데 면 고정 · Δ/2 씩 —
  `side` 로 한쪽).
- **D-735 · D-736 이 더한 것**(12-25 — StepForge `176fda66`). 정본은 도구의 인자 설명이다. 도구 수는 그대로다(226).
  - 치수(`dimension` 의 `param`) — `hole.cs_angle_deg` · 드릴 끝 구멍의 `hole.depth` · `slot.width` · `slot.length` · `face.draft_deg`(평면 벽 하나를 경첩 선 둘레로) · 이어진 띠 전부의 `chamfer.size`. 각도 변수의 `unit` 은 `deg` 다.
  - 못 고치는 까닭의 낱말 — `no_entry` · `between_chamfers` 가 늘고 `draft` 는 없어졌다.
  - 피처 더하기 — `add_hole` 의 `tip_angle_deg`(드릴 끝) · `add_rib` 의 `draft_deg` · `add_window` 와 `add_pad` 의 `region` · `region_piece`(평면 영역을 윤곽으로. 답의 `feature_add.contour`).
  - 몸체 · 조립 — `boolean_primitive` 의 `cone` · `torus` · `prism` · `shell` 의 `walls: [{faces, thickness_mm}]`(면마다 두께) · `replace_part` 의 `align: "match"`(두 조립의 대응에서 자리를 찾음. 답의 `placement_from`).
  - 거절 낱말 — `contour_not_parallel` · `on_seam` · `pattern_stale` · `void_filled` · `zero_wall`. 낡음 낱말 — `form_unknown`(더 새 판이 남긴 꼴이라 짓지 않는다).
  - **답의 칸 이름 하나가 바뀌었다** — `values.op.strip` 이 `values.op.strips`(목록)다. 허브는 이 칸을 읽지 않는다.
  - 보스가 판의 양쪽에 있으면 쪽마다 하나로 센다. `boss#k` 의 번호가 바뀔 수 있다 — 변수의 신원은 번호가 아니라 `part` + `address` 다(v1.6).
- **설계안 일괄의 실패 줄 `fault`**(12-25 — D-736) — `failed` 줄에만 있고 `design`(값의 탓) · `system`(그 밖). 모르는 것은 `system` 이다. 허브는 `design` 인 후보만 나쁜 후보로 원장에 적는다 — 앱이 넘어진 것까지 적으면
  최적화가 멀쩡한 값을 피한다.
- **자리 변수**(파트 옮김 · 간격 목표 · 맞대기)는 당분간 DynaForge `deck_param` 길이다(빠른 길). CAD 의 자리 덧대기는 StepForge 물결 E(몸체 · 조립 연산과 함께)다.
  v1.7(DynaForge 12-16 답) — 지금 DynaForge 가 받는 자리 바꾸기는 강체 옮김(`applyfold`)뿐이다. 간격 목표(두 파트 사이를 정한 간격이 되게 옮김) · 맞대기(닿게 옮김)는
  `deck_variants` 첫 판에 파트 옮김과 함께 들어간다(그쪽 사용자 결정 12-14 — 두 파트 사이 거리를 재어 옮길 거리를 구한다). 칸 꼴(대상 · 상대 파트 · 방향 · 목표 간격)은
  DynaForge 가 지을 때 이 절 표에 맞춰 회신한다 — 그 전에는 간격 목표 · 맞대기 변수를 내지 않는다. v1.8 — 회신 · 착지함(아래 표의 `gap`).
- **DynaForge `deck_param` 의 `param` 낱말**(v1.8 — `deck_variants` 착지 꼴 · 정본은 DynaForge 설명서 §53)

  | `param` | 대상 | 더 주는 칸 | 뜻 · 거절 |
  |---|---|---|---|
  | `shell_t` | `pid:` · `pids:` · `section:id:` | — | `*SECTION_SHELL` 두께. 나눠 쓰는 섹션은 대상만 새 섹션 사본. 솔리드 · 두께 셸 · 요소 두께 카드는 거절 |
  | `move` | `pid:` · `pids:` | `direction` | 강체 이동(mm) |
  | `rotate` | `pid:` · `pids:` | `axis` · `pivot` | 강체 회전(도) |
  | `gap` | `pid:` · `pids:`(옮길 쪽) | `other` · `direction` | 목표 간격 ≥ 0 — **0 이 맞대기**다. direction 으로 투영한 겉면 사이를 재고, 모든 단계를 건 끝 자리에서 다시 재어 다르면 그 후보 거절. 맞닿음은 파고듦이 아니다 |
  | `friction` | `contact:id:` · `contact:title:` | — | 정지 마찰 FS 만 · 0 ≤ FS < 2. 묶는 접촉은 거절 |
  | `add_mass` | `pid:` | — | `*ELEMENT_MASS_PART` 한 장 · 이미 있으면 거절 |
  | `mat` | `pid:` · `pids:` | `choices`(번들 재질 이름) | 대상 파트만 새 재질로 |
  | `op` | (처리의 칸) | `op` · `field` · `material` | 번호가 그대로인 형상 · 초기응력 처리만(warpage · bend · squeeze · indent · wrap) |

  거는 차례 — 모프 기저 → move · rotate · gap(정의 차례) → 두께 → 재질 → op → 마찰 · 질량. 정의째 거절하는 낱말 — `variables_schema` · `target_clash` · `basis_outside_pids` ·
  `follow_refused` · `op_field_unused` · `gap_pierced` · `gap_not_facing` · `gap_surface` · `gap_shared_nodes`. 모르는 칸(title 따위)은 지나보내되 일괄 열쇠에 든다.

```json
{"candidate": {"id": "<값 지문 12>", "values": {"rib_t": 1.2}, "source": "lhs"},
 "evaluation": {"candidate": "<id>", "deck": "<deck ref>", "runs": [{"ref": "<런 ref>", "state": "done", "job": "<잡 번호>", "doe": 1}],
   "kpis": {"max_vm_pid4": {"value": 312.0, "unit": "MPa", "criterion": {"op": "<=", "value": 350}, "verdict": "pass"}},
   "status": "done", "why": null, "cost": {"core_h": 1.2}, "repro": {"deck": {}, "kcr": {}, "core_h_from": "sacct"}}}
```

- `source` — `lhs` · `sobol` · `grid` · `bo` · `cmaes` · `llm` · `human`. `status` — `done` · `failed`(까닭 한 줄 — 실패한 평가도 남긴다).
- **평가의 재현 칸**(v1.8 — pyKooCAE PK-RL2 이름 그대로 받음) — `repro.deck{builder, fingerprint, candidate_id, fingerprint_is_id, batch_key, sha256, bytes, state, base_sha256,
  binary_sha256}` · `repro.kcr{campaign, scenario_sha256, runner_config_sha256, jobs}` · `repro.core_h_from`. `cost.core_h` 는 sacct CPUTimeRAW 다. 연구 원장의 `deck` 은 후보 덱의
  **절대 경로**라 클러스터 안에서만 뜻이 있다 — 원장에는 그대로 두고, 허브 · MCP 요약에는 경로 대신 `repro.deck.sha256` 과 `candidate` 를 싣는다. `runs[].ref` 도 폴더면 같다.
  경로가 드는 칸이 셋 더 있다 — `repro.deck.report`(덱 보고 파일) · `repro.deck.dynaforge.report`(섞은 연구의 앞 단계 보고 파일) · `repro.kcr.campaign`(캠페인 폴더). 요약에서는 이 셋도 뺀다.
  `study_status(view=full)` 은 평가기 설정의 덱 경로를 싣는다.
- **레시피로 지은 덱의 재현 칸**(12-23 — PK-RL4) — `repro.deck.builder` 는 `deck_variants` · `kmm_recipe` · `deck_variants+kmm_recipe` 다. 레시피가 들면 `repro.deck.recipe{name, version, sha256, rc}`
  가 있고, 섞은 연구면 앞 단계 값이 `repro.deck.dynaforge{fingerprint, batch_key, sha256, binary_sha256, report}` 에 있다. `repro.deck.state` 는 `built` · `existing` · `refused`(값이 맞지 않음) ·
  `failed`(KMM 이 실패했거나 값이 덱에 실리지 않음)다. 섞은 연구에서 앞 단계가 거절하면 `refused` 이고 `fingerprint` 는 null, `recipe` · `batch_key` 는 없다. 실행 파일이 아니라 명령
  목록(SIF 감싸개)으로 부르면 `binary_sha256` 은 null 이다.
- **런의 출처**(12-23 — PK-RL6) — `runs[].provenance_sha256` 은 KCR 런 기록의 해시다. 칸은 늘 있고 기록이 없으면 null 이다.
- **못 읽은 값과 빈 칸**(12-22 pyKooCAE 대조 · 12-23 PK-RL6 으로 바뀜) — sacct 를 못 읽은 잡은 어림으로 센다. `core_h_from` 의 낱말은 믿을 차례대로 `sacct`(잰 값) · `est:wall`(그 런의 벽시계 ×
  코어) · `est:median`(같은 연구에서 끝난 런의 중앙값) · `unknown` 이다. 섞이면 `sacct(1/2 잡)+est:wall(1/2 잡)` 처럼 이어 적는다. 어림이 섞인 평가에만 `repro.core_h_est`(어림 몫)가 있다.
  - 어림도 코어 시간 예산을 줄인다. 요약은 어림이 섞였다고 말한다.
  - `unknown` 만이면 `cost.core_h` 가 0 인데 「안 썼다」 가 아니라 「못 읽었다」 이고 그 몫은 예산에서 빠진다. 요약은 0 대신 모름으로 적는다.
  - 덱이 거절된 평가는 `deck` null · `runs` 빈 목록 · `core_h_from` 없음이다. 잡을 내지 못한 런은 `job` 이 null 일 수 있다.
  - **실패한 평가도 `runs` 가 비지 않을 수 있다** — 잡을 낸 뒤 시간 초과로 접은 평가는 쓴 만큼 예산에서 빼려고 런을 남긴다. 그 런의 `state` 는 아직 `running` 일 수 있다.
- 이름은 `[a-z0-9_]{1,40}` 이다. 단위는 덱 단위계 그대로 적는다 — mm-t-s 는 mm · t · **s** · N · MPa(ms 는 g-mm-ms 의 시간이다 — DynaForge 바로잡음). 후보 id 는 값의
  지문 12 자라 같은 값이면 같은 후보다.
- **후보 id 와 설계안 id 는 같은 셈이다**(v1.6) — sha256(JSON `[[이름, 값], …]` — 이름 차례 · 구분자 `,` `:` 빈칸 없음 · 한글 그대로) 앞 12 자. 값은 먼저 정규화한다
  (pyKooCAE `Runner/StudyLedger.py` `normalize_values` — 정수 변수는 floor(x + 0.5) 뒤 경계 안이어야 한다 · 실수는 유효숫자 6자리(`%.6g`)로 자른 값을 파이썬 float 의 글
  (repr — `5.0` · `1e-07`)로 적는다 · −0.0 은 0.0 · 경계 밖 오차가 1e-9 × max(1, |hi − lo|) 안이면 경계로 자르고 그 밖이면 거절 · 고르기는 고르기 목록 쪽 원소(1.0 을 줘도 목록의 1)). StepForge
  설계안 id 는 그 후보의 `cad_op` 변수만으로 같은 셈을 한다 — 빌드는 열쇠에 넣지 않는다(재배포가 형상을 다시 짓지 않게).
- **경계 값 접기**(v1.9 — pyKooCAE A350 · 01-02 · 짓기 전 · 그쪽 사용자의 승인 뒤) — 받은 값이 경계 안(1e-9 × max(1, |hi − lo|) 여유 포함)인데 6 자리로 자른 값이 그 여유 밖으로 나가면, 거절하지 않고 **경계 안쪽에서 가장
  가까운 6 자리 값**으로 접는다. 받은 값이 경계 밖이면 지금처럼 거절한다. 경계와 정의는 바꾸지 않으므로 연구 id 도, 지금 받는 값의 후보 id 도 그대로다. 벡터 — `9.424777961`(위 경계) → `9.42477` · `1.8518517`(아래) → `1.85186` ·
  `-41.2345678`(아래) → `-41.2345` · `-12.3456123`(위) → `-12.3457` · `-12.3456789`(위) → `-12.3457`(자른 값이 이미 안이라 접지 않는다) · `0.99999951`(위) → `0.999999` · `100000.4`(아래) → `100001.0`. 경계 안에 6 자리 값이 하나도 없을 만큼 좁으면(`[1.23456711, 1.23456719]`) 접을 곳이 없어 거절한다 —
  그런 변수는 연구를 만들 때 말한다. 접은 값은 다시 넣어도 그대로라, 셈의 사본(StepForge `core/design_space.py` · 게이트웨이 `design_chain.py` · DynaForge `DeckVariants.cpp`)이 아직 옛것이어도 후보 id 가 어긋나지 않는다.
  사본은 정본이 선 뒤 각자의 다음 판에서 맞춘다 — 그 전에는 사람이 긴 끝값을 직접 적을 때만 거절된다.
- **섞인 연구에서는 두 id 가 다르다**(v1.6 — StepForge 청) — `cad_op` 와 `deck_param` 이 함께 있는 연구는 설계안 id(`cad_op` 만) ≠ 후보 id(모든 변수)다. 같은 설계안을
  여러 후보가 나눠 쓴다(덱 변수만 다른 후보들). **허브가 후보 id → 설계안 id(그리고 그 설계안의 덱 ref)를 잇는 표를 쥔다**(HB-RL4 — 게이트웨이 `design_candidates_to_decks` 의 사슬, 12-23 착지).
- 고정값 시험 벡터 — pyKooCAE `tests/test_study_candidate_id_contract.py`(main `808e8862` — 세 벡터: `5.0` · `1e-07` · 1234567 → 1234570.0 · −0.0 · 정수 ±2.5 · 고르기 1.0 → 1 ·
  경계 자름)가 셈의 정본 예다. StepForge 설계안 id 구현은 같은 벡터로 맞댄다(포털이 그 시험을 사본에서 돌려 세 벡터 통과를 봤다).
- pyKooCAE 의 ask · tell 이 주고받는 후보는 §7 후보 꼴(`id` · `values` · `source`)이라 변수 정의 칸(`part` · `address` · `target`)을 후보마다 다시 싣지 않는다 — 정의는
  연구 원장(`study.json`)이나 `study status --view full` 에서 읽는다(pyKooCAE 12-15 실측 — 새 칸 둘이 원장에 그대로 남고 ask → tell 왕복 rc 0).
- **설계안 일괄**(v1.6 — StepForge U5) — 한 번에 50 까지 · 디스크 바닥 4 GiB 관문 그대로 · 지은 설계안 과제는 남긴다 · 일괄은 메시 캐시 씨앗을 끈다 · 같은 값 지문이면 다시 짓지
  않는다 · 설계안마다 자동 이월(새 걸기 자리 `variant_built`). 과제 이름은 `<설계 공간>-<설계안 id>` 다. **서비스 신원**(`system:auto-pipeline`)도 설계안을 짓는다(StepForge U4 — 새 서비스 일 하나 · 덱 등록과 같은 꼴).
  v1.8 착지 — 사람은 잡 `variant_batch`(run_job), 서비스는 REST `POST /api/projects/{id}/variant-batch` · 결과 `variant_batch_result`(view=state 는 300 자). 설계 공간 저장
  `save_design_space` 는 변수 1 ~ 30 개 · 미리 보기가 기본(`dry_run`)이다. 보통 쓰기라 포탈 신원 · 신원 없는 REST · 챗(MCP)이 모두 남긴다 —
  막히는 것은 **단언**이다. 서비스 단언은 403, 사람 단언은 401(StepForge 가 사람 단언을 받는 경로 여섯 밖). `variant-batch` REST 는 서비스 단언과 단언 없는 호출만 받고 사람 단언은 401 이다.
  그래서 허브는 사람 명의로는 MCP 길(`save_design_space` · `run_job`)로, 자동 사슬은 서비스 단언의 `variant-batch` 로만 부른다.
- KPI 이름과 기준 꼴은 DynaForge `auto_result` 의 kpis 와 맞춘다 — 이름 예 `axis_partN` · 기준 `{op: "<", value}`(지금 판정 경계 그대로 · 자동 파이프라인 계약 v1.1 의
  metrics 목록은 그대로 둔다 — 두 세션 합의).
- KPI 값 칸(pyKooCAE PK-RL3 착지 — v1.1) — 값이 `null` 이면 `reason`(예 탄성 런의 ε_p) · 최대 자리 `where: {pid, run}` · `verdict` 는 `pass` · `fail` · `unknown`(값이 null) ·
  `null`(기준 없음). 실제 Post v59 · v60 산출에서 뽑은 값이 원문과 같았다.
- **런이 빠진 값으로는 통과시키지 않는다**(v1.9 — pyKooCAE A349 · 01-02 · 짓기 전) — 런 사이의 가장 나쁜 값으로 내는 KPI 는 빠진 런의 수와 까닭을 함께 싣는다. 빠진 런이 있으면 있는 값만으로 이미 어긴
  제약은 `fail`, 아니면 `unknown` 이다. **지금 배포된 전처리 이미지(v147 까지)는 이렇게 하지 않는다** — 빠졌다는 말 없이 `pass` 를 낼 수 있다(그쪽이 런 넷 가운데 셋을 빼고 확인). DynaForge 의 자동 낙하
  (`auto_result`)는 판정이 늘 `unknown` 이고 끝난 각도와 실패한 각도의 수를 따로 내므로 해당하지 않는다(코드로 봄).

## 8. 모프 기저 — 빠른 반복

StepForge 가 변수 하나를 작은 Δ 로 바꾼 설계안을 짓고, 기준 덱에서 그 설계안까지의 변위장(이미 있는 이월 morph 계산)을 기저로 낸다(SF-RL9).
DynaForge 가 기저의 선형 결합을 덱에 더한다(DF-RL4).

- 파일 — 이월 변위장의 이진 꼴 그대로다(StepForge 요청서 §4 — 절점 `<u4` · 변위 `<f8`×3 · 꼴 `<u1`).
- 머리는 아래 꼴이다.

```json
{"format": "hwax-morph-basis", "version": 1, "base_deck_sha256": "<64>", "deck": {"<이월 계획 판 2 의 deck 묶음 그대로>": "…"},
 "variable": "rib_t", "unit": "mm", "bounds": [0.8, 2.0], "baseline": 1.0, "delta": 0.1, "field": "basis_rib_t.bin", "nodes": 1200, "layout": ["<이진 칸마다 name · dtype · offset · shape>"],
 "valid": [0.8, 1.6], "nonlinearity": 0.02, "nonlinearity_parts": {"delta_2delta": 0.01, "five_point": 0.02, "basis": "<무엇의 비>"}, "pids": [2],
 "points": ["<다섯 점의 판정>"], "op": {"<편집 연산 묶음>": "…"}, "key": "<기저 열쇠>", "files": [{"name": "basis_rib_t.bin", "sha256": "<64>", "bytes": 0}]}
```

- 머리의 칸은 v1.8 에 착지 꼴로 채웠다(StepForge `core/morph_basis.py` — 정본). 파일은 `basis_<변수>.json` 과 `.bin` 둘이고 `files` 로 대조한다. DynaForge 는 모르는 머리 칸을
  거절하므로 StepForge 가 칸을 더하면 판(`version`)을 올리고 알린다.

- **기준 덱 칸**(v1.6 — StepForge D-723) — `base_deck_sha256` 옆에 이월 계획 판 2 의 `deck` 묶음(닫힘 지문 · 주 덱 이름 · sha256 · 인클루드 — 꼴의 정본은 StepForge)을 싣는다.
  인클루드 덱의 기저도 어느 닫힘에서 잰 것인지 받는 쪽이 대조한다.
- **여러 PID**(v1.6) — 한 변수에 한 파일이다(PID 들 절점의 합집합 · 나눠 쓰는 절점은 한 번). 나눠 쓰는 절점이 PID 마다 다르게 움직이면 기저를 내지 않고 거절하며 그렇다고 말한다.
- **셸 두께 변수는 기저로 받지 않는다**(v1.6) — `morph_basis` 가 아니라 DynaForge `deck_param` 을 가리킨다(두께는 절점을 옮겨 바꾸는 값이 아니다).
- **Δ 기본값**(v1.6) — min(h/4, 범위 폭의 5%)(h 는 이월의 `max_disp ≤ h` 규칙의 그 요소 크기) · 변수가 Δ 를 주면 그 값.
- 적용 — 절점 변위 = Σᵢ (valueᵢ − baselineᵢ) / deltaᵢ × fieldᵢ. 값이 `valid` 밖이면 거절한다. 품질 관문(새로 뒤집힘 · `min_ratio` < 0.2 · 처음부터 납작한 요소는 셈 밖 `quality.flat`)은 이월 적용의 `follow` 와 같은 함수다. StepForge 도 12-22 판(D-725)부터 같은 규칙으로 `valid` 를 잰다. 그래도 거절은 날 수 있다 — StepForge 는 변수 하나씩 · 다섯 점에서만 재고, 여기서는 여러 기저를 더한 덱을 잰다. DynaForge 는 기저 적용(DF-RL4)과
  덱 변수(DF-RL5)를 **C++ op 하나**(`deck_variants` — 12-20 착지)로 짓는다 — 기준 덱을 한 번 읽어 후보 N 개 · 번호 그대로 검사 · 같은 품질 관문 · CLI SIF 에서도 같은 op. 나눠 쓴 절점은 `follow` 로
  돌고, 기저가 `pids` 밖 절점을 옮기면 거절한다.
- 일괄 덱의 자리(DynaForge 결정) — 세션 안 파일 `variants/<일괄 열쇠 12>/<값 지문 12>.k`(새 파일 종류 variant · 같은 값 지문이면 다시 안 짓는다). 사람 · LLM · 연구가 고른
  후보만 「후보를 세션으로 올리기」 연산(`promote_variant` — 12-20 착지 · `POST /sessions/{id}/variants/{file_id}/promote`)으로 자식 세션이 된다(그때 `auto_changes` 한 줄).
- `valid` — 면 구성이 그대로이고 요소 품질 관문을 지나는 범위다(12-22 — StepForge D-725. 앞 판은 뒤집힘만 보았다). StepForge 는 범위 안 **다섯 점**(끝 둘 + 안쪽 셋 · 고르게)에서 설계안을 지어 보고, 다섯 점이 다 지난 가장 넓은
  이어진 구간을 `valid` 로 낸다(필렛이 사라지는 값처럼 면 구성은 끝점 사이에서 바뀔 수 있어 끝점 둘로는 모자란다). `nonlinearity` 는 Δ · 2Δ 변위장의 상대 차와 다섯 점의
  선형 예측 오차 최대(상대)를 함께 낸다. `valid` 는 **기준값을 품는** 구간이다. 판정은 기저 잡이 면 구성 · 뒤집힘 · 비선형도로 한다(이월의 `max_disp ≤ h` 규칙이 아니다 —
  v1.6 · 12-15 StepForge 확인: 계획서의 「−2Δ … 2Δ」 는 잘못 적은 것이었고 위 v1 합의가 그대로다).
  **v1.8 바로잡음 — `nonlinearity` 는 값만 낸다.** 문턱이 없고 `valid` 를 좁히지 않는다. `valid` 는 면 구성과 선형 예측 자리의 요소 품질 둘로만 정한다. DynaForge 도 후보마다
  보고에 싣기만 하고 거절 · 경고하지 않는다(그쪽 사용자 결정 12-19 — 문턱을 정할 실측이 없다). 그래서 **값이 큰 기저를 막는 자리는 지금 어디에도 없다** — 기저로 고른 최선은
  그 값의 `cad_op` 설계안으로 한 번 다시 지어 확인한다(HB-RL4).
- **요소 품질 관문**(v1.8 고침 — StepForge D-725 `core/carryover_build.py` `check_elements`) — 넷 가운데 하나라도 있으면 못 지난다. 뒤집힌 요소 · 부피(셸은 넓이) 몫 0.2 아래 · 잴 수
  없는 요소 · 모서리의 1/4 ~ 3/4 밖에 남은 중간 절점. 처음부터 납작한 요소는 수만 싣는다(`flat`). 규칙의 정본은 DynaForge(`rebind::elementMinRatio` · `midNodeOutside`)다.
  `points[].state` 에 `low_quality`(뒤집히지는 않았지만 나머지 셋에 걸림)가 늘었다. 머리 칸과 `version`(1)은 그대로다. 나눠 쓴 절점의 이웃 요소가 Δ · 2Δ 점에서 이 관문을 못 지나면
  기저를 내지 않는다(`delta_failed`). 관문 판이 기저 열쇠에 들어가 같은 인자로 다시 걸면 새 열쇠로 다시 짓는다 — D-725 앞의 기저는 옛 규칙의 `valid` 를 싣고 있으니 쓰기 전에 다시 건다.
  이월 변위장의 `field.check.ok` 도 같은 관문이라, 예전에 모프로 지나가던 줄이 `review` 로 내려올 수 있다.
- **10절점 사면체의 중간 절점 차례**(12-23 — 포털이 매뉴얼 그림과 두 앱 코드를 봄) — 맞는 것은 R16 Vol I 그림 19-31 의 N8 = 2-4 · N9 = 3-4 · N10 = 1-4 다. DynaForge 는 12-22 판부터 이 차례로 쓰고
  읽는다. StepForge 는 D-729(`5316f4cb`)부터 이 차례로 쓰고, 읽기와 요소 품질 관문은 차례를 가정하지 않고 요소마다 좌표로 가린다(관문 판 3).
  옛 차례 덱 — DynaForge 는 그 덱에도 모프 줄을 적용하고 경고만 한다(StepForge D-729 기록). 중간 절점을 쓰는 자리(`shared_nodes: follow` · `deck_variants` · disconnect · boundary · rbe2)는 rc 1 로 멈추고 `convert` 로 바로잡으라고
  한다. StepForge 는 이월 모프는 짓고, 모프 기저(`tet10_order`)와 `check_deck` 은 거절한다. 고치는 길은 하나다 — DynaForge `convert`(tet10) 뒤 다시 등록(RL-D34 · RL-D36).
- **일괄 덱 보고**(v1.8 — `dynaforge-deck-variants` 판 1) — `batch_key` · `counts{built, existing, refused}` · `candidates[{id, fingerprint, values, state, file, sha256, bytes, max_disp,
  quality, nonlinearity, why}]`. 후보가 하나라도 거절되면 잡은 실패(rc 1)지만 지은 덱은 남는다 — 허브 · 연구는 잡 상태가 아니라 후보마다의 `state` 를 읽는다.
  위끝 — 변수 100 · 후보 1,000 · 기저 100 · 덱 크기 × 후보 ≤ 20 GB. 만들기 · 올리기는 세션 주인만.

## 9. 결과 → CAD 피처 → 수정안

```json
{"hotspot": {"deck": {"step_forge_project": "<과제 id>", "deck_id": "<12>"}, "pid": 4, "elem": 1234, "xyz_mm": [1.0, 2.0, 3.0], "frame": "initial",
             "quantity": "eff_plastic_strain", "value": 0.12, "unit": "-", "time_ms": 1.2, "run": "<잡 ref>"}}
```

StepForge 가 핫스폿을 CAD 면 · 피처에 잇고 수정안을 낸다(SF-RL10).

```json
{"hotspot": "<위 꼴>", "part": "<노드 경로>", "address": "<면 서명 주소>", "face": "F12", "feature": "fillet#3", "facts": {"r_mm": 0.3, "wall_t_mm": 0.8},
 "proposals": [{"op": "fillet", "args": {"feature": "fillet#3", "radius_mm": 0.8}, "why": "<한 줄>", "est": {"mass_g": 0.1, "method": "first_order"}}]}
```

- 핫스폿은 DynaForge 리포트 · pyKooCAE(KooD3plotReader 후처리)가 이 꼴로 낸다(DF-RL8 · PK-RL3). DynaForge 는 이미 있는 도구 `report_hotspots` 에 이 꼴 보기
  `view="contract"` 를 더했다(12-20 착지 — 양 하나 · |값| 큰 차례 · 줄마다 `reason`).
- **DynaForge 줄에는 자리가 없다**(12-22 판 — 그쪽 사용자 결정 · 코드로 확인) — `view="contract"` 의 `xyz_mm` 은 늘 null 이고 줄마다 까닭(`reason`)이 붙는다. 군집 중심은 결과 틀이라 덱의 처음
  자리와 같은지 확인하지 못했기 때문이다. `frame` 은 `initial` 그대로다. 허브(`dynaforge_hotspots_to_step_forge`)는 `elem` 이 있는 줄만 StepForge 에 넘긴다 — StepForge 가 요소로 자리를 잰다. 전각도(sphere)
  압축 리포트의 줄은 요소 번호도 null 이라 넘기지 않고 「자리 확인 안 됨」 으로 남긴다. **12-20 판은 결과 틀의 좌표를 `initial` 이라 적어 냈다** — 그 판에서도 규칙은 같다.
- **`deck` 은 허브가 채운다**(v1.6 — StepForge D-723) — `{step_forge_project, deck_id}`(deck_id 자리에 닫힘 지문 64 자도 받는다). 앱이 낸 덱 ref(DynaForge 세션 파일 따위)를
  그 덱의 StepForge 등록(허브 `dynaforge_deck_to_step_forge` 가 돌려준 deck_id — 닫힘 지문은 DynaForge 세션 파일의 sha256 과 `meta.includes`(출처 `modelmeta`)로도 셀 수
  있다)으로 바꿔 넣는다. 파일 경로가 오면 StepForge 가 한 줄로 거절한다. v1.8 — DynaForge 가 내는 값은 `{session_id, file_id, sha256}`(원본 덱이 묶이지 않은 리포트는 null)다.
  허브 도구 `dynaforge_hotspots_to_step_forge`(12-23 착지 · RL-D39)가 이 일을 한다 — 등록마다 닫힘 지문을 리포트 원본 K 파일의 sha256 으로 다시 세어 같은 등록만 고른다. 요소 번호가 없는 줄은 넘기지 않는다.
- **StepForge 받는 꼴**(v1.8 — `hotspot_proposals` 착지) — 한 번에 1 ~ 20 줄 · 요약은 1,500 자 안 · `allow_job=false` 면 잡을 걸지 않는다. 줄마다 거절 낱말 열여섯 — `deck_unknown` ·
  `deck_mismatch` · `deformed_frame` · `frame_unknown` · `pid_mismatch` · `pid_unknown`(덱에 그 PID 의 겉면이 없음) · `off_pid` · `elem_unknown` · `no_face`(그 자리의 CAD 면을 못 찾음) · `no_location` · `no_member` · `member_tie` · `not_a_row` · `pid_missing` ·
  `xyz_bad` · `elem_bad`. 모르는 `quantity` 는 받고 말한다. 수정안의 `variable` 은 `save_design_space` 에 그대로 넣는다.
  자리를 무엇으로 놓았는지는 `view="rows"` 의 `where.source`(`elem` | `xyz`)에 있다 — 둘 다 주면 `where.xyz_offset_mm`(요소 무게중심과의 거리)가 붙는다. 요약은 좌표로만 놓은 줄
  수를 `located_by_xyz` 로 싣고 그 줄에 「좌표로만」 을 붙인다(12-22 판 D-725 — 읽을 때 세므로 옛 보고서에도 나온다). 0 이 아니면 그 줄은 자리를 사람이 확인한다.
  허브 판정은 읽기다(사용자 결정 12-18 — 이월 표본 잡을 걸 수 있어 앱 표지는 쓰기지만, CAD · 덱을 바꾸지 않는다).
- **출력의 신원은 `part` + `address`**(v1.6) — `face`(F12) · `feature`(fillet#3)는 보이는 이름표다(§7 과 같다). 요소와 좌표가 어긋나면 요소의 PID 가 맞을 때 요소를 믿고
  거리를 말한다. 덱이 간소화한 피처(메운 필렛 · 구멍)는 `deck_treatment` 와 레시피 · 다시 메시 제안으로 말한다. 질량은 1차 근사다(`method: first_order`).
- `elem` — deep 산출 키(브리프 `parts[].peak.von_mises.element_id` 등)에서 채우고, 없으면 `null` + `reason`(pyKooCAE · DynaForge 합의 — sphere 압축 리포트에는 요소 번호가 없다).
- `xyz_mm` 과 **`frame`**(v1.1 — pyKooCAE 제안 · DynaForge 동의) — `frame: "initial" | "deformed"`(기본 `initial`). CAD 면 대응에는 처음(변형 전) 자리가 맞다 — 두 앱 모두
  처음 자리를 낸다(DynaForge 는 요소 번호로 덱의 처음 자리를 다시 잰다 — 전각도처럼 자세마다 결과 틀이 돌면 그 회전은 덱 쪽으로 되돌려 낸다 · pyKooCAE 는 KooD3plotReader
  군집 중심이 처음 형상이라 한다). 변형 자리를 낼 때만 `deformed` 로 적는다.
- 수정안 규칙 표는 판째 사전이다(씨앗은 StepForge 리포 yaml · 사람이 고친 판이 정본 · 문턱은 지어내지 않고 표시만). 씨앗 규칙 여섯 — 작은 필렛 둘레 → 반경 · 얇은 벽 큰
  변형 → 두께 · 리브 뿌리 → 뿌리 필렛 · 리브 두께 · 구멍 둘레 → 구멍 둘레 살(보스) · 모서리 집중 → 필렛 · 모따기 · 낮은 이용률 → 경량 창. 수정안 인자 범위는 그 피처의
  지금 값 기준 상대 범위다 — v1.6: 씨앗 규칙의 상대 배수이고 사람 값 표지가 붙으며 `save_proposal_rule` 로 고친다. 수정안은 곧바로 설계 변수(§7)가 된다.
  「낮은 이용률 → 경량 창」 은 PID 마다의 이용률 입력이 있어야 걸린다 — 그 입력이 아래 §9.1 이다(v1.9 — 세 앱 모두 짓기 전이라 지금은 표지만 낸다).

### 9.1 파트 이용률 — 덜어 낼 파트를 고르는 입력(v1.9 · 2027-01-02 — 세 앱 회신 반영 · 짓기 전)

핫스폿은 가장 큰 자리만 말하므로 「이 파트는 통째로 남는다」 를 말하지 못한다. 그 말은 파트마다 한 줄인 이 꼴로 한다. 한 번에 덱 하나의 줄을 1 ~ 200 개 싣는다.

```json
{"utilization": {"deck": {"step_forge_project": "<과제 id>", "deck_id": "<12>"}, "total": 312, "rows": [
  {"pid": 4, "ratio": 0.34, "quantity": "von_mises", "peak": 120.0, "limit": 350.0, "unit": "MPa", "limit_source": "part_yield",
   "cases": {"asked": 26, "counted": 26}, "complete": true, "where": {"elem": 1234, "run": "<잡 ref>"}, "reason": null}]}}
```

- **`ratio` = 피크 ÷ 한계**이고, 한계와 케이스가 여럿이면 가장 큰 값이다. `quantity` · `limit` · `peak` 는 그 값을 정한 한계의 것이다.
- **한계의 정본은 KMM 이 `DropSet.json` 의 `model.part_yield` 에 적은 파트마다의 한계 목록이다**(`von_mises` · `max_principal`). deep 요약의 `safety_factor` 를 정본으로 쓰지 않는다 — MAT_024 에 경화
  곡선(LCSS)이 있어도 LS-DYNA 가 무시하는 SIGY 를 한계로 쓴다(pyKooCAE 가 합성 덱으로 확인). 목록이 없어 deep 의 안전율로 물러설 수는 있지만 그때 `complete` 는 거짓이다. 목록이 아는 재료는 지금
  MAT_003 · MAT_024 · MAT_ORIENTED_CRACK 셋이라 나머지 재료의 파트는 참이 되지 않는다.
- `limit_source` — `part_yield`(KMM 목록) · `mat_card` · `manual` · `material_override`(deep 으로 물러섰을 때 그 낱말 그대로).
- **모르면 `ratio` 는 null 이고 `reason` 을 적는다.** 한계가 없을 때, 피크가 없거나 0 일 때다. 0 으로 적지 않는다 — 「거의 안 쓴다」 로 읽힌다. 재료 기본값을 지어 넣지도 않는다.
- **`cases` 는 DOE × 단계로 센다.** 누적 낙하처럼 단계가 여럿이면 앞 단계의 피크도 이용률이다. `asked` 는 돌리기로 한 수(캠페인의 `doe_count` × 단계 수)이고, `counted` 는 끝난 수가 아니라 **그 파트의
  비를 실제로 낸 수**다. 후처리만 실패한 런과 앞 단계의 변형을 잇지 못해 원본 모델로 돈 런(`degraded_input`)은 세지 않는다. 전각도 `report.json` 의 `total_runs` 는 결과 폴더의 수라 `asked` 로 쓰지
  않는다. 돌리기로 한 수를 모르면 `asked` 는 null 이다.
- **`complete`** — `asked` = `counted` 이고, 목록의 한계를 모든 케이스에서 쟀을 때만 참이다. 하나라도 빠지면 이용률은 실제보다 **작게** 나온다. 덜어 내는 쪽으로 틀리므로, 거짓이면 경량 창 규칙은 걸리지
  않고 값과 까닭만 보인다.
- **문턱은 씨앗에 없다.** 얼마 아래를 「남는다」 로 볼지는 사람이 `save_proposal_rule` 로 적는다. 적기 전에는 작은 차례로 보이기만 하고 수정안을 내지 않는다.
- **파트의 가장 큰 자리로 본 값이라 이 입력은 좁게만 말한다.** 낮으면 그 파트 어디나 낮다. 높다고 해서 넓은 면이 남지 않는다는 뜻은 아니다 — 그런 파트는 이 입력으로는 찾지 못한다(요소 분포는 뒤의 일).
  피크는 d3plot 에 저장된 시각들 가운데의 최대다. 저장 사이의 피크는 빠지고 `complete` 는 이것을 말하지 않는다.
- **응력만 본다.** 강성(처짐) · 좌굴 · 접촉 · 방열 · 외관은 보지 않는다. 수정안의 `why` 에 그 말이 들어가고, 고른 창은 늘 §10 연구로 다시 푼다.
- `peak` · `limit` 는 덱 단위 그대로다(SI 덱이면 Pa). 단위계를 모르면 `unit` 은 null 이고 `ratio` 는 그대로 선다. `quantity` 가 `max_principal` 이면 요소 번호가 없어 `where.elem` 이 null 일 수 있다.
- 내는 쪽 — 연구는 pyKooCAE(`StudyKpi`), 전각도 · 충격 리포트는 DynaForge. `deck` 은 핫스폿과 같이 허브가 채운다. 받는 쪽은 StepForge 이고 핫스폿과는 다른 입력이다. 강체 파트는 싣지 않는다.
- **묶음** — `total` 은 그 덱에서 낼 수 있는 줄의 수다. 200 을 넘으면 나눠 보내고 부름마다 같은 `total` 을 적는다. 받은 줄이 `total` 보다 적으면 StepForge 는 일부만 왔다고 말한다. 덱이 섞였거나 같은 `pid` 가
  두 번 오면 거절한다. 요약은 1,500 자 안에서 이용률이 낮은 것부터 보이고 나머지는 쪽으로 넘긴다.
- **StepForge 의 이름**(01-02 · 짓기 전) — MCP `utilization_proposals(project_id, utilization, pid, face, view, cursor, limit)` · REST `POST /api/projects/{project_id}/utilization-proposals`. `pid` 없이 부르면 낮은
  파트부터, `pid` 를 주면 창을 낼 면의 후보와 뺀 까닭, `pid` 와 `face` 를 주면 그 면의 수정안이다. 적용은 하지 않는다. 받은 줄을 저장하지 않으므로 부름마다 `utilization` 을 다시 싣는다(그 파트의 줄 하나만
  실어도 되고 `total` 은 원래 수). 예외 하나 — 파트가 커서 도구가 측정 잡의 호출문을 주고 사람이 그 잡을 걸면, 그 파트의 줄 하나가 잡의 인자에 남는다(도구가 잡을 스스로 걸지는 않는다). `deck.step_forge_project` 가 `project_id` 와 다르면 거절한다. 부름을 넘어 차례를 합치지 않으므로 200 줄이 넘는 덱은 **허브가 `ratio` 가 작은 줄부터**(null 은 뒤) 나눠 보낸다.
- **DynaForge 가 내는 줄**(01-02 회신 · 아직 짓기 전) — `complete` 가 참일 수 있는 것은 **돌리기로 한 수를 아는 한 단계 전각도 리포트**뿐이다. 그 수는 DynaForge 가 낸 잡의 인자 `num_directions` 나 사람이 붙인
  scenario.json 의 `expected_runs` 에서 온다. 나머지는 `asked` null · `complete` 거짓이다. 여러 단계 낙하는 `degraded_input` 이 리포트에 실리지 않아 거짓이고, 충격 리포트는 `part_yield` 를 읽지 않아
  `ratio` 도 null 이다. 리포트를 `--yield-map` 으로 만들었으면 한계 목록이 그 파일의 것으로 바뀌는데 실린 목록만으로는 가르지 못한다. 그래서 전각도 리포트의 줄은 `limit_source` 를 `part_yield` 로 적되
  `reason` 에 「한계 파일로 바뀌었을 수 있음」 을 남긴다(가를 표지가 리포트에 실리면 걷는다). 해석 꾸러미의 `safety_factor_complete` 는 어느 한 케이스에서라도 쟀으면 참이라 `complete` 로 쓰지 않는다.
- **DynaForge 의 이름**(01-02 · 지음 · 게시 전) — MCP `report_part_utilization(report_id, limit, offset)` · REST `GET /api/v1/reports/{report_id}/part_utilization`. 답은 `{report_id, kind, available, deck, total, offset,
  rows[], rigid[], notes[]}` 다. `deck` 은 답에 한 번만 있고 `{session_id, file_id, sha256}` 이다(원본 덱이 묶이지 않은 리포트는 null). 이용률이 낮은 것부터이고 모르는 것은 뒤다. `where.elem` 은 늘 null 이다.
  뺀 강체 파트는 `rigid` 에 있고, 원본 덱이 없으면 강체도 줄에 실리며 `notes` 가 그렇게 말한다. deep 리포트는 `available: false` 다. DynaForge 가 낸 전각도 잡은 한 단계로 본다 — SmartTwinMCP 의 전각도 틀이
  `num_steps` 1 이어서다. 그 틀이 여러 단계를 받게 되면 DynaForge 에 알린다.
- **창을 낼 면은 StepForge 가 후보를 내고 사람이 고른다**(01-02 회신). 이용률은 파트 하나의 값이라 자리를 말하지 않으므로 면은 형상만 보고 낸다. 다른 파트와 닿거나 붙은 자리, 구멍 · 가장자리 · 리브 ·
  보스와 그 둘레 여유, 곡면, 벽 두께를 못 잰 면은 뺀다. 차례는 면 전체가 아니라 **뺀 뒤 남은 빈 자리의 넓이**다(넓은 평면은 대개 다른 파트가 붙는 면이다). 뺀 면은 까닭을 적고, 관계 검출을 하지 않은
  과제는 짐작하지 않고 모른다고 적는다. 사람이 면을 직접 짚으면 그 면을 쓴다. 고르기 전에는 아무것도 적용하지 않는다.
- 규칙은 덱에서 그대로 남은(`kept`) **면**에만 건다(01-02 고침 — 파트 전체로 보면 덱을 만들 때 구멍 하나만 메워도 그 파트가 통째로 빠진다). 그대로 남은 면이 하나라도 있으면 그 면에만 창을 내고, 관통이면 반대편 면도
  그대로 남아 있어야 한다. 덱을 만들며 바뀐 면과 그 둘레 여유에는 내지 않는다. 메운 구멍 둘레의 응력은 이용률에 없으므로, 바뀐 면이 있는 파트는 `why` 에 「덱에서 바뀐 면 n 개 — 그 둘레의 응력은 이 값에 없다」 를 적는다.
  연구도 같은 덱 모델링으로 풀면 그 응력을 못 본다. 문턱은 0 보다 크고 1 이하인 값의 「아래」 만 받는다.
- 창의 크기 변수는 길이가 아니라 **창이 끝나는 자리의 좌표**(mm · `param` `window_end` · 음수일 수 있다)다. 연구는 그대로 흔든다 — 길이로 바꾸는 셈은 두지 않는다. 정의에 시작 좌표(`start_mm`)를 함께 실어 사람이 길이로
  읽게 한다(모르는 칸은 그대로 지난다). 기준값이 없는 더하기 변수라 `baseline` 은 **칸을 뺀다**. 이름은 연구 안에서 하나뿐이어야 하므로 창이 여럿이면 `name` 을 창마다 다르게 준다.
- 창의 크기는 벽 두께의 배수가 아니라 빈 자리의 몫으로 적고 사람 값 표지를 단다. 창의 수와 관통 여부는 사람이 정한다. StepForge 는 이 값을 안전율로 바꿔
  적지 않는다.

## 10. 연구(study) — pyKooCAE 가 주인

```json
{"study": {"id": "<열쇠>", "objectives": [{"kpi": "max_vm_pid4", "goal": "min"}],
  "constraints": [{"kpi": "mass_g", "op": "<=", "value": 150}], "variables": ["<§7 꼴>"],
  "budget": {"evals": 40, "core_h": 200}, "sampler": "lhs", "optimizer": "bo"}}
```

- 도구 — MCP 는 여섯이다. `study_create` · `study_ask(n)` · `study_tell(evaluations)` · `study_tick(n)` · `study_status(view)` · `study_result`. 읽기는 ask · status · result, 바꿈은 create · tell · tick 이다.
  **`study_run` 은 MCP 로 내지 않는다**(12-23 · RL-D40) — 잡이 다 끝날 때까지 돌아오지 않아(위끝 기본 72시간) 게이트웨이의 호출 제한에 걸린다. CLI 에만 남는다. 인자 · 답 꼴 · 도구 쪽에서 막을 칸은
  pyKooCAE `docs/design_study_20261212/pk_rl5_mcp.md` 가 정본이다.
- `study_ask` 가 내는 후보는 §7 꼴이고 `study_tell` 은 평가 꼴이다. LLM 은 `study_tell(source="llm")` 로 후보를 직접 넣을 수 있다. MCP 의 `study_tell` 은 한 번에 128 KiB 를 넘기지 못한다(SmartTwin MCP 가 인자를 환경변수로도 넘긴다) — 부르는 쪽이 나눈다.
- 평가 사슬 — `morph_basis` · `deck_param` 후보는 DynaForge op(KooRemapperStep)와 KMM 레시피 → KCR 시나리오 → KPI. `cad_op` 후보는 허브 사슬(§5 와 같은 길 —
  설계안 → 이월 → 적용 — HB-RL4)을 거친다. 12-23 착지 — 연구에 평가기를 두지 않고 만들면 허브가 ask 와 tell 사이를 맡는다. 해석은 DynaForge 전각도(`auto_submit`)로 내고 KPI 는 `auto_result.kpis` + StepForge 의
  `mass_delta_g` 다. 원장에는 그 값으로 형상 · 덱이 서지 않은 것만 실패로 적고, 디스크 · 연결 · 권한 고장은 적지 않는다(RL-D41).
- **평가 주인(두 세션 합의 12-12)** — 연구 평가의 해석 제출은 pyKooCAE KCR(Slurm 사슬 · 출처 · 거두기). DynaForge 는 덱 짓기 op · KPI 꼴 · 핫스폿을 낸다. DynaForge 의
  해석 제출(DF-RL6)은 전각도 자동 사슬(개정 따라가기 모델 · 사람 · 포털이 거는 해석)로만 둔다.
- 원장 · 최적화기(pyKooCAE — **v1.1 확정**, PK-RL1 착지 `0e1ed40d`) — 원장은 캠페인 폴더 아래 NFS 의 `study.json` + `evaluations.jsonl` 덧붙이기 + fcntl 잠금(NFS 의 sqlite 잠금이
  미덥지 않다) · `bo` = 가우스 과정(Matérn 5/2) + 기대 개선 · 제약은 실현 확률을 곱한다 · `cmaes`(목적 하나만) · 다목적은 ParEGO 스칼라화 + 파레토 앞(EHVI 는 다음) · numpy ·
  scipy 로(배포 KCR 묶음에 scikit-learn 이 없다) · KPI 기준값은 연구 정의의 사람 값. CLI `KooChainRun study create|ask|tell|run|status|result` — MCP 이름 · 꼴은 이 CLI 그대로.
- 연구 꼴의 더한 칸(v1.1) — `seed` · `n_init` · `settings` · `evaluator` 는 study 블록 옆에 둔다. `study_ask` 는 원장을 바꾸지 않는다(같은 원장 · 같은 도는 후보면 같은 후보). `study_tell` 에
  평가 없이 후보만 주면 줄 세우기다(LLM · 사람이 넣은 후보가 평가를 기다린다). `study_run` 의 답은 지금 동기 300 자 한 줄이고, 잡 시작 꼴은 PK-RL2 에서 정한다.
- **걸음 꼴 `study_tick`**(v1.8 — 위 「잡 시작 꼴」 의 답 · pyKooCAE 사용자 결정 12-20) — `KooChainRun study tick <폴더> [--n N]` (MCP 는 PK-RL5 에서 같은 이름 `study_tick`). 부를 때마다 끝난 런을
  거두고 다음 묶음을 낸 뒤 **기다리지 않고** 돌아온다. 답 300 자 안 — 상태 `running` · `done` · `stopped` · `busy`(다른 걸음이 잠금을 쥠), 다음에 부를 것 `tick` · `result` ·
  `status`, `wait_s`. 동시 한도는 `settings.max_inflight` 다. LLM 이 아니라 박자(크론 · 자동 파이프라인)가 부른다. 로그인 노드에서 돈다(계산 노드의 glibc 로는 KCR 이 안 돈다).
  체계 오류(`deck_build` · `kcr_unavailable` · `submit_failed`)는 원장에 쓰지 않고 멈추며, 고친 뒤 다시 부르면 멈춘 후보부터 잇는다. 평가기 `dynaforge_kcr` 은 `morph_basis` · `deck_param`, `kmm_recipe_kcr` 은 거기에 레시피 변수까지 받는다.
  덱을 짓는 곳은 `study_tick` 을 부른 로그인 노드다 — 그 노드의 배포 묶음에는 KooRemapper 가 없어 v145 는 `deck_build` 로 멈춘다. v146 부터는 시나리오 틀의 `environment.apptainer_sif` 로 감싸 부른다
  (pyKooCAE `f3990f8a` — PATH 의 apptainer 와, 연구 폴더 · 덱 · 기저가 `apptainer_bind` 안에 있어야 한다 · RL-D44).
- **평가기 `ready_deck_kcr`**(v146 부터 — dev 헤드 · Drive 에 12-24) — 밖에서 지은 덱을 받는다. 변수 종류를 따지지 않아 `cad_op` 연구도 클러스터에서 돈다. `study tick` → `study status --view full` 의 `waiting.candidates[{id, values}]` →
  `study deck <폴더> --input -` 에 `[{candidate, deck: 절대 경로, sha256}]` 나 `[{candidate, status: "failed", why}]` → `study tick`. 답은 `{accepted, skipped, waiting}` 이고 **틀린 줄이 있어도 끝 코드는 0 이라 `skipped` 를 본다.** 모르는 칸은 그 줄의 `ignored` 에 이름이 온다(`0a69354c`). `failed` 는 예산 한 칸을
  쓴다. 인클루드가 든 덱은 받지 않고, 먹인 덱은 평가가 원장에 들 때까지 그대로 두며, 경로는 로그인 · 계산 노드가 함께 보는 폴더여야 한다. 기다리는 후보 수는 `settings.max_inflight`(기본 1)다. 원장 `repro.deck.builder` 는 `ready_deck` 이고
  `fingerprint` · `batch_key` · `base_sha256` · `binary_sha256` · `report` 는 없다. KPI 이름은 KCR 의 것이다 — 질량은 `mass_g`(허브의 `mass_delta_g` 는 거절). 후보 id 셈은 그대로다. 예는 그 리포 `docs/design_study_20261212/ready_deck_example.md`.
  MCP 에는 아직 없다(`study_deck` · 평가기 종류 — SmartTwinMCP 에 청함)
- **연구가 읽을 파일을 클러스터에 넣기**(12-24 · RL-D46) — 허브 `artifact_to_cluster_input`. DynaForge 세션의 덱(`session_id` · `files`)이나 StepForge 산출물(`project_id` · `items[{kind, ref, filename}]`)을 SmartTwinMCP
  `POST /api/v1/inputs?name&sha256[&folder]` 로 부르는 사람 명의로 넣고 절대 경로를 돌려준다. 평가기의 `deck` · `bases` 에 그 경로를 적는다. 모프 기저의 머리와 변위장은 **같은 폴더에 머리에 적힌 이름 그대로** 둔다 —
  KooRemapper 가 그 이름으로 연다. 그래서 여러 파일은 창구의 `folder` 칸이 있어야 넣을 수 있다(SmartTwinMCP 에 청함 · 12-24).
  300 자 · 상태 넷 · 다음 낱말은 **정상 답**의 꼴이다(`busy` 도 정상 — 끝 코드 0). 오류 답은 `{error, why, next}` + 끝 코드 1 이고 `next` 는 낱말이 아니라 폴더 경로가 든 명령 글이라
  300 자를 넘을 수 있다 — 부르는 쪽은 `error` 칸과 끝 코드를 먼저 본다. tick 으로 도는 연구에 `study_ask` · `study_tell` 을 섞지 않는다 —
  ask 는 도는 후보를 빼고 내지만(pyKooCAE `32e9558c` · 12-23 · Pre v145 부터 — v144 까지는 빼지 않는다) 후보를 맡아 두지는 않아, ask 가 낸 후보를 다음 tick 이 낼 수 있다. 남은 예산이 모두 도는 후보
  몫이면 빈 목록과 `why` 를 답한다.
- **요약의 새 칸**(12-23 — PK-RL6) — `study_status` 의 `core_h` 에 `est`(어림 몫) · `unknown`(코어 시간을 다 세지 못한 평가 수)이 붙는다. 0 이면 칸이 없다. `study_result` 의 줄과 `study_status` 의
  최선에는 덱을 지은 후보만 `deck_sha256` 이 있다.
- PK-RL2 · PK-RL4 · PK-RL6 과 tick 은 pyKooCAE main 에만 있다(배포판 Pre v144 에는 없고 v145 부터 · 까는 판은 v146) — 가짜 Slurm 으로 배선만 봤고 실제 해석으로는 아직 돌리지 않았다.
- 시험 수치(K1 — 변수 둘 · 가짜 평가 · 예산 30 · 씨앗 1 ~ 5 의 중앙값) — Branin(최솟값 0.3979) `lhs` 1.168 · `bo` 0.398 · `cmaes` 0.713 · Rosenbrock(0) `lhs` 1.281 · `bo` 0.067 ·
  `cmaes` 0.629 · 제약이 있으면 제약을 지킨 최선 `lhs` 30 ~ 57 대 `bo` 2.39 · 다목적 초부피 `lhs` 0.38 대 `bo` 0.41. 끊고 다시 띄우기(K3) — SIGKILL 두 번에도 이어짐(같은 평가
  두 번 없음). 요약(K4) — 변수 8 · 목적 3 · 제약 2 · 평가 30 에서 1,020 자 · 변수 30 개도 890 자 + `truncated`.
- MCP 노출은 SmartTwinMCP(KooSlurm 리포)를 거친다(PK-RL5).

## 11. 응답 크기

| 도구 꼴 | 상한 |
|---|---|
| 요약 보기(`view="summary"`) | 1,500자 |
| 목록 한 쪽 | 20줄 + `next_cursor` · `total` |
| 잡 시작 | 잡 id · `wait_s` · 한 줄 |
| 상태 | 바뀐 것만 · 300자 |
| 파일 | ref · sha256 · bytes 만(바이트 · base64 는 싣지 않는다) |
| 오류 | 짧은 낱말 · 한 줄 까닭 · 다음에 부를 도구 |

**잼 기준(v1.4 — StepForge 물음에 정함)** — 글자 수는 앱이 내는 MCP `text` 블록 그대로 잰다(지금 들여쓰기 2 JSON). 게이트웨이는 앱 도구의 글을 기본으로 그대로 넘기고
줄일 수는 있어도 늘리지 않는다 — 그래서 이 값이 모델이 받는 글의 위끝이다. 압축 JSON 으로 재면 33 ~ 50% 짧게 나와 상한을 넘는 글이 통과해 보인다.
StepForge 실측(D-720) — `carryover_report(view="summary")` 1,407자(큰 합성 판 가장 긴 쪽 1,499) · `carryover_state` done 249 · queued 168.

받아들이기 — 개정 하나를 따라가는 끝에서 끝(§5)에서 LLM 이 보는 응답이 도구 3번 · 4,000자 안이다(PLAN 의 E2E-1). StepForge 의 E2E-1 실측 — 상태 → 요약 → 판정
미리 보기 세 번 2,532자(review 한 줄 판) · 바로 저장이면 2,869자 · 미리 보기 뒤 저장은 네 번 3,843자.

## 판 이력

- v0.1(2026-12-12) — 처음(요청서 셋과 함께 보냄).
- v0.2(2026-12-12) — DynaForge 회신(묻는 것 다섯 · 더 정한 셋 · 바로잡음 넷)과 pyKooCAE 회신(묻는 것 넷 · 평가 주인 합의).
- v1(2026-12-12) — StepForge 회신(묻는 것 여섯 · plan_key · 요약 접기 · role · 핫스폿 자리): 덱 등록 자리 · plan_key 확정 · role 열일곱 + unknown · 상황 서명 ·
  CAD 편집 연산 갈래(자유 변형은 안 함) · 모프 기저 다섯 점 · 수정안 씨앗 여섯 · 자동 걸기 끄기 설정.
- v1.1(2026-12-12) — pyKooCAE PK-RL1 · PK-RL3 착지(`0e1ed40d`)의 시험 수치와 더 정한 칸: §7 KPI 값 칸(null 이면 reason · where · verdict unknown/null) · §9 elem 출처 ·
  `frame` 칸(기본 initial — DynaForge 동의) · §10 원장 · 최적화기 확정 · seed · n_init · settings · evaluator · cmaes 는 목적 하나 · ask 는 원장을 안 바꿈 · tell 줄 세우기 ·
  run 답 꼴은 PK-RL2 에서.
- v1.2(2026-12-12) — §5 인클루드 닫힘 규칙(줄머리 `*INCLUDE` 만 · 변형 인클루드는 옮기지 않음 · 닫힘은 바이트를 끝까지 — `meta.includes` 는 앞 8MB) — 허브 HB-RL1b 를
  지으며 드러났다(RL-D19).
- v1.3(2026-12-12) — StepForge D-720(SF-RL P1 계획 — 덱 등록 REST 는 허브 도구의 꼴 그대로 · 사람 · 서비스 단언)의 바로잡음과 정함을 실음: §1 덱 자리 `decks/<deck_id>/` ·
  덱 열쇠 = 닫힘 지문 · plan_key 는 빌드에 딸린다 · §5 `ready.parsed` 가 pipeline 잡을 안 세는 결함과 덱 등록 걸기 자리. §5 닫힘 규칙을 두 앱의 정본(DynaForge
  `include_closure::read` = StepForge `kfile.include_closure`)으로 바로잡음 — v1.2 는 콘솔의 Python 훑기(첫 이름만)를 규칙으로 적었다(RL-D20). 같은 날 StepForge 답 —
  1열 규칙을 SF-RL1 에서 맞춤 · 이월 상태를 `auto_changes` 줄의 `carryover` 칸으로 · 재배포만으로는 다시 걸리지 않음(RL-D21).
- v1.4(2026-12-14) — StepForge D-720 · D-721 착지(main `42a72dc1`): §1 덱 등록 REST 의 답 꼴 · 상태 코드 · 위끝 · 단언 규칙(서비스는 되살림만) · §5 걸기 자리 셋 ·
  `ready.parsed` 뜻 바로잡힘 · `refs.step_forge_supersedes` 는 없다(앞 판은 `get_project_meta.revision.supersedes`) · 닫힘의 낱말 끊기 · BOM · 세 구현이 같아짐 ·
  `carryover` 칸 확정 · 서비스 단언도 등록을 받음(못 하는 것은 거두기 · 목록 — 같은 날 RL-D24 가 바로잡음) · §11 잼 기준(앱이 내는 MCP 글 그대로)과 실측(RL-D23).
- v1.5(2026-12-14) — DynaForge 큰 판(`dist-20261214-115835Z` · 코드 `16cf053`): §5 `meta.includes` 는 업로드 때 C++ 닫힘이 정본(`meta.includes_source` 가 `modelmeta` 일 때 ·
  `scan` 은 앞 8 MB 훑기) — 허브는 받은 바이트를 그대로 걷는다(RL-D25).
- v1.6(2026-12-15) — StepForge SF-RL P2 · P3 착수(D-723 · 그쪽 사용자 U1 ~ U5): §7 변수의 신원 `part` · `address`(이름표는 `target`) · 치수 연산 `dimension` 한 종류(잰 값과 다른
  baseline 거절 · 빈 값은 채우고 말함 · 인스턴스 전부 · 리브 대칭 기본) · 자리 변수는 deck_param · 후보 id = 설계안 id 셈(pyKooCAE `candidate_id` 그대로) · 일괄 50 · 서비스 신원 설계안 ·
  §8 기준 덱 칸(`deck` 묶음) · 여러 PID 는 한 변수 한 파일 · 셸 두께는 deck_param · Δ 기본 · §9 `deck` 은 허브가 `{step_forge_project, deck_id}` 로 채움 · 출력 `part` + `address` ·
  수정안 범위는 씨앗 규칙 상대 배수 · 질량 1차 근사(RL-D26). 같은 날 열린 물음 둘을 닫음(StepForge 답 — `valid` 는 v1 합의 그대로 · 여러 PID 는 한 변수 한 파일) ·
  후보 id 세부(float 글 · 경계 오차 · 고르기 타입)와 섞인 연구의 후보 → 설계안 표(허브 몫)를 더함(RL-D27).
- v1.7(2026-12-16) — DynaForge 답: 연산 이름 확정(그쪽 사용자 확인 — `derive_session_from_carryover` `POST /sessions/{id}/derive` · `session_lineage` `GET /sessions/{id}/lineage` ·
  `deck_variants` · `promote_variant` · `report_hotspots(view="contract")` — 앞 넷은 짓기 전) · 자리 변수는 지금 강체 옮김(`applyfold`)만, 간격 목표 · 맞대기는 `deck_variants` 첫 판에
  (칸 꼴은 지을 때 회신)(RL-D28).
- v1.8(2026-12-22) — StepForge D-724(물결 A ~ E · main `a91db715`)와 DynaForge DF-RL(12-20 판 · `aa96ca8f`) · pyKooCAE PK-RL2(main `8553eef0`) 착지를 코드로 읽어 실음: §1 계보 읽기 ·
  §5 서비스 신원의 묶인 세션 파일 읽기 · 파생 연산 착지 꼴 · 멱등 · 거절 낱말 · §6 `rebind_tol` 은 배수 · `min_ratio` 0.2 · §7 `owner` 낱말 셋(`pykoocae` 새로) · `deck_param` 낱말 표(간격 목표 ·
  맞대기 `gap`) · 평가의 재현 칸 · §8 머리 칸 · **`nonlinearity` 는 값만**(앞 판의 「비선형도로 판정」 을 바로잡음) · 일괄 덱 보고 · §9 받는 꼴 · DynaForge 자리 틀 주의 · §10
  걸음 꼴(RL-D29 · RL-D30).
  - 같은 날 고침 — StepForge D-725(코드 `81013fd7`) 착지: §8 `valid` 가 요소 품질 관문까지 본다 · `points[].state` `low_quality` · 기저 열쇠에 관문 판 · §9 요약의 `located_by_xyz`.
  - 같은 날 더함 — §5 세션 주인 읽기(RL-D31) · §4 `split_from`(StepForge D-726 · `a991ba3c`).
  - 12-23 — DynaForge 12-22 판(main `732eba01` · 코드 `b15ca99e`) 착지: §1 `derived_from.by` 뺌 · §5 주인 읽기 배포 · 멱등 열쇠의 옵션 넷 · §6 `new_part_contacts` 와 접촉 보고 · §8 10절점 사면체
    차례 · §9 `xyz_mm` null(RL-D34).
  - 12-23(두 번째) — StepForge D-728 · D-729(main `cbbffc0a` · 코드 `5316f4cb`) 착지: §2 모프가 관문을 못 지나면 `remesh` 먼저 · §5 간소화 CAD 를 사이에 둔 개정 · §8 10절점 사면체 차례가 세 앱 가운데 둘에서 맞음(RL-D36).
  - 12-23(세 번째) — §5 허브의 저절로 등록은 전사 공개 세션만(RL-D37). 앱이 고칠 것은 없다. §10 `study_ask` 가 도는 후보를 뺀다(pyKooCAE `32e9558c`).
  - 12-23(네 번째) — §5 단계 4 · 5 를 허브가 지었다(RL-D38). 앱이 고칠 것은 없다. 허브는 지금 판(StepForge `ready.current`)인 개정의 계획만 저절로 넘기고, 파생에 `linked_cad` · `dev_rev` · `rebind=geometric` 을
    준다. 앞 세션은 덱 등록의 출처 `source.session_id` 다.
- v1.8 덧붙임(2026-12-23 다섯 번째) — §9 `deck` 을 채우는 허브 도구가 섰다(RL-D39). 꼴은 그대로다.
- v1.8 덧붙임(2026-12-23 여섯 번째) — pyKooCAE PK-RL4 · PK-RL6 착지(main `d0aac490` · 코드 `d80bd386` · `732ccbea` · 배포는 Pre v145 부터): §7 평가기 `kmm_recipe_kcr` 와 섞는 차례 · 거절 ·
  레시피로 지은 덱의 재현 칸 · 런의 출처 · 코어 시간의 어림 낱말 · 실패한 평가의 `runs` · 요약에서 뺄 경로 셋 · §10 MCP 도구 여섯(`study_run` 은 CLI 에만) · 요약의 `est` · `unknown` · `deck_sha256`(RL-D40).
- v1.8 덧붙임(2026-12-23 일곱 번째) — 허브의 설계 사슬 착지(게이트웨이 `e04cdae` · RL-D41 · RL-D42): §7 후보 id → 설계안 id 표 · §10 `cad_op` 후보의 평가 길 · `study_tell` 크기. 앱의 꼴은 그대로다.
  청한 것 둘(없어도 돈다) — StepForge `variant_batch_result` 의 실패 줄에 `fault`(`design` · `system`), DynaForge `auto_changes` 의 `lineage` 에 갈래(이월 · 덱 일괄 후보).
- v1.8 덧붙임(2026-12-24) — 세 앱의 사본을 이은 한 바퀴(RL-D43): §6 조각이 없는 새 파트의 뜻을 적었다. StepForge 가 `fault` 를 지었다(D-736 · 아직 main 에 없음 — `failed` 줄에만, 왕복 확인이 어긋난 것은 `system`).
  DynaForge 에 물은 것 하나 — 넣지 않은 새 파트가 있는 파생을 `draft` 로 볼지.
- v1.8 덧붙임(2026-12-24 두 번째) — 받아들이기 시험 넷(RL-D44): §6 넣지 않은 새 파트는 DynaForge 다음 판부터 `draft`(위 물음의 답) · 빼기로 정한 새 파트 `added[].suggestion.decided`(StepForge 확정 · 짓는 중) · `auto_changes`
  의 `lineage.kind`(`carryover` · `variant`) · §10 평가기 `ready_deck_kcr` 와 `study deck`(v146 부터) · 덱을 짓는 로그인 노드의 KooRemapper(v146 이 푼다).
- v1.8 덧붙임(2026-12-24 세 번째) — 연구가 읽을 덱 · 모프 기저를 클러스터에 넣는 허브 도구(RL-D46): §10. 청한 것 — SmartTwinMCP 의 `folder` 칸과 도구 `study_deck`.
- v1.8 덧붙임(2026-12-24 네 번째) — 전처리 Pre v146 배포(dev 헤드 · Drive): §10 로그인 노드의 `study_tick` 과 `ready_deck_kcr` 가 이 판부터 된다. 운영 설치는 사람 몫(RL-D47).
- v1.8 덧붙임(2026-12-24 다섯 번째) — DynaForge 12-24 판(`dist-20261224-074051Z` · 코드 `2c5e0b45` · 바이너리 `cf8ec376`) 착지: §5 멱등 열쇠의 옵션 다섯 · §6 `new_part_velocity` 와 `added[].velocity` · 넣지 않은 새 파트는 이 판부터 `draft` ·
  `auto_changes` 의 `ready.main_deck` · `lineage.kind`(RL-D48).
- v1.8 덧붙임(2026-12-25) — StepForge D-730 ~ D-736(main `87716778` · 코드 `176fda66` · `dist-20261224-190028Z`) 착지: §4 기억은 파트를 따른다 · §5 앞 개정을 안 따라온 덱(`left_behind` · `off_place` · `already_in_deck`)과 허브의 멈춤
  `deck_off_place` · §6 `leave_out` · §7 새 치수와 연산 · `fault`(RL-D49). DynaForge 와 pyKooCAE 가 고칠 것은 없다.
- v1.9(2027-01-02) — §9.1 파트 이용률 한 줄의 꼴(피크 ÷ 한계 · 한계의 정본은 KMM 의 `part_yield` 목록 · 케이스는 DOE × 단계 · 모르면 null · 빠진 것이 있으면 경량 창 규칙을 걸지 않음 · 문턱은 사람). 묶음은 덱 하나 · 200 줄 · `total` · 창을 낼 면은 StepForge 가 후보를 내고 사람이 고름. 세 앱 회신 반영, 짓기 전(RL-D51). §7 에 빠진 런이 있는 KPI 의 판정을 더함(RL-D52).
