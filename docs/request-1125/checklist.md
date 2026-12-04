# 체크리스트 — 운영 요청 모음(11-24) 다른 세션 몫

> 계획은 [PLAN.md](PLAN.md), 결정은 [context-notes.md](context-notes.md).

## 확인 · 계획(11-25)

- [x] 몫 가름 — 포털 · 게이트웨이 · 에이전트 서버 · AIDataHub · 리스크 앱은 뺌(미배정, 87 확인 — R25-1)
- [x] 코드 대조 다섯 갈래(읽기만) — StepForge · DocForge · HEAXHub/MaterialTwin/SignalForge/MXWP · KooRemapper · ste/브리지/SmartTwin MCP
- [x] PLAN · context-notes · checklist
- [x] 받은 편지함 2026-11-25 — 요청서 판정 바로잡기 · 운영 쪽 답이 필요한 것(BG-2 진단 절차는 11-22 편지함에 이미 실림)
- [x] 이 폴더 · 편지함 커밋 · 올리기(경로를 짚어서만 — R25-6) — `e4611b7c`

## 세션에 보내기(11-25 — 아홉 곳 모두 전달됨)

- [x] StepForge `stepforge-d4` — ST-24 → ST-26 → ST-20 · 21 · 22 → ST-23 → ST-25(KooRemapper 와 같은 판) · ST-27 결정 대기 · 이미 됨 다섯 닫기 · BG-1 의 export_part_step REST 길
- [x] DocForge `docforge-f6` — IR-12(+ docx · xlsx) → IR-13 → IR-11 · 15 · 16 → IR-17 · 20 → IR-14 · 18 · 19 → IR-23 · IR-24 → DFO → P3 · IR-51
- [x] HEAXHub `heaxhub-4b` — HH-18 · IR-24 사본(SIF 다시 짓기 · Drive — R25-5) · SE-8 · HP-71
- [x] SignalForge `signalforge-c6` — SFO-1 · 2 → SFO-3 → SFO-5 · SFO-4(cae00 칸 이름 뒤) · HP-71
- [x] MXWhitePaper `mxwhitepaper-26` — MW-08 · MW-09 답 초안 확인 · MW-06(선택)
- [x] KooRemapper `kooremapper-4a` — R-04 → R-09 → ST-25-KR → KR-12(DP-13 뒤) · KR-10 · KR-19(운영 첫 제출 뒤) · HP-71
- [x] ste `smarttwinexplorer-06` — PA-02 · PA-15 답 · BG-6 units · 동결 뒤 17커밋 푸시
- [x] 브리지 `koosolvercontainer-da` — BG-1(P0, StepForge REST 길) · ST-1(SF-3 뒤) · ST-7 고를 일 · ST-17 다음 꾸러미
- [x] SmartTwin MCP `smarttwinmcp-4c` → `smarttwinmcp-c8`(11-25 옮김 — R25-14 · 코드는 KooSlurm) — SM-04 → SM-01 → SM-02 → SM-03

## 답 받기

