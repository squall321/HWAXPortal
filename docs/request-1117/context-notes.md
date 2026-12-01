# 11-17 요청 — 결정 기록

계획은 [PLAN.md](PLAN.md), 꼴은 [contracts.md](contracts.md), 할 일은 [checklist.md](checklist.md).

**R-1 사용자 결정 셋(11-17).** 리스크 앱 일곱 건을 한 번에 · 엔진이 묶음 id 를 받아 푸는 길은 앱 몫 먼저(포털 DL-01 로 이어서) · 수용은 dev 합성
뒤 PC 실제 대조. 차례는 리스크 앱 → 포털.

**R-2 과제 고유 칸은 데이터로 등록한다 — 코드에 박지 않는다.** 요청서의 판정표 칸 20개(RK-01)와 facts 키 24개(RK-05)는 원문에서도 '…' 로 줄여져
전부가 없고, 과제 고유 낱말이 섞인다. 칸 정의 · facts 틀을 API 로 등록하는 꼴로 지어(판정표 칸 정의 판 · facts 틀 판), PC 수용 때 그 정의를 등록한다.
리포에는 일반 꼴(칸 이름 · 차례 · SP 사전 키 칸 표지 · 등급 칸 표지)만 들어간다.

**R-3 스키마 v8 은 이 일의 표다 — 재설계 M4 의 `rr_reports.ra_*` 는 v9 로 민다.** v7 까지 굳었다(HWAXRisk `tests/test_store.py` PUSHED_DDL_SHA256).
M4 는 아직 짓지 않았고(cae00 M3 실주행 수치 뒤), 이 일이 먼저 나간다. 앱 CLAUDE.md · 시험 주석의 'M4 는 v8' 을 'v9' 로 고친다.

**R-4 요청서 원문은 리포에 넣지 않는다.** 미출시 과제 자료(과제 이름 · 모델 개정 이름 · 부품 · 넷 이름 · PC 경로)를 담고 있고 요청서 스스로 '넘기기 전
보안 승인 필요' 라 적었다. PLAN 에 과제 이름을 뺀 요약만 둔다.

**R-5 포털 쪽 사용자 결정 넷(11-17).** ① GW-01 은 카탈로그만이 아니라 **중계 업로드까지** 짓는다(11-12 '업로드는 포털 관리 세션' 결정을 넘어선다 —
사용자 결정으로 뒤집음). ② GW-03 은 좌석이 본 '실적 0' 이 어느 도구 · 칸이었는지와 stcx 월별 완료 수를 읽는 법을 **cae00 에 먼저 묻고** 짓는다(dev
소스에서 그 수치를 내는 도구를 찾지 못했다 — 짐작으로 짓지 않는다). ③ DL-02 의 끝남 알림은 **포털 알림 + 상태 조회**(바깥 주소로의 웹훅 없음).
④ GW-04 는 **점검표 문서 + 읽기만 하는 훑기 보고**(관리자 도구 · 저장 없음).

**R-6 GW-01 중계의 울타리(짓기 전에 정함).** 대용량은 MCP 로 못 나르므로 게이트웨이 REST 창구가 그 사람 PAT 로 받아 **흘려서**(메모리에 통째로 두지
않고) 앱의 선언된 적재 경로로 넘긴다. 토큰 종류는 선언이 정한다 — 포털 PAT 은 그 사람 것을 그대로, 앱 전용 토큰(kr_ PAT 따위)은 그 사람이 등록한
연결 토큰만(없으면 거절과 등록 길 안내), SSO 는 지금의 사람별 위임 단언. 서버 경로를 읽는 꼴(`upload_via_path`)은 박스가 정한 준비 폴더 하나 안에서만,
기본 꺼짐 — 임의 경로를 읽으면 파일 반출 길이 된다. 크기 상한 · 감사 한 줄 · 업로드 id · 상태.

**R-7 GW-02 — 읽기 전용 PAT 도 박스 덧씌우기를 읽고, 둘 다 바뀐 시각으로 다시 읽는다.** 지금 `read_tools.json` 은 기동 때 한 번만 읽고
(`READ_TOOLS = _load_read_tools() | READ_OVERRIDE`), `read_tools.local.json` 은 루틴 단계만 쓴다(`_routine_read_tools`). 읽기 전용 PAT 에서 덧씌우기를 뺀
기록된 까닭은 찾지 못했다 — 같은 박스 관리자가 쓰는 파일이라 신뢰가 같다. 닫기 목록(deny)은 그대로 먼저 이긴다.

