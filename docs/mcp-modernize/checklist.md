# 체크리스트 — MCP 현대화

> 계획 [PLAN.md](PLAN.md) · 결정 [context-notes.md](context-notes.md) · 공통 계약 [contract.md](contract.md).

## 파악 · 결정

- [x] 조사 네 갈래(계약 · 찾기 · 쓰는 쪽 · 사내) — audit/ (11-27, MM-1)
- [x] 스펙 2026-07-28 · Skills · Events · Python SDK 2.x 원문 확인(11-27, MM-2)
- [x] 계획 · 공통 계약 · 결정 기록(11-27, MM-3)
- [x] 사용자 결정 셋(11-27, MM-4 ~ MM-6) — 세션 없는 셋은 이 세션이 · 표지는 게이트웨이 판정으로 노출 · cae00 은 7차에 1단계까지

## M0 측정 바닥

- [x] 앱별 품질 카드 스크립트 `mcp_quality_card.py`(게이트웨이 `ea058fd` — 카탈로그 + 감사 원장, 설명 원문 · 사람 · 주소 없음, 받아 둔 파일로도 · 시험 6 · dev 실측 797 · 인자 설명 0.379 · 표지 0.343)
- [x] 감사 원장에 `isError` 결과의 사유(게이트웨이 `3d776c9` — 가린 다음 앞 200자)
- [x] 점수판이 중첩 인자(객체 · `$defs`)를 센다 · 「게이트웨이가 채움」 을 따로 — 게이트웨이 `5cf47fa`(arg_scores nested) · `5ed7083`(gateway_filled · /health contract.arg_doc_fill)
- [x] 도구 수 셋(health · tools-map · tools/list) 맞추기 — 게이트웨이 `5cf47fa`(/health contract.tool_counts 가 셋의 뜻을 말하고 /tools-map 이 REST 다리 둘까지 싣는다)
- [x] 보기 · prompts · skills 채택 셈을 날마다 원장에(`/usage-rollup`) — 게이트웨이 `0065f40`(usage-adoption.sqlite · /health adoption · /usage-rollup adoption, skills · events 갈래는 `29feeb0`)
- [x] dev 에이전트 서버 `.env` 의 16K 시절 도구 값 걷기(재기동은 확인 뒤) — 11-27 주석으로 걷음(백업 `.env.bak-20261127-mm`, M3 줄과 같은 날)

## M1 stateless

- [x] 우리 앱이 서버 → 클라이언트 채널(알림 · sampling · elicitation)을 쓰는지 확인 — 1단계에서 버려진다 — 11-29 이 세션 리포 일곱(게이트웨이 · 에이전트 서버 · AI 데이터 허브 · 리스크 앱 · 세션 없는 셋)을 훑어 0. 게이트웨이 events/stream 알림은 그 요청에 묶여(related_request_id) 요청 스트림으로 가니 stateless 에서도 산다. 앱 세션 답도 채널 0(RA · WDA 등)
- [x] 게이트웨이 세션 기댐 떼기 — 근거 원장은 신원으로만 · 재기동 막기는 비우는 동안 initialize 만 503(`7636080`)
- [x] 게이트웨이 stateless(1단계) — master `9bbc338` · dev 반영(11-27) · 실호출 확인(세션 번호 없음 · 세션 없이 / 옛 세션 머리로 tools/list 797 · tools/call 200). PC 킷(mcp-remote) 확인은 cae00 물음으로
  - [x] 에이전트 서버 루틴 실행기가 세션 번호 없이도 한 번만 연다(`df32ed2` · dev 반영)
- [x] 심의 MCP(에이전트 서버) — 이미 stateless
- [x] 앱 세션에 1단계 청(11-27) — DynaForge · RA · SignalForge · MaterialTwin · Laminate · WDA · SmartTwin MCP
  - RA(f6) — `b929a66` 로컬 커밋 · 채널 0 확인 · 배포는 RA 사용자 승인 뒤 · 아홉 항목 답 받음
    - **바로잡음 12-01(사용자 지적)** — RA 는 dev 세션에 청할 리포가 아니었다. 같은 내용을 개발 담당 요청서 [requests/report-archive.md](requests/report-archive.md) 로 — 건네는 것은 사용자, dev 로컬 21커밋은 참고 구현으로 둠(MM-15)
  - WDA(7e) — 로컬 적용 · 채널 0 · 원장은 meeting_id 로 디스크 · push 는 87 의 5차 동결 해제 뒤 · 아홉 항목 답 받음(R3 은 서버 지침으로 갈음 — 안 함)
