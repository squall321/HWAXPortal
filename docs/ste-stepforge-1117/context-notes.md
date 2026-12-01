# 레디쉬 · 결로 연계(StepForge → ste) — 결정과 까닭

> 원문은 같은 폴더의 `reddish-request.md` · `condensation-request.md`(11-17 cae00 디지털워커 시험). 포털 · 게이트웨이 몫은 레디쉬 PT-R1 ~ R4 · 결로 P-1 ~ P-3.

## SS-1 (11-18) 전달과 받을 곳

- 사용자 지시로 원문을 StepForge(`stepforge-d4`) · ste(`smarttwinexplorer-06`) · 브리지(`koosolvercontainer-da` — `KooSolverContainer/ste_integration/bridge`)에 나눠 보냈다.
- ste 06 이 코드와 맞대 몫을 다시 갈랐다. 'STE' 앞으로 온 항목 상당수는 ste 코어가 아니라 앱 래퍼 · 해석기 스크립트라서 koosolvercontainer-da 몫이다. S-1 · S-2 검출 · S-4 · 판정 · 빌더 검사 내용 · ST-R6 · R8 · R10 · S-6 · S-9 · 래퍼 종료 규칙이 여기에 든다.
  ste 코어(06)에 남는 것은 `result/stage.json` 을 읽어 failed_stage · reason_code 싣기 · `ste_job_summary` 틀 · 앱 기본 입력 받기 · 스키마 틀 · `mine` · `get_job_file` 범위다.
- ste main · Drive 는 `1e53260` 에 묶여 있다(hwaxportal-a5 와 정한 것 — cae00 update-all · 해석기 깔기 끝을 기다린다). a5 는 11-18 세션 목록에 없어 풀어도 되는지는 사용자에게 묻는다.

## SS-2 (11-18) 파일을 ste 로 옮기는 길은 게이트웨이(P-1)가 먼저

- 잡 안에 StepForge 자격을 넣지 않는다(ST-R1 보류). ste 잡은 모두 같은 계정으로 돌아, 공용 토큰을 잡 환경에 넣으면 같은 노드의 다른 사람 잡이 읽을 수 있다(06).
- 그래서 게이트웨이가 그 사람 신원으로 StepForge 산출물을 서버끼리 받아 ste 업로드 스테이징에 넣고 `upload_id` 만 돌려준다. part-study 는 파일 모드로 돈다.
  BR-R1(레지스트리 fetch)은 이 결과를 보고 남길지 정한다.
- ste 스테이징 창구(06 확인)
  - 흐름: 그 사람의 위임 PAT 로 `POST /api/uploads` → `{id, ticket, expires_at}` → 서버끼리 `PUT /api/uploads/{id}/{파일이름}`(`Authorization: Bearer <ticket>`, 파일마다 한 번, 디스크로 흘림) → 그 사람이 `submit_job(app, upload_id)`.
  - 규칙
    - 업로드 주인은 제출자와 같아야 한다(아니면 404).
    - 한 번만 쓴다(제출 뒤 409). 티켓은 24시간이고 그 업로드 경로 밖에는 권한이 없다. 안 쓴 업로드는 24시간 뒤 지운다.
    - 파일 이름은 경로 없는 평이름이다. 점으로 시작할 수 없고 예약 이름(slurm.out · status · job.sh 등)도 안 된다. 주 입력은 앱 패턴을 따른다(part-study 는 `*.step`).
  - 크기 상한 `STE_MAX_UPLOAD_MB`(기본 10,240 MB)는 **업로드 하나에 든 파일의 합계**다(`have + got > cap`). 처음에 '파일 하나당' 으로 적었는데 06 이 바로잡았다(11-21). 앞단 nginx 는 10240m 이다.
  - sha256 은 ste 가 돌려주지 않는다. 게이트웨이가 흘리며 직접 잰다. 06 에 파일별 sha256 을 상태에 실어 달라고 청했다(급하지 않음).
- 남은 물음: StepForge 산출물을 1 MB 상한 없이 흘려 받을 REST 경로가 있는지(stepforge-d4 답 기다림).