**R-8 사용자의 11-17 결정 문서(「플랫폼 개발 요청서 — 결정 사항 · 항목별 제안 v1.0」)를 얹는다 — GW-01 중계는 하지 않는다.** 문서의 C3 은 'GW-01 은
게시만 — 게이트웨이 안에서 적재를 대신 받거나 계산하지 않음', D4 는 'DynaForge 공식 답 전에는 11-12 결정(포털 관리 세션이 올림) 유지' 다. 같은 날
앞서 이 세션의 물음에는 '중계까지 짓는다' 를 골랐다(R-5 ①). 둘이 어긋나 **나중에 온 결정 문서를 따랐다** — 게이트웨이 가지에서 중계를 빼게 했고, 중계가
필요하면 사용자가 다시 말한다. 함께 반영한 것 — D5 환경 값 이름 · C1 인용 형식과 묶음 종류 · C2 DL-01 차례 · C4 GW-03 원천 · D1 을 GW-04 점검 항목으로
(contracts §5). 받는 쪽 세션(DynaForge · KooSlurm 둘 · ReportArchive 둘 · WebDesignAgents 둘)에는 그쪽 몫만 골라 보냈다(사용자 지시 '관련 세션에 보내라').
이 박스에 세션이 없는 MatNexus · SIREN · PLM/failuretrace · SP 사전 주인 · 자주검증 Datahub 몫은 보내지 못했다. 결정 문서 §5 의 사용자 확인 항목(C6 · C7
기본안 등)은 사용자 몫이다.

**R-9 GW-03 의 cae00 물음(받은 편지함 11-17 Q2 · Q3)은 C4 로 거의 풀렸다.** 원천이 KC-01 매니페스트 → DynaForge 캠페인 적재 상태로 정해져 stcx 월별
수를 게이트웨이가 셀 일이 없다(Q3 거둠). Q2(좌석이 본 '실적 0' 이 어느 도구였나)는 그 도구의 안내를 고칠 때 쓰려고 남긴다 — 급하지 않다.

**R-10 게이트웨이 가지(wt1117/gw) — 짓고 나서 정한 것.** ① 환경을 적지 않은 박스는 `unknown`(에이전트는 `dev` 로 채웠으나 고쳤다 — 운영 박스가
적기 전 운영 앱이 dev 로 보이면 요청이 막으려던 오판이다, contracts §5). cae00 은 게이트웨이 `app_keys.local.json` 에 `{"default_env": "prod"}`,
dev 는 `"dev"` 를 적는다. ② 읽기 전용 PAT 도 닫기 목록(deny)이 맨 먼저 이긴다(R-7 — 종전엔 읽기 전용 PAT 이 deny 를 보지 않았다, 닫는 쪽 변경).
③ 관리자 보기 `gateway_readonly_allowlist` 는 관리자의 tools/list · 검색에만 보인다(`/tools-map` 수에는 든다). 관리자의 웹 챗 묶음에서도 빼는 일은
에이전트 서버 `_UNBOUND_TOOLS` 에 더한다(병합 때). ④ 적재 경로 점검(`last_check`)은 메모리에만 — 재기동하면 없다. ⑤ 토큰 종류 낱말은
`portal_pat` · `app_token` · `sso` — 앱 쪽이 이 낱말을 받는지 확인할 것. ⑥ KooRemapper 의 `/system/capabilities` 는 적재를 말하지 않고 MCP 도구
`report_upload_instructions` 의 글만 있다(512 MB/파일 · 풀어 2,048 MB · kr_ PAT) · StepForge `upload_instructions` 는 아직 2 GB(포털 nginx 는 10 GB)
— 두 앱의 구조화된 공식 선언이 오기 전까지 추적 `ingest_routes.json` 의 routes 는 비어 있다(짐작하지 않는다 — 결정 D4).