- [x] 세션 없는 셋(MM-4) — ThermalShock `7cd9297` · 웹 리서치 `29d67f0`(stateless + 실제 전송 시험, 전체 65 · 47 통과) · PaperIngest 는 이미 stateless. 허브가 SIF 를 지음(안에 고침 확인)
  - [x] Drive 올리기 — 11-29 drive-drift 일치(열충격 `925c6b2` 판 · 웹 리서치 · PaperIngest — 「각자 니가 올려」 지시 뒤 이 세션이 올림)
- [x] SDK 2.x 2단계 — 게이트웨이 · 에이전트 서버 venv 3.11+ · AI 데이터 허브 · 리스크 앱 · 자동 파이프라인 judge(2.x 예외 가림) — 포털 몫 끝(에이전트 서버만 어댑터 때문에 못 옮김, MM-13 · MM-14)
  - [x] 게이트웨이 — master `3900e1c`(MM-12)
  - [x] 자동 파이프라인 · 절차 판정기 — 이미 「Error executing tool <이름>: 」 머리를 떼고 앱 JSON 을 읽는다(`backend/app/autopipe/gateway.py` · `procedures/judge.py` — DocForge 0.5.0 · StepForge 11-27 때)
  - [x] ~~에이전트 서버~~ — 못 옮긴다(11-29, MM-13): `langchain-mcp-adapters` 최신 0.3.2 도 `mcp<2.0.0` 을 요구한다. 심의 MCP 는 이미 stateless 이고 사람은 게이트웨이(2.x)로만 닿아 사람 쪽 영향은 없다 — 어댑터가 2.x 를 받으면 다시 본다
  - [x] AI 데이터 허브 · 리스크 앱 · 세션 없는 셋(열충격 · 웹 리서치 · PaperIngest) — 11-30 main(AI 데이터 허브 `9fa1294` · 리스크 앱 `b22a4a7` · 열충격 `2071cef` · 웹 리서치 `db8e2e3` · PaperIngest `ae63c41`) · 허브 SIF 넷 Drive(되돌리기 `dist-20261130-000828Z` · `-000952Z` · `-001057Z` · 리스크 앱은 S7 병합 `4da60b9` 로 다시 지어 `-013023Z`) · dev 게이트웨이 재기동 뒤 다섯 + StepForge 가 2026-07-28 세대 · 실호출 스모크 통과(MM-14)
  - [ ] cae00 — 8차에 받기 · 게이트웨이 /health mcp.backend_eras · AI 데이터 허브 기동 pip(받은 편지함 2026-11-30)
- [x] 앱 세션에 2단계 청(contract.md P2 · P3) — 11-27 계약과 함께 보냄(M2 첫 줄 — 「최대한 많이」 지시로 2단계도 그때)

## M2 정밀한 계약

- [x] contract.md 를 앱 세션에 보냄(11-27, 「최대한 많이」 지시로 2단계도 지금) — 정정 셋(C6 1.x camelCase · P3 2.3 머리 · C7 두 벌, `dede79ba` · `38f2884b` · C1 길잡이 `01ab9cc3`)
  - 받음 — RA(SDK 2.x 까지 · 로컬 21커밋 · 배포는 RA 승인) · DocForge(0.5.0 · 2.x · main) · DynaForge(가지 a03c02c0 · 2.x) · MaterialTwin(로컬 4커밋 · compare_materials 크래시 진짜 원인) · WDA(로컬) · MXWP(로컬 · 보안 b588a71) · ste(가지 · R1 job_events 이벤트 `list_job_events`) · Laminate(가지 · C5 는 가벼운 꼴)
  - ~~남음 — StepForge · SignalForge · SmartTwin MCP 답~~ — 셋 다 main 에 들어갔다(11-30 대조): StepForge D-712(SDK 2.x · 계약, `pyproject` `mcp>=2.3,<3`) · SignalForge 2단계(`c3ef92c` 까지 — ignored_args) · SmartTwin MCP KooSlurm `1309cddf`(C6 표지 · C4 경계) · `46806920`(R1 job_changes)
  - [ ] 착지(main · Drive) 대조 11-30 — **올리지 않은 것**: MaterialTwin(로컬 4) · WDA(로컬 4) — 둘은 5차 동결 해제(R25-16) 알림을 못 받아 기다렸다 → 11-30 알림(올릴 때는 그쪽 승인 · 8차 판은 87) · MXWP(로컬 4 — 해제 알림은 받음) · HEAXHub(로컬 1 — MaterialTwin 병합기 짝) · DynaForge(가지 `mcp-stateless` ⊂ `auto-on-c9` — 자동 파이프라인 착지와 한 판으로 87 과 맞춘다) · ste(가지 `mcp-contract` — cae00 ste 교체 뒤) · Laminate(가지 `mcp-modernize` · `mcp-sdk2` 작업 중) · RA(로컬 21 — RA 사용자 승인) → **사용자 지시 11-30 「다 올리게끔 해」 로 모두에 올리라고 보냄**(착지 값은 71 로 — request-1125 checklist)
