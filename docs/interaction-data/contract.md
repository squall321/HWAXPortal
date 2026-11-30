# 상호작용 데이터 — 리포 사이 계약(M0 · M1 ~ M7)

> 계획 [PLAN.md](PLAN.md) · 결정 [context-notes.md](context-notes.md)(IX-1 ~ IX-10). 이 문서가 정본이다 — 포털 · 게이트웨이 작업자가 같이 읽는다. 바꿔야 하면 바꾸지 말고
> '계약 변경 제안' 으로 알린다.

## 1. 스위치(모두 기본 꺼짐 — 끄면 지금과 바이트까지 같다)

| 자리 | 키 | 하는 일 |
|---|---|---|
| 포털 `infra/.env` | `INTERACTIONS_ENABLED=1` | 수집기(가져오기 · 옮기기) · 공유 창구 · 내 기록 · 분석가 화면. 꺼지면 창구 404 · 수집기 안 돎 |
| 게이트웨이(환경 또는 곁 `provision.env` — TS-9 와 같은 읽기) | `GATEWAY_INTERACTION_CAPTURE=1` | 도구 호출 원문을 수집 창고(spool)에 덧붙임 · 내부 가져가기 창구 · `share_conversation` 도구 |

update-all 끝 요약 「있는데 안 켠 것」 에 둘이 ○ 로 뜬다(켜는 법 붙여).

## 2. 저장소 — 포털 `interactions.sqlite`(IX-10 — IX-7 의 PostgreSQL 을 뒤집음)

- 자리는 데이터 레지스트리로(대화 저장소 `conversations.sqlite` 와 같은 꼴), WAL. 백업은 `backup-local.sh` 의 portal 대상에 더한다. Drive · 조각 동기화에 싣지 않는다.
- 표
  - `events` — 한 줄 = 한 사건. 칸 `id`(ULID) · `ts`(초) · `surface`(`web_chat` · `web_delib` · `think` · `routine` · `procedure` · `mcp_call` · `tool_search` ·
    `shared_claude` · `risk` — S7 리스크 앱, §10) · `actor`(이메일, 소문자) · `affiliation` · `client`(브라우저 · Claude Code · Claude Desktop · 앱 이름 · 판) · `conv_id` ·
    `turn_id` · `corr`(게이트웨이 연결 ID) · `rid` · `via`(게이트웨이 낱말 그대로 — `pat` · `chat` · `procedure` · `mcp-app` · `gw-token` · `service`, 게이트웨이 밖 원천은 비움 · §9) · `app`(백엔드 키) · `tool` · `model` ·
    `status`(`ok` · `error`) · `ms` · `tokens_in` · `tokens_out` · `input`(글) · `output`(글 — 한 줄 상한 1 MB, 넘으면 앞부분) · `output_chars`(원문 크기) ·
    `output_sha256` · `meta`(JSON) · `source`(옮겨 온 저장소 이름) · `source_ref`(그 저장소의 id — `UNIQUE(source, source_ref)` 로 한 번만).
  - `shared_sessions` — 공유한 Claude 대화. `id` · `owner` · `session_id`(같은 세션은 덮어씀 — `UNIQUE(owner, session_id)`) · `title` · `client` · `created` ·
    `updated` · `messages`(JSON 압축 — zlib) · `chars` · `kind`(`tool` — 도구로 받은 것 · `transcript` — 기록 파일 원문) · `raw`(기록 파일 원문 — 가린 뒤 zlib,
    `transcript` 만 · §9).
  - `ingest_cursors` — 가져오기 자리(`source` → `cursor`).
  - `view_audit` — 원문 열람 감사(`ts` · `viewer` · `owner` · `event_id` 또는 `shared_id` · `action`).
  - `erase_marks` — 지우기 표지(`actor` · `upto`). 지운 사람의 그 시각까지 기록을 수집기가 다시 옮기지 않는다(§9).
- 지우기 — 본인 청구는 그 사람의 `events` · `shared_sessions` 를 지운다(M5 가공층 · 임베딩도 같은 id 로 — M5 몫).

## 3. 게이트웨이 수집 창고(spool)와 가져가기

