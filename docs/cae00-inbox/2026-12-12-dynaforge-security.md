# 2026-12-12 — DynaForge 보안 긴급(경로 검사 없는 화면 파일 내주기) — 고치는 판은 바로 받기 · 로그 훑기와 배치 확인(읽기만)

> **고친 날 12-14 — SIF 를 손으로 굽지 않는다.** 아래 ③ · 덧붙임의 「Drive 판에 api.sif 가 없으니 · nginx.sif · postgres.sif 는 다시 굽는다」 는 틀렸다(DynaForge 세션 12-14
> 바로잡음 — 포털 세션이 Drive `SHA256SUMS` 와 받기 스크립트로 확인). Drive 판은 서비스 SIF(api · mcp · nginx · postgres)와 cli.sif 도 싣고, update-all 의 DynaForge 받기
> (`dist-from-drive.sh`)가 바뀐 SIF 를 `platform/infra/apptainer/` 로 들여온다. 새 nginx.sif · postgres.sif 는 다음 큰 판(§1-25)에 실려 온다 — 그 판을 받는다.
>
> 다른 글과 따로 먼저 읽는다. **고치는 판이 나왔다(12-12 07:22 UTC — 이 줄은 그 뒤 덧붙임)** — DynaForge Drive 판 `dist-20261212-072246Z`(코드 `71725f3` · 바이너리
> 그대로 `469424ca` · cli.sif 그대로 · 바뀐 파일은 셋 — `BUILD_INFO.txt` · `koorm-frontend-dist.tar.gz` · `api.sif`(파일 sha256 `59f7d2e4…` — `KOORM_API_BIND` 를
> 읽는 기동 줄 · 12-14 바로잡음) · **마이그레이션 없음**). 되돌릴 판 `dist-20261204-230529Z`(코드 `2c8f730`).
> 받는 차례 · 바뀐 것 셋 · 확인 표(판 · 경로 탈출 curl · 붙는 주소 `ss` · 콘솔 blob)는 DynaForge cae00 점검 문서 §1-24(KooRemapper main `86570f6e`)가 정본이다 —
> update-all(Drive 판 · main) → DynaForge API 재기동, MCP · 계산 노드 SIF 는 그대로. **정기 받기를 기다리지 말고 바로 받기를 권한다**(DynaForge 세션). 큰 판은 §1-25 로 밀린다.
> 아래 (가) · (나)는 판을 받기 전에도 뒤에도 **읽기만으로** 한다. 비밀 교체는 (가)의 결과를 본 뒤 정한다 — 지금 손대지 않는다.

**§1-24 덧붙임(12-12 오후 · KooRemapper main `98028ae5` · 코드 `8e31083` — 새 Drive 판은 없다)** — ④ DynaForge nginx 가 바깥에서 들어온 `X-Heax-Gateway-Secret` ·
`X-Heax-User-Email` · `X-Heax-User-Name` · `X-Heax-Client` 를 비운다(그 비밀과 메일 주소만 있으면 `/auth/sso` 가 그 사람의 kr_ PAT 를 냈다 — 허브 · 게이트웨이는 API · MCP
포트에 직결하니 영향 없음) · ⑤ DynaForge postgres 가 `POSTGRES_LISTEN_ADDRESSES`(비우면 127.0.0.1)에만 붙는다(dev 는 모든 주소에 열려 인터넷 스캐너가 탐침했다).
~~운영 노드가 DynaForge 의 nginx.sif · postgres.sif 를 쓸 때만 main 의 정의로 다시 굽고 다시 띄운다~~(12-14 바로잡음 — **손으로 굽지 않는다**. 지금 Drive 판의
nginx · postgres SIF 는 새 Drive 판이 아직 없어 옛 것일 뿐이고, 다음 큰 판(§1-25)에 새 nginx.sif(신원 머리 비우기) · postgres.sif(`POSTGRES_LISTEN_ADDRESSES`)가 실린다 —
그 판을 받고, 받은 뒤 다시 띄우는 차례는 §1-25 가 적는다). 이 박스가 터널로 그 노드의
DB 포트에 붙는다면 그 터널도 노드의 127.0.0.1 로 떨어지는지 아래 (나)에서 같이 본다. dev 는 둘 다 반영(09:00 · 09:01 UTC) · 포털 게이트웨이 스모크 그대로(DynaForge 3/3).

**고친 것(§1-24 요지)** — ① 콘솔 묶음을 내는 자리(SPA fallback)가 묶음 안 파일만 내고 나머지는 콘솔 첫 화면으로 · ② 「원본 리포트 보기」 의 blob 주소를 틀에 붙인 직후(1 초)
거둔다(12-04 긴급 판의 남은 구멍 — 새 탭에서 콘솔 원천으로 돌아 로그인 토큰을 읽을 수 있었다) · ③ api.sif 기동 줄이 붙는 주소를 `KOORM_API_BIND` 로 읽고 비우면
127.0.0.1(12-14 바로잡음 — 12-12 긴급 판에 새 api.sif 가 실려 있어 update-all 로 받았으면 따로 굽지 않는다. 운영 노드처럼 uvicorn 을 직접 띄우는 곳은 그 기동 줄의
`--host` 만 본다 — `ss` 한 줄).
dev 는 적용 끝(DynaForge 세션 확인 — 탈출 길 모두 첫 화면 · API 는 127.0.0.1:8700 에만 · nginx · 포털 게이트웨이 길 그대로 · 이 세션의 게이트웨이 스모크도 그대로 통과).

## 1. 무엇이 문제인가