## SS-3 (11-18) 잡 목록 소유자

- ste 는 MCP 출력에서 제출자 메일 · owner_id 를 뺐다(PA-20). 그래서 ST-R9 · PT-R4 는 `owner` 를 싣지 않고 항목마다 `mine` 만 둔다.

## SS-4 (11-18) P-1 을 지으며 본 것

- StepForge `download_artifact` 는 6000자를 넘는 답의 `data_base64` 를 접어 뺀다(chat_fold D-512). 게이트웨이는 조각을 늘 `full=true` 로 받는다. 시험의 가짜 StepForge 도 `full` 이 없으면 접게 해 두었다 — 그 칸을 빠뜨리면 시험이 깨진다.
- ste PUT 은 티켓뿐 아니라 업로드 주인 계정도 받는다(`routes/uploads.py put_file`). 그래서 게이트웨이는 위임 PAT 하나로 열기 · 올리기를 하고 티켓을 쥐지 않는다.
- ste 결함 둘을 06 에 알렸다.
  - 본문 도중 끊기면(`ClientDisconnect`) `.part` 가 남는다.
  - 업로드 상태의 `files` 가 그 `.part` 까지 센다.
  - 게이트웨이가 sha256 이 어긋나 일부러 끊는 바로 그 경우다. 고쳐질 때까지 게이트웨이는 끊긴 업로드를 `upload_id_broken` 으로 답해 쓰지 말라고 한다.
- StepForge `_download_chunk` 는 조각마다 파일 전체를 읽고 sha256 을 다시 잰다. 130 MB 파일이면 조각 130개 × 전체 읽기다. 파트 하나 STEP(57 KB)은 상관없다. StepForge 에 알렸다.
- 게이트웨이 가림(PII)은 base64 글을 거의 건드리지 않는다. 메일 · IP · 계정 꼴은 `@` · `.` 가 있어야 하고, IMEI 꼴은 Luhn 검사를 지나는 숫자 15자리 연속이 있어야 한다. 그래도 걸리면 sha256 대조가 끊는다.

## SS-5 (11-18) 읽기 도구 이름은 심의 좌석 접두를 피한다

- 요청서의 `material_gas_transport` 는 `material_` 로 시작한다. 에이전트 `deliberation.py` `_FREE_ALLOW` 가 여는 접두라, 그 이름이면 리스크 심사 · 심의 좌석의 자유 조회에 새로 열린다(D-18 — 리스크 심사에 새 길을 열지 않는다).
- 그래서 `gas_transport_lookup` 으로 지었다. 신뢰성 시험 쪽도 `reliability_test_conditions` 로 짓고 같은 시험을 걸었다. 좌석에 열지는 사용자 결정으로 따로 정한다.

## SS-6 (11-18) 공용 조건표는 만들지 않는다

- PT-R2 · P-2 의 "개인 토큰이 없으면 공용 프리셋으로 대신 받을지 묻는다" 에 쓸 공용 조건표가 어디에도 정의돼 있지 않다.
- 값을 지어내지 않는다. 토큰이 없으면 등록 안내와 "사람에게 시험 조건을 직접 묻는다" 를 답한다. 표가 생기면(누가 어떤 근거로 정하는지와 함께) 그때 잇는다.
- 조도(lux)는 TestScope 조건 어휘에 없다. 장비 사양에만 있다. 늘 null 과 까닭을 답한다.

## SS-7 (11-18) StepForge · HEAXHub 답

- **StepForge(stepforge-d4) — D-707, 그쪽 사용자 확인.** 전부 하고 두 번에 착지한다. main 은 cae00 이 `dist-20261117-215201Z` 를 받은 뒤에 민다.
  - 1차: SF-R1 `export_part_step`(산출물 kind `part_step` — `to_ste_upload` 는 안 만든다) · SF-R2 `part_outline_2d` · F-1 `cavity_openings`(조사부터) · F-2(포털 P-1 꼴) · F-8 · F-7 · SF-R6.
  - 2차: SF-R3 · R4 · R5 · F-3 · F-4 · F-5 · F-6.
  - P-1 이 기대는 `download_artifact` 조각 칸은 그대로 두고, 바꾸면 먼저 알린다. 조각마다 파일 전체를 다시 읽던 것은 이 판에서 고친다(seek · 파일 sha256 한 번).
  - 1 MB 상한 없는 REST `GET /api/projects/{id}/artifacts/{kind}/{ref}` 도 이미 있다. 게이트웨이는 사람 명의가 보장되는 MCP 조각 길을 쓴다.
