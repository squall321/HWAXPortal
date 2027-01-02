# 체크리스트 — 부품 앱의 CAD와 세트에 켜고 끄기

## 나누기(2026-12-28)
- [x] 요청서 원문 보관(공개 리포 밖)
- [x] 계약 초안 0.1
- [x] 앱마다 지시서 아홉
- [x] 세션 여덟에 전달 · PackageForge는 협업 문서로 전달(12-28 17:30 UTC)
- [x] 총괄 세션에 알림

## 받을 답
- [x] StepForge(12-28) — 계약 0.3의 칸, 자리 하나를 몸체 여럿으로 바꾸는 방법 확인. 가지 `feat-d742-setdetail`에서 시작. 미리보기의 숫자까지 지음(`ed069507`, 게시 전). 남은 차례는 개정 이어받기, 덱의 파트 번호, REST와 화면이다
- [x] DynaForge(12-28) — 덱 쪽 칸과 기록. 다 지었다(가지 `setdeck-1228`의 `31e66e8a`, 게시 전). 앞서 승인을 기다리던 `0d777064`의 고침도 들어 있다
- [x] InterconnectForge(12-28) — 함께 쓸 CAD 보기 화면이 나옴(가지 `cad-view`, 지금 가져갈 커밋은 `0b74091`, 게시 전). 같은 파일을 복사해 쓴다. igs 읽기도 넣음
- [x] InterconnectForge가 이번 몫을 다 지음(12-28, 가지 `cad-view`의 `76934fd`, 게시 전). 사용자의 게시 승인을 기다린다. 남은 것은 StepForge로 보내는 단추 하나이고 받는 주소가 생기면 붙인다
- [ ] 앱마다 — 이미 있는 것, 걸음마다 걸릴 시간, 디테일 묶음 표. 남은 곳은 PackageForge
  - [x] BatteryForge(12-28) — 가지 `set-detail`에서 시작. 좁은 테라스는 고침(`577cc5c`)
  - [x] DropForge(12-28) — `feat/deck-view`에서 시작. 부른 사람의 자격으로 DynaForge의 덱 받기, 규격 0.3.6까지 됨(게시 전). 남은 것은 설치 예행과 화면 확인
  - [x] PCBForge(12-28) — 이번 몫을 다 지음(가지 `set-detail`의 `e3ade72`, 엔진 `6b53bb1`, 게시 전). 사용자의 게시 승인을 기다린다. StepForge 가지 `ed069507`의 코드로 묶음을 읽고, 자리에 달고, 켜서 새 과제를 짓는 데까지 확인했다. HTTP로 보내는 것은 받는 주소가 생긴 뒤다
  - [x] MagneticsForge(12-28) — 다 지었다(가지 `setdetail`의 `f4c54c4`, 게시 전). 사용자의 게시 승인을 기다린다. 도구는 21개 그대로다
  - [x] ThermalForge(12-28) — 이번 몫을 다 지음(가지 `next`의 `5efeb0a`, 게시 전). 사용자의 게시 승인을 기다린다. 실행 이미지와 MCP 도구는 그대로다

## 포털이 할 일
- [x] 부른 사람의 자격으로 부르는 길의 설계안(`person-credential.md`)
- [x] 설계안대로 짓는다 — 토큰을 건네는 대신 포털이 중계한다(FC-35). 게이트웨이 `d72be0a`
- [ ] `forge_step_to_step_forge`에 새 과제 대신 자리에 등록하는 인자를 더한다(StepForge의 등록 기능 뒤)
- [x] 계약을 0.2로 고친다(앱 창 다섯의 답)
- [x] 계약을 0.3으로 고친다(StepForge의 답)
- [x] 상세를 등록하는 쓰기 길을 연다(`POST /api/projects/{id}/details`, 부른 사람의 서명)
- [ ] StepForge가 등록과 읽는 주소 셋을 지었다(가지 `f4a8f775`, 게시 전). 답의 꼴은 게이트웨이가 읽는 것과 맞는 것을 코드로 견줬다. 실제로 이어 보는 것은 아직이다. 그 판을 따로 띄우려면 MCP SDK 2.x가 든 파이썬이 있어야 한다(저장소의 `.venv`는 옛것이다)
- [x] 구성과 켠 자리의 묶음을 한 번에 DynaForge로 넘기는 게이트웨이 도구 `step_forge_set_to_dynaforge`(12-28). DynaForge가 켠 덱을 짓는 판일 때만 목록에 나온다. 웹 챗은 늘 확인 카드
  - [x] StepForge가 읽는 주소(규격 4.1절)를 그 이름대로 짓기로 함(12-28). 도구에서 고칠 것은 없다
  - [ ] StepForge와 DynaForge의 새 판을 dev에 올린 뒤 실제 구성으로 한 번 끝까지 해 본다
  - [ ] StepForge의 켜고 끄는 도구 이름이 정해지면 목적 묶음(`tool_purposes.json`)에 「세트에서 상세를 켜고 덱까지」를 넣는다
