# 체크리스트 — 상호작용 데이터 수집 · DB화 · 활용

> 계획 [PLAN.md](PLAN.md) · 결정 [context-notes.md](context-notes.md).

## M0 준비
- [x] 사용자 결정 다섯(IX-1 ~ IX-5) 기록
- [x] 저장 스키마 — contract §2 표 넷 + 포털 몫이 더한 것 둘(shared_sessions.raw · erase_marks — IX-13 · IX-14, 계약 변경 제안)
- [x] 비밀 가림 규칙(칸 이름 · 값 꼴) · 시험 꼴 — 포털 `app/interactions/redact.py` · 부록 벡터 다섯을 시험이 단언 · PC 킷 정규식도 같은 벡터(IX-15 · IX-17)
- [x] 알림 문구 — 포털 몫(토큰 화면 · 웹 챗 첫 화면, 켠 박스에서만 — `/interactions/status` 의 notice) · 게이트웨이 몫은 게이트웨이 가지 · **문구 확정은 사람**
- [ ] 회사 개인정보 · 보안 규정 확인 — **사람**

## M1 원장층
- [x] ~~DB `hwax_interactions`(AIDataHub PG)~~ → 포털 `interactions.sqlite`(IX-10) — 데이터 레지스트리 클래스(sync: none) · start.sh 경로 넘김 · 0600 · 시험 격리(IX-11)
- [x] 포털 수집기 — S1 대화 저장소 증분 · 백필, S6 루틴 · 절차 증분(IX-11)
- [x] S2 웹 챗 턴 메타 — 중계가 켠 박스에서만 답 meta.turn(모델 · 생각 · 자기검증 · 확인 카드)으로 남기고 수집기가 옮긴다(쓴 도구 · 루틴은 종전 meta — IX-12). 팀은 아직(에이전트 서버가 SSE 로 주지 않는다)
- [x] 게이트웨이 S3 — `_call_tool_body` 끝에서 인자 · 결과 원문을 스풀로(비밀 가림 · 상한 · via · corr · client) · 스풀 회전 · 넘침 알림 — 게이트웨이 `f28ae6c`(가지 wt1124/interactions → master, 스위치 `GATEWAY_INTERACTION_CAPTURE` 기본 끔)
- [x] 포털 수집기가 게이트웨이 스풀을 가져감(겹침 막기 — UNIQUE(source, source_ref) · via 그대로 · share_conversation 줄 건너뜀 — IX-11 · IX-15)
- [x] S4 도구 검색 질의 — 게이트웨이 `/search-log` 를 옮긴다(30일 백필은 1000줄 한도 — 자리 · 호출자는 **게이트웨이에 청할 것**, IX-19)
- [x] 박스 스위치 `INTERACTIONS_ENABLED`(기본 끔 — 끄면 바이트까지 지금과 같음) · 상태판 줄 · update-all ○(포털 · 게이트웨이 둘 — 3.5i) · /health/interactions(IX-16)
- [x] 백업 대상(`backup-local.sh` portal) · 레지스트리 sync: none 시험(`test_interactions_infra.py`)
- [x] 시험 · 변이 · 전체 회귀(포털) — 게이트웨이는 그 가지 몫
- [ ] dev 켜서 실제 쌓임 확인(사람 결정 뒤 — 이 가지는 dev 를 재기동하지 않았다)

## M2 공유 길
- [x] 게이트웨이 `share_conversation`(사람이 청한 때만 — 설명) → 포털 — 게이트웨이 master(수집 스위치가 켜졌을 때만 목록에 · 호출자 PAT 를 포털로 넘김, IX-3)
- [x] 포털 `POST /interactions/share`(PAT 또는 세션 + CSRF · 50 MB · 같은 세션 덮어쓰기 · 기록 파일 풀이 + 원문 가린 채 — IX-13)
- [x] PC 킷 — `/hwax-share` 명령 · 선택 `SessionEnd` 훅 · PC 쪽 비밀 가림 · 설정 배치에 선택 칸 · 박스 표시(IX-17)
- [ ] Windows 실시험(사람)

## M3 열람 · 지우기
- [x] 권한 `feat:interaction-analyst`(`grant_only`)
- [x] 내 기록 화면 · 검색 · 지우기 청구(원문 + 지우기 표지 — 가공본 · 임베딩은 M5 가 같은 id 로)
- [x] 분석가 화면 · 검색 · 원문 열기 감사 행(IX-18)