- **HEAXHub(heaxhub-4b) — 그쪽 사용자 확인.**
  - 꼴: 서버 줄마다 선택 칸 `build: {commit(7자), started_at(UTC ISO)}`.
  - 값은 떠 있는 인스턴스의 것이다(런처가 SIF 를 띄울 때 SIF 안 커밋을 적는다). built_at 은 싣지 않는다.
  - 모르면 칸째 뺀다. 프록시 앱 · 커밋 없는 SIF · 옛 인스턴스가 그렇다.
  - 게이트웨이 받는 쪽은 `629f32c` 다. 꼴이 맞을 때만 그대로 싣고, 칸이 없으면 줄에도 없다.

## SS-8 (11-18) HEAXHub main 보류 해제 · build 칸 dev 확인

- 11-12 에 hwaxportal-a5 가 건 "cae00 update-all 이 끝날 때까지 HEAXHub main 을 `d7098ad` 에서 더 올리지 말 것" 이 풀리지 않은 채 남아 있었다. cae00 은 그 뒤 11-14 · 11-17 에 update-all 을 돌렸다.
- 사용자 결정으로 보류를 풀고 `118059b`(보류 기록) · `ec240e1`(build 칸)을 함께 올렸다. 보류 줄을 지우는 일은 그 기록의 주인인 heaxhub-4b 몫으로 남겼다.
- dev 실제 목록에서 허브 앱 8개에 build 가 실렸다. step_forge 는 비었는데, 떠 있는 인스턴스가 뜬 뒤 디스크 SIF 가 새 빌드로 바뀌어 허브가 판을 '모름'으로 둔 것이다.
  - 즉 dev step_forge 는 디스크보다 옛 판으로 돈다.
  - 바꾸려면 `HEAXHub/deploy/apptainer/redeploy-app.sh step_forge` 를 쓴다. 운영 중인 앱 재기동이라 사용자가 정한다.

## SS-9 (11-22) 11-21 재시험 요청의 전달

- 사용자가 운영 박스 디지털워커의 재시험 결과(요청 초안)를 dev 포털 세션에 붙여 넣고 「적합한 세션에서 처리하게」 라고 했다. 원문은 `retest-1121-request.md` 에
  그대로 뒀다(줄 사이에 낀 빈 줄만 걷었다). 초안 머리의 「보내지 않음」 은 쓴 쪽의 상태다 — 이 전달이 그 보내기다.
- 받을 곳은 11-18 과 같은 세 세션이다(SS-1). ST 의 가름은 지난번처럼 ste 06 과 브리지 세션이 코드와 맞대 정한다 — 포털이 적은 것은 어림이다.
- 세션 사이 전언은 승인이 아니다. 각 세션은 제 사용자 확인이 필요한 일(main 밀기 · Drive · 운영 반영)을 제 세션에서 확인한다.
- 게이트웨이 · 포털 몫(BG-3 · BG-4 · BG-5 · PT-1 · PT-2)은 이 리포 세션이 맡되 통합 가지를 올린 뒤에 한다(게이트웨이를 여러 가지가 함께 고치는 중).
- 수치의 출처는 운영 박스의 잡 다섯이다(요청서 「이번 잡」 표). dev 에는 그 과제 자료가 없다 — 재현이 필요한 것은 11-18 결정대로 운영 박스에서 시험한다.