- **덧붙이는 자리** — SDK 바깥 처리기(`_call_tool_entry`)에서 호출이 끝난 뒤 한 줄(JSONL). 칸 `ts` · `corr` · `rid` · `actor` · `via` · `client`(initialize 의
  clientInfo name · version) · `tool`(노출 이름) · `backend` · `orig`(원래 이름) · `args`(가림 뒤) · `result`(content 글을 이은 것 + structuredContent JSON — 가림 뒤,
  1 MB 상한) · `result_chars` · `result_sha256` · `is_error` · `ms`. 실패한 덧붙이기는 호출을 막지 않는다(로그 · 셈만).
- 자리 `GATEWAY_INTERACTION_SPOOL_DIR`(기본 게이트웨이 곁 `interaction_spool/` — gitignore) · 조각 64 MB 회전 · 전체 상한 `GATEWAY_INTERACTION_SPOOL_MAX_MB`(기본 2048 —
  넘으면 오래된 조각부터 버리고 `dropped` 를 센다).
- **가져가기**(서비스 자격만 — `Authorization: Bearer <GW_TOKEN>` 정확히 한 번, `X-Forwarded-*` 가 실리면 받지 않음 — 결과 손잡이 내부 창구와 같은 막기)
  - `GET /internal/interactions?cursor=<글>&max=500` → `{events: [...], next_cursor, more}` — cursor 가 비면 가장 오래된 것부터.
  - `POST /internal/interactions/ack` `{cursor}` → 그 자리까지 다 읽힌 조각을 지운다.
- `/health` 에 `interactions: {enabled, spool_bytes, segments, dropped, errors, oldest_ts}`.
- 포털 nginx 는 `/mcp-gw/internal` 을 이미 막는다(TS-9 의 nginx 줄).

## 4. 비밀 가림(두 리포가 같은 규칙 — 같은 시험 벡터)

- 칸 이름(대소문자 무시)이 `authorization` · `token` · `access_token` · `refresh_token` · `api_key` · `apikey` · `x-api-key` · `secret` · `client_secret` · `password` ·
  `passwd` · `cookie` · `set-cookie` · `session` · `private_key` 이거나 그 말로 끝나면 값을 `<가림:칸>` 으로.
- 글 안의 꼴 — 차례는 **PEM → 칸 이름 → Bearer → JWT**(§8). PEM 비밀 키 덩어리 → `<가림:pem>`(`-----BEGIN … PRIVATE KEY-----` 사이 전부) ·
  `Bearer <글>` → `Bearer <가림:bearer>`(Bearer 뒤 구분은 빈칸 · 탭) · JWT(`eyJ` 로 시작하는 세 마디 점 이음) → `<가림:jwt>`.
- 시험 벡터 — 이 문서 끝 부록의 다섯 줄을 두 리포 시험이 그대로 쓴다.

## 5. 공유 길(M2)

- **게이트웨이 로컬 도구 `share_conversation`**(캡처 스위치가 켜졌을 때만 등록) — 설명 「사람이 '이 대화를 공유해' 라고 청한 때만 부른다」.
  인자 `title` · `messages: [{role: user|assistant, content}]` · `session_id?` · `client?`. 호출자 PAT 를 포털 `POST /interactions/share` 로 그대로 넘긴다
  (`save_conversation` 과 같은 길 — 주인 = PAT sub).
- **포털 `POST /interactions/share`**(PAT 또는 세션 + CSRF · `INTERACTIONS_ENABLED`) — 본문 `{session_id?, title?, client?, messages?: [...], transcript?: <Claude Code
  기록 JSONL 글>}`(둘 중 하나 · 50 MB 상한). 같은 `session_id` 는 덮어쓴다. 서버도 가림을 한 번 더.
- **PC 킷** — 토큰 화면 설정 배치의 선택 칸 「내 Claude 대화를 포털에 공유」(기본 끔). 켜면 ① Claude Code 사용자 명령 `/hwax-share`(지금 세션의 기록 파일을 올리는
  작은 PowerShell 을 부른다 — 없으면 `share_conversation` 으로) ② 선택 — 세션 끝 자동 올리기(`SessionEnd` 훅). 끄고 다시 돌리면 걷는다(토큰 절감 E 와 같은 표지 꼴).