- [ ] 각 세션의 받음 · 차례 · 착지 판(동결 해제 뒤 push) — 받음 · 차례 답: 아홉 곳 모두(R25-10 · SmartTwin MCP c8 은 R25-17) · 가지 커밋: SignalForge `sfo-1125`(SFO-1 · 2 · 3 · 5 · HP-71) · ste 로컬 main(PA-02 `2397f32` · BG-6 `21a1718`) · HEAXHub 로컬 main(HH-18 `c9f39fd` · HP-71 `0375156` · SE-8 `38baee7`) · DocForge 가지 `req1125`(17건 · 커밋 14 · 0.4.0 배치 대기) · KooRemapper 가지 `corelink-int`(R-04 · HP-71 · R-09 — 해제 뒤 R-04 먼저) · StepForge 갈래 `feat-1125`(ST-20 ~ 24 · 26 · BG-1 · ST-27 틀 — 남은 것 ST-25 · ST-27 표본)
- [x] ST-25 짓기 전 물음 넷 → 편지함 R25-Q13 ~ Q16(R25-13)
- [x] StepForge ST-25 블록(basis enum 바뀜 여부) → KooRemapper 에 전하기(StepForge 가 바이트 · sha 를 직접 함께 보낸다 — R25-13) — KooRemapper 가 블록 지문 8cc5a705…c171 을 StepForge origin 블록에서 다시 재서 같았다(R25-23)
- [x] 5차 동결 해제(사용자 결정 11-25 — R25-16) → 일곱 세션에 전함 · ste-06 · 브리지는 계속 묶음 전함
- [x] 사용자 결정 넷(11-25 모두 권장안 — R25-9) → StepForge · DocForge 에 전하기
- [ ] 운영 쪽 답(편지함 2026-11-25) → 해당 세션에 전하기 — R25-Q5 · Q12 ~ Q16 전함(R25-21) · 남은 것 Q1 ~ Q4 · Q6 ~ Q11 중 아직 안 온 것
- [x] IR-24 등록 사본은 DocForge 배치가 고친다 — 두 세션에 전함(R25-11)
- [x] ste PA-02 — 그쪽 사용자 결정 11-25: 도는 잡의 64 MB 넘는 파일은 잡 끝난 뒤 한 번 받기(R25-10)
- [x] StepForge ST-22 · ST-23 — 그쪽 사용자 결정 11-25(새 칸만 · 14,126)
- [x] ST-27 표본 — 편지함 R25-Q12 에 실음(StepForge `f0e63c5a` — `--counts-only --sample-only`, R25-12) · 답은 StepForge 착지 뒤 — 11-29 사용자 결정: 운영 노드(`71982cb4`)에서 잰다(받은 편지함 2026-11-29 5절)
- [x] KooRemapper R-04 · R-09 — 그쪽 사용자 결정 11-25(같은 뿌리 다섯도 · 풀고 안 되면 거절 · 데이터 뿌리 아래로)
- [x] KooRemapper 착지 때 — 편지함에 데이터 뿌리 `svc/kooremapper` 쓰기 권한(API 사용자) — 문안 받음(R25-17), 87 에 넘길 묶음에
- [x] HEAXHub SE-8 착지 때(R25-17 — `38baee7` · MANIFEST 셋) — dev models-to-drive 한 번(Drive MANIFEST — 그 전에는 모델 건너뛰기가 안 먹는다) · 편지함에 첫 실행 모습(appdata 한 번 병합 · `.pre-merge` 348 → DB 마다 3 · dist 첫 전체 검사)
- [x] DocForge 0.4.0 착지 때 — 편지함에 운영이 알 것 ① ~ ⑥ · 시험 덱 확인 · DFO-1 은 지우지 않고 stale 만(까닭) — 87 에 넘김(R25-20)
- [ ] ste PA-02 착지 때 — 사용자 PC 에이전트 새로 받기 · 두 번 누르기를 편지함 사람 몫으로
- [x] ste CalculiX 착지 때(요청서 밖 · 같은 라운드) — 동결 해제 뒤 ste push + KooCalculiX 꾸러미(SIF) Drive SmartTwinSolutions · 편지함에 「`/data/SmartTwinSolutions/KooCalculiX` 에 푼다」 — 12-04 대조: ste main `5ec328e` 올림 · 꾸러미 11-27 Drive, 남은 것은 cae00 반입
- [ ] 브리지 다음 꾸러미(ST-17 · `3bc5584` · ST-7 · BG-1 — 브리지 SIF `koo_stebridge-e52a03a.sif`(6c2e83f 아님 — R25-16 바로잡기) · ste 쪽 `47b108f` · `fa1af4b` · `58508e9`) — **ste 교체 보고 뒤** 그쪽 사용자 확인으로 Drive, BG-1 은 StepForge 착지와 함께여야 운영에서 쓰인다
- [x] KooRemapper stop rc 를 포털 `_stop` 이 삼키던 것 — 포털 몫 — 87 가지 `wt1126/koorm-stop-rc`(`566f72f6` · 포털 여섯 가지 병합 뒤 · 착지 해시는 87 이 6차 묶음에, leftovers-1121 L21-30) — main `45ffafd4` 로 병합됨(11-30 대조)
- [x] 사용자 지시 11-30 「다 올리게끔 해」 — 올리지 않은 다른 세션 몫을 열두 세션에 보냄(MaterialTwin · HEAXHub · WDA · MXWP · DynaForge · DocForge 0.5.0 · StepForge · SmartTwin MCP · Laminate · ste · 브리지 · RA) · 87 에 알림. 남긴 셋 — ste 라이선스 기본값 빼기 · 레지스트리 part 의미 · ste/브리지 Drive 스테이징(아래 줄들의 조건 그대로, 그쪽 사용자가 「그래도 지금」 이면 그대로)
- [ ] 위 열두 곳의 착지 값 모으기 → 8차 받은 편지함 덧붙임(지금까지 온 것은 [`../cae00-inbox/2026-12-01.md`](../cae00-inbox/2026-12-01.md) 에 실음 12-01 — SmartTwin MCP `1f6ff863` · 브리지 `a6a1536`(문서만) 12-01 더함, RA 는 개발 담당 요청서로 바꿈(사용자 지적 12-01 — mcp-modernize MM-15), 남은 DocForge 0.5.0 · pyKooCAE 는 오는 대로 그 글을 고친다) — 받음: WDA push `efdcc13` · Drive `dist-20261130-122719Z`(71) · MaterialTwin `ad47f85` · Drive `dist-20261130-121825Z`(그쪽) · dev 전환 · Laminate 0.32.0 `6d72296` · Drive `dist-20261130-123141Z`(71 — 허브 재빌드 · dev 전환 9584) · MXWP `716791e`(Drive 없음 — 사용자가 직접 push 지시) · HEAXHub `1d2616d`(Drive 없음) · DynaForge main `381da32c` · Drive `dist-20261130-124051Z`(auto-on-c9 통째 + KR-10, mcp.sif `b515cc05…` · 이관 0027 · 0028 · 게이트웨이 127 · 2026-07-28 — 포털의 :8701/mcp 점검 셋은 출력 코드로 판정해 GET 이 열린 SSE 여도 200 으로 읽음) · MXWP dev 재기동은 그쪽 auto 모드에 막힘(사용자 몫) → 12-01 그쪽 사용자 지시로 다시 띄움(`716791e` · stateless) · dev 게이트웨이가 51초 뒤 메타 변경을 보고 재집계 41(legacy — 1.x 라 맞음) · dev 게이트웨이 재기동 뒤 Laminate 2026-07-28 · MaterialTwin · WDA 는 1.x stateless 라 legacy(맞음) · ste main `5ec328e` · 가지 `mcp-contract` `44def45`(교체 보고 뒤 합침) / 미룸: StepForge(그쪽 사용자 — 다음 착지에 `feat-sp-0411` 과 한 판, main 커밋은 허브 캐시 열쇠를 바꾸니 Drive 와 늘 함께) / 막힘: DocForge 0.5.0 배치(그쪽 auto 모드가 운영 배치로 막음 — 사용자 승인 대기) / 더해짐: pyKooCAE Post v55 · v56 · Pre v142(올리기는 그쪽 notify_build.py — 87 줄이 가득 차 71 이 해제 확인을 대신 줌, 사용자 결정 11-30)
- [x] ~~8차 판 고정(12-01)~~ — **같은 날 풂**: 사용자 「cae00 은 이번 주 동안 업데이트 안 한다」(12-01) — 열둘 붙들 까닭이 없다. 업데이트 날이 정해지면 그 전에 다시 걸고 착지 값을 다시 모은다(12-01 글을 그날 판으로 고친다). 처음 건 줄 — 판이 실린 세션 열둘(WDA · MaterialTwin · Laminate · DynaForge · MX 백서 · HEAXHub · ste · 브리지 · SmartTwin MCP · StepForge · DocForge(release — 0.5.0 배치는 cae00 업데이트 뒤로) · SignalForge)에 「cae00 이 update-all 을 끝냈다고 알릴 때까지 main · Drive 그대로」 를 걸었다. 해제 조건 — 12-01 편지함 4절 7번 답(손으로 까는 갈래는 깔았다는 답까지). 87 은 받은 메시지 줄이 가득 차 못 보냄
- [ ] 받을 날이 정해지면 — 판 고정 다시 걸기 · 착지 값 다시 모으기 · **포털 화면 묶음 Drive 다시 올리기**(`build-all-to-drive.sh portal` — 12-01 화면 둘: 상호작용 탭 · LLM 서버별 표) · 12-01 글 판 표를 그날 판으로
- [ ] 레지스트리 part 의미 바꾸기(06 가지 `b4503ec` — 선언 + 튜플, 기록용 → 그 파트만 받기) — **새 브리지 SIF(`e52a03a`)와 StepForge `feat-1125` 가 운영에 든 뒤에만**(먼저 바꾸면 지금 요청이 실패, R25-10 브리지)

