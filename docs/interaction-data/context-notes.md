# 결정과 까닭 — 상호작용 데이터 수집 · DB화 · 활용

## IX-1 ~ IX-5 사용자 결정(2026-11-24)

- 요청 — 「모든 이용자가 했던 채팅이나 Claude MCP 로 나눈 데이터를 수집해 DB 화 · 활용」. 처음 분석(원문은 제자리 · 가린 가공본만 · 정책 먼저)에 대해 사용자가
  「최대한 많이 · 예외 없이」, 그리고 「Claude 대화는 기본으로 못 가져오지만 Claude 에서 보내는 명령을 MCP 로 부르면 그 텍스트를 끌어올 수 있다 — 사람들이 자의로
  제공하게」 라고 답했다.
- 그 뒤 물음 넷 — 모두 권장안. IX-2 MCP 호출은 모든 호출의 인자 · 결과 원문을 자동 저장(수집 사실을 알림) · IX-3 Claude 대화는 MCP 도구 + PC 킷 훅 둘 다(사람이
  스스로) · IX-4 원문은 본인 + 지정 분석가 · IX-5 무기한(본인 지우기 청구는 받는다).
- 「계획을 잘 세워 달라」 — PLAN 을 먼저 쓰고 단계마다 짓는다.

## IX-6 지금 남는 것을 먼저 센 까닭(2026-11-24)

- 이미 쌓이는 곳이 여럿이다 — 포털 대화 저장소(웹 챗 · 심의 원문, 주인만 봄 · 내 대화 의미검색 벡터), 심의 잡 원장, 게이트웨이 감사(인자 · 결과 없음),
  도구 검색 질의(30일 굴림), 루틴 · 절차 원장, 이용 통계. 새로 모아야 하는 것은 **개인 Claude 의 호출 원문(S3)과 공유 대화(S8)** 두 갈래뿐이고, 나머지는
  옮기거나 잇는 일이다. 그래서 M1 은 「새 수집 둘 + 옮기기」 로 묶었다.
- 도구 검색 질의는 30일 뒤 지워진다 — 무기한(IX-5)이면 지우기 전에 원장으로 옮겨야 한다(S4).

## IX-7 저장소 — AIDataHub PG 인스턴스의 따로 된 DB(2026-11-24, 이 세션 판단)

- 포털 SQLite 가 아니라 PostgreSQL — 무기한 · 원문 · MCP 결과까지 담으면 크기가 크고, 가공층 분류 · 집계 · 임베딩 검색에 PG 가 맞다.
- AIDataHub DB 안의 스키마가 아니라 **따로 된 DB** — AIDataHub 덤프 · 조각 스냅숏(dev → cae00 병합)이 DB 단위로 돈다. 같은 DB 면 dev 의 시험 데이터가
  cae00 에 섞이거나, cae00 원문이 덤프에 실려 Drive 로 나갈 길이 생긴다. 따로 된 DB 는 그 길이 없다. 백업은 박스의 `backup-local.sh` 대상으로만.
- 반대 검토 거리 — PG 인스턴스를 같이 쓰면 AIDataHub 재기동 · 이행이 수집기에 닿는다. 수집기는 스풀 · 재시도로 견딘다(4-1).

## IX-8 비밀은 원문이어도 남기지 않는다(2026-11-24, 이 세션 판단)

- 「예외 없이 원문」(IX-2)과 부딪히는 것처럼 보이지만 전제다. 도구 인자 · 결과 · Claude Code 기록 파일에는 토큰 · 키가 실린다(실제로 PAT 가 기록 파일에 남은
  적이 있다). 원장에 비밀이 들어가면 원문 열람 권한(IX-4)이 곧 남의 자격을 얻는 길이 된다. 칸 이름과 값 꼴로 지우고, 지운 자리는 `<가림:종류>` 로 남긴다.

## IX-9 수집이 호출을 막지 않는다 · 무음 실패 금지(2026-11-24, 이 세션 판단)

- 게이트웨이는 스풀에 한 줄 덧붙이기만 한다(포털이 가져간다). 포털이 내려가도 호출은 그대로 되고, 스풀은 회전한다. 스풀 넘침 · 수집 멈춤은 상태판 · update-all
  ✗ 로 알린다 — '실패가 정상 응답과 똑같이 생긴' 무음 결함(메모리 무음 결함 점검)을 되풀이하지 않는다.

## IX-10 저장소를 포털 SQLite 로 — IX-7 을 뒤집음(2026-11-24, 이 세션 판단)

- 포털 이미지(`portal.sif`)에 PostgreSQL 드라이버가 하나도 없다(psycopg · psycopg2 · asyncpg · sqlalchemy 모두 없음 — 11-24 확인). PG 로 가면 포털 이미지를 다시
  지어 Drive 로 보내야 하고, AIDataHub 의 재기동 · 이행이 수집기에 닿는다. 대화 저장소와 같은 꼴의 SQLite(`interactions.sqlite`, WAL)는 둘 다 없다.
- 지키던 것은 그대로다 — 포털 데이터 레지스트리의 파일이라 dev → cae00 병합 · Drive 덤프에 섞이지 않고, 백업은 portal 대상(로컬)이다.
- 크기 — 원문 1 MB 상한 · MCP 결과까지 담아도 SQLite 로 감당하는 범위(수십 GB). 가공층 분류 · 집계는 밤 배치가 읽는다. 커지면 그때 나눈다(달마다 파일).
- 계약 [contract.md](contract.md) — 스위치 둘 · 표 넷 · 게이트웨이 수집 창고와 가져가기 · 가림 규칙(공통 시험 벡터) · 공유 길 · 열람.

## IX-11 포털 몫 M1 · M2 · M3 를 지은 꼴(2026-11-24, 가지 wt1124/interactions)

- 스위치 `INTERACTIONS_ENABLED`(backend config · start.sh 가 infra/.env 값을 있을 때만 넘긴다) — 꺼지면 `/interactions/*` · `/health/interactions` 404, 원장 파일을
  열지도 않고, `/health/ready` 답 · 대화 사본(아래 IX-12 의 턴 메타)이 바이트까지 종전 그대로다. 수집기 주기는 `INTERACTIONS_INGEST_S`(기본 60, 0 이면 안 띄움).
- 원장 `interactions.sqlite` 는 대화 저장소와 같은 꼴(WAL · Lock · `with self._lock, self._conn:`). 데이터 레지스트리 클래스 `interactions`(sync: none — 박스 사이로
  옮기지 않는다) · backup-local portal · `_tighten_sqlite` 0600 · conftest 격리(`INTERACTIONS_STORE_PATH` · `INTERACTIONS_INGEST_S=0`) · test_suite_isolation.