## 6. 열람 · 지우기(M3)

- `GET /interactions/me?q=&surface=&before=` · `GET /interactions/me/{id}` · `DELETE /interactions/me`(전부 지우기 청구 — 확인 글) — 본인만.
- 권한 `feat:interaction-analyst`(`grant_only` — 「전부」 · 관리자 전권에 딸려 오지 않는다). `GET /interactions/admin/search` · `GET /interactions/admin/{id}` —
  원문 열기마다 `view_audit` 한 줄.
- 화면 — 「내 기록」(모든 사용자) · 관리 › 「상호작용 기록」(분석가만). 꺼진 박스에서는 메뉴가 없다.

## 7. 알림 문구(초안 — 사람이 확정)

「이 포털을 거친 대화와 도구 호출은 기록되어 품질 개선과 지식 정리에 쓰입니다. 원문은 본인과 지정 분석가만 보며, 언제든 지우기를 청할 수 있습니다.」 — 토큰 화면 ·
웹 챗 첫 화면 · 게이트웨이 initialize instructions · `share_conversation` 설명에 싣는다(켜졌을 때만).

## 부록 — 가림 시험 벡터

| 들어감 | 나옴 |
|---|---|
| `{"Authorization": "Bearer abc.def"}` | `{"Authorization": "<가림:authorization>"}` |
| `{"args": {"api_key": "k-123", "q": "응력"}}` | `{"args": {"api_key": "<가림:api_key>", "q": "응력"}}` |
| `curl -H 'Authorization: Bearer x1y2z3'` | `curl -H 'Authorization: Bearer <가림:bearer>'` |
| `토큰 eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ4In0.c2ln 끝` | `토큰 <가림:jwt> 끝` |
| `{"user_password": "p@ss", "count": 3}` | `{"user_password": "<가림:user_password>", "count": 3}` |

## 8. 짓고 나서 정한 꼴 — 게이트웨이(`wt1124/interactions` `f28ae6c`, 11-24)

- **자리** — 창고 기본 자리는 게이트웨이 곁이 아니라 결과 손잡이 · 그림 보관과 같은 체크아웃 밖 규칙(데이터 루트의 `interaction_spool`, 원장이 리포 안이면 리포
  옆 `<리포>-interaction_spool`, `GATEWAY_INTERACTION_SPOOL_DIR` 이 덮음). 조각 `ix-<첫 줄 ms>.jsonl` · 0600 · 폴더 0700.
- **호출을 늦추지 않는 법** — 처리기는 칸만 대기열에 넣고 돌아가고, 가림 · 쓰기는 일꾼 스레드 하나(대기열이 차면 버리고 `dropped`).
- **`args`** — 1 MB 를 넘으면 앞부분 글이 되고 `args_chars` 칸이 붙는다(객체가 아닐 수 있다). **`result_chars` · `result_sha256`** 은 가린 원문 전체 기준(가리기
  전 지문은 짧은 비밀을 맞혀 보는 길이 된다). 글 블록이 하나뿐이고 structuredContent 와 같은 JSON 이면 한 번만 싣는다.
- **가림 차례** — PEM → Bearer → JWT(Bearer 먼저면 `Bearer -----BEGIN…` 덩어리가 남는다). '끝나면' 은 글자 그대로의 끝 · Bearer 뒤 구분은 빈칸 · 탭 · 결과 글이
  JSON 이면 칸 이름까지 가린다. 포털도 같은 차례.
- **가져가기** — `max` 1 ~ 2000(기본 500) · 한 번에 ≤16 MB · 적어도 한 줄 · cursor 는 불투명 글(지금 꼴 `v1.<조각 ms>.<바이트 자리>` — 포털은 읽지 않는다) ·
  ack 답 `{ok, deleted, segments, spool_bytes}` · 내준 적 없는 자리 400. 내부 창구 막기는 `x-forwarded-` 로 시작하는 머리 전부로 넓혔다(결과 손잡이와 같은 함수).