## 6차 라운드로(R25-15)

- [x] 5차 cae00 update-all 결과(Q29 — 끝 코드 0 · ✗ 0) → 사용자 결정으로 해제(R25-16) → 87 에 전함
- [x] 일곱 세션에 push · Drive 알리기(SIF 올리기가 막히면 사람 몫) — ste-06 · 브리지는 ste 교체 보고까지 묶음
- [ ] cae00 ste 교체 보고(Q35 뒤 — 기한 11-26) → ste-06 · 브리지 풀기(ste 로컬 34커밋 · 브리지 SIF `e52a03a`)
- [ ] cae00 이 `STE_LSTC_LICENSE_SERVER` 를 넣었다는 답 → ste-06 에 전하기(라이선스 기본값 빼는 가지 `0313ceb` 를 그때 올린다)
- [x] 게이트웨이 `wt1124/ste-upload-sha` — 87 의 셋(`4b3cdc1`) 뒤 사본 시험(1,247 통과 · 3 건너뜀) → `--no-ff` 병합 · push `63eed05`(옛 ste 와도 맞물림 — sha 칸 없으면 대조 생략) · dev 재기동은 87
- [x] request-1125 착지 판 모음(push 뒤 해시 · Drive 이름 · SIF 파일 sha256 / 캐시 열쇠 이름 붙여) + 사람 몫 → 87(6차 편지함) — 여섯 곳 묶음 87 에 넘김(11-25) · R25-17 에 모으는 중: 받음 게이트웨이 · MX 백서 · SignalForge · KooRemapper · HEAXHub · StepForge / 기다림 DocForge(그쪽 사용자 승인) · SmartTwin MCP(SM 넷 진행 중) — 12-04 대조: 12-01 글이 대신 실었다
- [x] 6차 편지함 나가면 사용자에게 「서버 업데이트 가능」 알림 — `2026-11-26.md`(`4c84e2f5`) · 11-25 알림(R25-18)
- [x] DocForge 0.4.0 판 → 87(6차 글 덧붙임 절) — release `3a578a29` · Drive `dist-20261125-211307Z` · HEAXHub 판 `b4309c0` 으로 고침 부탁(R25-20)
- [x] 87 이 DocForge 덧붙임 · HEAXHub 판 줄을 올렸는지 확인 — `0e91cace`(9절 · Q51 · 한눈에 표 HEAXHub `b4309c0` · DocForge release 만)
- [x] cae00 update-all 끝 → DocForge 에 알리기(R25-22)
- [x] SmartTwin MCP SM-01 ~ 03 · 카탈로그 — KooSlurm main 에 넣기 전 알림 받기(6차 판 `d93017a5` 와 어긋남 막기) — 12-04 대조: KooSlurm `3c1bb8f2` · `efa49078` · `660ae47e` 가 main `1f6ff863` 에 들었다
- [x] 6차 글 덧붙임 — grant_only 셋(`train_pytorch_gpu` · `submit_distributed_train` · `submit_lsdyna_remote`)은 SM-01 판까지 남김 · 운영 이미지 v128 · v50 한 줄 → 87(R25-19) — `4b82e8da`(5절 · Q45 고침 확인)
- [x] SM-01 판이 운영에 든 뒤 — 셋의 grant_only 를 풀어도 된다고 운영에 알리기(R25-19) — 12-04 대조: 받은 편지함 2026-12-01 에 실렸다

