# 체크리스트 — 자동 파이프라인

> 계획은 [PLAN.md](PLAN.md), 결정은 [context-notes.md](context-notes.md).

## 파악 · 결정

- [x] 개념 제안(11-26) — 감지 · 규칙 · 해석 앱 계약 · 원장 · 보고서 다섯 층
- [x] 사용자 결정 다섯(11-27 — AP-D1 ~ AP-D5, 모두 권장안)
- [x] RA 시스템 연계 3종 원문 대조(RA `04a147e` 문서 §6 — 양식 · 계정 · 공간 · 게시판 지정 게시)
- [x] 계획 · 체크리스트 · 결정 기록

## M0 계약 굳히기

- [x] `contract.md` — 원천 `auto_changes` + 해석 다섯 · subject · 결과 봉투 · 상태 낱말 · idem_key 규칙(v1, 11-27)
- [x] `portal-api.md` — 포털 표 · 엔진 박자 · 창구 · 신원(11-27)
- [x] 계약 도구 이름이 심의 좌석 자유 조회 접두(`_FREE_ALLOW`)와 안 겹치는지 확인(D-18 — `auto_` 없음, 11-27)
- [x] 앱 코드 조사 → 계약 v1.1(AP-11)
- [x] 앱 요청서 `requests/` — StepForge · DynaForge · ThermalShock · KooSlurm · ODB 허브(11-27)
- [x] 보냄(11-27) — StepForge(stepforge-d4) · DynaForge(kooremapper-4a) · KooSlurm(smarttwinmcp-c8)
- [x] 받음(11-27, AP-28) — StepForge(사람이 정하는 개발 단계 칸 `set_revision(dev_rev)`) · DynaForge(세션에 과제 · 개발 단계 칸 · 기준 없이 수치만 ·
  auto_* 만 모두 읽기) — 둘 다 가지에서 짓고 main · Drive 는 87 의 다음 운영 회차에. KooSlurm(c8)은 앞 질문에 막혀 아직 못 읽음
- [x] 개발 단계를 나중에 넣어 풀린 항목의 막힘 줄을 걷는다(11-27, AP-28)
- [x] 앱 오류 글 앞의 FastMCP 머리(「Error executing tool <이름>: 」)를 떼고 앱 낱말로 읽는다(11-27, AP-30 — StepForge 청, 머리 있는 꼴 · 없는 꼴 둘 다 시험)
- [x] ThermalShock — 포털 세션이 지음(11-29 AP-D9) — main `925c6b2`(TS-AP1 ~ AP5 · 사람 값 set_human_inputs · get_human_inputs · 입력 upstream (가) · 시험 116, 포털 판독을 그 파일 그대로 읽어 대조) · dev 재빌드(9571 · 게이트웨이 19도구 — 쓰기는 auto_submit · set_human_inputs 둘) · Drive SIF(파일 sha256 `4c92cacf…` · 캐시 열쇠 `74f621df…` · 되돌림 `dist-20261129-133958Z`)
  - [ ] HE팀 열충격 운영자 정의에 `set_human_inputs`(confirm) · `auto_submit`(writes) — cae00 에 새 판이 뜬 것을 확인한 뒤(정의에 박스에 없는 이름을 적으면 그 박스 동기화가 통째로 rc 2 로 멈춘다). 그때까지 dev · cae00 에 「목록 밖 쓰기 he-calc-thermalshock」 ⚠ 가 뜬다 — 정상
  - [ ] HE팀 DynaForge 운영자 정의에 `set_campaign_settings` · `import_session_files` · `heaxkooremapper_mcp_auto_submit` · `heaxkooremapper_mcp_auto_cancel`(writes) — 같은 까닭으로 cae00 운영 노드의 DynaForge 가 `6fbe98f`(도구 130)로 떠 그 박스 게이트웨이 `/tools-map` 에 보인 뒤(받은 편지함 2026-12-03). 그림 셋 `mesh_*` 은 까닭과 함께 목록 밖(12-03 — 이름이 이미 있어 먼저 넣었다). 웹 챗의 잡 관문은 운영자 정의와 따로 `auto_submit` 을 바닥 목록으로 막는다(에이전트 서버 `e921165`)
  - [ ] SED 단위 — 원표에 없어 `config.SED_UNIT` 「원표 단위(미기재)」(짐작 안 함). 사람이 확인하면 그 한 줄
  - [ ] cae00 — 게이트웨이 `service_tools.local.json` 의 auto-pipeline 작업에 `heax-thermal_shock_mcp:auto_*` 다섯(켤 때)
