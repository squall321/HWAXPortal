# CAD 개정 이월 · 설계 반복 — 체크리스트

## 조사 · 계약 · 요청(12-12)
- [x] 세 리포 읽기 — StepForge(이월 a87 ~ a89 · 개정 줄 · auto_changes) · DynaForge(apply_carryover_plan 판 2 · 세션 linked_cad · 연산) · pyKooCAE(KCR · DOE · KMM 레시피 ·
      KooRemapperStep · 핫스폿 후처리 · 꾸러미)
- [x] 계약 초안 v0.1 [contract.md](contract.md) — 원칙 다섯 · 계보 · 요약 · 레시피 · 판정 기억 · 사슬 · 재결속 · 변수 · 기저 · 결과 → 수정안 · 연구 · 응답 크기
- [x] 요청서 셋 — [requests/stepforge.md](requests/stepforge.md) · [requests/dynaforge.md](requests/dynaforge.md) · [requests/pykoocae.md](requests/pykoocae.md)
- [x] 보냄(12-12) — stepforge-d4 · kooremapper-4a · pykoocae-53 · smarttwinmcp-c8(PK-RL5 알림) — 네 세션 받은 함에 들어감(읽음은 회신으로 안다)

## 회신 · 계약 v1
- [x] StepForge 회신(묻는 것 여섯) — 12-12 내용 회신(묻는 것 여섯 + 둘째 글의 넷 · 꼴은 그 답대로 v1) — 덱 등록 `raw/decks/<deck_id>/` · plan_key 받음 · 요약 접기 ·
      role 열일곱 + unknown · 상황 서명 · 연산 갈래(자유 변형 안 함) · 기저 다섯 점 · 수정안 씨앗 여섯 · SF-RL2 기본 켬(`STEPFORGE_CORE_LINK=off`). 묶음 넷으로
      차례 착지(① P1 ② 치수 · 피처 더하기 ③ SF-RL8 · 9 · 6 ④ SF-RL10 · 몸체 · 조립) — 착수 시기는 그쪽 사용자 결정 뒤
  - 12-15 P2 · P3 착수(D-723 · 그쪽 사용자 「진행해」 · 갈래 `feat-sfrl-p2`) — 차례 바꿈(U2 — 협력 앱이 기다리는 것부터): 물결 A(SF-RL7 ① 치수 · SF-RL9 첫 판 · SF-RL10)
    → B SF-RL8 → C SF-RL9 전부 → D SF-RL6 → E SF-RL7 ② ③ · 파트 구성을 바꾸는 큰 연산 · 착지는 A+B · C+D · E 세 번. 계약 꼴 여덟을 v1.6 에 실음(RL-D26) ·
    열린 물음 둘(§8 `valid` 다섯 점 자리 · 여러 PID 파일 단위 — 계획서와 알림 글이 다름)은 그쪽에 물음 → 같은 날 닫음(v1 합의 그대로 · 한 변수 한 파일 ·
    그쪽 계획서 고침 `5a74c3b5` — RL-D27)
  - 12-12 받음 확인(stepforge-d4) — D-717(웹 콘솔) 착지를 마친 뒤 읽고 회신. D-717 푸시 · Drive 전에 cae00 푸시 보류를 물어 「아는 보류 없음」 으로 답함(받은 편지함 ·
    커밋에 동결 · 보류 지시 없음 · 11-25 동결 해제) — 올린 뒤 dist · sha256 · .sif.hash · tip 을 받아 다음 받은 편지함 판 표에 싣는다
- [x] DynaForge 회신(묻는 것 다섯) — 12-12 내용 회신(그쪽 사용자 확인 — 다섯 + 더 정한 셋 · 변수 칸 · 바로잡음 넷) → 계약 v0.2 에 실음(RL-D14). 짓기는 「미완료 전부 + 콘솔 UX」 판 뒤
      P1 부터(파생 연산 · 이관 먼저 — C++ 변경 없음), 이름은 짓기 전에 그쪽 사용자 확인 뒤 알림
  - 12-12 받음 확인(kooremapper-4a) — 그쪽 사용자와 정한 순서: 「미완료 전부 + 콘솔 UX」 판 먼저(C++ 합침 셋 · 적대 재검토 · Drive · cae00 §1-24 — 따로 알림) →
    DF-RL 짓기. 설계 조사(묻는 것 다섯 답 초안 · 변수로 받을 칸 목록 · 계획)는 오늘부터 나란히, 답 초안은 그쪽 사용자 확인 뒤 회신 → 계약 v1. 착지 값은 지은 뒤