## 6차 운영 답(R25-21)

- [x] 일부 답(11-26) 몫별 전달 — Q45 → c8 · Q48 → ste-06 · 브리지 · Q50/R25-Q5 → MXWP · R25-Q12 ~ Q16 → StepForge · N26-1 · 공통 → 87
- [x] 채울 칸(Q40 ~ 44 · 46 · 47 · 51 · Q50 실행 결과) — 둘째 답 몫별 전달(R25-22) · 남은 것 Q45 `images{}`(템플릿 잡 진행 중)
- [x] c8 답 — v54 Post · Post GUI SIF 의 Drive 위치 · 누구 몫 → 다음 편지함 — 12-04 대조: Post v55 · v56 · v58 · v59 Drive(12-01 · 12-03 · 12-04 글)
- [x] c8 — `image_version_check` 가 얇은 배포 사본에서 스크립트를 찾도록 고침(다음 SM 판) — 12-04 대조: KooSlurm `9e930417`
- [x] StepForge ST-25 착지 판 → 87 · 블록 바이트 · sha 는 KooRemapper 에 직접 — Drive dist-20261126-215721Z(71982cb4) → 87(R25-24)
- [x] cae00 update-all 끝 → DocForge 에 release 풀어도 된다고 알리기 — 19:52:57 끝 · 시험 덱 일곱 줄 맞음(R25-22)
- [x] 87 — 6차 글 191행(MX 백서 seed 문장) · 19행 판 `7dfb637` 고침이 다음 편지함에 들었는지 확인(운영이 옛 문장을 되풀이함 — R25-22) — 12-04 대조: 6차 글 191행은 고쳐졌다(MW-08) · 19행 판은 12-01 글이 대신
- [x] c8 — 대시보드 업로드 폴더를 못 만들면 기동 실패로(운영 제안 — R25-22) — 12-04 대조: KooSlurm `7b0d7cae`(auto-pipeline KS-AP2 도 같은 커밋)
- [ ] Q45 `images{}` — 운영 템플릿 잡 끝나면 c8 · 87 에
- [x] KooRemapper 착지 셋(804a7acb · 664a2f28 · ST-25-KR 4f8f73ec) → 87(R25-23)
- [x] StepForge ST-25 착지 값(push · Drive · SIF 수 둘 · 손 할 일 · DB 이행) → 87 — KooRemapper 와 같은 회차 — 다섯 다 받아 87 에 넘김(R25-24)