- **`/health`** — `interactions: {enabled, spool_bytes, segments, dropped, errors, oldest_ts}`.
- **모든 자격을 적는다** — pat · chat · procedure · mcp-app · gw-token · service 를 다 적고 `via` 로 가른다(IX-1). 웹 챗과 겹치는 줄은 포털이 corr 로 거른다.
- **`share_conversation`** — 제목 · session_id · client 200자에서 자름 · 포털 200 · 201 둘 다 성공 · 50 MB 넘으면 보내지 않음 · 포털 404 면 「포털에서 수집이 꺼져
  있다」 · 그 호출 자체도 수집 줄로 남으니 포털 수집기는 `share_conversation` 줄을 건너뛴다(shared_sessions 와 겹치지 않게).
- **§7 알림** — 게이트웨이 지침이 가장 길 때 이미 2,031자라 계약 문구를 넣으면 2,048자를 넘는다. 들어가면 문구 그대로, 넘으면 「호출은 기록된다.」 한 줄을 싣는다
  (전체 문구는 `share_conversation` 설명에) — 이 세션 판단(권장안), 문구는 사람이 확정할 때 함께 다시 본다.

## 9. 짓고 나서 정한 꼴 — 포털(`wt1124/interactions` `be614294` ~ `88d8910b`, 11-24 — 결정 IX-20)

- **`via` 는 게이트웨이 낱말을 그대로 저장한다** — 처음 적은 여섯(§2 옛 판)은 게이트웨이를 짓기 전에 짐작한 것이다. 대응표를 두면 낱말이 셋째로 늘어 어긋날 곳만
  생긴다. 웹 챗 · 심의 · 절차처럼 포털이 옮겨 오는 기록은 `surface` 로 가르고 `via` 는 비운다.
- **`shared_sessions.raw`** — 기록 파일로 받은 공유(`kind` `transcript`)는 아는 꼴만 `messages` 로 풀고, 원문 전체는 가린 뒤 zlib 으로 `raw` 에 둔다(본인 · 분석가의
  `raw=1` 열기). 풀지 못한 줄도 잃지 않게.
- **`erase_marks`** — 본인 지우기 뒤 다음 수집 주기가 대화 저장소 · 절차 원장에서 같은 기록을 다시 옮겨 오지 않게, 그 사람 · 그 시각을 남긴다.
- **게이트웨이 줄의 열쇠** — 창고 줄에 고유 id 를 따로 두지 않는다. 포털이 `ts`(소수 초) · `corr` · `rid` · `actor` · `tool` · `backend` · `result_sha256` · `ms` ·
  인자 해시를 묶은 해시로 `source_ref` 를 짓는다(겹칠 일이 사실상 없다). 게이트웨이가 나중에 `id` 칸을 실으면 그것을 쓴다.
- **캡처가 꺼진 게이트웨이** — 가져가기의 401 · 403 은 게이트웨이 `/health` 의 `interactions.enabled` 가 참일 때만 실패로 센다(거짓이면 기다림). 그래서 게이트웨이가
  꺼졌을 때 404 를 내도록 바꾸지 않는다.
- **도구 검색 질의** — 게이트웨이 `/search-log` 를 그대로 쓴다. 30일 되돌아보기는 최근 1000줄까지만 된다 — `since` · 쪽 넘김 · 호출자 칸은 게이트웨이에 청할 것으로
  남긴다(지금 없어도 앞으로 쌓이는 것은 빠지지 않는다).

## 10. 원천 S7 — 리스크 앱 읽기 창구(리스크 앱 `wt1130/ix-read` · 포털 `wt1130/ix-read`, 11-30 — 결정 IX-21 ~ IX-23)

사용자 결정(11-30) — **지금 짓고 꺼 둔다.** 켜기는 회사 규정 확인 뒤 `INTERACTIONS_ENABLED` 를 켤 때 함께다(켜는 차례는 context-notes 끝 절).

- **창구** — 리스크 앱 `GET /api/internal/interactions?since=<epoch 초>&after=<열쇠>&limit=<1 ~ 50, 기본 20>`(HWAXRisk `app/interactions_feed.py`). 허브로는
  `<routes.env apps>/hwax_risk/api/internal/interactions`(허브 Caddy 가 접두를 떼고 넘긴다 — 앱은 `--root-path` 로 뜬다).