## SS-10 (11-22) 세 세션의 답
- **StepForge** — D-708 로 받음. 1차(SF-1 · 2 · 3 · 8 · 9 · 11 · 12)를 갈래에 넣고 전체 회귀 중, 착지는 그쪽 사용자 확인 뒤. SF-12 의 `source` · `to_ste_upload` 는
  처음부터 없다(11-18 — 옮기기는 게이트웨이 `artifact_to_ste_upload` 한 길). SF-2 의 접촉 넓이 0 은 결함이 아니라 참값으로 보인다(창 유리와 틀이 테이프를
  사이에 두고 떨어져 있다 — 이번 판부터 `contact_zero_why` · `relation_status`). SF-11 은 「게이트웨이 바인딩이 옛 서명」 으로 봤으나 게이트웨이는 도구마다
  이름 · 설명 · 입력 스키마의 지문을 견줘 다시 모은다(소스 확인 — `_tools_fp`) — 운영 박스에서 맨 이름이 다른 인스턴스를 가리키는지 · 검색 기본 꼴
  (선택 인자는 이름만)을 본 것인지를 받은 편지함으로 묻는다.
- **ste** — 코어 몫(ST-4 · ST-5 틀 · ST-12 · ST-14 · ST-16)은 지었고 로컬 main 에만 있다(Drive 1e53260 동결 — 운영 재시험이 못 본 판). ST-10 은 ste 가
  받는다(`submit_job` 이 files 와 upload_id 를 함께). 그래서 게이트웨이의 「업로드에 텍스트 더하기」 는 짓지 않는다. ST-3(잡 한정 토큰)은 11-18 ST-R1
  결정을 다시 여는 일이라 그쪽 세션이 사용자에게 묻는다 — 이 세션은 대신 묻지 않는다.
- **브리지** — 11-17 의 19 항목과 겹쳐 Phase 7 차례. SF-5 ↔ ST-7 은 StepForge 와 맞췄다(geometry 변환은 StepForge). BG-2 를 합성 판으로 재현해 고쳤다
  (단면 끝점 잇기를 허용오차 사다리로 — 운영 두 판이 이 원인인지는 진단기 숫자로 가린다). **새 결함 — part-study 레디쉬 길이 mm 좌표를 m 로 읽어
  1000배 판을 풀었다**(같은 케이스 침투깊이 0 mm → 좌표만 줄이면 35.49 mm · 기준 34.97). 운영에서 part-study 의 reddish 단계가 ok 로 끝난 잡의
  수치는 쓰지 않는다 — 받은 편지함으로 알린다.

## SS-11 (11-23) cae00 답 — 받은 편지함 2026-11-22 Q6 ~ Q10 · Q15
- **Q6 · PT-2(StepForge 줄의 build)** — `list_tool_apps` 의 StepForge 줄에 `build` 가 **없다**(리스크 · Laminate · MaterialTwin · WDA · thermal · web_research ·
  DocForge · PaperIngest 줄에는 있다). 허브 서버 목록(`/api/v1/mcp/servers`)의 StepForge 항목은 못 봄 — 인증이 필요한 창구라 401.
  인스턴스 시각과 디스크 SIF 시각은 견줄 것이 없었다 — 그 박스의 StepForge 인스턴스는 0 이다. 운영 StepForge 는 운영 노드에서 돌고 그 박스는 그쪽으로 잇기만
  한다. 그래서 dev 의 「떠 있는 인스턴스보다 디스크 SIF 가 새로우면 비운다」(SS-8)와는 다른 까닭일 가능성이 크다고 답했다. 그 박스 디스크의 SIF 는 동결
  되돌림용 사본(11-15 판)이다(같은 라운드에 update-all 이 그 사본을 덮은 일은 `../leftovers-1121/context-notes.md` L21-24 의 4).
- **Q7 · BG-5 · PT-1(토큰 없는 계정의 `reliability_test_conditions`)** — 못 봄. 신뢰성 시험 앱에 개인 토큰을 등록하지 않은 계정이 있어야 해서 사람 몫이다.
- **Q8 · SF-11** — `search_tools(query="leak_report", detail=true, limit=1)` 의 인자에 `parts` 가 **있다**(`array` 또는 `null`). `list_tool_apps` 의 StepForge 줄은
  **1** 이다. 지금 판의 게이트웨이 서명에는 그 인자가 있다 — 재시험 때 왜 안 보였는지는 가리지 못했다.