## 포털 몫(1-1 · 1-12 · 2절 — 사용자 결정 11-28, 가지 `wt1128/r1125-portal`, R25-28)

- [x] HP-57 감시 비켜서기 · HP-58 env-sync deploy/apptainer(알리기만) · SE-9 단계 시각 · HP-68 장애 안내 · HP-69 update-forges 프록시 · SYNCEFF-3 · HP-61
- [x] HPO-2 · HPO-3(까닭 칸) card-entity-bind · HPO-1 · HPO-4 · HP-82(types) 어휘표 · HP-72 · HP-74 · HP-75 nginx · HP-59 리스크 조회 점검 · HP-60 ste 잡
- [x] SE-2(① ② ④) 배포 전 백업 · SE-7(① ②) SignalForge 병합 · IR-01 · 02 · 07 · 08 DocForge 옵션 · IR-03 · 04 · 05 · 06 · WD-11 문서 붙이기
- [x] WD-05 — WD-03 포털 몫(엔진 창구 읽어 대화로)과 함께, 에이전트 서버 가지 `wt1128/r1125-as` 병합 뒤 → 아래 「WD 포털 몫」 절(R25-29)
- [x] HP-82 lookup FailureTrace 목록 꼴 — 게이트웨이 OL-6(`5027225`) 뒤 · 12-01 지음(가지 `wt1201/r25-ours` — R25-31) · SE-2 ③ · P-1 은 R25-30
- [ ] HPO-3 유도 규칙(선택) — 23-U1(운영 쪽 사용자 결정) 뒤 · 관리 기준 유도는 AIDataHub 잇기가 유도 연결을 받아야(R25-28 · R25-31)
- [x] 가지 병합 · push(부른 쪽) → cae00 절차 [server-setup.md](server-setup.md) — 받기 전 게이트웨이 읽기 목록 한 줄(0 절) — `08ea1c01`(Merge wt1128/r1125-portal) · 푸시됨

