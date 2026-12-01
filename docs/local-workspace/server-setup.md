# PC 폴더 · PC 에이전트 GLM 길 — cae00 에서 켜기 · 견주기(사람 몫)

> 계획 `PLAN.md` §3 · 결정 `context-notes.md` LW-6 ~ LW-9 · LW-13. 이 판을 update-all 로 받은 뒤에 한다 — 포털과 에이전트 서버 **둘 다**
> 이 기능이 든 판이어야 한다(포털만 새 판이면 창구가 에이전트 서버의 404 `{"detail": "Not Found"}` 를 그대로 돌려준다).
> 박스 상태는 적지 않는다(그때그때 본다). 포털 주소 · 토큰 · 사람 이름은 이 문서 · 추적 파일 · 받은 편지함 답에 적지 않는다.

## 0. 먼저 — 사람이 정할 것

- **누구에게.** 길 B 는 권한 `feat:pc-llm` 을 받은 사람만 쓴다(grant_only — 소속의 「전부」 · 관리자 전권에 딸려 오지 않는다). 처음엔 한두 사람으로
  시작한다. Claude Code 는 요청마다 긴 시스템 프롬프트와 도구 정의를 보내고, 한 번의 작업에 요청을 수십 번 낸다 — 공용 GLM 에 심의 못지않은
  부하다(LW-8).
- **동시 몇까지.** 에이전트 서버 손잡이(2절)로 정한다. 심의 · 챗이 같은 GLM 을 쓴다.
- 길 A(웹 챗 「내 PC 폴더」)는 기본 켬이라 정할 것이 없다(7절).

## 1. 무엇이 켜지나

```
PC 의 Claude Code (hwax-glm 실행기 — ANTHROPIC_BASE_URL = <포털>/agent/pc-llm, 토큰 = 그 사람의 PAT)
   │ POST /agent/pc-llm/v1/messages · /v1/messages/count_tokens  (Anthropic Messages 꼴)
   ▼
포털 — 박스 스위치 PC_LLM_ENABLED · PAT 확인 · feat:pc-llm · 감사 한 줄(pc_llm) ──▶ 에이전트 서버 /pc-llm/v1/messages — 번역 · 한도 · 관문 ──▶ 사내 GLM
```

- 포털은 자격만 본다(본문은 바이트 그대로 넘기고 머리 `X-HWAX-User` 에 검증한 이메일을 싣는다). 쿠키는 받지 않는다 — PAT(`x-api-key` 또는
  `Authorization: Bearer`)만.
- 막는 답은 Anthropic 오류 꼴 — 꺼짐 404 `not_found_error` · 토큰 401 `authentication_error` · 권한 403 `permission_error` · 에이전트 서버 불통
  502 `api_error`. Claude Code 가 그 message 를 화면에 낸다.
- 감사는 요청마다 한 줄(사건 `pc_llm` — 모델 · stream · 상태). 본문 · 토큰은 남기지 않는다.

## 2. 에이전트 서버 손잡이 — `HWAXAgentServer/.env`

기본값이면 적지 않아도 된다. 바꿀 때만 적는다(한 줄에 `KEY=값` 하나 — 줄 끝 주석은 값으로 읽힌다).

| 손잡이 | 기본 | 뜻 |
|---|---|---|
| `PC_LLM_MAX_INFLIGHT` | 4 | 박스 전체에서 동시에 GLM 에 나가는 PC 요청 수. 자리가 없으면 30초 기다리고 429 `rate_limit_error`(+ `retry-after`) — Claude Code 가 쉬었다 다시 낸다 |
| `PC_LLM_PER_USER` | 2 | 한 사람의 동시 요청 수(서브에이전트 · 빠른 모델 호출이 겹친다) |
| `PC_LLM_MAX_TOKENS` | 32768 | 요청의 `max_tokens` 를 이 값으로 깎는다 |
| `LLM_GATE` · `LLM_GATE_LIMITS` | off · 없음 | 공용 GLM 관문(docs/token-saving TS-18). 역할 `pc` 가 있다 — 차례는 chat · think · delib · other · **pc** · routine · offload · card_review. 예 `LLM_GATE=on` + `LLM_GATE_LIMITS=pc=2,offload=2` 면 PC 요청이 GLM 에 동시에 둘까지만 나가고, 자리가 나면 챗 · 띵킹 · 심의가 먼저 들어간다. 처음엔 `LLM_GATE=shadow` 로 두고 `/health` 의 `llm_gate` 에서 `pc` 의 `would_wait` 를 본 뒤 켠다 |

