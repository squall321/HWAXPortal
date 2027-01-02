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
- [x] 앱이 받아 넣음 — Interconnect · Thermal · Magnetics · Battery · PCB · Drop 은 코드에 있음(12-24 23:10 UTC, Drop 은 12-25 01:35 UTC 에 읽음), PackageForge 는 `e818113` 에서(12-25 19:55 UTC 에 읽음)
- [x] 앱이 정한 올리기 길을 게이트웨이 `ingest_routes.json` 에 — BatteryForge · MagneticsForge · InterconnectForge(그쪽 `1d6ac77`) · DropForge(그쪽 `1bab491`) · ThermalForge(게이트웨이 `160f92e`) · PCBForge(파일 · 한 번에 바꾸기) · PackageForge(STEP · 문서 · 시험 증빙, 게이트웨이 `43a6b42`) 실음
- [x] ThermalForge MCP 를 update-all 의 기대 목록에 — 등재는 앱의 `register_hwax.py --apply` 가 설치 때 스스로 한다(12-25)

## 새 포지 배선 대조 — 12-25 첫 게시. 하루 더 개발한 뒤 다시 본다(FR-11)
- [x] PackageForge — 첫 판은 git · Drive 게시본 같음(`4f046bf`), 포털 main 에 있음. 새 판은 아래 줄
- [x] PackageForge 새 판 — `e818113`(12-25 19:36 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 설치 스크립트 · 실행 이미지 · 포트는 바뀐 것이 없다. 포털 토큰을 받고, MCP 저장은 게이트웨이가 알린 사람이 있어야 한다. 인증 · 배포 시험 31개를 내보낸 사본에서 돌려 통과했다. 설치 예행은 총괄 세션이 임시 폴더에서 했다(12-25 20:00 UTC — 첫 설치 · 등록 파일 넷 · 두 번째 갱신 「변경 없음」 · 문지기 401 · 부른 사람 없는 저장 거절). 앞 판에서 올리는 갱신과 실제 포털 토큰 · 게이트웨이를 거친 호출은 해 보지 않았다. 앱 전체 시험은 620개 통과 · 오류 2(시험의 기댓값 한 줄이 새 칸 `dynaUnits` 를 빼지 않은 탓, 설치와 무관)
- [x] PackageForge 또 새 판 — `49e674a`(12-25 21:41 UTC 에 읽음, GitHub main 과 Drive 가 같다). 설치 스크립트 · 포트 · nginx 는 그대로다. AI 도구 다섯이 더해졌다 — 전층과 묶음 모델 비교, 두 판의 차이, 시험과 근거 조회, 개정 미리보기와 확정. dev 를 갱신해 자료 21건이 남는 것과 새 도구 둘(모델 비교 · 기록 조회)을 보았다
- [x] InterconnectForge — 첫 판은 git · Drive 게시본 같음(`3235a93`), 포털 main 에 있음(`8e7190aa`)
- [x] InterconnectForge 새 판 — `d37f066`(12-25 12:38 UTC, `2b5dc08` 에 `.data` 링크에서 직전 판을 지키는 고침을 더한 판). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포트 · 등록은 그대로이고, 갱신이 실패하면 DB 까지 갱신 직전으로 되돌리게 바뀌었다
- [x] InterconnectForge 또 새 판 — `10e8120`(12-25 22:40 UTC, 모델링 방식 견주기 · 커넥터의 메시 · 되풀이 굽힘 수명 · 폰 덱의 넓은 서식). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 배포 스크립트 · requirements · DB · 올리기 길 · `.env` 칸은 그대로다. 도구 하나(`interconnectforge_methods`)가 더해져 21개다. dev 를 갱신해 자료 76건이 남는 것을 보았다 — 46건은 새 칸의 기본값만 더해져 보이고 값은 그대로다. 공개 커넥터 12개에서 메시 작업이 모두 끝났다(핀 하나를 STEP 으로 떼는 것은 접점이 솔리드로 나뉜 넷에서만 되고, 나머지는 까닭을 알려 준다)
- [x] ThermalForge — 첫 판은 git · Drive 게시본 같음(`b38288b`), 포털 main 에 있음(`5b5d2670`). 새 판은 아래 줄
- [x] ThermalForge 새 판 — `3fe558d`(12-25 12:51 UTC, 앞의 `f9d87f7` 에서 `.data` 를 링크로 이으면 갱신이 직전 판을 지우던 것을 고침). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포트 · nginx 는 그대로이고 실행 이미지에 `mcp` 가 더해졌다. MCP 도구 16개(`/mcp`, 루프백만). 게이트웨이 등재와 update-all 기대 목록은 위 할 일 줄에 남아 있다
- [x] ThermalForge 새 판 — `7af2d62`(12-25 22:10 UTC, 부품마다 모델링 방식을 견주고 고르기). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포트 · nginx · 실행 이미지의 재료 · MCP 도구 16개는 그대로다
- [x] ThermalForge 새 판 — `838f272`(12-26 04:31 UTC, 물성 JSON과 덱 명세). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포트 · nginx · 실행 이미지의 재료 · MCP 도구 16개는 그대로다. `calculate` 에 task `properties`, `export` 에 `options` 가 늘었고 둘 다 읽기만 한다
  - 첫 판의 결함 — VC 의 L1 덱(고르게 편 기둥)이 41 ~ 46 % 무겁다. 그쪽 `df68097` 이 고쳤고 둘째 판에 들어간다(게시는 그 세션의 사용자 승인 뒤 — `5821ea9` 는 게시하지 않고, 편 기둥의 탄성계수까지 고친 커밋을 다시 알린다고 했다). 안내문 5절에 적었다. 편 기둥의 탄성계수는 두 판 다 벽의 값 그대로라(덱을 지어 확인 — 117 GPa, 넓이 몫 8.5 %) 구조 모델에는 쓰지 말라고 적고 그 세션에 알렸다. 둘째 판이 올라오면 그 글을 「받은 뒤 다시 만든다」로 줄인다
- [x] MagneticsForge — 첫 판은 git · Drive 게시본 같음(`9e1c549`), 포털 main 에 있음(`541f8d25`). 새 판은 아래 줄
- [x] MagneticsForge 새 판 — `96be58a`(12-25 11:10 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 설치 스크립트 · 실행 이미지 재료 · 포트 · nginx 는 바뀐 것이 없다(http 기본값 600초(HP-79), 앱의 읽기 시한 180초). MCP 도구가 다섯에서 열여덟로 늘었고, 저장하는 여섯은 앱이 쓰기 표지를 달아 읽기 전용 토큰에서 게이트웨이가 막는다. 게이트웨이 `magneticsforge-file` 안내 · 변경 기록 · 받은 편지함의 커밋을 고쳤다
- [x] MagneticsForge 또 새 판 — `7a08b21`(12-25 22:25 UTC, 모델링 방식 셋을 견주고 고르기). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포트 · 올리기 길 · DB · 도구 18개는 그대로다. `.data` 가 링크여도 직전 판을 남기게 고쳤다(`update.sh` 의 `-ef`). 모르는 칸을 422 로 거절하게 바뀌었는데, 포털 · 게이트웨이에 그 앱의 칸 이름을 적은 곳은 파일 올리기의 `name` 하나라 고칠 것이 없다
- [x] BatteryForge — `06d1b08`(12-25 12:30 UTC, 첫 게시 `d37df4e` 에 LS-DYNA 미확인 안내를 더한 판). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 포털 main 은 `a3e632f6`
- [x] BatteryForge 새 판 — `cbc6473`(12-25 22:36 UTC, 네 수준을 견주고 고르기 · 이름 없는 STEP 을 읽다 죽던 것 고침). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 배포 스크립트 · DB · 올리기 길 · `.env` 칸은 그대로다. 도구 하나(`batteryforge_levels`)가 더해졌고 설계를 저장하지 않는다. dev 를 갱신해 자료 42건이 남는 것과 새 도구를 보았다. 첫 시도는 등록된 배터리 하나 때문에 멈췄다(FR-26)
- [x] PCBForge(12-25 더함 · 8745) — `9cca027`(12-25 12:18 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 도구 20개. 이름표 · 영역 · 부른 사람 · 로고는 먼저 해 두었다
  - 새 판 `289fae6`(12-25 21:41 UTC 에 읽음, GitHub main 과 Drive 가 같다) — 모델링 방식에 적층 셸을 더하고 네 방식을 견준다. 도구 21개(`pcbforge_methods`). 게이트웨이의 올리기 길 안내에 `shell` 을 더했다(`6ed1a1a`). dev 를 갱신해 자료가 남는 것과 공개 8층 보드에서 방식 견주기가 되는 것을 보았다
  - 받는 스크립트 · 점검 · 올리기 길 둘은 게시를 본 뒤 BatteryForge 변경 위에 얹었다
  - 12-25 20:00 UTC 까지 게시 커밋이 오지 않으면 이번에는 뺀다(그쪽 세션이 12-25 11:56 UTC 무렵 청함). 가지는 다음 판까지 둔다
- [ ] DropForge(12-25 더함 · 8752) — 게이트웨이 `6cc5308` · 포털 main `ee40022e` · dev 설치와 등록 · 포털 · nginx · 게이트웨이 재기동 끝(01:49 UTC, 도구 10개). git 과 Drive 는 `e90d3239` 로 같음(01:48 UTC 에 읽음 — 마감 뒤 다시 본다). 그 세션이 설치한 판에서 덱 올리기부터 계산 · 요약까지, 큰 본문의 거절, 틀린 토큰의 401, 부른 사람 없는 저장의 거절을 봤다. 남은 것은 로그인한 화면 · 포털 토큰으로 올리기 · 사람을 실은 MCP 저장(사용자의 로그인이 있어야 한다)

## dev
- [x] 새 포지를 dev 포털에 모두 올림 — Package `e818113` · Interconnect `d37f066` · Thermal `3fe558d` · Magnetics `96be58a` · PCB `9cca027` · Drop `e90d323`(12-25 20:31 UTC, FR-20). 그 뒤 PCB `289fae6` · Package `49e674a` · Thermal `7af2d62` · Magnetics `7a08b21` · Battery `cbc6473` · Interconnect `10e8120` 으로 갱신했고 등록 자료가 그대로 남았다(Magnetics 는 부품 32개의 본문까지 앞뒤가 같다). 등록 · nginx · 게이트웨이까지 켜고 `/apps` 에 타일이 다 뜬다
- [x] 로그인한 화면으로 시험 — 여섯 앱 모두 자료 올리기 → 저장. ODB++(PCB · Interconnect), STEP(Thermal · Magnetics · Package), 덱(Drop)
- [x] AI 도구를 그 사람 신분으로 시험(절차 기능, FR-20) — 여섯 앱 모두 조회. 저장은 Thermal · Interconnect · Package, 계산은 PCB 해석 모델 · Magnetics 간소화 모델 · Drop 여섯 각도 비교. 게이트웨이 감사에 부른 사람이 남고, Package 이력에 저장한 사람이 남는다
- [x] 내려받기 — Thermal STEP · 등가 덱, Magnetics 덱 · STEP · DXF. Thermal 단독 덱은 열원과 주변 온도를 넣으라고 422 로 알린다(맞는 동작)
- [x] BatteryForge — 사용자 승인으로 8751 의 개발 서버를 내리고 `06d1b08` 을 깔았다. 등록 자료를 그대로 옮겼다. AI 도구 넷(찾기 · 읽기 · 용량별 두께 · 저장)을 그 사람 신분으로 불러 봄
- [x] 세션들이 시험에 쓴 사례를 dev 포털에 등록(FR-22) — 배터리 29 · FPCB와 커넥터 45 · PCB 과제 5(보드 13, 해석 모델 15) · 패키지 15 · 자기장 부품 28 · 방열 부품 12 · 낙하 덱 5. 동시 저장 시험처럼 기계가 만든 이름뿐인 것은 뺐다
- [x] 공개 CAD 를 받아 등록하고 계산까지(FR-23) — 배터리 12(그중 다섯은 상세 STEP · LS-DYNA 덱 · 보고서), 커넥터 12, 폰의 FPC 7(펼침 · 성형), 8층 ODB++ 보드 1(해석 모델), BGA 와 WLCSP 6, NFC 코일 4(인덕턴스 · Q), 공개 폰 치수의 낙하 덱 2. 방열 부품은 공개 폰용 CAD 를 찾지 못했다
- [x] 낙하 비교 일곱 묶음 112 케이스 끝(12-25 21:43 UTC)
- [x] 일곱 앱의 첫 화면을 브라우저로 봄 — 등록한 사례가 보이고 콘솔 오류 없음
- [x] BatteryForge 새 판(`cbc6473`)으로 공개 배터리 STEP 다섯을 원본 그대로 다시 읽었다(FR-24) — 다섯 다 끝까지 읽히고, 읽은 크기가 파일 이름에 적힌 크기와 같다
- [ ] 챗으로 시험 — dev 의 Claude API 키가 401 로 거절되고 사내 LLM 도 dev 에 없어 챗이 답하지 못한다(앱 탓이 아니다, 사람 몫)
- [x] 새 판 넷을 dev 에 올려 갱신 앞뒤 DB 의 줄을 하나씩 견줌 — 옛 줄이 하나도 바뀌지 않았다(Thermal 46 · Magnetics 32건 · PCB 142 · Battery 169줄). 새 도구 넷은 게이트웨이가 읽기 · 쓰기를 맞게 가린다(쓰기는 `magneticsforge_save_material`). 새 판이 낸 STEP · 덱을 `forge_step_to_step_forge` · `forge_deck_to_dynaforge` 로 보내 봄(Thermal · Magnetics · PCB)
- [x] InterconnectForge `3ea0ee6` 을 dev 에 올려 같은 것을 봄(12-26 05:40 UTC) — 항목 76 · 개정 160줄이 그대로다. 첫 시도는 디스크가 밀려 설치 검사가 거짓으로 멈췄다(FR-29). 실행 이미지를 미리 읽어 두고 다시 거니 87초에 끝났다. `interconnectforge_properties` 는 읽기로 부르고, STEP 하나를 StepForge 로 보내 봤다
- [x] InterconnectForge `02f1f06` 을 dev 에 올림(12-26 06:18 UTC) — 사용자가 「고친 판으로 올려줘」 라고 해 한 번 더 바뀌었다. 06:04 UTC 에 일곱 앱의 git = Drive 를 다시 봤다. 항목 76 · 개정 160줄이 그대로이고 API 는 커넥터 29개에 빈 `materials` 칸만 더한다. 첫 설치는 dev 메모리가 바닥나(다른 세션의 OpenRadioss 30 GB) 앱이 죽어 직전 판으로 돌아갔고, 다시 거니 116초에 끝났다
- [x] 「포털 점검용」 자료를 여섯 앱에서 지움(12-26 05:39 UTC) — 사례와 공개 CAD 는 남겼다
- [ ] 포털 토큰으로 REST 올리기(스크립트) — 새 토큰이 있어야 한다
- [x] DynaForge 자동 로그인 — 사용자 승인으로 허브의 공유 비밀을 새 값으로 바꾸고 허브를 다시 띄웠다(12-25 21:50 UTC, FR-25). 타일을 누르면 로그인된 대시보드가 바로 열린다. StepForge 타일도 그대로 열린다

## cae00
- [x] 받은 편지함 한 장 — `2026-12-25-forges.md`, 확인 명령은 dev 에서 돌려 봄
- [x] 새 포지 일곱의 git · Drive 를 12-25 12:18 UTC 에 읽어 모두 같은 것을 보고, 편지함 글을 일곱 앱 기준으로 고쳐 썼다
- [x] 게시된 일곱 판의 등록(`register_hwax.py --apply`)을 임시 폴더의 포털 · 게이트웨이 사본에 차례로 돌려 봄 — 타일 · 권한 · 주소 · 게이트웨이 등재가 서로 부딪히지 않는다. DropForge 타일이 색 이름 때문에 빠지던 것을 찾아 포털을 고쳤다(FR-17)
- [x] InterconnectForge 가 `.data` 링크에서 직전 판을 지키는 판(`d37f066`)을 내 안내문의 링크 문단에 더했다
- [x] **전체 업데이트 앞 — 허브 앱 이미지 셋과 포털 화면 묶음을 Drive 에 올렸다**(12-26 21:57 UTC, 사용자 승인). 셋 다 원격 sha256 이 같고 지문 목록은 32줄 그대로다. 올린 판의 사본은 `dist-20261226-215150Z` · `-215441Z` · `-215543Z` 폴더에 있다. 화면 묶음은 `images-20261226-215142Z` 다. 앞 것이 12-11 판이라 그 뒤의 화면 변경(StepForge · DynaForge 타일의 착지 등)이 빠져 있었다. 이번에는 옛 묶음을 지우지 않게(`HWAX_DRIVE_RETAIN=0`) 올렸다. 다시 돌린 점검에서 포털은 일치한다. 허브에 남는 `materialtwin-web` 은 Drive 판이 GitHub main(`ad47f85`)과 같아 cae00 에는 문제가 없고(dev 이미지만 올리지 않은 커밋으로 지었다), app-data 는 올리지 않기로 한 것이다. 아래는 올리기 전의 기록이다(12-26 09:10 UTC `drive-drift.sh heax`). `hwax-risk` · `laminate-analyzer-mcp` · `paper-ingest` 는 dev 가 main 끝으로 지었는데 Drive 에는 그 앞 판이 있다. 이대로 cae00 이 받으면 허브가 열쇠를 견주고 이 셋을 띄우지 않는다. `cd ~/claude/DocForge && SLUG=<앱> bash scripts/drive-push-sif.sh` 로 올린다(사람 확인이 드는 일). 라미네이트 · 논문 업로드는 `--dry-run` 을 통과했다
  - [x] `hwax-risk` — 응력 단위 고침을 main 에 합쳤고(`55f7677` · 전체 시험 4,949 통과) dev 허브가 09:15 UTC 에 새로 지었다. 이미지 안의 파일이 main 과 같고 dev 에서 새 판으로 떠 있다. `--dry-run` 도 통과했다
- [x] (12-26 08:55 UTC) DynaForge 가 `dist-20261226-083900Z`(코드 `a932befa`)로 또 바뀌었다 — 편지함 `2026-12-23.md` · `2026-12-23-revision-follow.md` 를 고쳤다. 아래 줄들의 DynaForge 판은 그때의 기록이다
- [x] 게시 마감 뒤 한 번 더 — **12-26 05:03 UTC 에 대조 끝, 마감 뒤 05:35 UTC 에 다시 봐도 같다.** Package `49e674a` · Interconnect `3ea0ee6` · Thermal `838f272` · Magnetics `2b66364` · PCB `3f622ce` · Battery `830bc6a` · Drop `e90d323` 이 모두 git main = Drive `latest/RELEASE` 다. StepForge `87716778` · DynaForge `3403ddd3`(뒤의 `9a07af4b` 는 계획 문서뿐)은 그대로다(마감은 12-25 20:00 → 12-26 05:30 UTC 로 늘었다. 05:35 UTC 에 본다, FR-19) — 새 포지 일곱과 StepForge · DynaForge 의 git · Drive · 포털 main 을 대조하고, 바뀐 커밋이 있으면 편지함 글을 맞춘다
  - 새 판을 기다리는 것은 Interconnect · Thermal · Magnetics · Battery · PCB 다섯이다. Package 는 `e818113` 이 나왔고 더 낼지는 모른다. Drop 은 끝났다. StepForge · DynaForge · DocForge 는 새 판을 내지 않는다(12-25 09:30 UTC 무렵 총괄 세션이 전해 옴 — 사용자가 계정 한도가 풀린 뒤에 한다고 했다).
  - StepForge `87716778` · DynaForge `29b997f7` 은 그 시각의 origin/main 과 같고, 편지함 `2026-12-23-stepforge.md` · `2026-12-23.md` 의 판과도 같다. 편지함에 아직 나가지 않는 기능은 적혀 있지 않다. 마감 뒤에는 기존 판이 그대로인지만 본다. Drive 의 두 판은 그때 읽는다.
  - (12-26 00:02 UTC) DynaForge 가 `3403ddd3`(코드 `955c7dc5` · Drive `dist-20261225-235740Z`)으로 바뀌었다. Drive 파일 열 개를 해시 목록과 대조했고 dev 도 이 판이다. 편지함 `2026-12-23.md` · `2026-12-25-forges.md` 를 고쳤다. 마지막 대조는 이 커밋으로 본다.
- [x] CLAUDE.md 문서 표에 이 폴더
- [x] 네 앱의 새 판을 받을 판으로 — PackageForge `6b91d52` · ThermalForge `8a91fa5` · MagneticsForge `ec489b2` · PCBForge `897b571`. 나머지 셋은 셋째 판 그대로다. 일곱 다 git main = Drive `latest/RELEASE` 를 읽었다(12-26 21:35 UTC)
  - [x] dev — 넷 다 첫 설치에서 됐다(Package 65초 · Thermal 77초 · Magnetics 58초 · PCB 30초). DB 의 표마다 줄 수와 줄의 지문이 갱신 앞뒤로 같고(PackageForge 는 빈 표 `proposal_events` 하나가 새로 생긴다) 포털을 거쳐 목록이 열린다. 새 도구 일곱이 게이트웨이에 저절로 올랐다(도구 921)
  - [x] 편지함 글 — 받을 커밋, 머리, 2절, 5절 맨 위 표, 6절의 MagneticsForge, 업데이트 이력
- [x] PackageForge 넷째 판 — `489d7c1`(12-27 00:35 UTC 게시, 사용자 승인 「그래 올려」). git main = Drive `latest/RELEASE` 를 읽었다. dev 8741 이 이 판으로 답하고 게이트웨이 도구 20개, DB 는 갱신 앞뒤로 표 17개의 행이 같다(빈 표 `component_records` 하나가 는다). 편지함 · 업데이트 이력 · 게이트웨이 올리기 길 `packageforge-die`
- [x] InterconnectForge · DropForge · BatteryForge 의 다음 판 — 게시하면 편지함의 커밋이 또 옛것이 된다. 게시한 날 바로 이 줄의 순서(FR-30)로 고친다 → 12-27 에 넷을 게시하고 그날 편지함을 고쳤다(아래 네 줄)
- [x] ThermalForge 여섯째 판 — `e1b110d`(12-27 10:42 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. StepForge 가 부품과 함께 준 `warning` 을 보이고 과제 목록을 120초까지 기다린다. DB · 포트 · nginx · 실행 이미지의 재료 · MCP 도구 16개는 그대로다. dev 8743 이 이 판으로 답하고 자료는 전후가 같다
- [x] InterconnectForge 다음 판 — `c39f702`(12-27 10:28 UTC). git main = Drive 를 읽었다. dev 8742 가 이 판으로 답한다. DB 구조 3 → 4, 빈 표 `measures` 가 더해졌고 다른 표는 같다. MCP 도구 22 → 23
- [x] DropForge 다음 판 — `fd75c5d`(12-27 10:36 UTC). git main = Drive 를 읽었다. dev 8752 가 이 판으로 답한다. 빈 표 둘이 더해졌고 다른 표는 같다. MCP 도구 20 → 23
- [x] BatteryForge 다음 판 — `387db44`(12-27 10:37 UTC). git main = Drive 를 읽었다. dev 8751 이 이 판으로 답하고 자료는 전후가 같다
- [ ] cae00 이 일곱 앱과 ComputerForge 를 받은 뒤 운영자 동기화를 한 번 더 돌린다(편지함 2026-12-27 의 2절 6번)
- [x] ThermalForge 다섯째 판 — `8a91fa5`(12-26 14:05 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 덱의 단위를 고르고 열패드의 압축 곡선을 구조 재료로 쓴다. 포트 · nginx · 실행 이미지의 재료 · MCP 도구 16개는 그대로다
- [x] ThermalForge 넷째 판 — `8a4ec8d`(12-26 10:59 UTC). GitHub main 과 Drive `latest/RELEASE` 가 같은 것을 읽었다. 앞 판을 내리는 자리(FR-32)와 계산 프로세스가 뜨는 시간(FR-29)을 고쳤다. 포트 · nginx · 실행 이미지의 재료 · MCP 도구 16개는 그대로다. 편지함의 받을 커밋은 아직 `05c192c` 다
- [ ] 여섯 앱의 셋째 판(12-26 08:16 ~ 08:21 UTC 게시) — InterconnectForge `d460d71` · ThermalForge `05c192c` · MagneticsForge `3de31fa` · PCBForge `f61de6d` · BatteryForge `108d012` · DropForge `617bcb1`. git main = Drive 를 여섯 다 읽었다
  - [x] dev — Magnetics · PCB · Battery · Drop. 앞 셋은 DB 의 표마다 줄 수와 줄의 지문이 갱신 앞뒤로 같다. DropForge 는 목록 7건이 열린다
  - [x] dev — InterconnectForge `d460d71`(설치 592초 — 디스크가 바빴다). 표 여섯의 행이 앞뒤로 같고 포털로 목록이 열린다
  - [x] dev — ThermalForge `05c192c`(12-26 09:11 UTC, 세 번째 설치에서 됨 · 72초). 첫 번째는 디스크가 바빠 자체 시험의 열 계산이 차례를 못 얻었고(FR-29), 두 번째는 자체 시험을 통과한 뒤 앞 판을 내리는 데서 멈췄다(FR-32). 표 넷의 행이 갱신 앞뒤로 같고 포털로 목록 21건이 모두 열린다
  - [x] 앞 판을 내리는 자리의 엇갈림(FR-32)은 여섯 앱의 `_service.sh` 몫이다 — 총괄 세션에 알림. 그때까지는 한 번 더 설치한다 → 일곱 앱 모두 고쳤다(12-27). 옛 판에서 올라올 때 한 번은 나올 수 있어 「한 번 더 돌린다」 는 안내는 남긴다
  - [x] 편지함 글 — 받을 커밋, 5절 맨 위의 「고친 것과 남는 것」 표, 6절, 업데이트 이력
  - [x] InterconnectForge 의 적층 표 읽기(`server/table.py`)와 폰 덱 단위는 `d460d71` 에서 그대로다 — 다음 판을 기다린다 → `c39f702` 에서 고쳤다
  - [x] BatteryForge `108d012` 도 쉼표로 나눈 글의 「두께,4,20 mm」 는 4 mm 로 읽는다(총괄에 알림) → `387db44` 에서 고쳤다. 쉼표 뒤에 빈칸이 있는 「두께, 4, 20 mm」 는 아직 4 mm 로 읽는다

## 새로 짓는 포지 등록(12-26, FR-34)
- [x] VirtualDeviceForge · ComputerForge · SiliconForge — dev 에 깔고 타일 · 권한 · 길 · 감시에 넣었다. 포털을 거쳐 로그인 없이 부르면 세 앱의 401 이 온다
- [x] 게이트웨이 — SiliconForge 13개 · VirtualDeviceForge 14개 도구(880 → 907). ComputerForge 는 MCP 가 없다
- [x] VirtualDeviceForge를 새 판 `e96d6b2`로 바꿈(01-02, 사용자 승인) — 시험대의 ComputerForge는 `57ce8df`. 항목 39개와 개정 40개가 갱신 앞뒤로 같고, 포털 경유 200, 게이트웨이 도구 14개. 설치본에만 있던 `8db41ae`는 뺐다(이름표 `before-0102`). 다시 설치할 때는 Drive 대신 `VDF_DRIVE_REMOTE=<설치본>/.data/hwax/local-drive`와 `HWAX_PORTAL_DIR=<포털 리포>`를 준다
- [ ] VirtualDeviceForge — 사람이 74HC273의 수 34개와 핀 20개를 자료표와 대조한다
- [x] PowerForge · DisplayForge · CameraForge · ActuatorForge · SpeakerForge · SensorForge · ShieldingForge — 「곧 공개」 타일
- [x] 임시 포털(시험 계정)로 앱 화면을 찍어 봄 — 셋은 열리고 일곱은 「곧 공개」. 권한이 없는 사람에게는 보이지 않는다
- [ ] 사용자 — 로그인한 화면에서 세 앱을 한 번씩 열어 본다
- [ ] 사용자 — 남은 두 앱의 GitHub 리포를 만든다. 그 뒤 첫 판 게시 → cae00 편지함
- [x] ComputerForge · SiliconForge 의 배포 스크립트(그 앱 세션 몫, 12-27) — ComputerForge `b0c27ad` · SiliconForge `398e8cf`. 이미지를 진짜로 짓거나 Drive 에 올리지는 않았다
- [ ] dev 의 SiliconForge를 그 스크립트로 다시 깔고 `services.yaml` 의 해당 항목(`if_env` 와 바로 부르는 uvicorn)을 각 리포 `docs/portal-notes.md` 의 값으로 바꾼다. GitHub 리포가 생겨 첫 판을 게시할 때 함께 한다
- [ ] SiliconForge 를 cae00 에 올리기 전에 그 서버의 사용자 이름 공간이 켜져 있는지 본다. 꺼져 있으면 앱은 뜨지만 고친 회로가 돌지 않는다(편지함에 물음으로 넣는다)

## ComputerForge 및 부품 발행기 일곱 종
- [x] 포털 배포, 스위치, 서비스 시작·중지와 상태 점검 연동.
- [x] 분리 노드 중복 설치 방지, 잘못된 판과 폴더, 최초·반복 설치 회귀.
- 개발 설치 백업, 공식 갱신 및 이웃 서비스 확인 결과는 전환 뒤 운영 기록에 남긴다.

## 12-27 라운드의 수령(회신 12-27)
- [x] cae00 — 포털 · 게이트웨이 · 에이전트 서버 · AIDataHub · 리스크 심사 · DynaForge · StepForge · MaterialTwin 을 받았다
- [x] 운영 노드 — 부품 앱 여섯과 InterconnectForge 를 받았고 자료의 행 수가 앞뒤로 같다. ComputerForge 는 처음 깔았다
- [x] AI 운영자 — 새 운영자 일곱과 DynaForge 운영자를 맞췄고 미리보기의 차이가 0 이다
- [ ] ste — 이번에는 바꾸지 않았다. 지금 깔린 판은 따로 답한다
- [ ] 로그인한 사람의 화면 확인 — 답을 기다린다
- [x] DropForge 의 파일 한도 2 GB — `4094aaa`(12-28 09:18 UTC 게시, git main = Drive). dev 8752 에 깔았고 그 창이 읽기만 해서 자료가 그대로인 것을 봤다. 게이트웨이 올리기 길도 같은 값(`f073c8b`)
- [ ] 로그인한 사람이 포털에서 큰 덱을 한 번 올려 본다 — 사용자
- [ ] cae00 — DropForge `4094aaa` 를 받고 설치 파일에서 한도를 고치던 줄을 뺀다(받은 편지함 2026-12-28)

## 2027-01-02 새 앱의 타일
- [x] LayoutForge · DocForge · SceneForge · HumanForge 타일과 SceneForge 결과 보기 화면을 main 위에서 합치고 시험했다(FR-44)
- [x] PerformanceForge를 「곧 공개」 목록에 더했다(FR-45)
- [x] main에 반영했다(사용자 승인 2027-01-02)
- [x] dev에서 `forge-coming-tiles.py --apply`를 돌리고 포털을 다시 띄웠다(2027-01-02)
- [ ] DisplayForge를 dev에서 연다(01-02, 사용자의 승인을 기다린다) — 작업본 `claude-0102`의 `c12a3e0`이 정식 앱이 됐다(포털 로그인, 저장과 개정, REST, MCP 도구 15개, 시험 173건 통과). 새 포트에 띄워 첫 화면과 LED 막대의 계산을 포털 창이 직접 봤다. 포트 8753, 이름 `displayforge`. 여는 차례는 ① main 병합과 dev 설치 ② 「곧 공개」 타일을 열리는 타일로 ③ 게이트웨이 등록과 운영자다
- [ ] DisplayForge의 휨 계산은 허브 앱 LaminateAnalyzer의 REST를 부른다. 허브의 고정 주소(`/apps/laminate_analyzer_mcp/`)는 로그인한 사람의 자격이 없으면 401이고, 앱이 직접 닿는 포트는 허브가 바꾼다. 그래서 포털 중계(FC-35)에 이 사이트를 더하고(계산 POST만) 앱이 부른 사람의 자격을 싣게 한다. 주소가 비어 있으면 휨만 「도구 없음」이고 나머지는 된다
- [x] ComputerForge 두 번째 게시(01-02, 사용자 승인) — ComputerForge `4fbe0e4`(Drive `dist-4fbe0e4…84f3f7cc…`), PowerForge `901a220`, SensorForge `1580f44`, ShieldingForge `87b5dd6`. GitHub main과 Drive latest의 커밋이 같다. VirtualDeviceForge는 로컬 main만 `c370aaa`로 옮겼다(GitHub 저장소가 없음). 개발 서버의 8746도 새 판(72초, DB 행 수 그대로). 안내는 받은 편지함 `2027-01-02-computerforge.md`