- **Q9 · Q10(SF-10 테이프 이름 꼴 · SF-6 인쇄 사양 그림)** — 그 박스에서 볼 수 없다. 과제 자료를 아는 사람에게 넘겼다(사용자 경유, 11-23).
- **Q15(ST-3 주소)** — 아직. ste 헤드 `.env` 의 `STE_STEPFORGE_BASE` 는 사람이 사용자 시점에 넣는다.
- 같은 라운드의 ste — staging `269f8c4` 을 받아 두었고, 도는 잡(11-23 14:50 기준 17)이 0 이 되면 저절로 바꾼다. 그 사이 dev 가 새 ste 판을 내면 기다림을 다시 건다.


## SS-12 (11-24) cae00 답 — 받은 편지함 2026-11-23 Q22 · Q25

- **Q22 ste** — 6-1 아직 안 함(도는 ste 잡 14). 그쪽 사용자 결정 「잡 0 이 되면 6-1 → 6-2 자동」 — 10분마다 보고 두 번 잇달아 0 이면 돈다(기한 11-26 00:00).
  6-1 의 세 파일 sha256 맞춤 · Drive staging `859a02db7d93` 확인 · 되돌릴 판 사본(`1e53260`) 떠 둠. update-all 은 옵션 없이 돌아 §2c 가 ste 를 배포하지 않았다(6-2 는
  그 스크립트가). ST-3 넣지 않음 — fetch 확인 없음. **그래서 ste 두 세션 · 브리지는 그 자동 교체가 끝났다는 답이 올 때까지 동결을 이어 간다** — 그 사이 Drive
  staging 이 바뀌면 그쪽 스크립트가 다른 판을 깐다.
- **Q25 StepForge D-708** — 운영 노드 `mcp_tools` 207 · `build.sha` `edcddf44` · reddish_geometry `geometry.builtin`(rounded_rect · 모서리 0.8 · 구멍 1) ·
  `edge_groups` 넷(3 · 7 · 4 · 4 변). 기본 응답이 147,749자라 챗 자르기(60,000)에 접혀 `full=true` 로 다시 봤다 — StepForge 에 넘김(L21-28 넘김 5).
  `list_tool_apps` 의 build 칸 아니오(허브가 띄우지 않은 앱이라 설계대로 — L21-28 넘김 4). 동결 사본 그대로(sha `36fc303a…` · mtime 11-15), ○ 동결 줄 뜸.

## SS-9 (11-21 ~ 11-24) ste 업로드 고침과 게이트웨이 맞추기

- ste 06 이 업로드 결함 둘을 고쳤다(`4e2bf0b`, 로컬 main · 스테이징 확인 — 운영 반영은 그쪽 사용자 확인 뒤).
  - 끊긴 PUT 의 조각은 `.<무작위>.part` 라 목록 · 제출에 끼지 않고 어떻게 끝나든 지워진다. 끊김은 400 이다.
  - 상태의 `files` · `bytes` 는 점 파일을 세지 않는다.
  - 같은 이름을 다시 올리면 바꿔 넣고, 상한 셈에서 옛 크기를 뺀다.
  - PUT 답과 `GET /api/uploads/{id}` 에 `sha256: {파일 이름: hex}` 맵이 생겼다. PUT 답의 `bytes` 는 전부터 업로드 합계다.
- 게이트웨이는 그에 맞춘다(가지에서 짓고 동결이 풀리면 올린다).
  - ste 가 sha256 을 주면 게이트웨이가 흘려 보내며 잰 값과 맞대어, 전송 구간까지 검증한다.
  - 올리기를 끊은 뒤에는 업로드 상태를 다시 읽는다. 그 파일도 `.part` 도 목록에 없으면 같은 `upload_id` 를 다시 써도 된다고 답한다. 옛 ste 처럼 `.part` 가 남으면 지금처럼 `upload_id_broken` 이다 — ste 판을 짐작하지 않고 상태로 가른다.