- [x] 쓰기 분류가 확인된 읽기 목록 먼저(`8094f68`)
- [x] 게이트웨이 M2 — master `30acbf8`(dev 실확인 11-27: 표지 272 → 550 · snake 0 · would_close 139 · 들여쓰기 570 도구 · 인자 채움 93 · 감사 사유) — 판정 합치기는 그림자 기본(MM-8)
- [x] 판정기(포털 procedures.judge)가 isError 의 앱 계약 JSON 을 사람 글로(`ac13ae0a` — DocForge 청)
- [ ] 읽기/쓰기 한 판정 — 부류를 `/tools-map` 에, 쓰는 쪽 일곱 벌을 그 부류 위로(모순 0 · 모름 0)
- [x] SmartTwin `_register_direct` 가 카탈로그 스키마를 살리기(c8) — KooSlurm `69903e67`(main `058c601c` 에 듦, c8 확인 12-01)
- [x] 포털 몫 계약 — AI 데이터 허브 `7ed5dd0`(인자 설명 · 표지 0 → 100%) · 리스크 앱 `9f2086f` + 바깥 도구 인자 꼴 고침 `f534ab1` · 심의 MCP `234d016`(표지 · 설명 7,757 → 1,496자) · ThermalShock `99905fb` · 웹 리서치 `dafd506` · PaperIngest `210dc1d`(+ 보안 `4f25168`) · HE팀 운영자 목록 밖 쓰기 셋 `93d59a3b`

## M3 목적 단위

- [x] 게이트웨이 M3 — 목적 72(다앱 13 · 앱 59) · 덧씌우기 · list_tool_apps(by='purpose') · 앱 입구 · 검색 목적 층(기존 183쌍 나빠짐 0 · purpose@1 0.94 · HE app@1 0.66 → 0.89) · 보기 purpose: · prompts · skill:// 자원 · 채택 원장. master `20cc30f`(WDA 입구 읽기 format_list · 회의록 트리거 좁힘 · 목적 목록 기본 단계 뺌 3.7만 → 1.7만 자 · 리스크 입구 읽기) · dev 반영 · 올림(11-27, 사용자 「빨리 다」)
- [x] 검색 작은 고침(M2 `c1ffe6e` — 나빠짐 0)
- [x] 검색 목적 층 · `list_tool_apps(by='purpose')` · 앱 입구 `entry`(M3)
- [x] 보기 `purpose:<key>` · prompts `purpose-<key>`(M3)
- [x] 포털 보기 목적(가지 `wt1127/mm-portal`, MM-10) — `hub_view.MODES` 에 purpose · `/auth/access/view` 의 purpose_options(`/tools-map` purposes 에서 화면 칸만 — list_tool_apps(by='purpose') 37K 자를 피한다) · 목적 키는 게이트웨이 표로 검증 · 화면 목적 고르기(여럿 · 거르기 · 관련 앱) · 브라우저 시험
- [x] PC 킷 목적 고르기(MM-10) — 설정 배치의 '목적 보기로 고정' 칸(기본 끔 — 연결 머리 portal 대신 `purpose:<키>,…`) · 등록 명령 조각 같은 값
  - [x] 게이트웨이 시험 `test_E4_포털이_저장하는_보기_글을_게이트웨이가_같은_뜻으로_읽는다` 가 `MODES == (full, bundle, light)` 를 단언한다 — 게이트웨이 `f626e62` 로 목적을 더한 판도 받는다(11-29 통과 확인)