- [x] pyKooCAE 회신(묻는 것 넷) — 제안 답 넷(시험 수치 뒤 확정) · 평가 주인 두 세션 합의(KCR 이 연구 평가의 해석 제출 · DynaForge 는 덱 짓기 op · KPI 꼴 · 핫스폿 ·
      DF-RL6 은 전각도 자동 사슬로만) · KPI 이름 · 기준은 DynaForge auto_result kpis 와 맞춤 → 계약 v0.2
- [x] pyKooCAE PK-RL1 · PK-RL3 착지(12-12 · main `0e1ed40d` · 결정 기록 `9763b5b2`) — 시험 수치(K1 bo 가 같은 예산 lhs 보다 Branin 0.398 대 1.168 · K3 끊고 다시 띄워도
      이어짐 · K4 요약 1,020 자) · KPI 가 실제 Post v59 · v60 산출과 같음 → 계약 v1.1 에 실음(RL-D17)
- [x] 핫스폿 `frame` 칸(initial · deformed — 기본 initial) — DynaForge 동의(자세마다 도는 결과 틀은 덱 쪽으로 되돌려 냄)
- [x] pyKooCAE PK-RL4 · PK-RL6 착지(12-23 · main `d0aac490` · Pre v145 부터) — 계약 §7 · §10 에 옮김(RL-D40). 가짜 Slurm 시험만
- [x] SmartTwinMCP 회신(PK-RL5) — `study_*` 여섯 착지(12-23 · KooSlurm `698deef9` · `study_run` 은 빼기로 RL-D40)
  - 12-12 받음 확인(pykoocae-53) — 범위가 큰 새 개발이라 **그 세션 사용자에게 시작 시점 · 범위를 먼저 확인받는다** · 지금 묶음(M8 → KMM 적대 리뷰 →
    KCR 리뷰 고침 C9 → Pre v143)은 그대로 먼저. 「묻는 것」 넷 · 착지 값 · 평가 제출의 주인(kooremapper-4a 와)은 그 뒤 회신
  - 12-12 시작(pykoocae-53 — 그쪽 사용자가 직접 확인) — PK-RL1 · PK-RL3 착수 · 계획 pyKooCAE `docs/design_study_20261212/`(커밋 `5c143d43`) · 전처리 묶음과 나란히.
    「묻는 것」 넷 제안 답(시험 수치 뒤 확정) — 원장은 캠페인 폴더 아래 NFS(`study.json` + `evaluations.jsonl` 덧붙이기 + fcntl 잠금 — NFS sqlite 잠금이 미덥지 않다) ·
    bo = 가우스 과정 Matérn 5/2 + 기대 개선(제약은 실현 확률을 곱함) · cmaes · 다목적은 ParEGO 스칼라화 + 파레토 앞(EHVI 는 다음) · **배포 KCR 묶음에 scikit-learn 이
    없어 numpy · scipy 로**(RL-D5 정정) · 평가 주인은 KCR 제안(DynaForge 는 덱 짓기 op DF-RL4 · 5 · DF-RL6 은 세션 쪽 프로필 실행 — kooremapper-4a 답 대기) ·
    KPI 기준은 연구 정의의 사람 값. CLI `KooChainRun study create|ask|tell|run|status|result` · MCP 꼴은 그 CLI 그대로(PK-RL5)
- [x] 계약 v0.2(12-12) — DynaForge · pyKooCAE 회신 반영(plan_key 제안 · 파생 세션 꼴 · 연결 낱말 열하나 · 영역 덮기 재결속 · shared_nodes follow · 단위 바로잡음 ·
      대상 지목 · 일괄 덱 자리 · 한 op · 평가 주인 · 원장 · 최적화기)