- 수집기 원천 넷의 자리.
  - gateway — 게이트웨이가 준 불투명 cursor 를 그대로 돌려준다. 넣기(커밋) → 자리 쓰기 → ack 차례라 그 사이에 죽어도 다시 읽은 줄은 UNIQUE 가 거른다.
    ack 가 400(내준 적 없는 자리)이면 같은 자리를 되풀이하지 않는다 — 다음 쪽 자리의 ack 가 앞 조각까지 지운다.
  - conversations — 메시지 rowid 차례 · 주기마다 20,000줄까지(큰 저장소는 몇 주기에 걸쳐 백필). 끝 줄이 지워지면 rowid 가 다시 쓰이므로 자리를 max(rowid) 로 내리고
    500줄을 되돌아본다. 읽기는 제 연결 mode=ro(WAL 이라 쓰는 쪽을 막지 않는다) — 대화 저장소에 색인을 더하지 않는다(꺼진 박스의 바이트가 바뀐다).
  - procedures — 끝난(ended_at) 절차 실행의 단계 · 루틴 실행의 호출과 보고서. ended_at 자리 + 300초 되돌아보기. 돌던 · 사람 관문에 선 실행은 끝난 뒤 들어온다.
  - tool_search — 게이트웨이 `/search-log`(공유 비밀). 처음 30일, 그 뒤 지난 자리부터의 날 수(최소 2 — KST 날 경계). 뒤이은 호출(outcomes)이 나중에 붙어
    바꿔 쓰되 바뀐 것이 없으면 쓰지 않는다(ON CONFLICT … WHERE).

## IX-12 도구 호출 사건은 게이트웨이 줄 하나 · 턴 메타는 켠 박스에서만 남긴다(2026-11-24)

- 웹 챗이 부른 도구는 게이트웨이도 본다. 웹 챗 답 사건은 메시지 하나이고 그 턴의 도구 목록(activity)은 meta 로만 싣는다 — 도구 호출 사건은 게이트웨이 줄(mcp_call ·
  via chat 등)로만 센다. 절차 · 루틴 단계는 그 실행 원장의 사본(surface procedure · routine, via procedure · routine)이라 같은 호출의 게이트웨이 줄과 둘이 된다 —
  호출 수를 셀 때는 surface mcp_call 만 센다(분석가 화면 · M6 집계의 규칙).
- PLAN S2(턴 메타) — 중계가 SSE `meta`(답한 모델 · 생각 · 자기검증)와 `confirm`(확인 카드)을 답 meta.turn 으로 남긴다. **켠 박스에서만**이다 — 꺼진 박스의 대화
  사본은 종전 그대로다. 수집기는 그것을 model 칸과 meta 로 옮긴다.

## IX-13 공유 — 기록 파일은 아는 꼴만 꺼내고 원문은 가린 채 둔다(2026-11-24)

- Claude Code 기록 파일(JSONL)의 줄 꼴은 공식 문서가 '안쪽 꼴 · 판마다 바뀐다' 고 적는다(code.claude.com sessions). 그래서 type user · assistant 의 message.content
  (글 · text · tool_use · tool_result 블록)만 꺼내고, 모르는 줄은 세기만 한다(skipped). 원문은 줄마다 JSON 으로 풀어 구조 가림 → 다시 쓴 것을 zlib 으로 둔다 —
  `shared_sessions.raw`(계약 §2 에 없는 칸 — 보고의 계약 변경 제안). 꺼낸 것이 0 이어도 받는다(꼴이 바뀐 것이 messages 0 으로 드러난다).
- 공유 하나는 사건 한 줄(surface shared_claude · source share · source_ref = 공유 id)도 같은 트랜잭션에 둔다 — 내 기록 · 분석가 검색이 같은 줄로 본다. 같은 session_id 는
  덮어쓴다(주인마다). 게이트웨이의 share_conversation 호출 줄(인자에 대화)은 수집기가 건너뛴다(겹치지 않게 — 게이트웨이 작업자 확정).

## IX-14 지우기 표지(2026-11-24)

- 본인 지우기는 그 사람의 events · shared_sessions 를 지우고 `erase_marks(actor, upto)` 를 남긴다. 표지가 없으면 대화 저장소 되돌아보기 창 · 게이트웨이 창고에 남은
  그 시각 전 줄이 다음 주기에 다시 들어와 지운 것이 조용히 되살아난다. 그 시각 뒤의 일은 다시 쌓인다(수집 사실은 알린다). 열람 감사는 지우지 않는다(누가 봤는지는 남는다).

## IX-15 게이트웨이 확정 꼴에 맞춘 것(2026-11-24 — 게이트웨이 가지 wt1124/interactions f28ae6c)

- via — 게이트웨이 낱말(pat · chat · procedure · mcp-app · gw-token · service …)을 **그대로** 칸에 둔다. 계약 §2 의 여섯(pat · panel · procedure · routine · agent ·
  service)과 다르지만 짐작으로 바꿔 적지 않는다 — 계약 변경 제안.
- 캡처가 꺼진 게이트웨이는 내부 창구를 일반 인증으로 보내 401 이다 — 공유 비밀이 틀린 것과 꼴이 같다. 그래서 게이트웨이 `/health` 의 interactions.enabled 가 참일 때만
  401 · 403 을 실패로 세고, 아니면 기다림(pending)이다. 404 · 405 · 연결 거부도 기다림이다.
- args 가 1 MB 를 넘으면 글(앞부분) + args_chars — 글도 받는다(args_chars 는 meta). result_chars · sha256 은 가린 원문 전체 기준이라 그대로 쓴다. ts 는 소수 초 → 초.
- 가림 차례 PEM → (칸 이름) → Bearer → JWT, Bearer 뒤 구분은 빈칸 · 탭만(게이트웨이와 같다 — 계약 §4 의 글은 Bearer 를 먼저 적었다).
- 게이트웨이 /health interactions.errors(창고에 덧붙이지 못한 줄)가 0 이 아니면 `spool_errors` 로 붉다.

## IX-16 실패가 정상처럼 보이지 않게(2026-11-24 — IX-9 를 지은 꼴)

- 문제 코드 — collector_off(켰는데 주기 0) · collector_dead · failing:<원천>(잇단 실패 3) · stalled:<원천>(마지막 성공이 10분 또는 주기 × 10 보다 오래 — 기다림은 제외) ·
  spool_dropped · spool_errors · spool_old(창고의 가장 오래된 줄이 1시간 넘음). 내는 곳 — `/health/interactions`(문제가 있으면 503 · 무인증이라 코드 · 시각만) ·
  `/health/ready` 의 interactions 칸(켠 박스만) · 상태판 줄(gen-status-config — 켠 박스만) · 로그 경고(까닭이 바뀔 때와 10번마다) · 분석가 화면 머리.