**R-11 리스크 앱 가지(wt1117/rk) — 짓고 나서 정한 것(앱 결정 LG-1 ~ LG-10 은 HWAXRisk context-notes).** 스키마 v8 새 표 아홉(판정표 틀 · 층 ·
판 · 행 · 칸, 근거 묶음, 숫자 · 금지값 · 내보내기 기록) — 모두 대상(`target_key`)에 매달려 반출 · 회수를 따른다. 칸 정의 · facts 틀 · 결정 칸 대응은
**대상 단위로 판을 매겨 등록하는 데이터**(R-2)이고, 등록 · 한눈 입구로 `risk_ledger_put_template` · `risk_ledger_overview` 를 더했다(도구 39 → 52).
묶음 id `eb_` · 보고 묶음 `rb_`, cite `source_version` 은 `"v<판>/c<칸 정의 판>"` 꼴. 개인정보 가림 `app/pii.py` 는 메일 · 전화 · 사설 IPv4 · 주민번호 꼴 ·
표지 붙은 사번만 가린다(사람 이름은 가리지 않는다 — 숫자 · 코드를 망가뜨리지 않는 쪽, HG-21 교훈). RK-06 은 앱이 가진 값만 — StepForge 과제 단계 · 판 이름,
DynaForge 덱 선언 요소 수 · 겹친 요소 id · 덱 판은 그쪽이 아직 내주지 않아 `unknown`(11-17 두 세션에 칸을 청했다). 판정 SP 키는 요청서의 `VRD-COND`
말고는 같은 꼴로 정한 자리(`VRD-GO` · `VRD-NOGO` · `VRD-UNDET`, `sp_keys_status: unconfirmed`) — SP 사전 주인(D3)과 맞출 일. MCP 읽기 문은 기존 읽기 도구와
같이 조직 공개 과제도 연다(REST 는 구성원) — 기존 규칙과 같게 두었다.

**R-12 사용자 결정 넷(11-17 — 반대 검토 뒤).** ① 게이트웨이 개인정보 가림이 근거 묶음 글을 바꿔 엔진의 지문 대조가 늘 실패한다(엔진 가지가 확인 —
`_pii_mask` 가 위임 세 갈래 모두에서 결과 글을 가린다) → **`heax-hwax_risk:risk_get_evidence_bundle` 하나만 게이트웨이 가림에서 빼고, 리스크 앱이 묶음을
늘 가린다**(가림을 끌 수 없다 — 개인정보는 앱 한 곳이 책임). ② DL-02 끝남 알림은 **포털 알림을 지금 짓는다** — 엔진이 끝난 묶음 목록을 내고(공유 비밀),
포털이 주기적으로 물어 건 사람에게 알림을 남기고 화면이 보인다(contracts §7). ③ 리스크 앱 판정표 · 근거 묶음의 MCP 읽기는 **구성원만**(REST 와 같게 —
기존 읽기 도구는 그대로). ④ DL-01 RA 파일은 **글 파일만**(문서 변환은 나중). 열린 채로 둔 것 — 묶음 멈춤은 줄에 선 잡만 취소(도는 잡은 그대로) ·
HTTP 묶음 시작은 공유 비밀 + 신원 머리(게이트웨이와 같은 믿음 — 긴 묶음은 토큰을 쥐지 않는다).

**R-13 묶음 끝남 알림 — 포털 가지(wt1117/notice)가 짓고 정한 것.** ① **원장은 새 sqlite 파일이 아니라 대화 저장소 파일(conversations.sqlite) 안의 표 둘**
(`notices` · `notice_cursors`)이다. 새 파일은 데이터 경로 레지스트리(cae00 은 `/data` 로 옮기는 needs_bind 클래스 — update-all 이 재기동하며 옮긴다) · 백업 ·
start.sh env 전달 · ui-check · conftest 에 모두 올려야 하는데, 알림은 대화와 같은 몫의 사람별 데이터(mirror)라 이미 다 오른 파일에 둔다 — 과제 인사이트가
절차 저장소에 표를 더한 길과 같다. 연결은 따로 연다(대화 저장소의 잠금을 다투지 않는다). 시험 격리는 `test_suite_isolation` 이 알림 원장이 격리된 대화 파일을
여는지 본다. ② **같은 묶음은 한 번** — (kind, source_id) 유일 색인 + INSERT OR IGNORE 로 경계 반복(엔진 next_since 는 마지막 묶음의 시각) · 재기동 · 여러
일꾼을 모두 막는다. 커서는 알림을 쓴 **뒤에** 옮기고 앞으로만 간다(MAX) — 그 사이에 죽으면 같은 쪽을 다시 읽을 뿐이다. 일꾼 사이 잠금(리스)은 두지 않았다 —
포털은 일꾼 하나이고, 여럿이어도 중복이 생기지 않는다(같은 쪽을 두 번 물을 뿐). 쪽 크기는 2 이상이어야 한다 — 꽉 찬 쪽이 모두 같은 시각이면 돌지 않고
까닭을 남긴다. ③ 주인은 엔진의 owner(퍼센트를 풀고 소문자)이고 **포털 원장(users)에 행이 있을 때만** 남긴다(상태는 보지 않는다 — 정지된 사람은 어차피 못
들어온다). ④ 링크는 비워 둔다 — 묶음 하나를 보여 줄 포털 화면이 아직 없다(목록에 묶음 id 를 보여 `deliberate_batch_status` 로 이어 보게 했다). 원장 · 화면은
포털 안 경로만 링크로 받는다. ⑤ `created_at` 은 묶음이 끝난 시각(엔진 finished_at, 지금보다 미래면 지금) — 당기기가 멈췄다 따라잡아도 목록 차례가 일이 일어난
차례다. ⑥ 손잡이 `DELIB_BATCH_NOTICE_S`(backend/.env, 기본 60 · 0 끔)는 `infra/.env.example` 에 넣지 않았다 — 포털 손잡이(INSIGHT_SYNC_S · WDA_DECK_ENABLED)는
backend/.env 에 적고 env-sync 는 infra/.env 몫이다. 시험(conftest)과 화면 점검 임시 포털(ui-check.sh)은 0 — 떠 있는 에이전트 서버를 실제 비밀로 부르지 않게.
⑦ 실패 로그는 까닭이 바뀔 때와 같은 까닭 60번(한 시간)마다 한 줄 · 다시 닿으면 한 줄(포털은 INFO 를 버리므로 둘 다 WARNING). **cae00 이 할 일은 없다** — 기본
켜짐이고 공유 비밀(GATEWAY_SHARED_TOKEN)은 인사이트 당기기가 이미 쓰는 그 값이다. 끄려면 backend/.env 에 `DELIB_BATCH_NOTICE_S=0` 을 적고 포털만 다시 띄운다.
엔진(DL-02)이 같이 나가야 한다 — 먼저 나가면 'HTTP 404 — DL-02 전의 판' 경고 한 줄을 남기고 기다린다.