- [x] 계약 v1(12-12) — StepForge 회신으로 「StepForge 확인」 자리를 모두 채움(판 이력 절)
- [x] StepForge SF-RL P1 착수(12-12 · D-720 · 갈래 `feat-sfrl-p1` · 그쪽 사용자 넷 다 추천안) — 덱 등록 REST 는 허브 도구 꼴 그대로 · 사람 · 서비스 단언(D2) · 바로잡을 셋
      (plan_key 는 빌드에 딸림 · 덱 열쇠 = 닫힘 지문 · `ready.parsed` 가 pipeline 잡을 안 셈) · 덱 자리 `decks/<deck_id>/` → 계약 v1.3(RL-D20)
  - [x] 1열 규칙(들여 쓴 `*` 줄은 자료)을 StepForge 닫힘에 맞춰 달라 — 12-12 알림 · **받음**(SF-RL1 에 넣음 — DynaForge isKeywordLine · isDataLine · namesFrom 그대로)(RL-D21)
    - [x] SF-RL1 착지 알림 뒤 게이트웨이의 `odd` 거절 걷기(시험의 들여 쓴 꼴 셋을 「옮긴다」 쪽으로 바꿈) — 12-14 StepForge `42a72dc1` · 게이트웨이 `7ad3f76`(낱말 끊기도 맞춤 · RL-D23)
  - [x] W2 이월 상태 받는 길 — **받음**: StepForge `auto_changes` 줄의 `carryover: [{deck_id, plan_key, state, review}]`(inputs 밖 · 칸 자리 · 상한은 SF-RL2 착지 때)(RL-D21)
  - [x] `ready.parsed` 고침(SF-RL2) 착지 알림 — 자동 파이프라인의 StepForge `parsed` 준비 키도 함께 산다(12-14 — 「지금 올린 STEP 으로 트리가 섰다」 · 계약 v1.4 §5)

- [x] 세 앱 착지를 계약 v1.8 에(12-22) — StepForge `a91db715` · DynaForge 12-20 판 · pyKooCAE `8553eef0` 를 코드로 읽음 · `owner` 낱말 `pykoocae` · 앞 계약 바로잡음 넷(RL-D29)
  - [x] StepForge D-725(`81013fd7`) 착지를 계약 §8 · §9 와 받은 편지함에(12-22)
  - [x] StepForge D-726 · D-727(`a991ba3c`) 착지를 계약 §4 와 받은 편지함에(12-22)(RL-D33)
  - [x] DynaForge 12-22 판(`b15ca99e` — 핫스폿 자리 null · `derived_from.by` 뺌) 착지를 계약 §1 · §9 와 받은 편지함 `2026-12-23` 에(12-23)(RL-D34)
  - [x] StepForge 의 10절점 사면체 차례(매뉴얼과 다름) — D-729(`5316f4cb`)에서 고침 · 포털이 같은 요소 시험으로 확인(12-23)(RL-D36)
  - [x] StepForge D-728(간소화 CAD 이어 짓기) · D-729 착지(12-23) — 계약 §2 · §5 · §8 · HE팀 운영자(선택 칸) · 게이트웨이 목적 묶음 `cad-simplified-follow` · 받은 편지함 `2026-12-23-stepforge`(RL-D36)
  - [x] 게이트웨이 시험 다섯(`백서` 찾기)이 dev 의 실제 설정으로 돌리면 실패하고 예제 설정이면 통과한다 — 이번 변경 전에도 같다. 시험이 박스 설정을 읽는 자리를 찾아 떼기(12-23)
    → 12-23 고침(게이트웨이 `3561ed6`) — 박스 설정에 MX 백서가 사람별 위임 앱이라 신원 없는 시험의 시야에서 빠졌다. 같은 부류 둘(옛 접두 · 시야 시험)도 함께. 두 설정 모두 실패 0
  - [x] pyKooCAE 의 같은 차례(질량 셈 `_TET10_SUB` · 거울 변환) — 그쪽이 고침(12-23 main `c04d1d39`), Pre v145 가 구워지면 편지함에(RL-D34) → 12-24 편지함 2026-12-24-preprocessor 2절 7 · 8번
  - [x] 받은 편지함 `2026-12-22` · HE팀 운영자(StepForge 쓰기 하나 · 확인 하나 · DynaForge 쓰기 셋) · `hotspot_proposals` 읽기(사용자 결정 12-18)