## IX-17 PC 킷 — /hwax-share · SessionEnd 훅(2026-11-24)

- 설정 배치 [5c]. 칸이 켜지면 `%USERPROFILE%\.hwax\hwax-share.ps1`(UTF-8 BOM — 5.1 은 BOM 없는 .ps1 의 한글을 깨뜨린다) · `<설정 폴더>\commands\hwax-share.md` ·
  (자동 칸) `<설정 폴더>\settings.json` 의 hooks.SessionEnd 에 명령 글이 hwax-share.ps1 인 훅(timeout 30 — 기본 1.5초 몫으로는 큰 기록을 못 올린다). 끄고 다시 돌리면
  표지(hwax-share)가 있는 파일 · 그 훅만 걷는다. settings.json 은 엄격한 UTF-8 JSON 객체일 때만 고치고 남의 훅은 그대로다. JavaScriptSerializer 로 다시 쓰므로 한 줄
  JSON 이 된다(뜻은 같다 — .claude.json 직접 쓰기와 같은 길).
- 기록 파일 자리 — 문서 규칙 `<설정 폴더>\projects\<프로젝트>\<세션 id>.jsonl`(설정 폴더는 CLAUDE_CONFIG_DIR 먼저). 명령은 `${CLAUDE_SESSION_ID}` 를 넘긴다 — 문서는
  스킬 치환표에 적고 옛 commands 파일에서 되는지는 적지 않는다. 안 풀려 빈 값이면 지금 폴더의 프로젝트 폴더에서 가장 새 파일을 고른다. 훅은 표준입력의 transcript_path.
- 토큰은 배치가 hwax 연결에 넣은 자리(.claude.json · .config.json 의 mcpServers.hwax — headers.Authorization 또는 env.AUTH)에서 그때 읽는다(재발급을 따라간다).
  포털은 직결(프록시 없음 — 배치가 mcp-remote 에 NO_PROXY 로 주는 것과 같다). 배치가 포털 인증서를 두었으면(needs_ca) 그 인증서로 고정해 받는다(이름 불일치는 거절).
- PC 쪽에서도 줄마다 가린다(서버와 같은 정규식 글자 — 시험이 벡터로 맞댄다). 50 MB 는 파일 · 본문 둘 다 본다. 스크립트 base64 가 cmd 한 줄 상한(8191자)을 넘어
  6000자 조각(HWAX_SHARE_PS1_00 …)으로 싣는다. Windows 실시험은 사람 몫이다(이 박스에 PowerShell 이 없다).

## IX-18 분석가 열람 감사 · 화면(2026-11-24)

- 분석가 창구는 세션만(PAT 로 남의 원문을 긁지 않게). 검색도 감사 한 줄(action search · owner 는 거른 사람) — 미리보기도 원문 조각이다. 원문 열기 open · 기록 파일 원문
  open_raw. 내 기록은 PAT 도 받는다(내 것만 · 남의 id 는 없는 것과 같은 404).
- 화면 — 계정 › '내 기록'(/records) · 관리 › '상호작용 기록'(/admin/interactions, 분석가만 — 관리자가 아니어도 분석가면 관리 메뉴에 그 줄만 보인다). 켠 박스에서만 메뉴와
  알림 문구(토큰 화면 · 웹 챗 첫 화면)가 그려진다 — `/interactions/status` 가 404 면 그리지 않는다.

## IX-19 도구 검색 질의의 한계 — 게이트웨이에 청할 것(2026-11-24)

- `/search-log` 는 limit 1000 · 새것부터이고 자리(since) · 쪽이 없으며 호출자가 없다. 처음 30일 백필은 최근 1000줄까지만이고, 한 번에 1000줄이 오면 놓쳤을 수 있다고
  상태에 남긴다. 청할 것 — since(ts 또는 id) 자리 · 쪽 넘김 · 호출자(actor) 칸. 그 사이 개인 Claude 의 search_tools 호출은 수집 창고 줄(mcp_call)로도 들어온다.

## IX-20 계약을 지은 꼴에 맞춤 — via 는 게이트웨이 낱말 그대로(2026-11-24, 이 세션 판단)

- 게이트웨이(`f28ae6c`)와 포털(`wt1124/interactions`)을 짓고 나니 계약과 다른 곳이 여섯 나왔다. 계약을 지은 꼴로 고쳤다(contract §2 · §3 · §4 · §9).
- `via` — 대응표를 두지 않고 게이트웨이 낱말을 그대로 쓴다. 처음 여섯은 짓기 전의 짐작이었고, 대응표는 어긋날 곳을 하나 더 만든다.
- 게이트웨이 쪽 제안 둘(창고 줄 고유 id · 캡처가 꺼지면 404)은 받지 않았다 — 포털 열쇠(소수 초 시각 · 연결 · 요청 · 인자 · 결과 해시)가 겹치지 않고, 꺼짐은
  `/health` 로 이미 가른다. 지금 꼴로 되는 일에 두 리포를 다시 고치지 않는다.

## IX-21 S7 리스크 심사 — 지금 짓고 꺼 둔다 · 무엇을 싣나(2026-11-30, 사용자 결정 · 가지 wt1130/ix-read 두 리포)

- 사용자 결정(11-30) — 리스크 앱 원장을 들이는 길을 **지금 짓고 꺼 둔다.** 켜기는 회사 규정 확인 뒤 상호작용 수집을 켤 때 함께다. 꺼진 동안은 리스크 앱
  창구가 503(비밀 없음 — 아무것도 내지 않는다)이고 포털 원천 risk 는 부르지 않는 off 다.
- 단위는 **끝난 잡**(completed · failed · cancelled)과 **종합 보고서 판** 둘이다. 잡은 사람이 띄운 심사 한 번(메모 · 범위 · 판단 LLM)과 그 결과(카드 대조는
  셀 수 · 전문가 요약 · 항목, 패널 · 쟁점 잡은 패널 표지 · 쟁점 결과 · 항목)이고, 보고서는 사슬 · 사람이 세운 판이라 잡에 묶이지 않는다(ack · manual
  계기). 대상 · 과제의 판정(verdict)은 읽는 때의 값이다 — 지난 잡을 처음 옮길 때는 지금 판정이 붙는다(target 칸).
