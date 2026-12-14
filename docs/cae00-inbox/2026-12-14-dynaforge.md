# 2026-12-14 — DynaForge 큰 판(`dist-20261214-115835Z`) — 받는 차례가 있다(워커와 API 를 함께 멈추고 0034 까지)

> 정본은 DynaForge cae00 점검 문서 §1-25(KooRemapper main `f966868e`)다. 이 글은 그 요지와 이 박스에서 볼 것이다. 같은 날의 `2026-12-14.md` 와 따로 읽는다.

## 1. 판

- Drive `dist-20261214-115835Z`(코드 `16cf053` · 바이너리 `448b2dbc` — 12-02 판 뒤 처음 바뀐다 · SP 서브모듈 `083d498` — 키트 2026-12-06). 되돌릴 판 `dist-20261212-072246Z`.
- 바뀐 파일 — `koorm-bin.tar.gz` · `koorm-frontend-dist.tar.gz` · `cli.sif`(`be3e54cb…`) · `nginx.sif`(`0176e888…`) · `postgres.sif`(`24afe060…`) · `BUILD_INFO.txt`, 새로 실린
  `THIRD_PARTY_NOTICES.md` · `koorm-licenses.tar.gz`. 그대로 — `api.sif`(`59f7d2e4…`) · `mcp.sif`(`b515cc05…`). 포털 세션이 Drive 판 폴더와 `latest/` 의 `SHA256SUMS` 를 읽어
  대조했다(같음).

## 2. 받는 차례 — 워커와 API 를 함께 멈추고 0034 까지 올린 뒤 새 코드로

마이그레이션 다섯(0030 ~ 0034 — 모두 null 허용 칸 · 기본값 칸 · 색인)이 있다. 옛 코드가 도는 동안 올리면 그사이 옛 코드가 만든 값이 「넣은 때」 로 잘못 읽힌다
(DynaForge 사용자 결정 12-05 D5).

- **이 박스의 update-all**(포털 deploy-all 의 DynaForge 구역)은 반입 → `stop.sh` → `start.sh`(postgres → 마이그레이션 → API · MCP · nginx) 차례라 이미 맞다 — 새 nginx ·
  postgres SIF 도 그때 쓴다. 이 박스의 DynaForge 사본이 멈춰 둔 되돌림 사본(`KOORM_LOCAL_PARKED`)이면 지금처럼 반입만 하고 띄우지 않는다.
- **운영 노드**(API 를 uvicorn 으로 바로 띄우는 곳 — 사람 몫) — 도는 잡 · 올리기가 없을 때 API(워커 함께)를 내리고 → `git pull` ·
  `git submodule update --init external/StandardPlatform` → `bash platform/infra/scripts/migrate.sh` → API 를 새 코드로 띄우고 → MCP 를 다시 띄운다. 그 노드가 이 판의
  postgres SIF 로 DB 를 띄우면 API 를 내린 김에 postgres(nginx 가 있으면 nginx 도)를 먼저 다시 띄운다.
- ⚠ `dist-from-drive.sh --restart` 는 옛 API 가 떠 있는 채로 마이그레이션을 먼저 돌린다 — **이번 판에는 인자 없이(반입만)** 부른다.
- SIF 는 손으로 굽지 않는다(12-12 보안 글의 12-14 바로잡음과 같다). 떠 있는 인스턴스는 갈아 넣은 SIF 를 다시 띄워야 쓴다.
- 새 설정 다섯은 모두 기본값이 있어 넣지 않아도 된다. 그중 `KOORM_STCX_REQUIRE_PLAT` 은 게이트웨이가 plat 두 장을 보내는 것을 본 뒤에만 켠다(먼저 켜면 MCP · 콘솔
  제출이 모두 막힌다).

## 3. 바뀌는 것

