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
- [x] 게이트웨이가 다섯 포지의 MCP 호출에 부른 사람을 싣는다 — PCBForge 를 더해 여섯(12-25)
- [x] 예시 문지기 · 도구 코드를 임시 포털과 작은 앱으로 돌려 봄
- [ ] 앱이 받아 넣음 — Interconnect · Thermal · Magnetics · Battery · PCB 는 코드에 있음(12-25 23:10 UTC 에 읽음), PackageForge 남음
- [ ] 앱이 정한 올리기 길을 게이트웨이 `ingest_routes.json` 에 — BatteryForge · MagneticsForge · InterconnectForge(그쪽 `1d6ac77`) 실음, Package · Thermal 은 답을 기다림
- [ ] ThermalForge MCP 가 서면 update-all 의 기대 목록에

## 새 포지 배선 대조 — 12-25 첫 게시. 하루 더 개발한 뒤 다시 본다(FR-11)
- [x] PackageForge — git · Drive 게시본 같음(`4f046bf`), 포털 main 에 있음
- [x] InterconnectForge — git · Drive 게시본 같음(`3235a93`), 포털 main 에 있음(`8e7190aa`)
- [x] ThermalForge — git · Drive 게시본 같음(`b38288b`), 포털 main 에 있음(`5b5d2670`), MCP 없음
- [x] MagneticsForge — git · Drive 게시본 같음(`9e1c549`), 포털 main 에 있음(`541f8d25`)
- [ ] BatteryForge — 저장소 비공개 됨. 배포 스크립트 · Drive · 포털 main 남음, 다음 차례에 싣는다
- [ ] PCBForge(12-25 더함 · 8745) — 이름표 · 영역 · 부른 사람 · 로고 · 포트 예약은 먼저 해 둠. 앱의 `deploy/hwax` · 저장소 · Drive · MCP 가 서면 배포 스크립트 묶음 · update-all 기대 목록 · 올리기 길을 잇는다

## dev
- [ ] DynaForge 자동 로그인 — 허브의 공유 비밀을 새 값으로(FR-6, 사람 결정)

## cae00
- [x] 받은 편지함 한 장 — `2026-12-25-forges.md`, 확인 명령은 dev 에서 돌려 봄
- [ ] BatteryForge 가 준비되면 다음 글
- [x] CLAUDE.md 문서 표에 이 폴더