- **S1 과 겹침을 가른 법** — 리스크 앱 웹 패널은 포털 대화(kind deliberation · 요청자의 PAT)를 만들어 `/agent/chat` 으로 돈다(HWAXRisk engine_client).
  발언 · 결정문은 이미 포털 대화 저장소에 남고 S1 이 web_delib 로 옮긴다. 그래서 패널은 `conv_id` 표지만 싣고, 포털 대화가 없는 패널(MCP 로 낸 결과 등)만
  결정문을 싣는다. 좌석 도구 호출 원문은 싣지 않는다. 카드 대조 호출은 포털 대화가 없고(대화 없이 `/agent/card-review`) S1 · S3 어디에도 없다 — 호출
  원문(rr_review_calls)은 수천 줄이라 옮기지 않고, 잡의 셀 수 · 전문가 요약 · 항목과 보고서 판 본문으로 그 결과를 싣는다(원문이 필요해지면 따로 청한다).
- 원천 하나의 이름은 `risk`, 사건 surface 도 `risk`(store.SURFACES · 화면 이름표 「리스크 심사」).

## IX-22 S7 의 문 · 커서 · 상태(2026-11-30, 이 세션 판단)

- **비밀은 Authorization 이 아니라 `X-Hwax-Interactions-Secret`** — 허브 Caddy 의 `/apps/<앱>` 길은 forward_auth(허브 authz)를 먼저 지나고 authz 는 허브가 아는
  토큰만 받는다(모르는 Bearer 401 · 토큰 없음은 beta 앱이면 401). 비밀을 Authorization 에 실으면 앱에 닿지도 않는다. 그래서 리스크 앱의 게이트웨이 전용 문
  (`/api/auth/sso` 의 `X-Heax-Gateway-Secret`)과 같은 꼴로 머리를 따로 쓴다.
- **포털 설정이 셋** — 요청은 「설정 둘(주소 · 비밀)」 이었지만 허브 길에는 관문 자격이 하나 더 있어야 한다. 수집기는 사람이 아니라 포털 PAT 를 찍을 이메일이
  없다(포털 PAT 는 그 이메일의 허브 계정을 찾는다 — 사람 이름으로 찍으면 사칭이다). 게이트웨이가 허브 앱을 부르는 길(`heax_registry.token` — 허브 서비스
  계정의 토큰)과 같이 허브 토큰을 `INTERACTIONS_RISK_HUB_TOKEN` 으로 둔다. 주소를 직접 준 길은 허브 토큰 없이 부른다. 허브 길인데 허브 토큰이 비면 부르기
  전에 까닭 있는 실패다(비밀을 넣고 토큰을 잊은 것 — off 가 아니다).
- **사람 머리 403 의 범위** — `x-heax-sso-assertion` · `x-hwax-delegate-email` · `x-hwax-user` · 허브 세션 쿠키. 관문이 싣는 `X-Heax-User-Email` 은 서비스 토큰으로
  지나도 실리므로 세지 않는다(세면 허브 길이 늘 403 이다). 차례는 503 → 401 → 403(에이전트 서버 `/delib/conversations` 와 같다).
- **커서는 (시각, 열쇠)** — 에이전트 서버 창구는 since 하나라 '꽉 찬 한 쪽이 같은 시각' 이면 멈춘다(mcp_delib 의 그 실패 글). 열쇠로 같은 초를 넘긴다. 시각을 잡고
  커밋하기까지의 틈에 같은 초 · 더 작은 열쇠가 늦게 들어와 지나치지 않게 끝난 지 120초가 지난 것만 낸다(되돌아보기 창 대신 — 되돌아보기는 창 안이 쪽 예산을
  넘으면 멈춘다). 경계는 다시 올 수 있고 UNIQUE(source, source_ref) 가 거른다.
- **꺼짐(off)** — 새 상태 낱말. 설정이 비어 부르지 않은 원천은 실패(failing)도 기다림(pending)도 아니고 멈춤(stalled)으로도 세지 않는다. `/health/interactions`
  · 상태판 원천 칸에 `off` 로 보인다. 로그는 첫 주기 요약에만(「꺼짐」). 다른 넷은 off 가 될 일이 없다(스위치가 켜졌으면 늘 부른다).
- 404 · 405 · 503(창구 없음 · 리스크 앱 비밀 없음) · 502 · 504(허브가 앱에 닿지 못함) · 연결 거부는 기다림이다. 401 · 403 은 본문 `error.code`(리스크 앱 꼴)가
  있으면 리스크 앱의 답(비밀 · 사람 머리), 없으면 허브 관문의 답(토큰 · 권한)으로 갈라 고칠 곳을 말한다.

## IX-23 S7 에서 열어 둔 것(2026-11-30)

- **폐기(purge) 전하기** — 리스크 앱은 폐기한 과제의 대상을 내지 않지만, 폐기 전에 이미 옮긴 줄은 포털 원장에 남는다(포털에는 본인 지우기 IX-14 뿐). 폐기는
  원문을 비우는 결정이라 원장에서도 지워야 맞다 — 리스크 앱이 폐기한 대상 목록을 창구에 싣고 포털이 source risk 의 그 대상 줄을 지우는 길이 필요하다(checklist).
- **패널을 창으로 고른다** — 패널 행에 잡 id 칸이 없다(스키마는 나간 판을 고치지 않는다). 같은 대상 · 같은 종류 · 잡이 선 뒤 ~ 끝난 시각으로 고르므로 두 길
  (GLM · Claude)의 같은 종류 잡이 겹치면 섞일 수 있다(`panels_by: window`).
- **카드 대조 원문** — 전문가 보고서 전문(report_gz)과 호출 원문(rr_review_calls)은 싣지 않았다(요약 · 항목 · 보고서 판으로 갈음). 무기한 원문이 필요하다고
  정하면 잡 하나를 여러 항목으로 나누는 계약 변경이다.
- **코퍼스 제외 · MCP 비공개 과제** — 내되 `project.corpus_excluded` · `mcp_visibility` · `classification` 을 실어 분석 · 가공층(M5)이 거른다(IX-1 「예외 없이」).

## IX-24 S7 폐기 전하기 — 리스크 앱이 쪽마다 폐기 목록을 싣고 포털이 지운다(2026-12-01, 가지 wt1201/ix-m5 두 리포)

- 사용자 결정(12-01) — cae00 은 이번 주 업데이트가 없으니 운영 답이 필요 없는 남은 개발(IX-23 의 폐기 전하기 · M5 · M6 · M7)을 지어 둔다. 모두 기본 꺼짐.
- **리스크 앱**(HWAXRisk `808e073`) — 창구 답에 칸 넷을 더했다. `purged`[{project_id, purged_at, target_keys(5,000까지), target_keys_truncated}] ·
  `next_purged_since` · `next_purged_after` · `purged_complete`. 커서는 항목과 따로인 (폐기 시각, 과제 id) 차례(인자 `purged_since` · `purged_after`)이고
  폐기한 지 SETTLE_S(120초)가 지난 것만 · 한 쪽 100 과제. **계약 낱말은 그대로 `risk-interactions/1`** — 칸을 더했을 뿐이라 옛 포털은 모르는 칸을 읽지 않고,
  옛 리스크 앱은 purged_* 인자를 모르는 인자로 버린다(FastAPI). 낱말을 /2 로 올리면 옛 포털이 '계약이 다르다' 로 멈춘다 — 그래서 올리지 않았다.