## 허브 몫(앱 꼴이 정해진 뒤)
- [ ] HB-RL1 파일 옮기기 도구 둘(DynaForge 세션 덱 → StepForge 덱 등록 · StepForge 이월 묶음 → DynaForge 파생 세션)
  - [x] 12-22 HB-RL1a 의 답이 파생 연산(`derive_session_from_carryover`)을 다음 부름으로 · `file_ids` 는 건너뛴 파일까지(게이트웨이 `ce869c2` · RL-D29)
  - [x] HB-RL1a StepForge → DynaForge 세션 `artifact_to_dynaforge_session`(12-12 · 사용자 「ㄱㄱ」) — 이월 묶음(plan · field · fragment · section)을
        `carryover/<열쇠>/` 한 폴더로 · 그 밖의 산출물은 items · 그 사람 명의(StepForge MCP 조각 받기 + DynaForge REST per_user) · sha256 대조 · 같은 바이트는
        건너뜀 · 다른 바이트는 하나도 안 올림 · 게이트웨이 `d680e90` · 시험 21 · 변이 열 붉음 · 전체 1,449 · dev 재기동(02:54 UTC · 지도에 있음)(RL-D13)
  - [ ] HB-RL1b DynaForge 세션 덱 → StepForge 덱 등록 `dynaforge_deck_to_step_forge`
    - [x] 지음(12-12 · 사용자 「ㄱㄱ」) — StepForge 12-12 안의 꼴(`POST /api/projects/{id}/decks` multipart · 사람 단언)로 · 주 덱 + `*INCLUDE` 닫힘을 그 사람 명의로
          받아(DynaForge REST per_user) 한 요청에 넣음 · 닫힘은 받은 바이트를 끝까지 훑음(`meta.includes` 는 앞 8MB) · 폴더 밖 · 절대 · 없음 · 변형 인클루드는 하나도
          안 넣음 · 크기 받기 전 · 받는 중 · sha256 · 받기 전 StepForge OpenAPI 로 창구 확인 · 게이트웨이 `a090ba6` · 시험 19 · 변이 스물 붉음 · 전체 1,469 · dev
          재기동(05:45 UTC · 지도에 있음 · 스모크 통과)(RL-D19)
    - [x] 닫힘을 두 앱의 정본 규칙 그대로(12-12 · 사용자 「더 해」) — DynaForge `include_closure::read` = StepForge `kfile.include_closure` 의 걸음을 세션 목록 위에서 ·
          이름 여러 장 · ` +` 이음 · 파일마다 `*END` · 1열 키워드 · 중첩도 주 덱 폴더 · `*INCLUDE_PATH` 찾기 · 다시 끌어오기 · 깊이 16 · 들여 쓴 꼴은 거절 · 게이트웨이
          `1a369f7` · 시험 30 · 변이 37 붉음 · 전체 1,480 · dev 재기동(07:35 UTC · 지도에 있음 · 스모크 통과)(RL-D20)
    - [x] StepForge SF-RL1 착지 때 경로 · 칸 이름 · 답 꼴 대조 — 경로 · 칸은 그대로, 답의 `carryover_jobs` 를 싣게 고침(게이트웨이 `7ad3f76` · RL-D23)
    - [ ] 사람 PAT 로 dev 실호출(이 세션의 HWAX 토큰이 만료 — 사용자 PAT 가 있을 때)
