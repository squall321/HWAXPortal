# 토큰 절감 — 체크리스트

계획 · 검토는 [PLAN.md](PLAN.md), 결정은 [context-notes.md](context-notes.md).

## T0. 검토(dev — 11-02)
- [x] 설계안 v1.0 의 코드 주장 확인 · 항목별 판정 · 셈(TS-1 · TS-2)
- [x] 사용자 결정 — 작은 코드 셋 지금 · 서버 엔진을 기본 길로 · P4b · P2 는 측정 뒤(TS-5, 11-02)
- [ ] cae00 측정(받은 편지함 Q13) — via=pat 도구별 호출 · chars · 상태 묻기 비율 · 보기별 연결

## T1. 오늘 — PC 설정(사용자)
- [x] P1 `X-HWAX-View` 머리(권장 시작 `bundle:expert,report,knowledge` 또는 `portal`) · `list_tool_apps` 로 확인 — PC 마다 할 일이 없어졌다(12-04): 등록 배치 연결(`portal` 머리)은 보기를 안 고르면 「보고서 · 지식」 묶음이 기본(TS-22). 남은 것은 머리가 생기기 전 배치로 등록한 PC 의 다시 등록뿐
- [x] PC CLAUDE.md 습관(상태 고리 금지 · search_tools detail 없이 · list_agents compact · risk_next_step 부터) — PC 에 깔 것 없음(12-04 대조): 넷 모두 게이트웨이 서버 지침이 연결마다 싣는다 — 1번(`detail` 은 필요할 때만) · 7번(`compact=true`) · 11번(`risk_next_step` 부터) · 13번(`wait_s` 로 한 번 · 고리 금지)

- [x] TS-21 역할별 묶음 보기 — cae00 목록 받기(사용자가 `tool-inventory.py` 를 cae00 에서 돌려 붙여 온다) → 역할 묶음 설계(디지털 워커 · 보고서 · 지식 · 그 밖의 역할) → 등록 배치 연결(`portal` 머리)인데 보기를 안 고른 사람의 기본을 묶음으로 → 시험 · 반대 검토
- [x] TS-22 역할 묶음 짓기(사용자 결정 12-04 — context-notes TS-22) — 게이트웨이 `ab590b6` · 에이전트 서버 `8533774` · 포털(이 판), 남은 것 cae00 확인(받은 편지함 12-04 §4)
  - [x] 게이트웨이 — 영역 `ecad` · `test` · 미분류 앱 다섯 · `roles` 일곱(default 보고서 · 지식) · 포털 연결인데 보기 없음 → 기본 묶음(`GATEWAY_PORTAL_DEFAULT_VIEW`) · 형제 읽기 · `/tools-map` roles · default_view · 시험 · README
  - [x] 포털 — 보기 화면에 역할 단추 · 기본 표시 · 권한 안 수(형제 읽기 포함) · 시험 · 빌드
  - [x] `tool-inventory.py` 에 역할 절 · 업데이트 이력 · cae00 받은 편지함 · dev 게이트웨이 재기동
  - [x] 반대 검토(12-04 — TS-23): MED 셋 · LOW 여섯 모두 고침 — 게이트웨이 `fb2a186` · `43c73aa`, 포털 저장 묶음 옮기기 · 역할 수(다음 커밋)

## T2. 작은 코드(S)
- [x] 에이전트 서버 — `deliberate_status(wait_s, brief)` — `aadd591`(11-02, dev 반영)
- [x] 에이전트 서버 — `deliberate_result(view="summary")` 골라 쓰기(기본 full) — `aadd591` · 루틴 쪽 view 버림은 게이트웨이 `95fdbe9`
- [x] 게이트웨이 — `search_tools` 촘촘한 JSON(소비처가 모두 JSON 으로 읽어 기본으로) · `detail=true` 상한 25,000자 — `6dc4abc`(11-02, dev 반영)
- [x] 안내 글 — 게이트웨이 서버 지침 13번(`6dc4abc`) · 워크플로 다섯의 설명(`6327d0fb`). 등록 배치는 안내 글을 깔지 않아 손대지 않음