- **포털** — 같은 쪽의 항목을 넣은 **뒤에** 그 쪽의 폐기 목록을 지운다(리스크 앱은 폐기한 과제의 항목을 내지 않지만 폐기와 읽은 때가 엇갈릴 수 있다).
  맞추는 칸은 meta 의 `project.project_id` 또는 `target.target_key`(항목 머리가 늘 싣는다) · source risk 만. 같은 목록이 또 와도 지울 것이 없을 뿐이다(멱등).
  폐기 목록이 남았으면(purged_complete false) 항목이 끝나도 이어 묻는다. 폐기 목록이 **없는** 답(옛 리스크 앱)이면 지우지 않고 원천 상태 note 에
  「옛 판 — 폐기한 과제의 줄을 지우지 못한다」 를 남긴다(실패로 세지 않는다 — 수집은 되고 있다).
- **지우기 연쇄 하나**(store._cascade) — 본인 지우기(IX-14)와 폐기가 같은 길로 원문 → 가공본(processed) → 임베딩(processed_vectors) → 지식 후보를 지운다.
- 폐기 보고서(리스크 앱 `purge_report.remaining`)에는 포털 원장 층을 더하지 않았다 — 꺼진 박스의 보고서 바이트를 바꾸지 않게(남긴 것 — 아래 물음 Q-3).
- **남긴 것** — 패널이 만든 포털 대화(S1 web_delib — conv_id 표지)는 지우지 않는다. 그 대화는 사람 것이고 리스크 앱의 폐기 보고서도 `portal_conversations:
  not_owned` 로 남는다고 적는다. 원장의 사본만 지우면 대화 저장소와 원장이 어긋난다(사람 결정 Q-2).

## IX-25 가공층 밤 배치(M5) — 지은 꼴(2026-12-01)

- 표 `processed`(사건 하나에 한 줄 — event_id 가 원문 id) · `processed_vectors`(요지 임베딩 — 공간 표지 tag 를 벡터마다). 칸 — ts · day(KST) · surface · role ·
  pseudo · affiliation · app · tool · status · masked_input · masked_output(가린 글 4,000자) · signals(JSON) · intent · topic · summary · llm_state(pending · done ·
  failed · skip) · llm_tries · llm_model · llm_error · rule_ver.
- **세 단계 · 한 주기** — `INTERACTIONS_PROCESS_S`(기본 0 = 안 띄움) 초마다, KST 창 `INTERACTIONS_PROCESS_HOURS`(기본 0-7 — 꼴이 틀리면 돌지 않는다) 안에서만.
  ① 규칙(외부 호출 없음) ② LLM ③ 임베딩. 단계마다 상태 · 까닭 · 잇단 실패를 들고 세 번 잇달아 실패하면 `failing:process_<단계>` 로 상태판이 붉다.
- **가림** — 게이트웨이 나가는 응답 가림의 규칙(HG-20 ~ HG-22)을 글자 그대로 옮긴 `pii.py`. 포털 컨테이너는 게이트웨이 리포를 보지 못하고 게이트웨이 모듈은
  MCP SDK 를 끌어와 import 할 수 없어 사본으로 두되, 시험이 형제 리포 소스의 같은 구획을 떼어 돌려 같은 입력에 같은 글이 나오는지 맞댄다(어긋나면 붉다).
  비밀은 원장에 넣을 때 이미 지웠다(redact.py) — 가공층은 그 위에 개인정보를 한 번 더 가린다.
- **가명** — `p-` + HMAC-SHA256(키, 이메일 소문자) 앞 16자. 키 `INTERACTIONS_PSEUDO_KEY`(backend/.env 0600 — 박스 비밀). **키가 없으면 가공층이 돌지 않는다**
  (`process_no_key` — 키 없는 해시는 사내 이메일 사전으로 풀린다). 키를 바꾸면 가명이 모두 바뀐다(옛 가명과 새 가명이 이어지지 않는다 — 바꾸지 않는다).
- **결과 신호(규칙 몫)** — tool_error(mcp_call · procedure · routine · risk 의 오류) · tool_not_found(오류 글이 unknown tool 꼴 · 도구 검색 뒤 아무것도 안 부름) ·
  self_check_fixed(턴 메타 self_check.status fixed) · confirm_rejected(앞 답에 확인 카드가 있고 이번 사람 말이 부정 · '취소' 로 시작 — 에이전트 서버
  `_confirm_reply` 의 근사) · re_asked(같은 대화 앞 사람 말과 15분 안 · 글자 두 자 조각 자카드 0.5 이상) · ok(실패 신호가 없고 오류가 아님). LLM 이
  no_evidence 를 더하면 ok 를 뺀다(실패와 성공은 함께 서지 않는다). self_check_fixed 는 실패가 아니라 ok 와 함께 선다(고친 답이 나갔다).
- **답 줄의 masked_input** — 같은 대화의 바로 앞 사람 발화(가린 것 1,000자). 질문과 답을 짝지어 보고(집계 · 지식 후보) LLM 에 맥락을 준다.
- **LLM** — 사람 말이 든 겉면(web_chat · web_delib · think · shared_claude · routine · risk)만, 심의 좌석 발언(persona)은 뺀다(수가 많고 질문 · 결정문이 그
  심의를 말한다). 가린 글만 보낸다. OpenAI 호환 `/chat/completions`(INTERACTIONS_LLM_URL · _MODEL · _KEY — 비면 그 단계만 off, 규칙 · 가림 · 가명은 돈다).
  답은 JSON 한 개(summary · topic · intent(조회 · 해석 · 비교 · 작성 · 운영 · 기타) · no_evidence). 줄마다 세 번까지(그 뒤 failed — 다시 안 부른다).
- **한가할 때만** — 에이전트 서버 `/health` 의 delib_active · delib_queued · review_active 가 모두 0 이고 **이 포털에 도는 챗 턴이 없을 때**. 띵킹은 에이전트
  서버 `/health` 에 수가 없고 슬래시로도 열려 요청만으로 가를 수 없어, 도는 챗 턴이 하나라도 있으면 바쁜 것으로 본다(넉넉히 — 밤 배치라 손해가 작다).
  `/health` 를 못 읽거나 심의 수가 없으면(옛 판) 모르는 것 = 바쁜 것. 부르는 동안에도 30초마다 다시 보고 바빠지면 남은 줄은 다음 주기로.
  동시 수 `INTERACTIONS_LLM_CONCURRENCY`(기본 2, 1 ~ 8).