- [x] HB-RL2 포털 자동 파이프라인 「개정 이월」 단계(그림자 → 한 번 눌러 → 자동 · 기본 꺼짐) · 자동 파이프라인 계약 v1.2
  - [x] 자동 파이프라인 계약 v1.2(12-12) — DynaForge 준비 키 `final`(초안이면 거짓 · 칸을 비우지 않음 · 규칙이 `kooremapper_mcp.final` 로 고름) · 선택 칸 `lineage` —
        포털 코드 변경 없음(엔진이 이미 준비 키로 거름) · kooremapper-4a 에 알림(RL-D15)
  - [x] 설계(12-12) — [hb-rl2-design.md](hb-rl2-design.md) · 감시 둘(W1 덱 등록 — 새 판 전에 미리 · W2 계획 넘기기) · 스위치 `AUTO_PIPELINE_REVISION_FOLLOW` off|shadow|click|auto ·
        원장 `revision_follow` · 앱에 더 청할 창구 넷(RL-D18)
  - [x] W1 그림자 미리 지음(12-12 · 사용자 결정 「그림자만 미리 짓기」) — 포털 `revision.py` · 엔진 `_follow_tick`(따로 둔 커서 `follow:<백엔드>`) · 원장
        `revision_follow` · 창구 `GET /autopipe-api/revision-follow` · 화면 「개정 따라가기」 · 스위치 `AUTO_PIPELINE_REVISION_FOLLOW`(off 기본) · 검증기가 `links` ·
        입력 `name` 을 남김(자동 파이프라인 계약 v1.3) · 시험 15 · 변이 21 붉음(RL-D22 · AP-34)
    - [x] 덱이 여럿인 세션의 주 덱 — DynaForge `ready.main_deck` 을 읽어 그 덱을 등록(12-24 · RL-D45 · 그쪽 12-24 판부터)
    - [ ] cae00 에서 그림자로 켜 묶인 세션 수 · `main_deck_ambiguous` 수 보기(엔진 `AUTO_PIPELINE_ENABLED` 도 켜야 한다 — 박스 결정)
  - [x] 단계 짓기 — 앱 창구가 정해진 뒤(W1 · W2 모두 12-23). 정해진 것(12-12): StepForge 덱 등록 REST(사람 · 서비스 단언) · 이월 상태 `auto_changes.carryover` · DynaForge `links.step_forge` ·
        `deck_ready`(이미 있다). 남은 것: DynaForge 파생 연산 경로 · 서비스 계정 허락(파생 + **W1 덱 내려받기** — 12-12 더 청함) · 멱등 · 착지 값
  - 12-16 DynaForge 답 — 이름 확정(`derive_session_from_carryover` `POST /sessions/{id}/derive` · `session_lineage` · `deck_variants` · `promote_variant` ·
    `report_hotspots(view="contract")` — 앞 넷은 짓기 전) · 간격 목표 · 맞대기는 `deck_variants` 첫 판에(칸 꼴은 지을 때) → 계약 v1.7(RL-D28)
  - [x] 막던 것 풀림(12-22) — DynaForge 12-20 판이 파생 연산 · 멱등 · 서비스 신원의 묶인 세션 파일 읽기를 냈다 → 계약 v1.8 §5(RL-D29)
  - [x] W1 앞의 막힘 — 세션 주인을 서비스 신원으로 아는 길 · DynaForge 가 지음(12-22 main `832db514` · 12-22 판에 배포)(RL-D31)
  - [x] 주인 확인 걸음 — 받기 전과 넣기 바로 앞에 두 번 · 결과 낱말만 원장에 · 모르면 막음(12-23 · RL-D31 · RL-D37)
  - [x] 비공개 세션의 덱을 저절로 등록할지 — 사용자 결정 12-22 「비공개는 빼기」(RL-D32)
  - [x] DynaForge 주인 읽기에 공개 범위 칸 `visibility` — 지음(그쪽 `13fa4e30` · 12-22 판에 배포)(RL-D32)
  - [x] DynaForge 새 파트 접촉 칸(`added[].contacts` · `policy.new_part_contacts`) — 계약 §6(12-23). 자동 사슬은 `inherit` 를 켜지 않는다(RL-D34)
  - [x] 팀 · 부서 공개 세션을 저절로 등록할지 — 사용자 결정 12-23 「전사 공개만」(RL-D37)
  - [x] W1 실제 등록(서비스 신원 — DynaForge 내려받기 → StepForge 덱 등록 · click · auto · 기본 꺼짐)(12-23 · RL-D37)
    - [ ] 실물 확인 — cae00 에서 shadow → click 한 줄 → auto(받은 편지함 2026-12-23-revision-follow)
  - [x] W2 파생(StepForge `auto_changes.carryover` 가 done 이면 묶음을 파생 연산에 · `linked_cad` 를 늘 준다 · 재결속 geometric)(12-23 · 게이트웨이 `493d812` · `bf2a8c9` · RL-D38)
    - [ ] 실물 확인 — 묶인 세션의 덱이 등록된 과제에 다음 개정이 왔을 때(같은 편지함 5절)