- **문** — 비밀은 리스크 앱 secrets.env 의 `HWAXRISK_INTERACTIONS_SECRET`(파일에서만 · 0600) = 포털 `INTERACTIONS_RISK_SECRET`. 머리
  **`X-Hwax-Interactions-Secret`** 로 보낸다(`Authorization` 은 허브 Caddy 관문의 몫 — §10 끝). 비면 **503** `interactions_off`(아무것도 내지 않는다) ·
  틀리면 **401** `interactions_secret_mismatch`(hmac.compare_digest) · 사람 신원 머리(`x-heax-sso-assertion` · `x-hwax-delegate-email` · `x-hwax-user`)나
  허브 세션 쿠키(`heax_access_token`)가 실리면 **403** `service_only`. 답의 오류 본문은 리스크 앱 꼴 `{error: {code, message}}`. 관문이 싣는
  `X-Heax-User-Email` 은 사람 표지로 세지 않는다(서비스 토큰으로 지나도 실린다).
- **답** — `{contract: "risk-interactions/1", items, next_since, next_after, complete}`. items 는 (at, key) 오름차순. 커서는 since 보다 늦거나 같은 시각에서
  열쇠가 after 보다 큰 것(after 가 비면 since 이상 — 경계는 다시 올 수 있고 포털 UNIQUE 가 거른다). 끝난 지 120초(SETTLE_S)가 지난 것만 낸다. 한 쪽은
  800만 자에서 끊는다(적어도 한 항목 · complete false). 폐기(purged)한 과제의 대상은 내지 않는다.
- **항목 `job`**(끝난 잡 — completed · failed · cancelled, at = 잡 행 updated_at) — `kind` · `key`(`job:<id>`) · `at` · `job_id` · `mode`(panels · reviews ·
  issues · synth) · `tier` · `state` · `state_by` · `error`(2천 자) · `created_at` · `finished_at` · `requester`(params.requester, 없으면 owner) · `owner` ·
  `credential`(kind 만) · `credential_email` · `llm`(glm · claude) · `consent_source` · `consent_external_by` · `modifiers` · `memo`(긴 글 꼴) ·
  `exclude_evidence_n` · `scope` · `panels_done` · `panels_total` · `chain`{root_job_id, prev_job_id, stage, round} · `target`{target_key, kind, ref_id,
  base_project_id, flow, level, level_label, close_level, verdict_candidate, verdict_final, verdict_note, verdict_by, verdict_at — 읽는 때의 값} ·
  `project`{project_id, code, name, stage, sp_task, classification, lifecycle, mcp_visibility, corpus_excluded, excluded_reason, owner} ·
  `panels`[{panel_id, panel_no, kind, issue_id, tier, status, engine, tool_mode, **conv_id**, rounds, model, llm_calls, started_at, ended_at, error,
  decision(긴 글 꼴 — **conv_id 가 없을 때만**)}] · `panels_by`(`window` — 패널 행에 잡 id 가 없어 창으로 고른다) · `issues`[{issue_id,
  anchor_cluster_key, unit_id, types, p_class, priority, rank, state, state_reason, outcome, panel_id, attempts, severity_after, judgement_after,
  grade_after, contest_note}](쟁점 잡) · `cells`{total, by_state, n_fail, n_warning, n_ok, n_na, n_undetermined, llm_calls, tokens_in, tokens_out}(카드
  대조 잡) · `experts`[{agent_key, domain, state, findings_n, coverage_status, card_basis, model, finalized_at, summary}] · `summaries`[{summary_id,
  scope_kind, scope_key, state, state_reason, model, attempts, finished_at}](종합 잡 — 서술 글은 report 항목에) · `findings`[{finding_id, panel_id,
  source_kind, source_id, agent_key, unit_id, origin, direction, domain, mechanism, mechanism_detail, change_kind, subject_key, severity, judgement,
  evidence_grade, precedent, requirement_ref, status, cluster_key}](500개까지) · `findings_total` · `trimmed`.
- **항목 `report`**(종합 보고서 판, at = created_at) — `kind` · `key`(`report:<uid>`) · `at` · `report_uid` · `version_no` · `trigger` · `flow` · `level` ·
  `level_label` · `narrative_state` · `title` · `counts` · `pages_n` · `owner` · `target` · `project` · `text`(긴 글 꼴 — `synth.render_report_md` 마크다운,
  100만 자) · `unreadable`.