- [ ] ODB 허브 요청서 — 사용자가 건넴(AP-D9) · OH-AP2 에 metrics 이름 · 단위 표를 옮김(11-29)
- [ ] StepForge `ready.parsed` 가 pipeline 반입 과제에서 늘 거짓(AP-33 — D-720 이 짚음) — SF-RL2 착지 알림 뒤 cae00 그림자에서 StepForge 원천이 `parsed` 참으로 나오는지 확인
- [x] cae00 물음 `cae00-questions.md` AQ-1 ~ AQ-9(11-27)
- [x] 87 에 넘김(11-27) → [x] cae00 답(11-28 — 사실만) → [x] 사용자 결정 AP-D6 ~ D9(11-29, 모두 권장안) → [ ] 받은 편지함 2026-11-29 에 실음
- [x] StepForge `ready.current` — main `777aaf30`(코드 `6be8e925`) · Drive `dist-20261130-001553Z`(11-30 D-711 · D-712 착지 — 앞서 가지 `58512db0`)(11-29 — draft · superseded · 개정 안 정함 · 지움은 false, 상태가 바뀌면 커서 뒤에 다시 나옴 · 지울 때도) → 규칙 틀 `ready_when` 에 `step_forge.current` 를 더함(AP-D8). `auto_changes` 자체가 아직 cae00 에 없어 먼저 넣어도 더 막히는 것이 없다. 알아 둘 것 — 새 판을 current 로 정해도 앞 판이 저절로 superseded 가 되지 않아 한 과제에 current 가 둘일 수 있다(사람이 정한다)

## M1 포털 뼈대(dev)

- [x] 표 — `auto_rules` · `auto_rule_versions` · `auto_cursors` · `auto_subjects` · `auto_runs` · `auto_run_steps` + `auto_events` · `auto_lock`(절차 저장소, `backend/app/autopipe/store.py` — 11-27 가지 `wt1127/autopipe-core`)
- [x] 규칙 스펙 검증(범위 · 트리거 · 단계 연결도 순환 · 참조 · 한도 · stage, analysis → analysis 허용 — `autopipe/spec.py`)
- [x] 감지기(묻기 · 커서는 끝까지 받았을 때만 · quiet_s · 입력 지문 · project/revision null → 막힘 — `autopipe/engine.py`)
- [x] 그림자 실행 — 판정 · auto_check 까지, 제출 없음 · 「냈을 것」 사건(cost · sync)
- [x] 끄기 스위치 `AUTO_PIPELINE_ENABLED`(기본 꺼짐 — start.sh 가 값이 있을 때만 넘김) · 권한 `feat:auto-pipeline`(grant_only) · 창구 `/autopipe-api`
- [x] 현황판 · 규칙 화면(11-27, 가지 `wt1127/autopipe-ui`) — 절차 › 「자동」 탭 `/procedures/auto`: 상태 머리 · 규칙 목록 · 편집(JSON · 검증 · 새 판) · 켜기(자동 제출은 확인) ·
  현황판 · 실행 상세(결과 봉투 · 입력 확인 · 보고서 · 승인 · 취소) · 감지 목록, 시험 `backend/tests/test_autopipe_page_in_browser.py`(가짜 창구 — 실제 창구로 보기는 백엔드 뒤)