- [x] 화면을 쓰는 사람의 자격으로 부르는 길. DropForge의 DynaForge 연결도 이것을 쓴다(토큰을 건네지 않고 중계)
- [ ] 앱이 새 길로 바꾼 뒤 로그인한 사람으로 한 번 끝까지 해 본다
- [ ] 시범 둘의 시험 결과를 받아 적는다
- [ ] 운영 안내(앱이 게시될 때)
- [ ] DropForge의 새 판이 게시되면 — ① `he-team.json`의 DropForge 선택 칸(`dropforge_dynaforge_take`)을 지운다. 새 판에서는 세 도구가 없어진다. 선택 칸이라 도구가 없으면 저절로 빠지므로 어느 쪽을 먼저 받아도 운영자는 그대로다 ② 안내에 `DROPFORGE_DYNAFORGE_URL`을 포털 중계 주소로 적고 `DROPFORGE_DYNAFORGE_TOKEN`은 지운다고 쓴다
- [x] InterconnectForge의 새 도구 `interconnectforge_detail`(만들기)을 운영자의 선택 칸에 넣음(12-28). 도구가 없는 판에서는 저절로 빠져 게시와 차례가 엮이지 않는다
- [ ] InterconnectForge의 새 판이 게시되면 — 안내에 쓴다. ① `.env`는 고치지 않아도 전처럼 된다. 부른 사람의 자격으로 잇게 하려면 `INTERCONNECTFORGE_STEPFORGE_URL`과 `INTERCONNECTFORGE_DYNAFORGE_URL`을 포털 중계 주소로 적고 토큰 둘을 비운다 ② 각지게 솟은 자리가 있는 FPCB는 STEP을 한 번 다시 넣는다. 앞 판이 그 자리를 말없이 구멍으로 읽었다 ③ 되돌릴 판은 `c39f702`
- [x] PCBForge의 새 도구 `pcbforge_set_bundle`(만들기)을 운영자의 선택 칸에 넣음(12-28). `pcbforge_cad`(읽기)도 함께 알린다
- [ ] PCBForge의 새 판이 게시되면 — 안내에 쓴다. ① 앱의 `.env`에 `PCBFORGE_STEPFORGE_URL`을 포털 중계 주소로 적는다. 포털 `54a499e3`과 게이트웨이 `d72be0a`를 먼저 받아야 한다. 비우면 단추가 보이지 않고 묶음을 파일로 받는다 ② 실행 이미지가 80 MB에서 152 MB가 된다. 갱신할 때 한 번 받는다 ③ 되돌릴 판은 `897b571`. 부품 높이나 기구 CAD를 저장한 버전이 하나라도 있으면 DB도 갱신 직전의 사본으로 바꾸어야 한다
- [ ] MagneticsForge의 새 판이 게시되면 — 안내에 앱의 `.env`에 `MAGNETICSFORGE_STEPFORGE_URL`을 포털 중계 주소로 적는다고 쓰고, 앞 판(`ec489b2`)이 지름 40 µm보다 작은 점이 든 ODB++ 기판을 거절하던 것이 고쳐졌다고 적는다. 운영자 정의는 고칠 것이 없다
- [ ] ThermalForge가 게시되면 — ① 받은 편지함 `2026-12-28.md` 6절(굽은 STEP의 두께)에 고친 판 `5efeb0a`를 적는다 ② 변경 안내는 `round-1229/thermalforge.md` 끝의 5절에 있는 줄을 쓴다. 「확인해 주세요」 두 줄은 빼지 않는다 ③ 되돌릴 판은 `e1b110d`. 새 판에서 굽힘이나 층마다의 외곽을 적은 부품은 앞 판이 덱을 거절하거나, 말없이 무시한 덱을 낸다
- [x] DynaForge — 한 파트에 몸체가 여럿인 상세를 켜면 기록에 마지막 몸체만 남던 것을 고침(12-28, 가지 `5a9d0901`, 게시 전). InterconnectForge의 적층 셸(파트 24개, 156줄)로 확인했다고 한다
- [ ] DynaForge의 전체 시험이 끝나면 게시할 커밋과 지문이 바뀐다(`round-1229/dynaforge.md`). ThermalForge의 묶음으로는 아직 해 보지 못했다. 누르는 자리에 적층 셸이 있으면 억지끼움 설정을 만들지 않고 안내한다 — 게시될 때 안내에 적는다