- **긴 글 꼴** — `{text, chars, sha256, truncated}`. chars · sha256 은 자르기 전 전체 글의 값(메모 10만 · 결정문 2만 · 보고서 100만 자).
- **S1 과 겹치지 않게** — 웹 패널은 포털 대화(kind deliberation)를 만들어 그 대화로 돈다. 발언 · 결정문은 포털 대화 저장소에 있고 수집기 S1 이 옮긴다
  (surface web_delib). 그래서 패널은 `conv_id` 표지만 싣는다. 좌석 도구 호출 원문(rr_panel_calls)은 싣지 않는다(포털 대화 meta · 게이트웨이 S3).
  리스크 앱이 띄운 엔진 잡(started_by=app)은 에이전트 서버 S5 길에서 빠지므로 이 원천이 그 잡의 결과(쟁점 · 항목 · 보고서)를 맡는다.
- **포털이 옮기는 꼴**(`collector.risk_event`) — 둘 다 `surface risk` · `source risk` · `source_ref` = 항목 key · `app hwax_risk` · `via` 비움(§9).
  job — `actor` = requester · `input` = 메모 글 · `output` = {panels, panels_by, issues, cells, experts, summaries, findings, findings_total, trimmed} JSON ·
  `model` = llm · `status` completed→ok · failed→error · cancelled→비움 · `ms` = 끝남 − 만듦 · `meta` = 나머지 머리(+ `risk_kind job` · 메모 크기 · sha256).
  report — `actor` = owner · `input` = 제목 · `output` = 마크다운 · 리스크 앱이 잘라 보냈으면 `output_chars` · `output_sha256` 은 그쪽 값 · `meta` = 판 머리
  (+ `risk_kind report`). 커서는 `ingest_cursors` 의 risk = `{"since": …, "after": …}`.
- **포털 설정**(backend/.env) — `INTERACTIONS_RISK_SECRET`(비면 원천 off — 부르지 않고 실패로 세지 않는다) · `INTERACTIONS_RISK_URL`(비면 routes.env 의
  apps + `/hwax_risk` — 루프백 포트에 직결하지 않는다) · **`INTERACTIONS_RISK_HUB_TOKEN`**(허브 Caddy 길의 관문 자격 — 아래).
- **허브 관문 — 설정이 셋인 까닭** — 허브 Caddy 의 `/apps/<앱>` 길은 forward_auth 로 허브 authz 를 먼저 거친다. authz 는 쿠키 · 허브 PAT · 포털 PAT(그
  이메일의 허브 계정)만 받고, 모르는 Bearer 는 401, 토큰이 없으면 beta 앱(hwax_risk)은 401 이다. 수집기는 사람이 아니라 포털 PAT 를 찍을 이메일이 없다.
  그래서 게이트웨이가 허브 앱을 부르는 길(`heax_registry.token` — 허브 서비스 계정의 토큰)과 같이 허브 토큰을 Authorization 에 싣고, 앱 몫의 비밀은 따로
  머리로 보낸다(리스크 앱 `/api/auth/sso` 의 `X-Heax-Gateway-Secret` 과 같은 꼴). 주소를 직접 준 길에서는 허브 토큰 없이 부른다.
- **포털 상태** — 원천 risk 의 상태 낱말에 `off` 가 더해졌다(설정이 비었다 — 멈춤 · 실패로 세지 않는다). 404 · 405 · 503(창구 없음 · 꺼짐) · 502 · 504 ·
  연결 거부는 기다림, 401 · 403 은 본문 `error.code` 로 리스크 앱(비밀 · 사람 머리)인지 허브 관문(토큰 · 권한)인지 갈라 까닭을 말한다.

## 11. 짓고 나서 정한 꼴 — 폐기 전하기 · 가공층 · 활용(리스크 앱 · 포털 `wt1201/ix-m5`, 12-01 — 결정 IX-24 ~ IX-29)