- **임베딩** — 요지를 AIDataHub `/api/embed`(포털 대화 의미검색과 같은 함수 conv_search.embed — 같은 공간). 표지가 바뀌면(임베더 교체) 옛 벡터는 남고 새 요지만
  새 표지다 — 다시 임베딩하는 길은 짓지 않았다(필요해지면 표지로 골라 지우면 다시 돈다).
- **자리** — 넣은 차례(events.rowid) 자리 + 500줄 되돌아보기 + 가공본이 없는 것만(anti-join). 끝 줄이 지워져 rowid 가 다시 쓰이는 틈은 대화 저장소 수집과
  같은 꼴로 덮는다. 원장은 VACUUM 하지 않는다(rowid 가 바뀐다) — 복원한 원장이 rowid 를 잃었으면 `ingest_cursors` 의 process 줄을 지우면 처음부터 다시
  훑는다(가공본이 있는 것은 건너뛴다).
- start.sh 는 `INTERACTIONS_PROCESS_S` · `INTERACTIONS_PROCESS_HOURS` 를 값이 있을 때만 넘긴다(infra/.env). update-all 3.5i 는 INTERACTIONS_ENABLED 를 켠
  박스에서 가공층을 안 켰으면 ○(켜는 법 붙여). 시험 격리 conftest `INTERACTIONS_PROCESS_S=0`.

## IX-26 가공층을 끄면 지금과 같다(2026-12-01)

- 표는 원장을 여는 박스(INTERACTIONS_ENABLED)에서만 생긴다 — 꺼진 박스는 파일도 없다. 켠 박스라도 `INTERACTIONS_PROCESS_S` 가 0 이면 배치를 띄우지 않고
  `/health/interactions` 에 process 칸이 없다. `/interactions/status?detail=1` 은 가공층 수(layer)를 늘 싣는다(분석가 · 관리자 화면 머리 — 비어 있으면 0).
- `/health/interactions` 에는 capacity 칸(원장 · WAL 크기 · 디스크 전체 · 남은 자리 — 수만)이 켠 박스에서 늘 붙는다(M7 — IX-28).

## IX-27 활용층(M6) — 집계 · 실패 지도 · 평가셋 · 지식 후보(2026-12-01)

- **누가 무엇을** — 집계 · 실패 지도 · 용량은 관리자 · 분석가(가공층만 — 원문 칸을 읽지 않는다). 가린 사례가 실린 요청서 초안과 내보내기는 분석가만 · 감사
  한 줄(action export_request:<앱> · export_pairs · export_replay — 막혀 아무것도 내지 않은 부름은 남기지 않는다). 지식 후보 목록은 분석가 · 승인자.
- **집계의 k** — 사람은 가명으로만 센다. 소속은 서로 다른 사람이 5명 이상인 것만 이름을 보이고(OD-9 와 같은 k), 나머지는 「5명 미만 소속 묶음」 한 칸으로
  접으며 그 묶음도 5명 미만이면 숨기고 숨긴 사건 수만 적는다. 주제 · 앱에는 k 를 걸지 않았다(주제는 가린 글에서 LLM 이 지은 짧은 구).
- **수요 지도** — 도구를 못 찾은 신호(tool_not_found)가 붙은 줄의 주제 상위 · 앱 × 의도.
- **평가셋 내보내기** — ① 도구 검색 정답 후보: tool_search 사건의 질의(가린 것) → 뒤이은 호출 가운데 성공한 도구(게이트웨이 결과 줄의 t — '앱키:원래
  이름'), 같은 질의(빈칸 · 대소문자 무시)는 합치고 정답은 순위 차례로 10개까지. 꼴은 게이트웨이 `tool_search_eval/pairs.jsonl` 의 줄({id: ix-<sha1 10>,
  query, gold, source: "interactions", reviewed: false, ref, note}). **사람이 검토해** 관리 › 도구 검색 검토(POST /search-review)로 박스 정답쌍에 올린다 —
  자동으로 게이트웨이에 넣지 않는다(검토 안 된 쌍이 평가를 오염시킨다). ② A/B 재생 질문: web_delib · think · web_chat 의 대화마다 첫 사람 발화(가린 것 ·
  한 줄 · 앞의 슬래시 명령을 뗌 · 같은 질문 하나) — 에이전트 서버 `tools/delib_ab.py --questions` 가 읽는 꼴(한 줄에 하나 · '#' 주석). 웹 챗 첫 발화도
  싣는 것은 모델 A/B(Qwen · GLM · Claude)용이다 — 지금 러너는 '/심의 ' 를 붙여 보내므로 심의 A/B 에는 surface=web_delib 로 고른다.
- **실패 지도 → 요청서 초안** — 앱마다 신호 수 · 실패가 많은 도구 · 가린 사례 앞부분 300자 다섯. 마크다운을 화면에서 복사해 사람이 다듬어 그 앱 세션에
  보낸다. 포털은 초안을 저장하지 않고 리포 · Drive 에 싣지 않는다(원문 조각이 든다 — 박스 안에서만).
- **지식 후보 → AIDataHub** — 분석가가 올리고(제목 · 질문 · 답 · 근거 사건 id · 전문가 키 — 서버가 비밀 · 개인정보를 한 번 더 가린다) 새 권한
  `feat:interaction-knowledge-approver`(grant_only)가 승인 · 반려한다. **올린 사람은 자기 후보를 정하지 못한다**(두 사람). 승인하면 AIDataHub
  `/api/records/import?auto_seq=true&external_source=hwax-interactions` 로 한 장(_external_id = 후보 id — 다시 보내면 같은 기록을 바꾼다). 까닭 —
  AIDataHub 검색은 기록 상태(status)를 거르지 않아 넣는 순간 다른 사람의 근거가 된다. 그래서 초안을 AIDataHub 에 'draft' 로 넣고 거기서 승인하는 길이 아니라
  **포털 큐에서 승인한 뒤에만 보낸다**(PLAN §7 — 사람 승인 없이 다른 사람의 근거가 되지 않는다). 키 `INTERACTIONS_AIDH_API_KEY` 가 없으면 승인으로 남고
  「보낼 곳 없음」 을 말한다. 기록 머리 기본값은 data_type DOC · team HE · group CAE · doc_type faq · status approved — `INTERACTIONS_AIDH_RECORD`(JSON)로
  덮는다. **무엇으로 넣을지는 사람 결정**(물음 Q-1). 근거 사건을 본인이 지우면 아직 안 보낸 후보는 함께 지우고, 이미 보낸 후보는 지울 수 없어
  source_erased 로 표시한다(AIDataHub 에서 거두는 것은 사람 — 물음 Q-4).