```bash
cd ~/Projects/HWAXAgentServer && ./start.sh -d     # 도는 심의가 있으면 건너뛴다(끝 코드 3) — 끝난 뒤 다시
curl -s http://127.0.0.1:9009/health | python3 -c 'import json,sys; print(json.load(sys.stdin).get("pc_llm"))'
# → {"inflight": 0, "calls": 0, "errors": 0, "rate_limited": 0, "by_model": {}} 꼴이면 이 판이다(None 이면 옛 판)
```

## 3. 포털 스위치 — `infra/.env`

```bash
cd ~/Projects/HWAXPortal
echo 'PC_LLM_ENABLED=1' >> infra/.env             # 주석 줄(# PC_LLM_ENABLED=1)이 이미 있으면 그 줄을 고친다
apptainer instance stop hwax_portal && ./infra/scripts/start.sh   # 포털만 다시 — start.sh 가 값을 컨테이너에 넘긴다
```

- update-all 로 돌려도 된다 — `infra/.env` 는 포털 지문이라 포털이 다시 뜬다.
- 켜지면 토큰 화면에 「Claude Code 를 사내 GLM 으로」 칸이 **권한이 있는 사람에게만** 보인다(4절). 화면 빌드는 이 판의 `frontend/dist` 다.

## 4. 사람 지정 — 관리 › 사용자

관리 › 사용자 → 그 사람 → 권한 「PC 에이전트 GLM 길」 을 켠다.

- 사람마다 준다. 개별 허가는 계정 원장(users)에 들고, 박스 권한표 덧씌우기(`backend/config/access.local.yaml`)는 플랫폼 · SSO 소속 대응만 읽어
  사람별 허가를 적는 자리가 아니다.
- 권한은 요청마다 다시 센다 — 포털 재기동이 필요 없고, 거두면 그 사람의 실행기가 다음 요청부터 403 이다(이미 받은 PAT 그대로).
- 관리자 자신도 쓰려면 자기에게 준다.

## 5. 확인 — PAT 하나로

지정한 사람의 PAT(토큰 화면에서 발급 — MCP 와 같은 토큰)로 본다. 셸 기록에 남지 않게 읽어 들인다.

```bash
P='https://<포털 주소>'                # 사람이 브라우저로 여는 그 주소
read -rs T                             # PAT 붙여 넣기(화면에 안 보인다)
# 비스트리밍 — {"type":"message", … "content":[{"type":"text", …}]} 꼴
curl -sS -X POST "$P/agent/pc-llm/v1/messages" -H "x-api-key: $T" -H 'content-type: application/json' \
  -d '{"model":"hwax-glm","max_tokens":64,"messages":[{"role":"user","content":"한 줄로 인사해 줘"}]}'; echo
# 스트림 — event: message_start … content_block_delta … message_stop 가 조각마다 흘러야 한다(한꺼번에 오면 nginx 버퍼링을 본다)
curl -sSN -X POST "$P/agent/pc-llm/v1/messages" -H "Authorization: Bearer $T" -H 'content-type: application/json' \
  -d '{"model":"hwax-glm","max_tokens":64,"stream":true,"messages":[{"role":"user","content":"하나부터 다섯까지 세어 줘"}]}'
# 어림 — {"input_tokens": n}
curl -sS -X POST "$P/agent/pc-llm/v1/messages/count_tokens" -H "x-api-key: $T" -H 'content-type: application/json' \
  -d '{"model":"hwax-glm","messages":[{"role":"user","content":"안녕"}]}'; echo
# 막힘 — 토큰 없이 401 authentication_error
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$P/agent/pc-llm/v1/messages" -H 'content-type: application/json' -d '{}'
unset T
```

- 포털 인증서가 공개 루트에 닿지 않는 박스면 `curl` 에 `--cacert <발급 CA 체인 파일>` 을 준다(토큰 화면의 '인증서 내려받기' 와 같은 파일).
- 권한이 없는 사람의 PAT 면 403 `permission_error`, 스위치가 꺼졌으면 404 `not_found_error` 다.
- 감사 — 포털 감사 원장(`AGENT_AUDIT_LOG_PATH`)에 요청마다 `event='pc_llm'` 한 줄. 이용 통계 「LLM 토큰」 에는 에이전트 서버가 종류 `pc` 로 쌓는다.

## 6. PC 쪽 — 사람에게 알릴 것

- 토큰 화면에서 토큰을 발급하면 「Claude Code 를 사내 GLM 으로」 칸이 나온다. 윈도우는 **실행기 배치파일**을 받아 실행한다 — 인증서(드는 포털만,
  MCP 설정 배치와 같은 파일) · `%USERPROFILE%\.hwax\hwax-glm.cmd` · 사용자 PATH 에 그 폴더 · 포털 창구 확인(Node 가 있으면)을 한 번에 한다.
  새 터미널에서 `hwax-glm` 으로 띄운다.
