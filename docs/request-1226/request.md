<!-- 사용자가 12-26 에 붙여 넣은 요청 원문 — 빈 줄만 정리했다 -->
# 개발 요청 — 포지 7종 운영 배포 뒤 고칠 것 4건 (2026-12-26)

포지 7종(PackageForge · InterconnectForge · ThermalForge · MagneticsForge · PCBForge · BatteryForge · DropForge)을 StepForge · DynaForge 와 같은 **운영 노드**에 올렸다. 포털 서버는 SSH 통로로 붙는다. 네 건 모두 운영 쪽에서 임시로 막거나 돌아가게 해 두었고, 원본에 넣어야 다음 업데이트에서 되돌아가지 않는다.

## 1. StepForge — 큰 CAD 가 다 저장됐는데 「실패」로 표시된다 (먼저)

**현상**

- 파트 약 2,400~3,300개짜리 STEP 의 파싱이 94~95 % 에서 `워커가 종료되지 않았다(상태 불명)` 로 끝난다.
- 12-23 부터 12-26 오전 10시 45분까지 19건이다(12-23 1건 · 12-24 3건 · 12-25 3건 · 12-26 12건).
- 뒤이은 `section_atlas` 는 18건이 끝났고 1건은 도는 중이다. 행을 세어 본 최근 11건은 트리 · 정의 · 산출물이 모두 있다. 결과가 없는 것이 아니라 표시만 틀렸다.
- 운영을 새 판으로 바꾼 뒤(12-26 10시 26분)에도 1건 났다.
- 쓰는 사람은 실패로 알고 같은 CAD 를 다시 올린다. 한 번에 8~10분씩 걸려 서버가 더 바빠진다.

**원인**

- 실패 시각마다 서버 로그에 `[jobs] 잡 태스크 실패: OperationalError: database is locked` 가 있다. 대개 그 앞 30초 안에 `클레임 실패` 가 먼저 찍힌다.
- 감시 함수 `app/jobs.py` 의 `pump` 는 진행률이 바뀔 때마다 `UPDATE jobs SET progress=…` 를 쓴다. 다른 연결이 쓰기 잠금을 30초(`busy_timeout`) 넘게 쥐면 이 한 줄이 예외를 올리고 감시가 통째로 끝난다.
- 그때 워커는 아직 돌고 있어 `proc.returncode` 가 `None` 이고, `_finalize` 가 위 문구로 실패를 적는다.
- 어느 쓰기가 30초 넘게 잠그는지는 확인하지 못했다. 파싱 끝(94~95 %) 부근이다.
- 새 판(`90d529ba`)도 이 부분은 옛 판과 한 글자도 다르지 않다.

**요청**

1. `pump` 에서 진행률 쓰기가 잠금으로 실패하면 그 줄만 건너뛰고 감시는 계속한다. 진행률은 다음 줄에서 다시 맞는다.
2. `_finalize` 에 `None` 이 오면 바로 실패로 닫지 않고 `proc.wait()` 로 끝을 기다린 뒤 종료 코드로 정한다.
3. 파싱 끝에서 30초 넘게 잡는 쓰기를 찾아 나눈다. 관계 검출에서 117초를 0.66초로 줄인 것(D-260)과 같은 방식이다.
4. 이미 잘못 표시된 잡을 바로잡는 한 번짜리 도구가 있으면 좋다. 조건은 `kind='parse'` · 위 오류 문구 · 같은 과제의 `section_atlas` 가 `done` 이다.

**확인 방법**: 다른 연결로 `BEGIN IMMEDIATE` 를 40초 쥔 채 파싱을 돌린다. 잡이 `done` 으로 끝나면 된다.

## 2. HWAXPortal — `<앱>_ENABLED` 를 `infra/.env` 에서도 읽기