## 2027-01-02 — 게시된 판과 이어받기(FC-45 ~ FC-47)
- [x] 부품 앱 여섯의 상세 묶음이 GitHub main에 들어간 것을 확인함(12-30에 게시). InterconnectForge `9dc9edc`, BatteryForge `29e26b7`, MagneticsForge `671ff62`, PCBForge `b892030`, ThermalForge `3ae63ab`, DropForge `cf0ac35`. 위의 「게시 전」과 「사용자의 게시 승인을 기다린다」는 이 여섯에는 더 해당하지 않는다
- [ ] StepForge의 켜고 끄기(`f4a8f775`)와 DynaForge의 켠 덱(`5a9d0901`)은 아직 게시되지 않았다. 둘이 올라가야 세트에서 상세를 켤 수 있다
- [ ] 둘이 게시되면 앱의 `.env`에 포털 중계 주소를 적는 안내를 받은 편지함에 쓴다. 지금 적으면 받는 쪽이 없어 단추를 눌러도 거절된다
- [x] 공용 인계서를 실제 클로드 담당 창에 보냄. 창이 없는 HousingForge, LayoutForge, PackageForge는 포털 창의 하위 작업으로 이어 간다
- [ ] 세 앱의 결과를 받아 적는다
  - [x] HousingForge(01-02) — 승인한 개정을 사람이 고르고, 물성을 넣고, 명세를 따로 승인해 모델을 내려받는 데까지 됨(격리 사본 `b253c61`). 재시작하면 전에 승인한 개정을 화면에서 고를 수 없고, MatNexus 물성이 연결된 부품은 새 개정으로 그 연결을 옮길 길이 없다. 둘 다 StepForge 창에 전함
  - [ ] LayoutForge
  - [ ] PackageForge
- [x] PCBForge(01-02) — 읽지 못한 홀이 있으면 기판 교체를 막음(격리 사본 `9070415`, 엔진 가지 `pcb-unread-holes`의 `1b4f8b4`). 공용 전체 시험은 게시 전에 돌린다
- [ ] PCBForge를 다음에 게시할 때 — 배포 스크립트는 엔진을 엔진 저장소의 로컬 main에서 짓는데, 그 main에 이미 게시된 엔진(`6b53bb1`)도 없다. 합치지 않고 지으면 홀 정보가 없는 옛 엔진이 들어간다. 합칠지는 PCBForge 창이 사용자에게 묻는다
- [x] DynaForge의 승인 개정 수신부(01-02, 가지 `receipt-0102`의 `aaebb3cd`, 게시 판 `5a9d0901`에는 들어 있지 않음)
- [x] 두 앱 사이를 나르는 길의 규격 초안 `approved-model.md`
- [ ] StepForge 원장이 main에 들어가면 게이트웨이 도구 `step_forge_approved_model_to_dynaforge`를 짓는다

## 사용자에게 받을 것
- [x] 요청서가 가리키는 문서 셋 — 따로 없다. 받은 요청서의 내용만으로 정한다(12-28 사용자)
- [x] StepForge 과제에 볼 사람을 두는 것 — 아직 만들지 않는다(12-28 사용자)
- [x] 볼 사람을 정한 항목의 상세 — 막지 않고 보낸다(12-28 사용자, 규격 8절)
- [x] x_t와 dwg — 변환기를 들이지 않는다. 「STEP으로 바꿔 올려 주세요」라는 안내만 둔다(12-28 사용자)
- [x] PCBForge의 실행 이미지가 80 MB에서 152 MB로 커지는 것 — 괜찮다. 다른 앱도 실행 이미지가 커지는 것은 묻지 않고 진행한다(12-28 사용자)
- [x] PCBForge에도 항목마다 볼 사람을 둘지 — 아직 만들지 않는다(12-28 사용자). BatteryForge와 ThermalForge의 공통 7도 함께 미룬다
- [x] 판 가운데만 솟거나 꺼진 모양 — 실제로 있다(12-28 사용자). 규격 3절 `embossed`
- [x] 볼 사람의 기본값 — 기능을 만들지 않으므로 정하지 않는다
- [x] DropForge `4094aaa` — cae00이 받았다(12-28). 판 고정을 풀었다
- [x] StepForge `d0e9cbec` — cae00이 12월 28일 판으로 올렸다(12-28 사용자). 판 고정을 풀었다. 남은 것은 받은 편지함 2026-12-28의 Q3 · Q7
