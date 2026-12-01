# PC 폴더 · PC 에이전트 GLM 길 — 계획

> 사용자 요청 12-01 「웹 포털은 로컬 파일을 못 써 제한되고, Claude Desktop 은 토큰이 많이 든다 — HWAX 기능을 로컬 폴더에 두고
> Claude Desktop 처럼 쓸 방법」 → 길 다섯을 견준 뒤 사용자 결정 「둘 다 할 수 있게」(④ 웹 챗 로컬 폴더 · ① Claude Code + GLM).
> 결정과 까닭은 `context-notes.md`, 할 일은 `checklist.md`, cae00 에서 켜는 절차는 `server-setup.md`.

## 1. 무엇을 짓나

| 길 | 사람이 하는 일 | 모델 · 토큰 | 설치 |
|---|---|---|---|
| **A. 웹 챗 「내 PC 폴더」** | 웹 챗에서 폴더를 연다 → 챗이 그 폴더를 훑고 · 읽고 · 찾고, 허락하면 쓴다 | 서버 Qwen · GLM 그대로(웹 챗 Claude 를 고른 사람은 Claude) | 없음 — Chrome · Edge |
| **B. PC 에이전트 GLM 길** | 내 PC 의 Claude Code 를 `hwax-glm` 실행기로 띄운다 → 로컬 파일 · HWAX MCP 는 그대로, 모델만 사내 GLM | 사내 GLM — Claude 토큰 0 | Claude Code CLI + 실행기 배치 한 번 |

둘은 서로 기대지 않는다. A 는 웹 챗만, B 는 Claude Code 만 바꾼다.

## 2. A — 웹 챗 「내 PC 폴더」

### 2.1 흐름

```
브라우저(폴더 손잡이) ──챗 요청 + local_folder──▶ 포털 ──▶ 에이전트 서버(챗 턴)
        ▲                                                    │ 모델이 local_* 도구를 부름
        │ SSE local_call {id, op, args}  ◀──── 포털 중계 ◀────┘ (도구는 답을 기다린다)
        │
        └─ 폴더에서 실행 ─▶ POST /agent/local/result ─▶ 포털 ─▶ 에이전트 서버 /local/result ─▶ 도구가 답을 받아 모델에
```

- 폴더는 **File System Access API**(`window.showDirectoryPicker`)로 사람이 고른다. 브라우저가 그 폴더 밖에는 닿지 못한다.
- 도구는 브라우저가 **실행**한다 — 미리 올리기가 아니다. 모델이 무엇을 볼지 고르고, 브라우저가 읽은 글만 도구 결과로 간다.
- 원본 파일을 서버에 저장하지 않는다. 읽은 글은 도구 결과라 그 턴의 근거(대화 서버 사본)에 남는다 — 문서 붙이기와 같다.

### 2.2 계약 — 브라우저 ↔ 포털 ↔ 에이전트 서버

**챗 요청 칸** (브라우저 → 포털 `POST /agent/chat`, 포털 → 에이전트 서버 `POST /chat` 같은 이름)

```json
"local_folder": {"name": "<사람이 고른 폴더 이름, 200자 이하>", "write": false}
```

- 폴더가 열려 있을 때만 싣는다. `write` 는 폴더 막대의 「쓰기 허용」 스위치(기본 끔).
- 포털은 **박스 스위치 `LOCAL_FOLDER_ENABLED`(기본 켬) · 권한 `feat:local-folder` · 세션 쿠키 요청**일 때만 옮긴다. 아니면 칸을 버린다(PAT 로 온
  챗은 폴더를 가진 화면이 없다 — 패널 표지 HA-20 과 같은 까닭).

**SSE 사건** (에이전트 서버 → 포털 중계 → 브라우저, 바이트 그대로)

```
event: local_call
data: {"id": "<32자 hex>", "op": "list|read|search|write", "args": {...}, "timeout_s": 60}
```

