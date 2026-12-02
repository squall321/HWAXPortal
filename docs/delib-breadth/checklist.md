# 심의 생각의 폭 — 체크리스트

계획 `PLAN.md` · 결정 `context-notes.md`. 갈래마다 가지(`wt1202/db-*`)에서 짓고 메인 세션이 차례로 합친다.

## W1 · 20만 창 몫 (HWAXAgentServer — 가지 wt1202/db-w1)
- [x] 20만 · 26만 창에서 좌석 top_k 카드와 역할이 잘리지 않음 — 엔진 예산 회계로 넘지 않음 증명(중간 창 `_mid` · 카드 12,000자 — DB-9)
- [x] 1백만 창 몫 그대로(바이트)
- [x] 조회 턴 역할 자르기를 창에서 유도

## W2 · 카드 밖 관점 (HWAXAgentServer — 가지 wt1202/db-w2)
- [x] 첫 라운드 `general` 칸 · 「[일반지식]」 표시 · 결정문에서 [무근거] 아님 · 수치 금지 유지
- [x] 일반 시각 지정석(`DELIB_GENERALIST_SEAT` 기본 켬 · `delib_opts.generalist`)
- [x] 리스크 심사 계열 제외

## W3 · 의장 해설 (HWAXAgentServer + HWAXPortal — 가지 wt1202/db-w3)
- [x] 엔진 commentary 단계 — 모델 고르기(Claude 허가 · 박스 LLM) · 입력 · 꼴 · 결정문 절 · 사건(`delib_commentary.py` · DB-5 ~ DB-7)
- [x] `DELIB_COMMENTARY` auto · llm · off · 실패 알림 · 리스크 제외
- [x] 포털 — `delib_opts` 칸(없음 — 손잡이는 박스 env 뿐) · 화면 카드 · 저장된 심의 다시 열 때도 보임(답 `meta.delib_commentary` — DB-8) · `feat:chat-claude` 설명
- [x] 시험 — 에이전트 `tests/test_delib_commentary.py` · 포털 `backend/tests/test_delib_commentary.py`
- [ ] 실제 Claude 호출로 해설 한 번(대역으로만 시험했다 — dev 반영 뒤 사람이 웹 심의 하나로 본다)

## 합치기 · dev 반영 (메인 세션)
- [x] 세 가지 합침 · 두 리포 전체 시험 · dev 재기동 · 업데이트 이력 · 편지함