## SS-13 (12-01) BG-3 큰 파일 · cavity_step — 깨질 자리를 코드로 짚고 진짜 전선 하네스로 옮겨 봄

사용자 결정 12-01(cae00 은 이번 주 업데이트 없음 — 운영 답이 필요 없는 남은 개발을 지어 둔다). 게이트웨이 가지 `wt1201/ste-ops`(`187254c`), 포털 같은 이름 가지.

- **결함 하나 — 게이트웨이를 SDK 2.x 로 올린 판(8차, 게이트웨이 `3900e1c`)에서 옛 세대 앱의 1 MiB 넘는 결과가 모두 실패한다.** SDK 2.x 클라이언트
  (`mcp/client/streamable_http.py` 의 `DEFAULT_MAX_SSE_EVENT_SIZE = 1024 * 1024` → `httpx2/_sse.py` 가 SSEError)는 SSE 한 사건을 1 MiB 까지만 받는다(1.x 의
  httpx-sse 는 상한이 없었다). 옛 세대(initialize)로 붙은 앱은 답을 SSE 로 내고, StepForge 조각 하나(1,000,000 바이트 → base64 1,333,336자)는 그 상한을
  넘는다. 그래서 `artifact_to_ste_upload` 가 **첫 조각에서** 「heax-step_forge: … 자격증명으로 호출하지 못했습니다 (ExceptionGroup(…))」 로 멈춘다 — 자격 문제로
  읽히는 글이라 원인을 짐작하기 어렵다. 새 세대(2026-07-28)는 JSON 한 덩이로 답해 걸리지 않는다 — dev StepForge 는 새 세대라(`/health` mcp.backend_eras)
  dev 실호출로는 이 결함이 안 보인다. cae00 의 운영 StepForge(11-24 판 — SDK 1.x)는 옛 세대라 8차 게이트웨이를 받는 순간 큰 파일 옮기기가 깨진다.
  같은 상한이 옛 세대 앱 전부(심의 · RA · MXWP · SignalForge · DocForge · ste · SmartTwin MCP 등 — dev `/health` 의 legacy 줄)의 1 MiB 넘는 결과에 걸린다.
- **고침** — 게이트웨이 손잡이 `GATEWAY_BACKEND_MAX_EVENT_BYTES`(기본 128 MiB — 받는 본문 상한과 같은 값, 1.x 의 '상한 없음' 과 거의 같고 메모리는 지킨다) ·
  `/health` 의 `mcp.max_backend_event` · 기동 줄. 상주 세션 · 단발 세션(사람별 위임) 둘 다 같은 `_mcp_session` 을 지난다. 박스 설정은 없다.
- **나머지 자리는 코드로 짚어 문제없음** —
  - 받는 본문 상한 `GATEWAY_MAX_REQUEST_BODY`(128 MiB)는 이 길에 없다 — 바이트는 게이트웨이로 들어오는 요청을 지나지 않는다(StepForge 조각 → PUT 본문).
  - 흘려 보내기 — 본문 생성기(`body_stream`)가 조각마다 base64 를 풀어 httpx PUT 에 흘린다(통째로 쥐지 않는다). 129.7 MB 에서 최대 RSS 증가 30 MB.
  - 대조 — 조각마다 `file_sha256` 이 처음과 같고 자리(offset)가 맞아야 하며, 끝에 흘려 잰 sha256 · 바이트가 맞아야 하고, ste PUT 답의 sha256 맵과도 맞댄다
    (`ste_verified`). 가림(개인정보) · 근거 원장이 base64 를 건드리면 sha256 이 어긋나 끊긴다 — 무작위 바이트 · 실제 STEP 둘 다 맞았다.
  - 시간 — 전체 `GATEWAY_STE_UPLOAD_TIMEOUT_S`(1800초) · 조각 한 번 `GATEWAY_CALL_TIMEOUT`(600초). 129.7 MB 가 루프백에서 21초.
  - ste — `STE_MAX_UPLOAD_MB`(10240 — `backend/src/ste/config.py`) · PUT 은 디스크로 흘려 쓰며 sha256 을 잰다(`routes/uploads.py`).
  - nginx — 포털 정문은 `client_max_body_size 10240m`(`infra/nginx/hwax.conf.tmpl`) · `/ste/` 는 `proxy_request_buffering off`(`gen-nginx-conf.sh`) · stcx 앞단
    도 같다(ste `deploy/nginx/ste-stcx.conf.snippet`). dev 게이트웨이는 ste 헤드로 바로 간다.
  - StepForge — 조각 상한 `STEPFORGE_MCP_DOWNLOAD_MAX`(1,000,000) · offset 길에는 파일 크기 상한이 없다 · 파일 sha256 은 (경로, mtime, 크기)마다 한 번(D-707).
  - cavity_step — `build_cavity` 잡이 `export/cavity.step` 을 ref 빈칸으로 등록한다(StepForge `core/job_worker.py`) → 도구는 ref 를 싣지 않고 StepForge 의 파일
    이름(cavity.step)을 그대로 쓴다 — 이름 규칙을 지나고 part-study 의 `*.step` 에 맞는다.