**R-14 사용자 결정 둘(11-17 — 올린 뒤).** ① **StepForge `interference_recheck` 는 읽기로 본다** — 게이트웨이 `read_tools.json` override 에 더했다(게이트웨이
`master` — 시험 1,084). 검출 간섭을 다시 재기만 하고 장부를 안 바꾸며, 한 호출 상한에 멈추면 측정 잡 한 줄을 건다(StepForge D-706 · `app/kept.py`). RF-29 의
단면 · 적층 잡 도구 넷과 같은 갈래라 읽기 토큰 · 루틴 단계가 스스로 걸고 확인 카드가 뜨지 않는다. 이름 규칙(`recheck`)은 쓰기로 남겨 둔다 — 덧씌우기를
걷으면 다시 닫힌다. 웹훅을 바깥으로 보내는 `job_subscribe` 는 그대로 쓰기이고, HE팀 StepForge 운영자 목록은 StepForge 의 MODIFY 집합과 같아야 해서(HA29)
`interference_recheck` 를 넣지 않은 채 그대로다. ② **dev AXWB 의 죽은 인스턴스를 이 세션이 되살린다** — squashfuse 사고(11-17)로 목록에만 남았던
`axwb_redis` · `axwb_caddy` 를 그 리포의 `stop.sh` → `start.sh` 로 다시 띄웠다(PONG · caddy admin · `/health` 200). `axwb_postgres` 도 같은 꼴(이미지가 끊겨 새 연결이
곧바로 비정상 종료 — 떠 있는 postmaster 만 남음)인데, 재기동은 자동 모드가 막아 사용자에게 넘겼다.

