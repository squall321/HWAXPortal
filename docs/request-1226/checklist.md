# 할 일

계획 [PLAN.md](PLAN.md) · 결정 [context-notes.md](context-notes.md). 날짜는 KST.

## 1. StepForge — 거짓 실패

- [x] 코드에서 확인(`app/jobs.py` 의 `pump` · `_finalize` 가 요청서 말대로다 — StepForge `87716778`)하고 StepForge 세션에 넘김(12-26)
- [x] 12-28 — StepForge `d0e9cbec`(Drive `dist-20261228-092205Z`)가 고쳤다. 산출물 표에 색인이 없어 파싱 끝의 DB 잠금이 길어지던 것이다. dev 서버의 확인 일곱과 화면 열둘이 통과했다
- [ ] cae00 — 받은 뒤 바로잡는 명령을 한 번 돌린다. 운영의 로그로 까닭이 같은지 견준다(받은 편지함 2026-12-28 Q3 · Q7)
- [ ] 그 세션의 답 — 언제 들어가는지, 요청서의 `90d529ba` 가 무엇인지. 오면 받은 편지함에 받을 판을 적는다

## 2. 포털 — 일곱 스위치

- [x] `deploy-all-from-drive.sh` · `deploy-packageforge.sh` · `services.py` 가 환경 다음으로 `infra/.env` 를 읽는다. 0 이면 「운영 노드에서 돈다」 한 줄
- [x] `infra/.env.example` 에 일곱 줄(주석으로)과 설명
- [x] 시험 — `.env` 만 0 · 환경이 이긴다 · 못 읽으면 깔지 않는다
- [x] cae00 — `~/.bashrc` 의 일곱 값을 `infra/.env` 로 옮긴다(받은 편지함 2026-12-26 1절) — 회신 12-27

## 3. HWAXProd

- [ ] 저장소 자리와 파일(install · heal · backup · 타이머 · 통로 셋)을 받는다 — 사용자
- [ ] `deploy/` 에 넣고 `make-env.sh` 가 `APPTAINERENV_KOORM_MCP_READ_ROOTS` 를 남기게 한다

## 4. 운영자 정의

- [x] `he-data-arp` — 없어진 올리기 넷을 빼고 `ai_score_submit` · 가져오기 둘을 넣음
- [x] `make_*` 일곱의 이름을 받아 `writes` 에 넣는다(R26-6) — 12-28(R26-12)
- [x] 새 쓰기 도구 — DynaForge 4 · ThermalShock 2 · 정본 허브 9 · Report Archive 와 DocForge(지식 연계) · SmartTwin 3. StepForge 6 은 이미 있었다(R26-4)
- [x] `sync-he-personas.py` — 이름이 틀린 운영자만 빼고 나머지를 올린다(끝 코드 3). update-all §3 도 이어 간다
- [x] 게이트웨이 읽기 목록에 Report Archive `get_knowledge_link`(게이트웨이 `18844f5`)
- [x] 부품 앱 일곱의 운영자 — 앱마다 하나씩(R26-7 · R26-10, 사용자 결정 12-26). `he-cad-{packageforge,interconnectforge,thermalforge,magneticsforge,pcbforge,batteryforge}` · `he-sim-dropforge`
- [x] 관문과 미리보기가 부품 앱의 이름에서 접두를 떼지 않게 한다 — `native_prefix`(R26-11, 에이전트 서버도 같은 셈)
- [x] dev 에 반영하고 미리보기에서 「목록 밖 쓰기」 · 「읽기를 쓰기로」 가 0 인지 본다
- [x] 정본 허브의 `document_write` 를 confirm 으로 — 12-28(R26-12)
- [ ] cae00 — 받은 뒤 미리보기를 보고 덧씌우기에서 뺄 것을 뺀다(받은 편지함 2026-12-28 2절)