- [x] 계약 꼴 가짜 앱(진짜 꼴 그대로 — `tests/autopipe_fakes.py`) · 시험 113(엔진 · 스펙 · 보고서 · RA · 토큰 · 창구 · 격리)
- [x] update-all 기다림(11-27, AP-26) — deploy-all 포털 `_stop` 이 내리기 직전에 `/internal/autopipe/quiesce`(공유 시크릿) — 새 박자 멈춤 + 도는 박자가 접히기를
  `HWAX_AUTOPIPE_WAIT_S`(300) 기다림. 해석 잡은 기다리지 않는다(앱 쪽에서 돌고 다시 뜬 포털이 이어 묻는다). 꺼진 박스 · 옛 포털 ○, 못 기다림 ⚠

## M2 첫 해석 끝까지(cae00)

- [x] approve 단계 — 사람 한 번 누름(`POST /autopipe-api/runs/{id}/approve`) → `auto_submit`(코드 · 가짜 시험)
- [x] `auto_status` 재기동 넘기 · 결과 봉투 판정(꼴 틀림 → failed envelope_invalid · isError=false 의 error 칸도 실패) · sync 앱은 제출 답 done → 곧바로 결과
- [x] 해석별 보고서 렌더 · 시스템 계정 게시 코드(박스 파일 `auto_pipeline` 줄 · 0600 토큰 파일 · dry_run → ai-draft → mounts) · 형식 정의 `infra/ra/formats/auto-pipeline.json`
- [ ] RA 시스템 양식 등록 · 시스템 계정 · 시스템 공간(운영 — AQ 물음)
- [x] ~~서비스 PAT 만료 표시~~ — 필요 없어짐(AP-8 · AP-13 — 호출마다 15분 토큰)
- [ ] cae00 실주행 — 계약을 먼저 갖춘 앱 하나로 그림자 → approve → 결과 봉투 → 보고서 → RA 시스템 공간

## M3 ~ M5

- [x] 두 번째 해석 · DAG(upstream 넘기기 · 앞 단계 실패면 upstream_failed) · 종합 · 이전 차수 대비(코드 · 가짜 시험)
- [x] AP-D5 대체 사슬(도는 것 끝까지 · 안 낸 해석 취소 · 보고서는 「대체됨」 표지로 남김 — AP-14)
- [x] auto 단계 · 한도(박스 · 규칙 동시 · 과제당 24시간) · 야간 창
- [x] ~~알림 감지(StepForge 웹훅 또는 SP 변경 목록)~~ — 변경 목록은 계약의 `auto_changes` 묻기로 이미 받는다. 이벤트로 바꾸지 않는다(11-29 — 게이트웨이 Events 허브도 같은 원천을 30초마다 묻는 폴러이고 규칙은 조용함 1800초를 기다린다, `../mcp-modernize/context-notes.md` MM-13). 웹훅은 앱이 밀어 주는 길이 설 때
- [x] 막힌 단계 다시 확인(11-27, AP-24) — `POST /runs/{id}/recheck` · 실행 상세 「막힌 단계 다시 확인」(확인 뒤) — 같은 실행을 다시 연다
- [x] 지금 돌리기(11-27, AP-25) — `POST /rules/{id}/run` · 감지 목록에서 규칙을 고르고 줄마다 「지금 돌리기」(확인 뒤) — 켜기 전에 본 과제 · 차수에도
- [x] `ra-register-format.py --auto-pipeline`(11-27, AP-27) — 형식 등록과 박스 파일 `auto_pipeline` 줄(formats 셋 · board · token_file)을 한 번에
- [x] 과제 인사이트 보기 — 과제 보기 차수 칸에 실행(규칙 · 상태 · 단계 · 보고서 RA 게시) · 과제 목록에 `자동 N`, 권한 feat:auto-pipeline 가진 사람에게만(11-30, AP-31)
- [x] 판정 넘침 → 심의 — 사용자 결정 11-30 「사람이 눌러 시작」: 실패 · 경계 실행 화면의 「심의로 넘기기」 · 챗 중계 `delib_opts.auto_run` · 요약 창구 `GET /runs/{id}/handoff`(AP-32). 리스크 심사로는 넘기지 않는다