- `deploy-all-from-drive.sh` 는 `PACKAGEFORGE_ENABLED` 같은 일곱 값을 프로세스 환경에서만 읽는다. 값이 없으면 포털 서버에 포지를 다시 깐다. 그러면 운영 노드로 가는 통로와 포트가 부딪힌다.
- PackageForge 는 옛 자료 폴더를 치워 두어 빈 DB 로 뜨지는 않는다.
- 지금은 포털 서버의 `~/.bashrc` 맨 위에 일곱 값을 0 으로 적어 막았다.
- **요청**: 다른 배포 옵션처럼 `infra/.env` 의 값도 읽는다. 0 이면 「운영 노드에서 돈다」 한 줄을 찍고 건너뛴다.

## 3. HWAXProd — 포지 배포 파일을 원본에 넣기

운영 노드에 손으로 만든 것이 있다. 저장소에 없어서 노드를 새로 차리면 사라진다.

| 파일 | 하는 일 |
|---|---|
| `forges/install.sh` | 앱마다 정해진 커밋을 받아 앱의 `deploy/hwax/update.sh` 로 설치 |
| `forges/heal.sh` + 타이머 | 1분마다 응답을 보고, 멈춘 앱만 다시 띄움 |
| `forges/backup.sh` + 타이머 | 1시간마다 앱 DB 와 파일을 백업 저장소로 복사(바뀐 것만 · 지우지 않음) |
| 포털 서버의 통로 3개 | 새 앱 6종 · PackageForge · 되돌아오는 로그인 확인 |

- **요청 1**: 위 파일을 `deploy/` 에 넣는다. 파일은 말하면 보낸다.
- **요청 2**: `deploy/node/make-env.sh` 가 만드는 DynaForge MCP 설정에 `APPTAINERENV_KOORM_MCP_READ_ROOTS` 한 줄을 남긴다. 12-26 판부터 이 값이 없으면 파일 경로를 받는 도구가 모든 경로를 막는데, 지금 생성기를 다시 돌리면 이 줄이 빠진다.

## 4. HWAXPortal — ARP 운영자 정의에 없어진 도구 이름이 남아 있다

- `infra/personas/he-team.json` 의 `he-data-arp` 가 `arp_upload_create` · `arp_upload_stage` · `arp_upload_register` · `arp_upload_discard` 를 적고 있다. ARP 는 이 도구를 더 내놓지 않는다.
- 이름 하나가 틀리면 `sync-he-personas.py` 가 멈춰 **다른 운영자의 갱신도 모두 막힌다**. 이번에 StepForge · DynaForge · ODB Hub 운영자 갱신이 여기서 막혔다.
- 지금은 운영 쪽 덧씌우기(`he-team.local.json`)로 고쳐 22명 모두 반영했다.
- **요청 1**: 정본을 아래처럼 고친다.
  - `writes`: `ai_score_submit` 과 `make_*` 리포트 도구 7개
  - `confirm`: `arp_simflow_import` · `arp_tarantula_import`
  - `can`: 파일 올리기 문장을 뺀다. 사람이 올리는 길은 ARP 웹 화면이다.
- **요청 2**: 새로 생긴 쓰기 도구가 `writes` · `confirm` 어디에도 없다. 맞는 쪽을 정해 넣는다.

| 운영자 | 목록에 없는 쓰기 도구 |
|---|---|
| `he-cad-stepforge` | `register_deck` · `retire_deck` · `resolve_carryover_review` · `save_design_space` · `save_modeling_recipe` · `save_proposal_rule` |
| `he-sim-dynaforge` | `auto_cancel` · `auto_submit` · `import_session_files` · `set_campaign_settings` |
| `he-calc-thermalshock` | `auto_submit` · `set_human_inputs` |
| `he-data-coreontology` · `he-doc-reportarchive` · `he-doc-docforge` | 각 9개. 미리보기의 「목록 밖 쓰기」 줄에 나온다 |

- **요청 3**: 새 포지 7종은 담당 운영자가 없다. 도구는 게이트웨이에 모두 있으니, 운영자를 둘지 정한다.