- [x] HB-RL3 게이트웨이 「설계 반복」 목적 묶음 · 읽기/쓰기 판정 · 검색 낱말 · 개인 Claude 길잡이(12-23 — 셋째 조각 「설계 연구」 `e04cdae`)
  - [x] 첫 조각 — 목적 `cad-revision-carryover`「CAD 개정을 해석 모델로 이월」(set_revision → run_job carryover → carryover_report →
        artifact_to_dynaforge_session → run_operation apply_carryover_plan → get_job · 쓰기 넷은 확인) — 설계 공간 · 연구 단계는 그 도구가 서면 더한다
  - [x] 둘째 조각 — 목적 `cad-design-edit`「CAD 설계안 편집을 해석 덱에 반영」(describe_part → export_step 열기 · 짓기 → shape_op → match_parts_across →
        run_job carryover → carryover_report → 옮기기 → apply · StepForge 안내 사슬 차례 · 게이트웨이 `4af3b44` · dev 반영 — 목적 76 · 살아 있는 것 73)
- [ ] HB-RL4 CAD 수준 반복 사슬(설계안 → 이월 → 적용 → 덱 ref) — 설계 `hb-rl4-design.md` · RL-D41 · RL-D42· RL-D43(코드 끝 12-23 · dev 한 바퀴 12-24, 남은 것 cae00 실물)
  - [x] 게이트웨이 `design_candidates_to_decks`(후보 → 설계안 → 이월 → 파생 → 덱 변수) · `design_decks_evaluate`(전각도 → KPI → `study_tell`)(12-23 · `e04cdae`)
  - [x] 포털 — 설계안의 파생 세션이 공식 모델의 입력을 덮지 않게(StepForge `get_project_meta` · DynaForge `session_lineage` 로 가림)(12-23 · `60e8e4de`)
  - [x] 목적 묶음 — 새 「설계 연구」 · `design-variants` · `design-hotspot-fix` 에 새 걸음 · `study_*` 읽기/쓰기 판정 · 검색 낱말(12-23 · `e04cdae` — 검색 평가 322쌍의 순위는 그대로 · 새 4쌍 모두 맞는 목적)
  - [x] 에이전트 서버 확인 카드에 도구 둘과 `study_tick`(진행 보기는 카드 없음)(12-23 · `a5310f7`)
  - [x] dev 에서 합성 데이터로 한 바퀴 — 앱 셋의 사본을 이어 후보 셋 36초 · 스물 187초 · 연구(CAD 치수 + 덱 변수) · 고른 해 확인 · 개정 따라가기까지. 해석 제출만 흉내(12-24 · RL-D43 · 게이트웨이 `d4d8906` · `1604066`)
  - [ ] 실물은 cae00 — 등록된 실제 덱과 전각도 해석으로
  - [x] DynaForge 답 — 넣지 않은 새 파트가 있는 파생을 `draft` 로 봄(`removed_in_deck` 만이면 `final`) · `left_out` · `lineage.kind`(12-24 — 그쪽 `6ab28b8b` · 12-24 판에 배포)
    - [x] 포털이 `kind` 를 읽음 · 표의 글을 초안 / 확정으로 가름 · 새 세션이 이은 옛 초안을 흐리게(12-24 · RL-D44)
    - [x] 그 판이 Drive 에 올라 받은 편지함 2026-12-23 과 계약을 그 판으로(12-24 · `dist-20261224-074051Z` · RL-D48)
    - [x] 둘째 판(배터리 부풂 · `assemble` 접촉의 `pids`)으로 편지함을 다시(12-25 · `dist-20261224-185656Z` · RL-D48)
    - [x] 셋째 판(배터리 `phase: 2`)으로 편지함을 다시 · 다시 만들어도 남는 것 넷(12-25 · `dist-20261224-204827Z` · RL-D48)
    - [x] 넷째 판(초기 응력의 방향 · 배터리 `side` · 처음 틈 · 외압)으로 편지함을 다시 · 남는 것 셋(12-25 · `dist-20261224-221216Z` · RL-D48)
    - [x] 12-26 판(부품 조각 넣기 `place_fragment` · 덱 비교)으로 편지함을 다시 · 달라진 응답 셋이 우리 코드에 닿지 않는 것 확인(`dist-20261225-235740Z` · RL-D48)
    - [x] 12-26 저녁 판(마이그레이션 0036 · 방향 · 응력 단위 · 부착 검토)으로 편지함을 다시 · 설계 사슬이 사람을 기다리는 후보에서 멈추지 않게(게이트웨이 `616dfb5`)(`dist-20261226-083900Z` · RL-D48)
    - [x] 리스크 앱의 응력 단위 고침을 HWAXRisk main 에 합침(12-26 09:13 UTC · `55f7677`) · dev 허브가 새로 짓고 새 판으로 바꿔 띄움
    - [ ] 그 이미지를 Drive 에 올리기 — 사람 확인. 올리기 전에는 cae00 허브가 리스크 심사를 띄우지 않는다(`docs/forge-rollout/checklist.md` 의 「허브 앱 이미지 셋」)
    - [x] 새 파트의 초기 속도도 사람이 볼 것으로 — 표와 설계 사슬의 답(12-24 · RL-D48)
  - [x] 확인 길 — 다시 지은 덱이 연구가 푼 덱과 같은지 견주고, 같으면 해석을 다시 권하지 않음(12-24 · RL-D44)
  - [x] 새 파트를 빼는 결정 `suggestion.decided` — 허브 쪽 셈과 표(12-24 · 게이트웨이 `28d7f94`)
    - [x] StepForge 가 지은 판으로 한 번 이어 보기 · 「개정 이월」 목적 묶음에 `leave_out` 걸음(12-25 · `176fda66` 의 이미지로 · RL-D49)
  - [x] 클러스터 입력 길 — 게이트웨이 `artifact_to_cluster_input`(DynaForge 덱 · StepForge 모프 기저 → 클러스터 경로 · 사람 명의)(12-24 · `fc15c2d` · RL-D46)
    - [ ] 여러 파일을 한 폴더로 — SmartTwinMCP `folder` 칸(청함 12-24)이 서면 진짜 창구로 다시 이어 보기
    - [ ] cae00 — SmartTwin 사람별 위임 켜기(받은 편지함 2026-12-24-cluster-input)
  - [ ] 밖에서 지은 덱을 받는 연구 `ready_deck_kcr` 잇기(SmartTwinMCP `study_deck` 이 선 뒤 — 입력 길과 pyKooCAE v146 은 섰다)
  - [x] StepForge D-736(`fault` · 새 편집 종류와 인자)이 main 에 오르면 계약 §7 에 옮기기(12-25)
  - [x] 앞 개정을 안 따라온 덱을 저절로 넘기지 않기 — `deck_off_place` 로 멈추고 사람이 누르면 넘김(12-25 · 게이트웨이 `bb5af60` · RL-D49)
  - [x] §9 핫스폿 `deck` 을 허브가 `{step_forge_project, deck_id}` 로 채우기 — 게이트웨이 `dynaforge_hotspots_to_step_forge`(12-23 · `884d4e4` · RL-D39)
    - [ ] 실물 확인 — 등록된 덱과 그 deep 리포트로 한 번(받은 편지함 2026-12-23-postprocessor Q2)
  - [x] HB-RL3 「설계 반복」 묶음 — 새 목적 둘 `design-hotspot-fix` · `design-variants`, 이월 묶음에 파생 · 계보(게이트웨이 `ce869c2` · RL-D29)
  - [x] 핫스폿은 `elem` 이 있는 줄만 넘기기 · 없는 줄은 「자리 확인 안 됨」(RL-D30) · DynaForge 에 자리 틀을 물음(12-22 판 — DynaForge 가 자리를 비움 · 12-23 도구가 줄을 가림 RL-D39)
  - [x] 기저로 고른 최선은 그 값의 `cad_op` 설계안으로 한 번 다시 지어 확인(`nonlinearity` 는 값만이라 막는 자리가 없다 — 계약 v1.8 §8)(12-23 — 시작 인자 `confirm`)
  - [x] 섞인 연구(cad_op + deck_param)의 후보 id → 설계안 id(+ 덱 ref) 표를 허브가 쥐기(계약 v1.6 §7 — 설계안 id 는 cad_op 만이라 후보 id 와 다르다)(12-23)