- DynaForge API 의 화면 파일 내주기(SPA fallback · `platform/backend/app/main.py` · 06-17 판부터)가 경로를 검사하지 않아, `GET /%2Fetc%2Fhostname` · `GET /../../etc/passwd` 같은 요청에
  디스크의 아무 파일이나 **인증 없이** 내준다 — API 에 바로 · nginx 를 거쳐 · 게이트웨이로는 로그인한 사람이면. 남이 올린 리포트 HTML 도 이 길로 콘솔 원천에서 돌아 12-05 글의
  sandbox 고침을 비켜 간다. dev 에서 무해한 파일로 재현했다.
- dev 실측(DynaForge 세션) — dev API 로그(약 2 주)에 바깥 주소 `45.61.187.99` 의 자동 스캐너가 11-28 · 12-08 에 경로 343 개(.env · 클라우드 자격 · /proc/self/environ 따위)를 요청했다.
  실제로 나간 것은 컨테이너의 passwd · hostname · profile 류와 비밀 아닌 한 줄짜리 파일이었고, 비밀이 든 `platform/.env` 는 요청되지 않았다. 그 전 기간은 로그가 없어 모른다.
- 포털 쪽 dev 확인 — 포털 nginx 접근 로그(11-29 부터)에는 그 주소 · 경로 넘나들기 요청이 0 이었다(스캐너는 DynaForge API 포트에만 닿았다).

## 2. 청하는 것(읽기만 — 아무것도 바꾸지 않는다)

**(가) 운영 노드 DynaForge API 접근 로그 훑기** — DynaForge 가 도는 운영 노드의 API 로그(uvicorn `app.main` 접근 줄 — 자리는 그쪽 §1-24 가 적는다)에서 경로가 아래 꼴인 요청을
날짜 · 보낸 곳 · 수로 모은다.

```bash
# <API 접근 로그> 자리에 파일을 준다(돌아간 로그 · gz 도 같은 방식 — zcat).
grep -aE '"(GET|HEAD|POST) (//|[^" ]*%2[fF]|[^" ]*/\.\./|[^" ]*\.\.%2[fF]|[^" ]*%2[eE]%2[eE])' <API 접근 로그> | wc -l
grep -a '45.61.187.99' <API 접근 로그> | wc -l
grep -aE '\.env|/proc/self/environ|credentials|\.aws|\.ssh|id_rsa' <API 접근 로그> | grep -aE '%2[fF]|/\.\./|^[^"]*"(GET|HEAD) //' | wc -l
```

- 특히 `.env` · `platform/.env` · `/proc/self/environ` · 자격 파일 경로가 있었는지, 그 줄의 응답 코드(200 이면 나간 것)를 본다.

**(나) 배치 — 운영 노드 DynaForge API(8700)를 누가 어떤 주소로 부르나** — 고치는 판의 기본은 127.0.0.1 에만 붙는 것이다(위 ③). 운영 노드는 uvicorn 을 직접 띄우고,
HWAX 10-23 요청서 3장(KooRemapper `docs/requests/hwax-job-launcher-request-2026-10-23.md`)은 그 기동 줄이 이미 `--host 127.0.0.1` 이라고 적었다 — 그렇다면 지금 길은 이미
루프백이다. 그래도 확인한다.
- 이 박스(cae00)의 허브 · 게이트웨이는 운영 노드 DynaForge 를 10-31 전환 때의 터널 세 포트와 `KOORM_BASE` 로 부른다(HEAXHub 10-31 전환 README). 그 터널이 운영 노드의
  **127.0.0.1 로 떨어지는지**(그대로 둔다), 운영 노드의 바깥 주소로 붙는지(그 노드에서만 `--host` 를 그 값으로 — api.sif 길이면 그 노드 `.env` 의 `KOORM_API_BIND`)를 본다.
  운영 노드에서 `ss -ltn 'sport = :<API 포트>'` 가 `127.0.0.1:<API 포트>` 면 루프백이다(§1-24 확인 표의 「붙는 주소」 줄).
- 그 밖에 다른 호스트에서 운영 노드 8700 을 직접 부르는 것이 있는지 — KooSlurm 결과 귀환 · stcx · StepForge · 다른 앱.
- (덧붙임 ⑤) 운영 노드 DynaForge DB 포트에 다른 호스트 · 이 박스의 터널이 바로 붙는지 — 붙으면 그 노드에서만 `POSTGRES_LISTEN_ADDRESSES` 를 넣는다(§1-24 덧붙임).

**(다) 공유 비밀 교체** — dev 는 DynaForge · HEAXHub 가 갈기로 했다(DynaForge 세션이 그쪽 사용자와 값 넣는 법을 정한 뒤 — 1단계 「구멍을 막고 확인」 은 끝).
dev 는 12-12 08:09~08:14 UTC 에 갈았고 포털 게이트웨이의 DynaForge 서비스 자격(kr_ PAT · 위임 비밀)도 08:17 UTC 에 다시 지었다(스모크 heax-kooremapper_mcp 3/3 ·
허브 쪽 비밀은 HEAXHub 몫). 운영은 (가)의 결과를 본 뒤 정한다 — 지금은 손대지 않는다.

## 3. 돌려받을 것

- (가) — 날짜 · 보낸 곳 · 수 표(바깥 주소만 그대로 · 사내 주소는 「사내」 로 뭉갠다), 민감 경로가 있었는지와 그 응답 코드.
- (나) — 호출자마다 붙는 꼴(같은 노드 127.0.0.1 · 터널 · 다른 호스트). 실제 주소 · 토큰 · 비밀은 적지 않는다.