## M4 심의 · 리스크 편입
- [x] S5 심의 잡 원장 → 원장층(끝난 잡 증분) — 따로 짓지 않았다(11-29): request-1125 WD-03 이 끝난 MCP 엔진 잡을 주인의 포털 대화(source mcp)로 들이고(에이전트 서버 `/delib/conversations` · 포털 `app/agent/mcp_delib.py` · `DELIB_CONV_SYNC_S` 기본 60초) S1 수집기가 그 대화를 읽는다. 리스크 앱이 띄운 잡(started_by=app)은 그쪽에서 빠진다 — S7 몫
- [x] S7 리스크 앱 읽기 창구 · 편입 — 지음 · 꺼 둠(11-30 사용자 결정): 리스크 앱 `GET /api/internal/interactions`(가지 wt1130/ix-read — 끝난 잡 · 보고서 판, 비밀 없으면 503 · 틀리면 401 · 사람 머리 403) · 포털 수집기 원천 risk(설정 셋 · off 상태) — contract §10 · IX-21 ~ IX-23
- [ ] S7 켜기(cae00 — 사람) — 회사 규정 확인 뒤 INTERACTIONS_ENABLED 와 함께: 비밀 두 곳 · 허브 토큰 · 확인(context-notes 끝 절)
- [x] S7 폐기 전하기 — 리스크 앱이 쪽마다 폐기 목록(purged — 과제 id · 대상 열쇠, 커서 purged_since · purged_after)을 싣고(HWAXRisk `808e073`, 계약 낱말 그대로) 포털이 source risk 의 그 대상 줄을 원문 · 가공본 · 임베딩 · 지식 후보까지 지운다 — 가지 wt1201/ix-m5(IX-24)
- [x] S7 폐기 보고서의 포털 원장 층 — 리스크 앱이 창구 비밀이 있을 때만 remaining 에 portal_interactions(next_collection — 다음 수집 때 지운다), 끈 박스 보고서는 바이트까지 그대로(시험) — HWAXRisk 가지 wt1201/small2 `cc4b7e6`(IX-30 ③ · IX-31)

## M5 가공층
- [x] 밤 배치 — 가림(게이트웨이 규칙 사본 · 형제 소스와 맞대는 시험) · 가명(HMAC — 박스 비밀 키) · 앱 · 결과 신호(규칙) · 요지 · 주제 · 의도(GLM — 심의 · 띵킹 · 카드 대조 없는 때 · 동시 수 손잡이) · 요지 임베딩(AIDataHub) — 스위치 INTERACTIONS_PROCESS_S 기본 0(IX-25 · IX-26)
- [ ] 가공층 켜기(cae00 — 사람): 가명 키 · 요지 LLM · 주기(context-notes 끝 절)

## M6 활용
- [x] 집계 화면(수요 지도 · 결과 신호 — 가공층만 · 소속 5명 묶음, 관리자 · 분석가)(IX-27)
- [x] 평가셋 내보내기 — 도구 검색 정답 후보(게이트웨이 pairs.jsonl 줄 꼴 · 사람이 /search-review 로 올린다) · A/B 재생 질문(delib_ab --questions 꼴)(IX-27)
- [x] 실패 지도 보고 → 플랫폼별 요청서 초안(가린 사례 · 분석가만 · 감사)(IX-27)
- [x] 지식 후보 큐 → AIDataHub 승인 흐름(분석가가 올리고 승인자 feat:interaction-knowledge-approver — 다른 사람 — 가 승인한 뒤에만 보낸다)(IX-27)
- [ ] 지식 후보를 AIDataHub 의 무엇으로 넣을지 · 쓰기 키 · 승인자 지정 — **사람**(IX-29 Q-1) — 무엇으로는 12-01 사용자 결정 「권장안대로」(IX-30 — faq · approved), 남은 것은 team/group 값 · 쓰기 키 · 승인자(켤 때 운영)

## M7 운영
- [x] 용량 추세(날마다 한 줄 · 차는 날 어림) · 상태판(disk_low · 가공층 실패를 같은 줄에) · 복구 연습(restore-rehearsal.sh interactions)(IX-28)
- [ ] cae00 에서 복구 연습 한 번(백업이 돈 뒤 — 사람)
- [ ] cae00 받은 편지함(켜는 차례 · 알림 · 규정 확인 뒤)