- **재현 방법(dev, 사람 PAT 없이)** — 게이트웨이 시험 `test_BG3_진짜_전선으로_StepForge_조각을_ste_에_흘려_sha256_이_맞는다`. 가짜는 둘뿐이다 — StepForge
  `_download_chunk` 답 꼴을 그대로 내는 앱(1.x — 옛 세대 SSE 길) · ste 처럼 흘려 쓰는 PUT 을 하위 프로세스(진짜 소켓)로 띄우고, 게이트웨이의 진짜 길
  (`_call_tool_body` 사람별 위임 → 단발 세션 → 가림 · 근거 원장 → 본문 생성기 → HTTP PUT)로 옮긴다. 기본 3.5 MB(조각 넷). 손으로
  `GATEWAY_BIG_UPLOAD_MB=129.7`(130 조각 · 21초 · RSS +30 MB) · `GATEWAY_BG3_FILES=<파일:…>`(dev StepForge 의 실제 cavity.step 셋 26,678 · 50,228 · 56,489 B ·
  46.6 MB step_export — 다 sha256 이 맞고 ste_verified). 고침 전 상한(1 MiB — `GATEWAY_BACKEND_MAX_EVENT_BYTES=1048576`)으로 돌리면 첫 조각에서 붉다.
  세 전선(1.x · 2.x 옛 세대 · 2.x 새 세대)의 1.4 MB 결과 시험도 더했다.
- **사람 PAT 실호출은 하지 않았다** — 이 세션의 PAT 는 만료됐고, 새 PAT 를 만들지 않았고, 게이트웨이 공유 토큰에 사람 머리를 실어 그 사람인 척 부르지도 않았다
  (그 사람 명의의 ste 업로드가 생긴다). 사람이 PAT 를 넣은 셸에서 돌릴 명령은 포털 `infra/scripts/ste-gateway-check.py upload`(이 가지에서 더함 — 에이전트 서버
  venv 로, `--expect-file` 로 StepForge 디스크 원본과도 맞댄다). dev 는 StepForge 가 새 세대라 고침 없이도 지난다 — 그 실호출은 dev 실물 길(그 사람 권한 ·
  위임 · ste 헤드)의 확인이고, 결함 재현은 위 하네스가 한다.
- **곁에서 본 것 둘(고치지 않음)** — ① AIDataHub `api_server/src/api/services/mcp_federation.py` 도 SDK 2.x `streamable_http_client` 를 기본값(1 MiB)으로 연다 —
  옛 세대 앱의 큰 결과를 연합할 때 같은 실패가 난다(그 리포 세션 몫). ② 게이트웨이 시험을 `pytest test_gateway.py` 처럼 **파일 이름을 적어** 돌리면 start.sh
  시험의 `stop` 이 명령줄에 `gateway.py` 가 든 pytest 를 게이트웨이로 알고 내린다(종료 143). `pytest -q`(이름 없이)로 돌린다.