| op | args | 브라우저가 돌려줄 글 | 기한 |
|---|---|---|---|
| `list` | `{"path": "", "depth": 1}` (depth 1 ~ 3) | 항목 줄(디렉터리는 `/` 꼬리 · 파일은 크기). 항목 수 상한 없음 | 60초 |
| `read` | `{"path": "…", "offset": 0, "limit": 0}` (줄 단위, limit 0 = 끝까지) | 본문(줄 번호 없이). 크기 상한 없음 | 60초 |
| `search` | `{"query": "…", "glob": ""}` (query 는 대소문자 무시 부분 문자열, glob 은 `*` `?` 만 · 비면 전부) | `경로:줄번호: 줄` 꼴. 건수 · 훑는 파일 수 · 파일 크기 상한 없음 | 300초 |
| `write` | `{"path": "…", "content": "…"}` | 쓴 경로 · 새 파일/덮어씀 · 글자 수. 사람이 거절하면 오류 | 300초 |
| `download` | `{"url": "/…", "path": "…"}` (포털과 같은 출처의 주소만 — 그림 · 산출물 · 발표자료 등) | 받은 경로 · 크기 · 형식. 사람이 거절하면 오류 | 300초 |
| `upload` | `{"path": "…", "destination": ""}` (destination 은 올리기 목적지 id — 비면 사람이 고른다) | 스테이징 결과(파일 이름 · 크기 · 고를 수 있는 목적지). 목적지를 고르고 보내는 것은 사람이 올리기 카드에서 한다 | 300초 |

- **크기 상한은 두지 않는다**(사용자 결정 12-01 — LW-13). 모델이 한 번에 볼 수 있는 양은 모델 창이 정한다 — 창을 넘는 도구 결과는 에이전트 서버의
  루프 맞추기가 앞부분만 남기고 줄이며 화면에 그렇게 알린다(`loop_results_cut`).
