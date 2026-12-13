# 스마트트윈 낙하 파이프라인 개선 — 할 일

> 계획 [PLAN.md](PLAN.md) · 결정 [context-notes.md](context-notes.md).

- [x] 조사 — 이미지 쓰임 · 설치 길 · 판 점검 · 끝까지 한 번 · dev E2E 가능성 · 열린 결함(SP-1)
- [x] 결함 셋 직접 확인 — F1 Drive Pre v136 덮어씀 · F2 옛 배포 스크립트 · F3 크기만 견주기
- [x] 사용자 결정 — D1 전처리 v136 · D2 dev 노드 VM 켜서 돌린다 · D3 dev 값은 세션들이 dev 전용으로 맞춘다(SP-2)
- [x] 1 포털 문서 정정 — 2026-11-12 Q15(전처리 SIF + NFS tar · 후처리 v51 · 노드 배포 길 · 확인 값) · 가이드 §1-4 · §5-1 · 2026-11-09 Q3 · Q5 에 대신함 표시
- [x] 2 KooSlurm(-de) — 노드 배포 안전 지음(가지 `feat/dropline-node-deploy` `357c7b65` · `af33570a` · `4279c9de` · `f4722b03` · `6f4ddf29`, 판 고정 동안 안 올림, 11-14):
  크기 + 시각이 같아야 같은 판(설치가 원본 시각을 고정 — 같은 크기 다른 빌드 · 옛 판 되돌림을 잡음) · `--verify-only`(아무것도 안 씀, 노드별 표, 다르면 exit 1) ·
  `--sha256` / `--sha256-sample N`(원본은 한 번만) · 원자적 교체(대상 파일시스템에 임시 → rename, 열린 옛 SIF 는 옛 inode) · 컨트롤러 사본도 같은 절차 ·
  phase3 Step 16 이 `apptainer/deploy_compute_images.sh` 를 더는 부르지 않음(파일은 gitignore 라 cae00 · icn401 의 사본은 손으로 지운다 — 받은 편지함 몫) ·
  덤으로 phase8 의 `$SCP_OPTS` 미정의 · set -e 요약 줄 · `--image` 가 --dry-run · --nodes-file 을 무시하던 것도 고침. 지역 시험 62 통과
- [ ] 2b node001 에서 `--verify-only` 실측 — dev 노드 VM 을 켜야 한다(지금 남은 메모리 31 GB, 30 GB 규칙에 걸림 — 사용자 결정) · 그쪽 사용자 승인
- [x] 5 KooSlurm(-35) — 읽기 전용 이미지 점검 `cluster/utils/image_version_check.sh`(가지 `feat/dropline-check-e2e` `de55def2` · dev 전 항목 OK) — 다음 라운드 받은 편지함에
- [x] 3 DynaForge(fd) — 가지 `dropline-1112`(`734e735` API 셋 · `8073ebb` 점검 스크립트 · 절차) — 판 고정 풀린 뒤 main · dev API 재기동 → 11-15 main 에 합침(`6d4dd78` · `c6fb1eb` · 고침 `8b49d2a`) · Drive `dist-20261115-093042Z` · cae00 은 받은 편지함 2026-11-15
- [x] 7 pyKooCAE(굽기 스크립트) · KooD3plotReader — 판 이름 산출 · `SHA256SUMS` · 포털에도 알림
      · 11-23 이름 규칙을 PLAN §3-1 에 정의(SP-4) — 별칭은 지금 고정 이름 그대로, 판 파일 · 판 해시 · `release.json` 을 곁에. 첫 적용 Pre v142 · Post v54. pyKooCAE 에 자리를 알림
      · 11-23 pyKooCAE 가 굽기 스크립트를 고침(판 해시 · `release.json` 은 Pre · Post 둘 다 그쪽이 쓴다 · 메일 sha256 · 날짜 KST, v141 · v53 산출물로 예행 — Drive 안 건드림). 남은 것 — 첫 실제 굽기(v142 · v54)를 Drive 에서 확인.
      · 11-23 Post v54 첫 실제 적용 — Drive 에서 대조 끝(판 파일 셋 · 판 해시 세 줄 · `release.json` v54 · 별칭 둘이 판 파일과 같은 바이트). 이제 별칭이 v54 라 v53 SIF 는 Drive 에 판 이름으로 남지 않는다(v53 은 tar 만 — 규칙 앞 판). Pre v142 는 아직 다른 이미지(SmartTwinSolutions · VNC)의 굽기 셋은 아직 고정 이름 — 이 규칙 밖
- [x] 4 포털 절차 씨앗 「결과 귀환 확인」(읽기만) — `docs/procedures/fixtures/drop-return-check.yaml`(포털 `1bb54c55` · 실제 응답 꼴에 맞춘 고침 `951fe9c6`, main `67fccb15` — 11-22). 씨앗 이름은 R2d 다(R2c 는 이미 축 태그 붙이기 `report-add-tags.yaml`). 예약 잡 → 잡 키 `stcx:<Slurm 잡 ID>` 로 찾은 리포트 → 종류 · 후처리 판. 실박스 확인은 8(dev E2E) · cae00
- [x] 6 귀환 매니페스트 이미지 출처(3 · 5 뒤) — KooSlurm `19eecafe` · `73475f2d`(images{} — manifest_node 의 pre · post SIF sha256 · 판 · report_node, 11-25, 12-01 대조)
- [ ] 8 해석기 없는 dev E2E — 준비 끝(KooSlurm `70774ded` · DynaForge dev 값 · e2etest), ① node001 배포까지 하고 멈춤(메모리 30 GB 밑 — 사용자 결정, SP-3).
      다음에 ② 부터 — 메모리 확보 뒤 사용자에게 다시 묻는다
      · 11-22 다시 물음 — 남은 메모리 27 GB(30 GB 규칙 아래 · 큰 몫은 사용자의 VS Code · Chrome · Ollama), 사용자가 **미룸**을 골랐다(`docs/leftovers-1121` L21-5 ③ 의 VM 줄). 사용자가 메모리를 비우고 '낙하 E2E 진행' 이라 하면 ② 부터
- [ ] 9 SmartTwinMCP — cae00 받은 편지함에 PA-16(stcx `:5013`) 확인 묻기
- [ ] 10 DynaForge 큰 판(그쪽 §1-25) 착지 뒤 — `docs/cae00-deploy-guide.md` 「잡의 오류 문구」 표 넷(구성 안 됨 · sso_401 · sso_404 · sso_400)을 새 말투로 고친다(큰 판이 서버 글 말투를 바꿨다 — 바뀐 글은 §1-25 에 실린다, DynaForge 세션 12-13 알림). 같은 판의 보안 머리 겹침은 포털 nginx 가 풀었다(`docs/access-control` D-11)