**R-15 DL-01 의 넷째 kind `dynaforge_report` 를 열었다(12-01 — 사용자 지시 「남은 개발 또 있으면 계속 진행」, 에이전트 서버 가지 wt1201/small2).**
기다리던 'DF-01(리포트를 근거로 내는 도구)' 은 DynaForge 쪽 번호가 달라졌다 — DF-01 은 캠페인 적재(KooRemapper `6c179266`)로 지어졌고, 리포트 숫자를
근거로 내는 꼴은 DF-13 보고서용 묶음(`build_report_bundle` · `report_bundle` · `report_bundle_diff`, KooRemapper `87632b12`, 11-22)이다. 그것으로 연다.
① **이름은 C1 낱말 그대로 `dynaforge_report`(이 세션 결정 12-01).** DynaForge 는 제 인용(citation)의 `source_kind` 를 `dynaforge_bundle` 로 새로 지었다
(`campaigns/services._citation`). C1 은 엔진 kind 와 RA 인용 낱말을 하나로 맞춘 결정이라 엔진 낱말을 바꾸지 않고, `dynaforge_bundle` 은 **받는 쪽
별칭**으로 받는다(`delib_refs.KIND_ALIASES` — 그 인용을 옮겨 적은 참조도 풀린다). 기록 · 인용 · 이어하기는 늘 `dynaforge_report` 로 적는다. DynaForge 는
바꾸지 않는다 — RA 가 DynaForge 인용을 그대로 받을 때 두 낱말이 같은 것을 가리킨다는 것은 RA-02 형식 초안의 주인(ReportArchive)이 정할 일로 남긴다.
② **푸는 길은 다른 열린 kind 와 같은 꼴** — 그 사람 신원으로 게이트웨이 호출 전용 별칭 `heaxkooremapper_mcp_report_bundle` 을 한 번. dev `/tools-map`
(12-01)에서 `report_bundle` → 백엔드 `heax-kooremapper_mcp` · 읽기(app_annotation) · `orig` 에 없음(dev 는 맨 이름)을 확인했다. `/tools-map` 의 `orig` 로
노출 이름을 찾지 않은 까닭 — 호출 전용 별칭 `<백엔드 키에서 하이픈 뺀 것>_<원래 이름>` 은 게이트웨이가 겹침과 상관없이 늘 등록하고(`alias_route`) 목록의
접두와 무관하다(포털 autopipe 는 목록 이름으로 부르는 GatewaySession 이라 orig 가 필요했다). 백엔드 키는 두 박스 모두 `heax-kooremapper_mcp` 이다
(게이트웨이 사건 표 · 엔진 좌석 도구 영역이 같은 키를 쓴다, 옛 키 `dynaforge-prod` 따위는 GW-05 별칭 표가 안내).
③ **id 는 `<bundle_id>`(마지막 판) 또는 `<bundle_id>:<판>`(그 판).** 묶음은 한 주소에 판을 쌓는다 — 판을 고르지 않으면 이어하기가 그 사이 생긴 새 판을
싣고 `previous.same` 거짓으로 알린다(리스크 묶음은 판마다 새 id 라 이 일이 없다). 꼴이 틀린 판(0 · 글 · 두 번)은 잡을 만들기 전에 거절한다.
④ **싣는 것은 항목 하나** — 답의 머리 · 기준 줄(basis — 「유효 n / 전체 N · 제외 까닭」) · 명세 · 표(tables — 숫자 전부와 리포트 · 케이스 · 파트 열이라
출처 경로를 되짚을 수 있다) · 그림 인용 · 바뀐 수 · `latest_version`(옛 판을 고른 참조면 더 새 판이 있다는 표지)만. 앞 판 대비 바뀐 숫자 목록(`changes` —
크다, 수는 `changes_counts`) · 판 목록 · 출처 목록(표 · basis 와 겹친다)은 뺀다. 숫자 항목 쪽(`items=true`)은 부르지 않는다 — 표와 같은 숫자를 줄마다
되풀이한다. 표가 크면 엔진의 항목 천장 · 합계 예산이 덜어내고 그렇다고 적는다(미리 보기 `deliberate_resolve_evidence` 가 크기를 먼저 보여 준다).
⑤ **인용** — `source_platform: dynaforge`(DynaForge 제 인용의 낱말) · `source_kind: dynaforge_report` · `source_id`: 묶음 주소(참조 id 의 `:<판>` 은 떼고 —
DynaForge 제 인용과 같은 꼴) · `source_version`: 답의 `version` · `scope`: 묶음 인용의 `{campaign_ids}`(없으면 답의 campaign_ids, 둘 다 없으면 null).
scope 가 객체인 것은 이 kind 뿐이다 — 묶음 하나가 캠페인 여럿을 담아 글 하나로 줄이면 지어내게 된다.
⑥ **남긴 것** — 실호출 확인은 못 했다(dev 게이트웨이 PAT 만료 · dev 에 묶음 실물 없음 — 시험은 KooRemapper `bundle_view` 꼴의 가짜). 운영 박스는
DynaForge 가 DF-13 판으로 떠 있어야 하고, 아니면 그 참조는 '게이트웨이에 그 도구가 없다' 로 빠진다(심의는 연다). 묶음 주인 확인(남의 묶음 404)은
게이트웨이의 사람별 위임이 DynaForge 사용자로 이어진다는 전제다 — 처음 실제로 쓸 때 본인 묶음이 실리는지 한 번 본다. GW-03(캠페인 적재 상태)은 이 일과
따로다(체크리스트 그대로). 리스크 심사 좌석 울타리(D-18)는 건드리지 않았다 — 참조 풀이는 시작 전 근거 싣기이고 좌석 조회가 아니다.