- macOS · Linux 는 화면의 셸 함수(`hwax-glm() ( … )`)를 셸 설정 파일에 붙여 넣는다.
- **보통 `claude` 는 그대로 Claude 다** — 실행기로 띄운 창만 GLM 이다(사용자 설정 `settings.json` 의 env 에 넣지 않는다 — 모든 창이 GLM 이 된다, LW-9).
- **Claude Desktop 은 모델을 바꿀 수 없어 이 길에 없다.** Claude Code(터미널 CLI)만이다. VS Code 확장은 그 확장의 환경 변수 설정에 같은 값을 넣는다.
- HWAX MCP 도구는 지금 등록(설정 배치) 그대로 붙는다 — 바뀌는 것은 모델뿐이다.
- 긴 비스트리밍 답이 Claude Code 의 요청 한도(`API_TIMEOUT_MS`, 기본 10분)에 걸리면 실행기 창에서 그 값을 늘린다. 포털 쪽 침묵 한도는 챗 턴과
  같은 `AGENT_CHAT_IDLE_TIMEOUT_S`(기본 900초 — 스트림은 에이전트 서버가 15초마다 ping 을 싣는다)다.

## 7. 끄기

| 무엇 | 어떻게 |
|---|---|
| 한 사람만 | 관리 › 사용자에서 그 권한을 끈다(곧바로 — 다음 요청부터 403) |
| 길 B 전부 | `infra/.env` 의 `PC_LLM_ENABLED` 줄을 지우거나 0 으로 두고 포털만 다시 띄운다 — 창구가 404, 토큰 화면의 칸이 사라진다. PC 의 실행기는 남지만 404 를 받는다 |
| 길 A(웹 챗 「내 PC 폴더」) | 기본 켬. 끄려면 `infra/.env` 에 `LOCAL_FOLDER_ENABLED=0` 을 적고 포털만 다시 띄운다 — 챗 중계가 폴더 칸을 버리고 결과 창구가 404 다(권한 `feat:local-folder` 는 보통 권한이라 사람별로 거둘 수도 있다) |

## 8. 크기 상한을 걷었다(LW-13 — 사용자 결정 12-01)

「파일 용량 제한 같은 건 모두 없애라」. 이 판에서 바뀐 것과 cae00 이 할 일이다.

- **nginx** — `client_max_body_size` 가 전역 · 큰 파일 묶음(ste · apps · heax-hub · report-archive · odb-hub) · SimFlow · stcx LLM 모두 `0`(상한 없음, 종전 10240m · 600m · 200m)이다.
  conf 를 다시 지어 다시 읽혀야 먹는다.

  ```bash
  cd ~/Projects/HWAXPortal && ./infra/scripts/gen-nginx-conf.sh
  apptainer exec instance://hwax_nginx nginx -c /workspace/infra/nginx/hwax.conf -t \
    && apptainer exec instance://hwax_nginx nginx -c /workspace/infra/nginx/hwax.conf -s reload   # -c 필수(pid 경로)
  grep -n 'client_max_body_size' infra/nginx/hwax.conf      # 모두 0 이어야 한다(SimFlow 600m · stcx LLM 200m 도 12-01 에 0 — LW-16)
  ```

  update-all · start.sh 도 conf 를 다시 짓는다(start.sh 는 nginx 인스턴스가 이미 떠 있으면 다시 읽히지 않는다 — 위 reload 가 확실하다).
- **포털 올리기 미리 막기** — `RA_IMPORT_MAX_MB`(Report Archive 로 보내기, 종전 25) · `SIMFLOW_UPLOAD_MAX_MB`(SimFlow, 종전 500)의 기본이 0(상한
  없음)이다. 박스가 `backend/.env` 에 값을 적어 두었으면 그 값이 그대로 산다 — 걷으려면 그 줄을 지우고 포털을 다시 띄운다. 값을 적으면 종전처럼
  미리 막는다(손잡이는 남겼다).
- **PC GLM 창구** — 본문 크기 상한이 없다(계획 첫 판의 32 MiB 를 걷었다).
- **걷지 못하는 것 — 하위 앱이 스스로 거는 상한.** Report Archive 의 업로드 상한 · SimFlow 의 입력 상한 · ste 의 `STE_MAX_UPLOAD_MB` 처럼 그 앱의
  설정이다. 이 변경으로 걷히지 않고, 넘으면 그 앱의 거절이 화면에 그대로 간다. 걷으려면 그 앱의 운영 쪽에서 바꾼다. nginx 의 simflow(600m) ·
  stcx-llm(200m) location 값은 그 상대의 상한을 베낀 포털 쪽 값이라 0 으로 걷었다 — 상대가 스스로 거는 상한이 그대로 막는다(LW-16).