## T3. 중간(M) — 측정 뒤
- [ ] P2 `{tool, args}` 근거 — 확인된 읽기 울타리 · 사람 없으면 막기 · 봉인 · 기준일 · 출처 표지
- [ ] P4b 머리로 고르는 결과 줄이기 + `result_get` — 따로 쓰는 저장소 · 사람에 묶은 손잡이 · content + structuredContent · 검증 근거엔 전체
      — 꼴은 2판 B 로 지어져 있다(게이트웨이 `57212f4` · `c43382b` — TS-7 · TS-9, 기본 꺼짐). 남은 것은 켤지 · 문턱(TS-17 재측정 · Q13 — TS-18)

## T4. 나중 — 12-01 코드로 다시 가름(TS-18 ~ TS-20)
- [x] (a) 역할별 한도 · 공용 GLM 우선순위 관문 — 에이전트 서버 `llm_gate.py`(`LLM_GATE` off · shadow · on, 기본 off · `/health` `llm_gate`) · 포털 update-all 3.5g ○ · env 킷 —
      가지 `wt1201/ts-t4`(에이전트 서버 `c2d94cb` · 포털 `3b73bdc7`, 합치기 전 — TS-18)
- [x] (a) R1 결과 요약 — 요약 길(D `llm_transform(ref)` · B `result_ask` — 에이전트 `b0fd922` · 게이트웨이 `57212f4`)이 결과 손잡이에 기대던 것을 `llm_transform(call={tool, args})`
      로 P4b 없이 서게 · 원문 손잡이 `original{kind, ref | tool · args, chars, sha256}` · 숫자는 코드 대조 — 가지 `wt1201/ts-t4` 에이전트 서버 `bda6b3a`(`TRANSFORM_ENABLED` 아래, TS-19)
- [x] (b) R2 근거 묶음 — 짓지 않음: Claude 쪽은 A 위임 · B 인용(`b0fd922` · `57212f4`), 심의 쪽은 엔진 `evidence_prepass` · 근거 참조 DL-01(`delib_refs.py`), 남는 일반 꼴은
      P2(T3 — 측정 뒤) · 엔진 근거 계약 「미리 자르지 마라」 와 어긋남(TS-19)
- [x] (b) R4 절 초안 — 2판 C `draft_section`(에이전트 `b0fd922` · OF-4 `b8de57b`)
- [x] (b) P7 md → docx — PC 키트 변환기(포털 `0afddd9e`) · `kit_get`(게이트웨이 `13c20c8`) · WDA 마크다운 입구(`report_ingest` 가 .md — WDA `8007bad`). WDA 세션에 보낼 것 없음
- [ ] (b)+(c) P6 · R3 인사이트 원장 — 포털 몫은 과제 인사이트 그래프 M2 ~ M4(`e53bbf92` · 게이트웨이 `b9fcd00` · 엔진 `fe2629a` · `f269f28` — 카드는 코드 · 사람 확인).
      허브 셋 SP 스키마는 SP 몫 — 요청서 초안 [sp-insight-request.md](sp-insight-request.md)(보내는 것은 사용자 · Q17 과 함께 — 그 팀이 받겠다고 할 때만, 11-02 결정)
- [ ] (d) P8 큰 결과 서버 집계 — 묻는 꼴은 B `result_ask` · D 로 있다. 결정적 집계(손잡이 원문 거르기 · 세기)는 B 를 다시 켠 뒤 Q13 의 큰 결과 꼴을 보고 정한다
- [ ] 리스크 심사 루틴 — 토큰 몫은 TS-5(리스크 잡 GLM 서버 러너)로 풀림. 루틴의 '확인된 읽기만' 울타리를 열지는 사용자 결정(짓지 않음)
- [ ] (e) §4.5 Claude Code 를 GLM 으로 — 사용자 PC 의 선택 · 도구 사용 품질을 따로 잰다
- [ ] 관문 켜기(cae00 · 사람) — `LLM_GATE=shadow` → `/health` `llm_gate` 의 역할별 peak · would_wait → `LLM_GATE_LIMITS`(offload · card_review 먼저) → on.
      shadow 를 기본으로 할지는 사용자 결정(MM-16 꼴 — TS-18)