- 경로는 **연 폴더 기준 상대경로**다. `..` · 절대경로 · 드라이브 문자는 거절한다. `\` 는 `/` 로 읽는다.
- `list` · `search` 는 `.git` · `node_modules` · `__pycache__` · 점으로 시작하는 폴더를 건너뛴다.
- `read` 는 글이 아닌 파일(NUL 바이트 · UTF-8 이 아님)을 거절한다. 오피스 · PDF(`pptx docx xlsx pdf …`)는 **같은 폴더의 `<이름>.hwax.md`**(문서 추출
  도우미 산출물)가 있으면 그것을 읽고, 없으면 「브라우저가 못 읽는 형식 — 문서 추출 도우미로 .hwax.md 를 만들면 읽는다」 오류다. DRM 머리
  (`isEncryptedOffice`)면 그렇게 적는다.
- `write` · `download` 는 폴더 막대의 「쓰기 허용」이 켜져 있어야 도구가 묶인다. 와도 **한 건마다 화면 카드**(경로 · 새 파일/덮어씀 · 크기 · 글이면
  앞 40줄)로 사람이 허락해야 쓴다. 카드는 `timeout_s` 가 지나면 저절로 거절이다. 같은 이름이 있으면 덮어쓰기를 카드에 크게 적는다.
- `download` 는 포털과 같은 출처(`/` 로 시작하는 경로)만 받는다 — 브라우저가 그 사람의 세션으로 받아 폴더에 쓴다. 다른 출처 주소는 거절한다.
- `upload` 는 폴더의 파일을 **지금의 챗 올리기 흐름**(`POST /agent/upload` 스테이징 → 목적지 고르기 → `/agent/upload/dispatch`)에 그대로 싣는다.
  브라우저가 스테이징한 뒤 올리기 카드를 띄우고(모델이 준 목적지가 있으면 미리 골라 둔다), 보내기는 사람이 누른다. 보낸 결과는 지금처럼 대화의
  업로드 알림 · 근거로 남아 다음 턴이 안다. 「쓰기 허용」과 상관없이 묶인다(사람이 카드에서 고르는 것이 허락이다).

**결과 창구** (브라우저 → 포털)

```
POST /agent/local/result        (세션 + CSRF)
{"id": "<사건의 id>", "ok": true, "text": "<글 — 길이 상한 없음>", "error": ""}
```

포털은 검증된 주체의 이메일을 붙여 에이전트 서버로 넘긴다.

```
POST {agent}/local/result
{"id": "…", "user_email": "<포털이 채운다>", "ok": true, "text": "…", "error": ""}
```

- 답: 200 `{"ok": true}` · 404 `{"code": "unknown_call"}`(모르는 id · 기한 지남 · **다른 사람의 호출** — 셋을 같은 답으로) · 409 `{"code": "already"}`.
- 포털은 에이전트 서버의 상태 코드를 그대로 돌려준다.

### 2.3 에이전트 서버 몫

- 새 모듈 `local_folder.py` — 기다리는 호출 표(id → 사람 · Future · 기한), 도구 여섯(`local_list` · `local_read` · `local_search` · `local_upload`,
  쓰기 허용일 때 `local_write` · `local_download`),
  턴 맥락 ContextVar, `/health` 셈.
- 도구는 호출을 표에 걸고 `adispatch_custom_event("local_call", …)` 로 사건을 낸 뒤 Future 를 기다린다. 기한은 §2.2 표(list · read 60초, search · write · download · upload 300초).
  기한이 지나면 「브라우저가 답하지 않았다 — 폴더 창이 닫혔거나 탭이 떠났다」를 도구 결과로 돌려준다(턴은 이어 간다).
- 챗 턴(`_agent_stream_turn`)이 `on_custom_event` `local_call` 을 `_sse("local_call", …)` 로 흘린다.
- 도구는 `req.local_folder` 가 있을 때만 그 턴의 에이전트에 붙는다. 에이전트 캐시 열쇠에 칸이 하나 붙는다(폴더 있음 · 쓰기) — 폴더가 없는 턴의 열쇠는
  종전 그대로다. 띵킹 · 심의 · 루틴에는 붙이지 않는다.
- 시스템 프롬프트에 한 줄 — 「사람이 연 PC 폴더 「이름」 에 local_list · local_read · local_search(· local_write) 로 닿는다. 경로는 그 폴더 기준
  상대경로다. 쓰기는 사람이 화면에서 허락해야 한다」.
- 확인 관문(HA-29)은 `local_*` 를 막지 않는다 — 쓰기는 화면 카드가 따로 묻는다.
- `/health.local_folder` — `{on, pending, calls, timeouts, rejected}`.

### 2.4 포털 몫

- `LOCAL_FOLDER_ENABLED`(기본 켬) · `access.yaml` 기능 `local-folder`(보통 권한 — 모두).
- `ChatRequest.local_folder` 칸 · 중계 조건(§2.2) · `POST /agent/local/result`.
- **받기는 연 폴더로** — 폴더가 열려 있으면 챗 화면의 내려받기(대화 내보내기 · 발표자료 · 그림 · 보고서 문서 등 `downloadBlob` 과 챗 영역의
  `<a download>`)가 브라우저 받은 파일함 대신 그 폴더에 저장된다(사람이 누른 것이 허락이라 「쓰기 허용」과 상관없다 — 읽기로 연 폴더면 그 클릭에서
  쓰기 권한을 다시 묻는다). 같은 이름이 있으면 ` (1)` 을 붙인다. 저장한 곳을 짧게 알린다. 폴더가 없으면 종전 그대로 받는다.
- **폴더의 파일 올리기** — 폴더 막대의 「폴더 파일 올리기」가 폴더 파일 목록(찾기 칸)을 열고, 고른 파일을 끌어 놓기 · 파일 고르기와 같은 올리기
  흐름에 싣는다.
- **올리기 크기 상한 걷기**(LW-13) — 포털 쪽 올리기 상한(목적지별 `*_max_mb` 의 미리 막기 · 스테이징)과 nginx `client_max_body_size` 를 걷는다.
  하위 앱이 스스로 거는 상한(예 Report Archive 의 업로드 상한)은 그 앱의 설정이라 여기서 못 걷는다 — 그쪽 거절은 그대로 보인다.
- 화면 — 입력창 곁 「폴더 열기」(지원 안 되는 브라우저는 까닭과 함께 잠금) · 폴더 막대(이름 · 쓰기 허용 · 닫기 · 웹 챗 Claude 를 고른 대화면 「폴더에서
  읽은 글도 Claude(사외)로 갑니다」) · 최근 폴더 다시 열기(IndexedDB 에 손잡이, 권한은 누를 때 다시 묻는다) · 쓰기 허락 카드.

## 3. B — PC 에이전트 GLM 길

### 3.1 흐름

```
PC 의 Claude Code (hwax-glm 실행기 — ANTHROPIC_BASE_URL = <포털>/agent/pc-llm, 토큰 = 그 사람의 PAT)
   │ POST /agent/pc-llm/v1/messages  (Anthropic Messages 꼴)
   ▼