## 받아들이기
dev 에서는 앱 사본과 합성 CAD · 가짜 해석으로 넷 다 통과했다(12-24 · RL-D44). 실제 데이터와 해석은 cae00 에서 본다.
- [x] E2E-1 개정 따라가기(사람 · LLM 없이 · LLM 이 보는 것 도구 3번 · 4,000자 안) — 등록 4초 · 새 세션 약 35초 · 2,878자
  - [ ] cae00 실물(받은 편지함 2026-12-23-revision-follow)
- [x] E2E-2 판정 기억 — 한 번 정한 줄은 다시 묻지 않음 · 작게 움직인 개정은 사람 손 없이 확정
  - [ ] cae00 실물
- [x] E2E-3 빠른 반복(연구 다섯 바퀴 LLM 없이) — 21초 · 후보 열 · 요약 1,061자 · 고른 해의 CAD 덱이 모프 덱과 바이트까지 같음
  - [ ] cae00 실물 — 전처리 이미지 v147 설치(로그인 노드에서 덱 짓기 · Drive 에 12-27)와 SmartTwin 사람별 위임이 먼저다(RL-D44 · RL-D46)
- [x] E2E-4 결과 → 수정안 → 설계안 → 덱 — 필릿 후보 둘 47초(리포트만 흉내)
  - [ ] cae00 실물 — 진짜 deep 리포트로