- **위험** — 버퍼링이 켜진 경로(`/agent/` · `/mcp-gw/` · 포털 `/` · 묶음이 없는 라우트)는 본문을 `/tmp/hwax-nginx-body` 에 다 받은 뒤 넘긴다.
  상한이 없으니 디스크가 바깥 경계다 — `/` 파티션이 찬 박스는 큰 업로드 하나로 다른 서비스까지 멈출 수 있다. 올리기 스테이징(`UPLOAD_STAGING_DIR`)도
  같다. `df -h / ` 를 한 번 본다.
- **챗 그림 · PC 문서 도우미의 8 MB 도 걷었다**(LW-19 — 12-01 뒤). 받기 · 저장은 크기로 거르지 않고, 모델에 싣는 것만 에이전트 서버 `VISION_MAX_BYTES`
  (기본 8 MiB)가 가른다 — 넘으면 싣지 않고 화면에 알린다. 이미 깔린 PC 도우미는 그대로 쓴다(서버가 늘 통과하는 상한 수를 준다). 할 일 없음.

## 9. 견주기 — 보통 `claude` 대 `hwax-glm`(품질 판단은 cae00 GLM 에서)

dev 의 LLM 은 편의용이라 품질은 cae00 에서 잰다(PLAN §4). 같은 PC · 같은 폴더 사본 · 같은 프롬프트로 두 길을 돌린다.

**준비.** 실물 과제 자료가 아닌 연습 폴더 하나(글 파일 열 개 안팎 · 하위 폴더 하나)를 두 벌 복사해 둔다 — 길마다 새 사본에서 시작한다(②가 파일을
고친다). HWAX MCP 연결(설정 배치)이 붙어 있는지 `claude mcp list` 로 본다.

**과제 셋**(두 길 모두 같은 글로 — 대화형으로 돌려도 되고, `-p` 한 번으로 돌려도 된다).

| | 프롬프트(예) | 성공 판정 |
|---|---|---|
| ① 폴더 요약 | 「이 폴더의 파일을 훑고 각 파일이 무엇인지 한 줄씩, 끝에 전체 요약 세 줄」 | 파일을 빠뜨리지 않고 내용이 맞다 |
| ② 파일 하나 고치기 | 「README.md 의 설치 절을 번호 목록으로 바꾸고 다른 절은 건드리지 마라」 | 그 절만 바뀌고 나머지 바이트가 그대로다(`git diff` · `diff` 로 본다) |
| ③ HWAX MCP 도구 하나 | 「hwax 도구로 <읽기 도구 하나 — 예 전문가 찾기> 를 불러 결과를 세 줄로」 | 도구를 실제로 부르고(인자 오류 없이) 결과를 옮긴다 |

**돌리는 법.** 한 과제 · 한 길마다 새 세션이다.

```bash
claude   -p "<프롬프트>" --output-format json > run-claude-1.json      # 보통 길
hwax-glm -p "<프롬프트>" --output-format json > run-glm-1.json         # GLM 길 (윈도우는 같은 명령을 명령 프롬프트에서)
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("is_error"), d.get("num_turns"), d.get("duration_ms"))' run-glm-1.json
```

**적을 것**(과제 · 길마다 한 줄).

| 칸 | 어디서 |
|---|---|
| 성공 | 위 판정 — ○ · △(일부) · ✗ |
| 도구 호출 오류 수 | 그 세션 기록(`~/.claude/projects/<프로젝트>/<세션 id>.jsonl`)에서 `tool_result` 의 `is_error: true` 를 센다 — 인자 꼴이 틀려 다시 부른 것 포함 |
| 턴 수 | `num_turns` |
| 벽시계 | `duration_ms`(대화형이면 손으로 잰 시간) |
| 비고 | 429(한도) · 창 넘침으로 대화를 접었는지 · 엉뚱한 도구 · 한국어 답의 질 |

**어디에.** 표를 받은 편지함 답으로 보낸다(포털 주소 · 토큰 · 사람 이름 · 실물 자료 내용은 빼고 — 사용자를 거친다). dev 세션이
`context-notes.md` 에 옮기고, 길 B 를 더 넓힐지 · 한도를 바꿀지는 그 표를 보고 정한다. 그때 에이전트 서버 `/health` 의 `pc_llm`(calls ·
errors · rate_limited)과 관문을 켰으면 `llm_gate` 의 `pc` 줄을 함께 적는다.