포털 — PAT 확인 · feat:pc-llm · 박스 스위치 · 감사 ──▶ 에이전트 서버 /pc-llm/v1/messages — Anthropic ↔ OpenAI 번역 · 한도 · 관문 ──▶ 사내 GLM
```

- GLM 끝점을 PC 에 직접 열지 않는다. 사람 토큰 · 권한 · 감사 · 동시 한도가 포털 · 에이전트 서버에 있다.
- HWAX MCP 는 지금처럼 `.mcp.json` · 사용자 설정의 게이트웨이로 붙는다. 바뀌는 것은 모델뿐이다.
- 보통 `claude` 는 그대로 Claude 다. `hwax-glm` 실행기로 띄운 창만 GLM 이다.

### 3.2 계약 — 포털 창구

```
POST /agent/pc-llm/v1/messages                 (Anthropic Messages — stream 참/거짓 둘 다)
POST /agent/pc-llm/v1/messages/count_tokens
```

- 자격 — `x-api-key: <PAT>` 또는 `Authorization: Bearer <PAT>`(PAT 청중 `pat_chat_audience` — MCP 와 같은 토큰). 쿠키는 받지 않는다(CSRF 없이 열린
  창구라).
- 막는 답은 Anthropic 오류 꼴 `{"type": "error", "error": {"type": "…", "message": "…"}}` — 꺼짐 404 `not_found_error` · 토큰 401
  `authentication_error` · 권한 403 `permission_error`.
- 본문 크기 상한은 두지 않는다(LW-13). 본문은 그대로 에이전트 서버로, 머리 `X-HWAX-User: <검증된 이메일>` 을 붙인다. 답은 상태 · 형식 · 바이트 그대로 흘린다(SSE 면 조각마다).
- 박스 스위치 `PC_LLM_ENABLED`(기본 끔 — cae00 은 공용 GLM 부하를 보고 운영자가 켠다, dev 켬) · 권한 `feat:pc-llm`(**grant_only** — 운영자가 사람마다).
- 감사 한 줄(`pc_llm` — 모델 · 상태 · stream). 본문은 남기지 않는다.

### 3.3 계약 — 에이전트 서버 번역기

```
POST /pc-llm/v1/messages              (127.0.0.1 — 포털만 부른다)
POST /pc-llm/v1/messages/count_tokens
머리 X-HWAX-User 가 없으면 403
```

- **모델** — 요청 `model` 이 `hwax-qwen` 이면 챗 전용 LLM(`CHAT_LLM_*`, 없으면 GLM), 그 밖은 전부 GLM(`VLLM_*`). 답의 `model` 칸은 요청 이름을
  그대로 돌려준다.
- **번역 — 요청**: `system`(글 · 블록) → system 메시지. `messages` 의 블록 — text · image(base64 → data URL `image_url`) · tool_use(assistant
  `tool_calls`) · tool_result(`role: tool` · `tool_call_id`, 같은 user 메시지의 글보다 앞에) · thinking(버린다). `tools` → `{type: function, function:
  {name, description, parameters}}`. `tool_choice` auto → auto · any → required · tool → 그 함수 · none → none. `max_tokens` 는
  `PC_LLM_MAX_TOKENS`(기본 32768)로 깎는다. `temperature` · `top_p` · `stop_sequences`(→ stop) 는 옮긴다. `metadata` · `thinking` 은 버린다.
- **번역 — 답**: content → text 블록, `tool_calls` → tool_use 블록(arguments JSON 을 input 으로 — 깨진 JSON 이면 `{}` 에 원문을 붙인 오류 글),
  finish_reason stop → `end_turn` · length → `max_tokens` · tool_calls → `tool_use`. usage prompt → input_tokens · completion → output_tokens.
  reasoning_content(생각 글)는 v1 에서 보내지 않는다.
- **스트림** — Anthropic SSE(`message_start` → `content_block_start` · `content_block_delta`(text_delta · input_json_delta) · `content_block_stop` →
  `message_delta` → `message_stop`). 상류가 비스트리밍(`app.state.llm_nostream` — cae00 GLM 우회)이면 다 받은 답으로 같은 사건들을 지어 낸다.
  기다리는 동안 15초마다 `event: ping`.
- **오류** — 상류 400 의 창 넘침(context length)은 `invalid_request_error` 「prompt is too long: …」(Claude Code 가 이 낱말로 대화를 접는다). 그 밖
  4xx → `invalid_request_error`, 5xx · 연결 실패 → `api_error`(529 아님), 한도 → 429 `rate_limit_error` + `retry-after`.
- **한도** — 박스 동시 `PC_LLM_MAX_INFLIGHT`(기본 4) · 사람당 `PC_LLM_PER_USER`(기본 2). 자리가 없으면 30초 기다리고 429. 공용 관문
  `LLM_GATE` 에 역할 `pc` 를 둔다(차례 — chat · think · delib · other · **pc** · routine · offload · card_review). 사람별 LLM 토큰은 종류 `pc`.
- **count_tokens** — 상류에 묻지 않는 어림(글자 수 기반) `{"input_tokens": n}`.
- `/health.pc_llm` — `{inflight, calls, errors, rate_limited, by_model}`.

### 3.4 PC 실행기

- 토큰 페이지에 「Claude Code 를 사내 GLM 으로」 칸(권한 `feat:pc-llm` 이 있고 박스가 켰을 때만). 내려받는 배치가 `%USERPROFILE%\.hwax\hwax-glm.cmd`
  를 쓴다.
- 실행기가 거는 환경 — `ANTHROPIC_BASE_URL=<포털>/agent/pc-llm` · `ANTHROPIC_AUTH_TOKEN=<PAT>` · `ANTHROPIC_MODEL` · `ANTHROPIC_DEFAULT_OPUS_MODEL` ·
  `ANTHROPIC_DEFAULT_SONNET_MODEL` · `ANTHROPIC_DEFAULT_HAIKU_MODEL` · `ANTHROPIC_SMALL_FAST_MODEL` = `hwax-glm` · `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` ·
  포털 인증서(MCP 설정 배치가 이미 쓰는 그 묶음) `NODE_EXTRA_CA_CERTS` · 포털 호스트를 `NO_PROXY` 에. `ANTHROPIC_API_KEY` 는 그 창에서 지운다.
  그다음 `claude %*`.
- macOS · Linux 는 같은 환경 줄을 화면에 셸 꼴로 보인다(배치 없음).
- Claude Desktop 은 모델을 못 바꾼다 — 이 길은 Claude Code(CLI · VS Code 확장은 그 확장의 환경 설정으로)만이다.

## 4. 재는 것

- A — dev 에서 폴더 열기 → 훑기 · 읽기 · 찾기 · 쓰기(허락 · 거절 · 기한) 한 바퀴. 서버 반쪽은 SSE 를 손으로 받아 결과를 넣는 시험으로 본다.
- B — dev 에서 Claude Code CLI 를 실행기 환경으로 띄워 ① 파일 훑고 요약 ② 파일 하나 고치기 ③ HWAX MCP 도구 하나 부르기를 돌린다. dev 의 LLM 은
  편의용이라 **품질 판단은 cae00 GLM 에서** — 같은 과제 셋을 보통 `claude` 와 `hwax-glm` 으로 돌려 견주는 절차는 `server-setup.md`.

## 5. 하지 않는 것

- 웹 챗이 브라우저 안에서 오피스 · PDF 를 푸는 일(v1 은 `.hwax.md` 곁 파일 · 도우미 안내).
- 폴더 밖 경로 · 명령 실행(셸) — 브라우저는 고른 폴더만, 실행은 없다.
- 오픈소스 데스크톱 에이전트(②)용 OpenAI 꼴 창구 — 요청받지 않았다. 지으려면 같은 자격 · 한도 위에 통과 창구 하나다.
- Claude Desktop 의 모델 바꾸기 — 할 수 없다.
