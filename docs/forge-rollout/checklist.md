# 할 일

## 타일
- [x] 카탈로그에 `landing` 칸 — 핸드오프 타일에만, 같은 출처 경로만
- [x] StepForge · DynaForge 타일과 권한 표 연결
- [x] 새 탭의 `/launch/<id>` 가 로그인 뒤 `landing` 으로 간다
- [x] 로고 둘, 앱 검색에서 같은 앱이 두 번 나오지 않게
- [x] 시험 · 빌드 · dev 브라우저 확인 — 전체 6,707건 통과(MagneticsForge 를 합친 `541f8d25` 에서 6,721건). StepForge 는 로그인된 채 열림, DynaForge 는 dev 비밀 불일치로 로그인 화면(FR-6)
- [x] 업데이트 이력

## 게이트웨이
- [x] 새 포지의 이름표 · 설명 · 도구 영역

## AI · 스크립트의 자격(rest-credential.md)
- [x] 포털 `GET /systems/<id>/access` — 토큰 주인 · 권한 · 읽기 전용
- [x] 게이트웨이가 다섯 포지의 MCP 호출에 부른 사람을 싣는다 — PCBForge 를 더해 여섯, DropForge 를 더해 일곱(12-25)
- [x] 예시 문지기 · 도구 코드를 임시 포털과 작은 앱으로 돌려 봄
- [ ] 앱이 받아 넣음 — Interconnect · Thermal · Magnetics · Battery · PCB · Drop 은 코드에 있음(12-24 23:10 UTC, Drop 은 12-25 01:35 UTC 에 읽음), PackageForge 남음
- [ ] 앱이 정한 올리기 길을 게이트웨이 `ingest_routes.json` 에 — BatteryForge · MagneticsForge · InterconnectForge(그쪽 `1d6ac77`) · DropForge(그쪽 `1bab491`) 실음, Package · Thermal 은 답을 기다림
- [ ] ThermalForge MCP 가 서면 update-all 의 기대 목록에

## 새 포지 배선 대조 — 12-25 첫 게시. 하루 더 개발한 뒤 다시 본다(FR-11)
- [x] PackageForge — git · Drive 게시본 같음(`4f046bf`), 포털 main 에 있음
- [x] InterconnectForge — git · Drive 게시본 같음(`3235a93`), 포털 main 에 있음(`8e7190aa`)
- [x] ThermalForge — 첫 판은 git · Drive 게시본 같음(`b38288b`), 포털 main 에 있음(`5b5d2670`). 새 판은 아래 줄
- [x] ThermalForge 새 판 — `f9d87f7`(12-25 12:13 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포트 · nginx 는 그대로이고 실행 이미지에 `mcp` 가 더해졌다. MCP 도구 16개(`/mcp`, 루프백만). 게이트웨이 등재와 update-all 기대 목록은 위 할 일 줄에 남아 있다
- [x] MagneticsForge — 첫 판은 git · Drive 게시본 같음(`9e1c549`), 포털 main 에 있음(`541f8d25`). 새 판은 아래 줄
- [x] MagneticsForge 새 판 — `96be58a`(12-25 11:10 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 설치 스크립트 · 실행 이미지 재료 · 포트 · nginx 는 바뀐 것이 없다(http 기본값 600초(HP-79), 앱의 읽기 시한 180초). MCP 도구가 다섯에서 열여덟로 늘었고, 저장하는 여섯은 앱이 쓰기 표지를 달아 읽기 전용 토큰에서 게이트웨이가 막는다. 게이트웨이 `magneticsforge-file` 안내 · 변경 기록 · 받은 편지함의 커밋을 고쳤다
- [ ] BatteryForge — 저장소 비공개 됨. 배포 스크립트와 포털 변경은 그쪽 사본에 준비됨(12-25). push · Drive · 포털 main 은 그 창의 사용자 승인을 기다림
- [ ] PCBForge(12-25 더함 · 8745) — 이름표 · 영역 · 부른 사람 · 로고 · 포트 예약은 먼저 해 둠. 앱은 준비를 마쳤고(그쪽 main `9cca027`, 도구 20개) 저장소와 Drive 폴더를 만드는 것이 그 창의 사용자 승인을 기다린다
  - 포털과 게이트웨이에 이을 것은 지어 시험했다. 두 리포의 로컬 가지 `wt1225/pcbforge` 에 있고 올리지 않았다(포털 `674c6d93` · 게이트웨이 `0e0ab61`). 게시 커밋을 받고 Drive 와 같은 것을 본 뒤 main 에 얹는다. BatteryForge 가 먼저 들어가 겹치면 같은 자리를 다시 넣는다
  - 12-25 20:00 UTC 까지 게시 커밋이 오지 않으면 이번에는 뺀다(그쪽 세션이 12-25 11:56 UTC 무렵 청함). 가지는 다음 판까지 둔다
- [ ] DropForge(12-25 더함 · 8752) — 게이트웨이 `6cc5308` · 포털 main `ee40022e` · dev 설치와 등록 · 포털 · nginx · 게이트웨이 재기동 끝(01:49 UTC, 도구 10개). git 과 Drive 는 `e90d3239` 로 같음(01:48 UTC 에 읽음 — 마감 뒤 다시 본다). 그 세션이 설치한 판에서 덱 올리기부터 계산 · 요약까지, 큰 본문의 거절, 틀린 토큰의 401, 부른 사람 없는 저장의 거절을 봤다. 남은 것은 로그인한 화면 · 포털 토큰으로 올리기 · 사람을 실은 MCP 저장(사용자의 로그인이 있어야 한다)

## dev
- [ ] DynaForge 자동 로그인 — 허브의 공유 비밀을 새 값으로(FR-6, 사람 결정)

## cae00
- [x] 받은 편지함 한 장 — `2026-12-25-forges.md`, 확인 명령은 dev 에서 돌려 봄
- [ ] 게시 마감(12-25 20:00 UTC) 뒤 새 포지 일곱과 StepForge · DynaForge 의 git · Drive · 포털 main 을 대조하고 편지함 글을 고쳐 쓴다 — DropForge 포함(사용자가 총괄 세션에서 「DropForge도 이번 업데이트에 넣고 포털 세션에 알려줘」 라고 했다고 전해 옴)
  - 새 판을 기다리는 것은 Interconnect · Thermal · Magnetics · Battery · PCB 다섯이다. Package 는 불확실하고 Drop 은 끝났다. StepForge · DynaForge · DocForge 는 새 판을 내지 않는다(12-25 09:30 UTC 무렵 총괄 세션이 전해 옴 — 사용자가 계정 한도가 풀린 뒤에 한다고 했다).
  - StepForge `87716778` · DynaForge `29b997f7` 은 그 시각의 origin/main 과 같고, 편지함 `2026-12-23-stepforge.md` · `2026-12-23.md` 의 판과도 같다. 편지함에 아직 나가지 않는 기능은 적혀 있지 않다. 마감 뒤에는 기존 판이 그대로인지만 본다. Drive 의 두 판은 그때 읽는다.
- [x] CLAUDE.md 문서 표에 이 폴더