- [x] §9.1 파트 이용률 초안(01-02 · RL-D51)
- [x] §9.1 에 pyKooCAE · DynaForge · StepForge 회신을 실어 v1.9 로 굳히기(01-02)
- [x] §9.1 DynaForge 의 줄 `report_part_utilization`(01-02 · 가지 `part-utilization-0102` 의 `99256a65` · 승인 모델 묶음 다음 판에)
- [ ] §9.1 짓기 — StepForge 는 받는 쪽과 R6, pyKooCAE 는 `StudyKpi`(그쪽 사용자의 승인 뒤), DynaForge 는 전각도 리포트의 줄. 허브가 `deck` 을 채워 나르는 도구는 두 쪽이 나온 뒤(받는 도구 `utilization_proposals` · 비가 작은 줄부터 나눠 보낸다)
- [x] §9.1 허브의 도구 `dynaforge_utilization_to_step_forge`(01-02 · 게이트웨이 가지 `feat/utilization-0102` 의 `614d59b` · 전체 시험 1,844건 통과 · 두 앱이 모두 아는 판에서만 목록에 뜬다 · StepForge 는 가짜로만 봤다)
- [ ] §7 경계 값 접기 — pyKooCAE 의 정본(A350)이 서면 게이트웨이 `design_chain.py` 의 사본을 계약의 벡터로 맞춘다. StepForge · DynaForge 는 각자의 다음 판에서(RL-D54)
- [ ] §9.1 두 앱의 새 판이 나오면 실제로 한 번 잇고, 목적 묶음(`tool_purposes.json`)에 「덜어 낼 파트 찾기」 를 넣는다
- [ ] 빠진 런이 있는 연구 평가를 `unknown` 으로(pyKooCAE A349 · RL-D52) — 그쪽 사용자의 승인 뒤. 나오면 편지함 글에 고친 판을 적는다