- 한 마디 경로 `/interactions/admin/{eid}` 는 라우터 맨 끝으로 옮겼다 — 앞에 두면 `/admin/aggregate` · `/admin/knowledge` 같은 새 창구를 원장 id 로 먼저 집는다.

## IX-28 운영(M7) — 용량 추세 · 상태판 · 복구 연습(2026-12-01)

- **용량** — 수집기 주기가 KST 날이 바뀐 뒤 처음 돌 때 `capacity_daily` 에 한 줄(원장 파일 · WAL · 사건 · 가공본 · 임베딩 · 공유 대화 수 · 디스크 전체 · 남은
  자리 — 줄 수 세기는 표를 훑으므로 날마다 한 번). 분석가 화면이 하루 평균 증가와 이대로면 디스크가 차는 날 수를 보인다.
- **상태판** — 따로 줄을 더하지 않고 기존 포털 상호작용 수집 줄(`/health/interactions` 의 ok)에 문제 코드를 더했다 — `disk_low`(원장이 사는 디스크의 남은 자리가
  `INTERACTIONS_DISK_MIN_FREE_GB`(기본 10) 보다 작다 · 0 이면 보지 않는다) · `process_no_key` · `process_dead` · `failing:process_<단계>`. 경보 글을 고쳤다.
- **백업** — 가공층 · 지식 후보 · 용량 표는 같은 `interactions.sqlite` 안이라 backup-local portal(sqlite backup API · 0600 tar)이 이미 담는다(새 대상 없음 ·
  Drive 로 나가지 않는다).
- **복구 연습** — `infra/scripts/restore-rehearsal.sh interactions [라이브 원장]` — 최신 portal 백업 tar 의 interactions.sqlite 를 0700 임시 폴더에 풀어
  sha256 · integrity · 표 집합 · 행수를 라이브와 대조하고 지운다(라이브는 읽기만). 표가 빠진 옛 백업은 붉다(표를 더한 판 뒤의 백업이 아니다).
  실제 복원(사고 때)은 아래 「켜는 차례」 의 복원 절. cae00 받은 편지함 줄은 남겼다(규정 확인 뒤 사람 몫).

## IX-29 사람 결정이 필요한 물음 — 짓지 않고 권장안만(2026-12-01)

- Q-1 **지식 후보를 AIDataHub 의 무엇으로** — 권장: doc_type faq · data_type DOC · team/group 은 이 박스의 카드 정본과 같은 값 · status approved · 전문가
  키를 고른 후보만 agents 에 묶는다(기본값이 이 권장이다 — 다르게 하려면 INTERACTIONS_AIDH_RECORD). 쓸 AIDataHub API 키는 사람이 발급한다(쓰기 권한).
- Q-2 **리스크 폐기 때 패널 대화(S1)도 원장에서 지울까** — 권장: 지우지 않는다(대화는 그 사람 것 · 대화 저장소와 원장이 어긋나지 않게). 지우기로 하면 risk 줄의
  panels[].conv_id 로 같은 대화의 S1 줄을 함께 지우는 한 줄을 더한다.
- Q-3 **리스크 앱 폐기 보고서에 포털 원장 층을 적을까** — 권장: 켤 때(비밀이 있을 때만) remaining 에 `portal_interactions: 다음 읽기에 지운다` 를 더한다.
  지금은 꺼진 박스 보고서 바이트를 지키려 더하지 않았다.
- Q-4 **이미 보낸 지식 후보의 근거를 본인이 지웠을 때** — 권장: 승인자에게 알리고(화면 표시는 지었다) AIDataHub 기록을 사람이 지운다. 자동으로 지울지는
  AIDataHub 지우기 API 가 없어(리스크 앱 폐기 보고서의 adh 층과 같은 까닭) 결정 뒤에.
- Q-5 **가명 키 회전** — 권장: 돌리지 않는다(돌리면 가명이 끊겨 사람별 추세가 끊긴다). 키가 새면 새 키로 가공층을 다시 짓는다(processed 를 비우고
  ingest_cursors 의 process 줄을 지우면 처음부터 다시 돈다).

## cae00 에서 S7 을 켜는 차례(사람 몫 — 회사 규정 확인 뒤 INTERACTIONS_ENABLED 와 함께)

1. 리스크 앱 · 포털이 이 가지를 받은 판으로 떠 있는지 본다 — 리스크 앱은 SIF 를 다시 지어 받아야 창구가 생긴다(창구가 없으면 포털은 기다림 「창구가 없다」).
2. 비밀 하나를 만든다 — `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`(화면에 남기지 않게 바로 두 곳에 넣는다).
3. 리스크 앱 데이터 디렉터리의 secrets.env(0600)에 `HWAXRISK_INTERACTIONS_SECRET=<값>` 한 줄. 재기동은 필요 없다(요청마다 파일을 읽는다).
4. 포털 backend/.env(0600)에 `INTERACTIONS_RISK_SECRET=<같은 값>` 과 `INTERACTIONS_RISK_HUB_TOKEN=<허브 토큰>` — 허브 토큰은 허브에서 서비스 계정으로 발급한
   PAT(게이트웨이 `heax_registry.token` 과 같은 종류 · 그 계정이 hwax_risk 를 볼 수 있어야 한다). 리스크 앱 주소를 따로 줄 때만 `INTERACTIONS_RISK_URL`.
   포털 재기동(`apptainer instance stop hwax_portal && ./infra/scripts/start.sh`) — backend/.env 는 기동 때 읽는다.
5. 확인 — `/health/interactions` 의 `sources.risk.state` 가 `ok`(off 면 비밀이 안 읽혔다 · pending 이면 창구 없음/앱 비밀 없음 · error 면 관리자 '상호작용 기록'
   머리의 까닭 — 401 은 비밀 또는 허브 토큰, 403 은 허브 권한). 분석가 화면에서 겉면 「리스크 심사」 로 줄이 보이면 끝이다. 원문은 이 박스 밖으로 꺼내지 않는다.

## 가공층 · 활용 · 운영을 켜는 차례(사람 몫 — 회사 규정 확인 뒤, INTERACTIONS_ENABLED 를 켠 박스에서)

1. 가명 키 — `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` 를 화면에 남기지 않게 backend/.env(0600)에 `INTERACTIONS_PSEUDO_KEY=<값>`.
   이 키는 백업(backup-local secrets 의 .env)에 함께 실린다 — 잃으면 가명이 끊긴다.