- **리스크 앱 창구에 더한 칸**(§10 의 답 — 계약 낱말 `risk-interactions/1` 그대로, 칸을 더했을 뿐) — 인자 `purged_since`(epoch 초 · 0 이상) ·
  `purged_after`(과제 id · 200자 안), 답 `purged`[{project_id, purged_at, target_keys(5,000까지), target_keys_truncated}] · `next_purged_since` ·
  `next_purged_after` · `purged_complete`. (폐기 시각, 과제 id) 오름차순 · 폐기한 지 SETTLE_S 가 지난 것만 · 한 쪽 100 과제. 포털은 같은 쪽 항목을 넣은 뒤
  source risk 가운데 meta `project.project_id` 또는 `target.target_key` 가 맞는 줄을 지우고(원문 · 가공본 · 임베딩 · 지식 후보), risk 커서에
  `{since, after, purged_since, purged_after}` 를 쓴다. 폐기 목록이 없는 답은 옛 판으로 읽고 지우지 않는다(상태 note).
- **표 넷 더**(§2 — 같은 `interactions.sqlite`) — `processed`(사건 하나의 가린 사본 — event_id = events.id) · `processed_vectors`(요지 임베딩 · tag =
  AIDataHub /api/embed 의 공간 표지) · `knowledge_candidates` · `knowledge_sources`(후보 ↔ 근거 사건) · `capacity_daily`(KST 날마다 한 줄). 지우기는
  원문 id 를 따라 한 번에(본인 지우기 · 폐기).
- **가공층이 바깥에서 기대는 꼴** — 에이전트 서버 `/health` 의 `delib_active` · `delib_queued`(정수 — 없으면 모름 = 바쁨) · `review_active`. 요지 LLM 은
  OpenAI 호환 `POST <url>/chat/completions` 의 `choices[0].message.content`. 임베딩은 AIDataHub `POST /api/embed {texts, kind: passage}` 의
  `vectors` · `model` · `dim`(포털 대화 의미검색과 같은 함수).
- **내보내기 꼴** — 도구 검색 정답 후보는 게이트웨이 `tool_search_eval/pairs.jsonl` 의 줄({id, query, gold: ["앱키:원래 이름"], source: "interactions",
  reviewed: false, ref, note}) — 게이트웨이에 직접 넣지 않고 사람이 검토해 `POST /search-review` 로 박스 정답쌍에 올린다. A/B 재생 질문은 에이전트 서버
  `tools/delib_ab.py --questions` 의 파일(한 줄에 질문 하나 · '#' 주석).
- **지식 후보 → AIDataHub** — 승인한 뒤에만 `POST <AIDataHub>/api/records/import?auto_seq=true&external_source=hwax-interactions`(머리 `X-API-Key`),
  본문 `{records: [{_external_id: <후보 id>, title, summary, data_type, team, group, year, doc_type, status, tags, source_system: "hwax-interactions",
  content: {question, answer, source, approved_by, approved_at, candidate_id}, agents?}]}`. 답 `results[0].id` 를 후보에 남긴다. AIDataHub 를 고치지 않았다.
- **포털 창구 더** — `GET /interactions/admin/aggregate` · `/admin/failure-map` · `/admin/capacity`(관리자 · 분석가) · `/admin/failure-map/request?app=` ·
  `/admin/export/search-pairs` · `/admin/export/replay`(분석가 · 감사) · `GET /admin/knowledge`(분석가 · 승인자) · `POST /admin/knowledge`(분석가 · CSRF) ·
  `POST /admin/knowledge/{id}/decide` · `/send`(승인자 · CSRF · 올린 사람은 못 정한다). 모두 `INTERACTIONS_ENABLED` 가 꺼지면 404.
- **스위치 · 설정**(모두 기본 꺼짐 — 끄면 지금과 같다) — infra/.env `INTERACTIONS_PROCESS_S`(기본 0) · `INTERACTIONS_PROCESS_HOURS`(기본 0-7), backend/.env
  `INTERACTIONS_PSEUDO_KEY` · `INTERACTIONS_LLM_URL` · `_MODEL` · `_KEY` · `_CONCURRENCY`(기본 2) · `INTERACTIONS_AIDH_API_KEY` · `_URL` · `_RECORD`(JSON) ·
  `INTERACTIONS_DISK_MIN_FREE_GB`(기본 10 — 켠 박스의 상태판 문턱). 권한 `feat:interaction-knowledge-approver`(grant_only).