- MCP 도구 130 → 135 — `list_changes` · `list_campaigns` · `get_campaign` · `update_campaign` · `delete_campaign`. HE팀 DynaForge 운영자에 새 쓰기 둘을 넣었다(캠페인
  고치기는 쓰기 목록 · 지우기는 확인 목록 — 포털 이 판). update-all §6 동기화가 이 박스 AIDataHub 의 운영자 프롬프트를 고친다.
- REST 맨 위 칸의 `null` 은 422 다(후처리 예약만 null 을 없는 칸으로 받는다) — 값이 없으면 칸째 뺀다.
- 서버 글이 합쇼체가 됐다(뜻은 같다). 포털 안내서가 옮겨 적은 다섯(구성 안 됨 · 위임 창구 sso · `/info` 404 · 꾸러미 지문 · 어휘 판)을 고쳤다
  (`docs/cae00-deploy-guide.md`). 기계 머리말(`renderer_missing:` 따위)은 그대로다.
- 보안 머리 — 모든 응답에 nosniff · `X-Frame-Options: SAMEORIGIN` · `Referrer-Policy: same-origin`, 콘솔 문서에 CSP · Permissions-Policy. 포털 정문은 앱이 같거나 더 엄한
  Referrer-Policy 를 내면 덧붙이지 않아(같은 날 글 4절) 허브 길에도 한 줄이다. 허브(Caddy)는 응답 머리를 건드리지 않는다(포털 세션이 설정 짓는 코드로 확인).
- 비밀번호를 바꾸거나 관리자가 재설정하면 그 사람의 옛 로그인(JWT)이 끊긴다(kr_ PAT 는 그대로). 원본 리포트 틀 안의 alert · prompt · confirm 은 조용히 버려진다.
- 인클루드 닫힘 — 세션 파일의 `meta.includes` 는 업로드 때 도는 C++ 닫힘(modelmeta)이 정본이 됐다(출처 `meta.includes_source`). 허브의 덱 옮기기는 받은 바이트를 스스로
  걷는 그대로다(바뀌는 것 없음).

## 4. 확인(읽기만 — 명령과 기대값의 정본은 §1-25 확인 표)

- 운영 노드 DynaForge `/api/health` — `revision` 이 `16cf0538…` · `revision_matches_binary` true · `binary_sha256` 이 `448b2dbc…`.
- 마이그레이션 — `migrate.sh` 가 「Running upgrade」 다섯 줄(0030 ~ 0034) 뒤 「✓ migrations applied」, 다시 돌리면 줄 없음.
- 이 박스 게이트웨이 `/tools-map` 의 `heax-kooremapper_mcp` — 도구 135 · reachable. 받은 뒤 `infra/scripts/mcp-smoke.py` 의 `heax-kooremapper_mcp` 줄이 성공.
- 보안 머리 — 운영 노드 API 포트에서 응답 머리 다섯 줄(§1-25 의 curl 한 줄).
- 허브 길 — 포털 정문으로 연 DynaForge 콘솔 첫 화면의 응답 머리(브라우저 개발자 도구)에 `Referrer-Policy: same-origin` 한 줄.
- 기본 관리자 — 운영 노드에서 시드 관리자 계정에 `.env.example` 의 기본 비밀번호로 로그인을 시도해 상태 코드만 본다(명령은 §1-25). `401` 이면 좋다. `200` 이면 콘솔
  「내 계정」 에서 바꾸고(그 계정의 다른 로그인은 끊긴다) 그 노드 `.env` 의 `KOORM_ADMIN_PASSWORD` 도 같은 값으로 둔다. dev 는 12-14 에 바꿨다.
- nginx · postgres SIF — 그 노드가 이 판의 SIF 로 띄울 때만 §1-25 의 두 줄.

## 5. 돌려받을 것

- 받은 시각 · 운영 노드 health 의 `revision` 앞 8자 · 마이그레이션 다섯 줄이 나왔는지 · 게이트웨이 도구 수 · 허브 길 Referrer-Policy 줄 수(1 이면 좋다) · 기본 관리자 로그인
  상태 코드(숫자만). 주소 · 계정 · 비밀번호는 적지 않는다.
