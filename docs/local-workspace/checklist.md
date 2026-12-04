# PC 폴더 · PC 에이전트 GLM 길 — 체크리스트

계획 `PLAN.md` · 결정 `context-notes.md`. 갈래마다 가지(`wt1201/lw-*`)에서 짓고 메인 세션이 차례로 합친다.

## A. 웹 챗 「내 PC 폴더」

### A-서버 (HWAXAgentServer — 가지 wt1201/lw-a)
- [x] `local_folder.py` — 기다리는 호출 표 · 도구 여섯(list · read · search · upload, 쓰기 허용이면 write · download) · 턴 맥락 · 셈
- [x] 크기 상한 없음 — 큰 결과는 루프 맞추기로(LW-13)
- [x] `ChatRequest.local_folder` · 턴 맥락 걸기 · 에이전트 묶음에 도구(캐시 열쇠 칸) · 시스템 프롬프트 한 줄
- [x] `on_custom_event` `local_call` → SSE `local_call`
- [x] 확인 관문이 `local_*` 를 막지 않음
- [x] `POST /local/result` · `/health.local_folder`
- [x] 시험 — 왕복 · 기한 · 남의 id · 두 번 답 · 쓰기 없는 턴에 local_write 없음 · 폴더 없는 턴의 열쇠 · 묶음 그대로

### A-포털 (HWAXPortal — 가지 wt1201/lw-c)
- [x] `LOCAL_FOLDER_ENABLED` · 기능 `local-folder`
- [x] `ChatRequest.local_folder` · 중계 조건(스위치 · 권한 · 세션)
- [x] `POST /agent/local/result`(세션 + CSRF) → 에이전트 서버
- [x] 화면 — 폴더 열기 · 막대 · 최근 폴더 · 쓰기 허락 카드 · Claude 알림 · 잠금 까닭
- [x] 브라우저 실행기 — 경로 검사 · list · read(곁 파일 · DRM) · search · write · download(같은 출처) · upload(지금 올리기 흐름) · 크기 상한 없음
- [x] 받기는 연 폴더로 — `downloadBlob` · 챗 영역 `<a download>` · 이름 겹침 ` (1)` (LW-11)
- [x] 「폴더 파일 올리기」 — 폴더 파일 목록 → 올리기 흐름 (LW-12)
- [x] 시험 — 백엔드 계약 · 소스 단언 · 화면 캡처

## B. PC 에이전트 GLM 길

### B-서버 (HWAXAgentServer — 가지 wt1201/lw-b)
- [x] `anthropic_compat.py` — 요청 · 답 · 스트림 번역, 비스트리밍 상류, 오류 꼴
- [x] `POST /pc-llm/v1/messages` · `/count_tokens` · X-HWAX-User
- [x] 한도 · 관문 역할 `pc` · 사람별 토큰 종류 `pc` · `/health.pc_llm`
- [x] 시험 — 번역 표 · 도구 왕복 · 스트림 사건 차례 · 비스트리밍 · 창 넘침 문구 · 한도 429

### B-포털 (HWAXPortal — 가지 wt1201/lw-d)
- [x] `PC_LLM_ENABLED` · 기능 `pc-llm`(grant_only)
- [x] `/agent/pc-llm/v1/messages` · `/count_tokens` 중계(자격 두 머리 · 오류 꼴 · 감사 · 본문 상한 없음)
- [x] 올리기 크기 상한 걷기 — 목적지별 `*_max_mb` 기본 없음 · nginx `client_max_body_size 0` (LW-13)
- [x] 토큰 페이지 실행기 배치 · 셸 꼴 안내
- [x] `server-setup.md`(cae00 켜는 절차 · 견주기 절차)
- [x] 시험 — 창구 · 배치 산출물

## 합치기 · dev 반영 (메인 세션)
- [x] 네 가지 합침(--no-ff) · 각 리포 전체 시험
- [x] dev 반영 — 에이전트 서버 재기동 · 포털 빌드 · 재기동
- [x] A 서버 반쪽 손 시험(SSE 받고 결과 넣기 — 남의 id 404 · 두 번 답 409) · 화면 캡처(폴더 막대 · 폴더 파일 목록)
- [x] B 손 시험 — Claude Code CLI 2.0.74 를 번역 창구에 직접(가짜 상류 — 도구 왕복 · 비스트리밍 · 창 넘침). 포털 경유 실호출은 PAT 가 있어야 해 cae00 · 사용자 몫(server-setup §5)
- [x] 업데이트 이력 · CLAUDE.md 문서 표 · 받은 편지함

## 12-01 뒤 — 「남은 것 중 해야 하는 것」
- [x] 챗 그림 · PC 문서 도우미 8 MB 걷기 — 받기 · 저장 상한 없음, 모델에 싣는 상한만(LW-19)
- [x] update-all 끝 요약 두 줄(웹 챗 폴더 · PC GLM 길) · 서버별 LLM 현황에 PC GLM 호출(LW-20)

## 남은 것
- [x] 소속 없는 사람(기본 `feat:chat` 만)에게도 폴더를 열지 — 사용자 결정(LW-15) — 12-03 「지금대로」: 소속 없는 사람은 「파일 올리기」처럼 운영자 개별 허가로 연다(기본 권한 그대로 · 코드 변경 없음)
- [x] 반대 검토(12-04 — LW-21): 폴더 · PC GLM 길 둘, 고친 것 열넷(에이전트 서버 `c23af1f` · `c336ea6`, 포털 `fdf8f0d5`), 고치지 않은 것 둘은 기록
- [ ] 실제 브라우저에서 폴더 고르기 · 쓰기 허락 · 받기 · 올리기 한 바퀴(사람 — 고르기 창은 자동 시험으로 못 연다)
- [ ] 실행기 배치를 실제 Windows PC 에서(PATH 등록 · 인증서 · 프록시)
- [ ] cae00 — B 켜기 여부 · GLM 견주기(server-setup §9)