## WD 포털 몫 — 에이전트 서버 · 게이트웨이가 지은 창구 · 사건을 화면까지(가지 `wt1128/wd-portal`, R25-29)

- [x] WD-03 — 엔진 `GET /delib/conversations` 당기기(공유 비밀 · 커서 · job_id 멱등 · 뿌리 잡으로 한 대화) · 사이드바 source=mcp 표지 · 거르기
- [x] WD-04 — 사이드바를 새로 고침 없이(주기 · 화면이 다시 보일 때 목록 다시 읽기) · 심의 결정문에 좌석 · 결정문 활동을 되살려 앞 턴 근거로
- [x] WD-05 — MCP 심의 대화의 '이어가기' 를 엔진 `POST /deliberate/continue` 로(새 웹 심의를 열지 않는다) · 진행 카드를 대화에 남긴다
- [x] WD-06 — 확인 카드 맨 위 요약 · 바꾸기(save_report · job · rounds) · 승인 말에 `confirm_edit` · 포털 중계
- [x] WD-13 — SSE `job_card` 그리기 · 서버 사본 meta.job_cards · 진행 조회(deliberate_status)로 끝나면 결과 링크
- [x] WD-08 — 내 엔진 잡 목록(날짜 · 글 거르기 · 더 보기) · 결정문 전문 보기 · 「이 대화에 싣기」
- [x] 업데이트 이력 · 화면 빌드 · 화면 시험
- [x] 포털 전체 회귀(여섯 조각 · 조각마다 rc — 스크래치 wd-regression-summary.txt, 붉은 둘은 고친 뒤 다시 초록)
- [x] 가지 `wt1128/wd-portal` 병합 · push(부른 쪽) → cae00 절차 [server-setup.md](server-setup.md) 3 절 — `f9d25cc2` · 푸시됨

- [x] WD-05 — WD-03 포털 몫(엔진 창구 읽어 대화로)과 함께, 에이전트 서버 가지 `wt1128/r1125-as` 병합 뒤 — 위 「WD 포털 몫」 절과 같은 줄(겹침)
- [x] HP-82 lookup FailureTrace 목록 꼴 — 위 87행과 같은 줄(겹침 — 12-01 지음, R25-31) · HPO-3 유도 규칙은 위 줄
- [x] 가지 병합 · push(부른 쪽) → cae00 절차 [server-setup.md](server-setup.md) — 받기 전 게이트웨이 읽기 목록 한 줄(0 절) — 위 84행과 같은 줄(겹침 — `08ea1c01`)

## 남은 결정 넷(사용자 결정 11-28 「권장안으로」, 가지 `wt1128/dec4`, R25-30)