## 2판 — 서버 Qwen · GLM 에 일 맡기기(TS-6 · [offload-v2.md](offload-v2.md))
- [x] 계약 문서(A ~ E · 스위치 · 리포 사이 창구)
- [x] 에이전트 서버 — A 위임 잡(`DELEGATE_ENABLED`) · C `draft_section`(`DRAFT_ENABLED`) · D `llm_transform`(`TRANSFORM_ENABLED`) · 묻기 창구 `/llm/ask_over_text`
- [x] 게이트웨이 — B 결과 손잡이(`GATEWAY_RESULT_REFS` + `X-HWAX-Result: ref`) · `result_get` · `result_ask` · 내부 ref 창구 · `/health` 표지
- [x] 포털 — E 설정 배치 선택 칸 · Claude Code 명령 둘 · CLAUDE.md 규칙 묶음 · 박스 꺼짐 표시 · update-all ○ 줄 넷 · env 킷 · 이력 — 가지 `wt1124/offload-v2`(합치기 전, TS-10 ~ TS-13)
- [ ] 포털 — Windows PC 에서 배치 실제 한 번(켬 → 다시 켬 → 끔 — 명령 둘 · CLAUDE.md 표지 사이 · 머리 · 걷은 뒤 바이트 대조, BOM · LF 파일 · 사람 파일 같은 이름)
- [x] 서버 LLM 토큰 칸(`draft_section` · `llm_transform` · 묻기 창구 `tokens`, 게이트웨이 `result_ask` 는 그대로 넘김 — 시험만) · 테스트셋이 호출마다 더함 · 사람별 사용량 종류 `offload`(에이전트 서버 · 포털 접기 · 통계 · 화면) — 가지 `wt1124/offload-finish`(합치기 전, TS-16)
- [x] 합치기 · 리포마다 전체 회귀 · dev 에서 켜고 실제 한 번씩 · 끄면 바이트 같음 확인 — 가지 `wt1124/offload-*` 셋 리포 모두 합쳐짐(가지 지워짐) · 5차 글로 cae00 이 켜서 본 실행 64 · 판정 32(TS-17 — 아래 줄)
- [x] cae00 받은 편지함 — 켜는 법(켤지는 사람) — 5차 글(11-24) · 에이전트 서버 `b0fd922` · 게이트웨이 `c43382b`

### 2판 비교 테스트셋(TS-14 · [eval-plan.md](eval-plan.md) · `infra/offload-eval/`)
- [x] 과제 16(R · M · W · T 넷씩 — 읽기만 · 공개 리포라 스스로 찾게) · 기대 꼴 검사
- [x] 실행기 `run-eval.mjs` — check · run(섞인 차례 · 이어 하기 · 울타리 대조) · judge(눈가림 · 한 번 다시) · human(4쌍) · report(합계 · 중앙값 · 개선율 · 숫자 대조 · 서버 LLM 따로)
- [x] 시험 `backend/tests/test_offload_eval.py` — 가짜 claude · 가짜 게이트웨이, 변이 열셋 모두 붉음 — 가지 `wt1124/offload-eval`
- [x] 사용자 확인 — 결과 파일 Read 허용(README 4-3) · 판정 기준 제안(패배율 ≤ 10% · 어긋남 늘지 않음) — 권장안(TS-15)
- [x] cae00(사람) — 스위치 켜기 · check · 연기 시험 · 본 실행 64 · 판정 32 · 보고서 돌려받기 — 패배율 25% 로 기준 미달 · 다시 끔(TS-17)
- [ ] 사람 4쌍과 판정의 일치(사용자 검토)
- [x] OF-1 ~ OF-5 고침(운영 요청서 — 첨부 읽기 · 위임 깊이 · 숫자 대조 단위 · 초안 권고 · 기다리기) — 에이전트 서버 `b8de57b`(Merge wt1128/r1125-as · OF-1 `7fbf7c2` 등)
- [ ] 같은 과제로 다시 재기(cae00 — 스위치를 켜는 것은 사람)