2. 요지 LLM — backend/.env 에 `INTERACTIONS_LLM_URL`(GLM 의 OpenAI 호환 /v1 주소 — 에이전트 서버 .env 의 VLLM_BASE_URL 과 같은 곳) · `INTERACTIONS_LLM_MODEL` ·
   `INTERACTIONS_LLM_KEY`(있으면) · 필요하면 `INTERACTIONS_LLM_CONCURRENCY`(기본 2). 비우면 규칙 칸만 돈다.
3. infra/.env 에 `INTERACTIONS_PROCESS_S=3600`(필요하면 `INTERACTIONS_PROCESS_HOURS=0-7`). 포털 재기동(`apptainer instance stop hwax_portal &&
   ./infra/scripts/start.sh`) — update-all 이면 infra/.env 가 포털 지문이라 저절로.
4. 확인 — `/health/interactions` 의 `process.rules.state` 가 ok(창 밖이면 waiting · 키가 없으면 문제 process_no_key), 관리 › 상호작용 기록 머리의 「가공층 —」 줄,
   집계 탭에 수가 오른다. 요지 LLM 은 심의 · 띵킹 · 카드 대조가 없는 창 안에서만 돈다(「요지 LLM busy(…)」 는 정상).
5. 지식 후보 — 승인할 사람에게 권한 `feat:interaction-knowledge-approver` 를 사람마다(관리 › 사용자 — 분석가와 다른 사람). AIDataHub 로 보내려면 backend/.env 에
   `INTERACTIONS_AIDH_API_KEY`(쓰기 키 — 사람이 발급) · 필요하면 `INTERACTIONS_AIDH_URL` · `INTERACTIONS_AIDH_RECORD`(Q-1). 키가 없으면 승인으로만 남는다.
6. 용량 — 문턱을 바꾸려면 backend/.env 의 `INTERACTIONS_DISK_MIN_FREE_GB`(기본 10, 0 이면 끔).
7. 복구 연습 — 백업이 한 번 돈 뒤 `./infra/scripts/restore-rehearsal.sh interactions` 가 ✓ 인지 본다. **실제 복원(사고 때)** — 포털 인스턴스를 멈추고
   (`apptainer instance stop hwax_portal`) 최신 portal 백업 tar 에서 `interactions.sqlite` 를 원장 자리(레지스트리 INTERACTIONS_STORE_PATH)에 0600 으로 놓고
   옆의 `-wal` · `-shm` 을 치운 뒤 start.sh. 백업 뒤에 쌓였던 게이트웨이 수집 창고 줄은 창고에 남아 있으면 다시 들어온다(ack 된 것은 잃는다) — 대화
   저장소 · 절차 원장 · 리스크 앱은 자리가 되감겨 다시 옮긴다(UNIQUE 가 겹침을 거른다). 본인 지우기 표지(erase_marks)도 백업 시점으로 돌아가므로 그 뒤의
   지우기 청구는 다시 걸어야 한다(내 기록 화면의 지우기 — 로그의 '본인 지우기 청구' 줄로 누가 청했는지 본다).


## IX-30 IX-29 의 물음 다섯 — 사용자 결정 12-01 「권장안대로」

1. **지식 후보를 AI 데이터 허브의 무엇으로** — doc_type faq · DOC · status approved, 전문가 키를 고른 후보만 agents 에 묶는다(지금 기본값). team/group 값과
   쓰기 키는 켤 때 운영이 정한다(이 박스 카드 정본과 같은 값으로 맞춘다).
2. **리스크 폐기 때 패널 대화(S1)** — 원장에서 지우지 않는다. 대화는 그 사람 것이다(리스크 앱 폐기 보고서도 `not_owned` 로 남긴다).
3. **리스크 앱 폐기 보고서의 포털 원장 층** — 비밀(`HWAXRISK_INTERACTIONS_SECRET`)이 있을 때만 적는다. 꺼진 박스의 보고서 바이트는 그대로다(아직 짓지 않음 — 켤 때 함께).
4. **이미 보낸 지식 후보의 근거를 본인이 지웠을 때** — 화면 표시까지(지금 판). AI 데이터 허브 기록은 사람이 거둔다(허브에 지우기 API 가 없다).
5. **가명 키 회전** — 돌리지 않는다(돌리면 사람별 추세가 끊긴다). 새는 일이 있으면 그때 사람이 정한다.

## IX-31 IX-30 ③ 을 지었다 — 리스크 앱 폐기 보고서의 포털 원장 층(2026-12-01, HWAXRisk 가지 wt1201/small2 `cc4b7e6`)

- 리스크 앱 `purge_project` 가 보고서 `remaining` 끝에 `{"layer": "portal_interactions", "reason": "next_collection", "detail": "포털 상호작용 원장에 이미
  옮긴 줄은 포털이 다음 수집 때 지운다(이 앱이 창구의 폐기 목록으로 전한다)."}` 를 **창구 비밀(secrets.env 의 `HWAXRISK_INTERACTIONS_SECRET`)이 있을 때만**
  더한다. 판정은 폐기하는 그때의 `config.interactions_secret()` — 창구 문(503 · 401)과 같은 읽기다(요청마다 파일을 읽으니 재기동이 필요 없다).
- **끈 박스는 바이트까지 종전 그대로** — 시험이 같은 과제를 두 원장에서 같은 시각으로 폐기해 견준다: 끈 쪽 `remaining` 은 adh · ra · portal_conversations ·
  drive 넷 그대로이고, 켠 쪽에서 그 층 하나를 빼면 원장에 적힌 보고서(`purge_report_json`)가 끈 쪽과 바이트까지 같다. RA 층을 다시 적는 동기 주기
  (`ra_client.refresh_purge_report`)는 RA 층만 갈아 끼우므로 이 층을 지우지 않는다(시험).
- **까닭 낱말 `next_collection`** — 다른 층의 낱말(`delete_api_absent` · `not_owned` · `retention_window` · `personal_space`)처럼 「왜 아직 남았나」 를 말한다.
  지워지는 때는 폐기한 지 SETTLE_S(120초)가 지난 뒤 포털의 다음 수집이고(IX-24), 포털이 수집을 켜지 않았으면 원장에 옮긴 줄도 없다.
- **이미 폐기한 과제의 보고서는 다시 쓰지 않는다** — 비밀을 나중에 넣은 박스에서 그 전에 폐기한 과제의 보고서에는 이 층이 없다(그때는 창구가 꺼져 옮긴 줄도
  없었다). 비밀을 뺀 뒤의 폐기도 이 층이 없다 — 그때 포털에 남은 옛 줄은 창구가 꺼져 폐기 목록이 가지 않으므로 「다음 수집 때 지운다」 가 거짓이 된다.
- 패널 대화(S1)는 IX-30 ② 대로 원장에서 지우지 않는다 — 보고서의 `portal_conversations: not_owned` 그대로다.