- [x] HP-75 평문 막기 기본 켬(`*-mcp` · 끄기 none) · HP-72 권장 차례는 server-setup 에(기본 그대로)
- [x] SE-2 ③ — 그날 일일 덤프 · 이관 없음이면 배포 전 롤백 지점으로 다시 쓰기(`HWAX_PREDEPLOY_DUMP=fresh` 로 늘 새로)
- [x] P-1 — PC 킷 연결 설정에 `X-HWAX-Result: ref` 기본(효과는 박스 스위치 뒤)
- [x] G-1 화면 문구(가벼운 · 목적 보기 설명) — 게이트웨이 G-1 과 같은 회차로
- [x] 받은 편지함 2026-11-28 · server-setup · 업데이트 이력 · 화면 빌드 · 바뀐 갈래 시험
- [x] 포털 전체 회귀(조각마다 rc) — 여섯 조각 모두 rc 0 · 6,251 passed · 27 skipped(11-28 16:38 KST)
- [x] 가지 `wt1128/dec4` 병합 · push(부른 쪽) — `cef27f78` · 푸시됨

## 미배정 남은 것 다시 대조(12-01 — 사용자 지시 「남은 개발 또 있으면 계속 진행해」, 가지 `wt1201/r25-ours`, R25-31)

- [x] 1-1 ~ 1-3 · 1-6 · 1-8 · 2절 우리 몫 · L21-24 의 1 · 2 · 4 · 5 를 커밋 · 코드로 판정(판정표 R25-31) — 됨이 대부분, 지음 HP-82 ② 하나
- [x] HP-82 ② — `core_vocab.json` lookup.failuretrace 를 두 줄 목록으로(요청서 그대로) · `_doc` 고침 · 포털 시험(형제 게이트웨이 실제 함수로 채움 · 앞 판 게이트웨이면 붉음)
- [x] SYNCEFF-1 답 — 조각 길에 없다(AP-18 · 코드 변경 없음)
- [x] HA-14 요청서 판정 바로잡기 — 패치 · 출력 상한은 10-29(`969e723`), 남은 입력 몫 상한 값은 운영 p95 뒤
- [x] server-setup 1 절 HP-82 줄(덧씌우기의 failuretrace 사전을 걷는다) · ontology-first server-setup 7 절 4(줄 여럿)
- [x] 포털 시험 — 어휘표 22 · 전체 여섯 조각 6,403 통과 · 33 건너뜀(개발 SAML 키 없음) · 붉음 둘은 워크트리 전용(박스 파일 `infra/.env` · `infra/tls` 이 없다 — main 체크아웃에서 그 둘 통과) · 게이트웨이 전체(이 표로 — 1,396 통과 · 5 건너뜀) · 에이전트 서버 어휘표 시험(185 통과)
- [ ] 사람 결정 셋 — WD-10 대상 핀((가) 프롬프트 한 줄 + 칩 먼저 권장) · G-3(짓지 않음 권장 — stateless) · G-4(측정 판 뒤 권장)
  - [x] WD-10 (가) 지음 — 12-02 사용자 지시 「남은 개발 계속」 아래 권장안으로(R25-32): 포털 대상 칩 · 찾기 · 채우기 창구 · 발화 meta.target, 에이전트 서버 이 턴 안내 · G-3 · G-4 는 권장안대로 할 일 없음
- [ ] 앞 조건 대기 — HPO-3 유도(23-U1) · A-2 · B-2 의 에이전트 서버 · 게이트웨이 설명(운영 측정 판) · HA-14 입력 상한 값(운영 p95) · ER-06(ODB 허브 OH-01 · 02) · WD-01 나머지 셋(다른 갈래 delib_refs · P2 측정)
- [x] 받은 편지함 — 다음 글에 HP-82 ② 한 줄(같은 판으로 받는다 · 덧씌우기의 failuretrace 줄을 걷는다)과 HA-14 · SYNCEFF-1 답(부른 쪽이 싣는다) — HP-82 ② 는 12-01 글 1-12 에 이미 실렸다, 답 둘은 12-04 글 5절