- [x] 웹 챗 목적 예산 · 좌석 · 위임 · 루틴이 목적 표를 읽음 — 에이전트 서버 main `87bcd64`(모두 그림자 기본 · dev 그림자 측정: 입구 놓침 2/10 → 0 · 토큰 Qwen −55% · Claude −88 ~ 90%) · dev `.env` 16K 값 걷고 `CHAT_TOOL_PURPOSE=on`(백업 `.env.bak-20261127-mm`)
  - [ ] cae00 그림자 기간 뒤 on 으로 16문항 A/B · 좌석은 panel_read 후보(안 3)가 먼저 · 위임 목적 예산 켜기
- [ ] 평가셋 — HE samples(app@1) · 목적 쌍(purpose@1) · 186쌍 사람 검토 · cae00 스냅숏 평가

## M4 Skills · Events

- [x] SKILL.md 를 resource `skill://hwax/<키>/SKILL.md` 로(M3)
- [x] 게이트웨이 SDK 2.x 이행 — 가지 `wt1127/sdk2`(`40461b8` · `9020d95`, 저수준 Server · 두 세대 · 전용 venv Python 3.12 · 바퀴 꾸러미 tools/gateway-wheels · 시험 1,350) — **cae00 에 venv 를 먼저 지어야 해서 master 에 안 넣음**
- [x] update-all 의 게이트웨이 전용 venv 단계(가지 `wt1127/mm-portal`, MM-9) — 내리기 전에 판 대조 → Drive `tools/gateway-wheels/<열쇠>/` 받기 · sha256 · 판 대조(심의 기다림 앞) → install.sh(내리기 바로 앞), 못 하면 내리지 않고 ✗ · 사람 몫 · 끝 요약 · §5 재프로비저닝 · 자동 복구도 같은 판정, 창구 `infra/scripts/gateway-venv.sh`(check · ensure · push-cmd)
  - [x] 꾸러미 Drive 올리기 — `py3.12-x86_64-3e95a4468388`(11-29, cae00 MQ-8 · MQ-9 답 — 31바퀴 · 9.7M · sha256 · 빈 3.12 venv 오프라인 설치 · venv 없는 자리로 update-all 받기 길 탐침, MM-12)
  - [x] Skills 확장(skills/list · get — 목적 72 · 워크플로 다섯) · Events 허브(poll · stream · 로컬 도구 events_poll — ste · SmartTwin 은 그 사람 자격으로 당겨 받기, StepForge 는 폴러) — 가지 `wt1127/sdk2` `29feeb0`(시험 1,364)
  - [x] 꾸러미 Drive 에 오른 뒤 8차에 sdk2 를 master 로 — 게이트웨이 master `3900e1c`(11-29 — master 21커밋을 가지에 합침 `92eb81c` · 전체 1,389 · dev 재기동 SDK 2.3.0 · 도구 769 · 백엔드 17 그대로 · 실호출 15/17, MM-12)
  - [ ] cae00 8차 update-all 에서 전용 venv 받기 · 깔기 · `/health` `mcp.sdk` 2.3.0 확인(받은 편지함 2026-11-29)
- [x] 게이트웨이 Events 확장(poll · stream) — `29feeb0` → master `3900e1c`(events/list · poll · stream · 로컬 도구 events_poll · 원천 넷 · 덧씌우기 event_sources.local.json). 원천 판: ste `list_job_events`(가지) · SmartTwin `job_changes`(main 058c601c) · StepForge `auto_changes`(가지) — 원천이 없는 박스는 그 이름이 안 뜬다
- [x] ~~자동 파이프라인 감지를 이벤트로~~ — 안 바꾼다(11-29, MM-13): 게이트웨이 허브도 같은 `auto_changes` 를 30초마다 묻는 폴러라, 포털이 60초 묻기 대신 events/poll 을 부르면 같은 원천을 한 번 더 건너고 cae00 허용 목록(jobs.events)만 늘어난다. 규칙은 조용함 1800초를 기다리니 지연도 안 준다. 앱이 밀어 주는 길(webhook)이 서면 그때 다시 본다
- [ ] Tasks — SDK 구현을 지켜본다

## M5 cae00 팔로업

- [x] cae00 받은 편지함 — 절 초안 `cae00-7th-section.md`(점검 MQ-1 ~ MQ-10 · 되돌리기 · 판 표) → 87 에 넘김 · 7차에 실림(답 MQ-1 ~ MQ-10 은 받은 편지함 2026-11-29)
- [x] 사내 앱 주인 요청서 13장 `requests/`(README 목록) — [ ] 사용자가 건넨다
- [ ] cae00 카드 · 평가 결과를 받아 덧씌우기 튜닝
