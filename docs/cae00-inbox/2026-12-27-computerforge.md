# ComputerForge와 일곱 부품 포지의 일괄 갱신

ComputerForge 한 판에 DisplayForge, CameraForge, SpeakerForge, ActuatorForge, PowerForge, SensorForge, ShieldingForge의 소스와 발행본이 함께 들어간다. ComputerForge의 부품 포지 화면에서 일곱 부품의 출처와 ZIP을 보고 예제를 실행한다. 8746 하나만 쓰며 일곱 앱의 서버를 따로 띄우지 않는다. MCP는 없다.

| 앱 | 12월 27일 확인한 main | HTTP | 배포 폴더 |
|---|---|---|---|
| ComputerForge | `0671d17` | 8746 | `ComputerForge/dist` |

## 먼저 어느 호스트에서 실행할지 정한다

**기존 부품 앱처럼 포털 서버와 운영 노드를 나눴다면 1절을 따른다.** 포털 서버에서 전체 갱신을 실행해도 다른 호스트에서 명령을 대신 실행하지 않는다. 같은 서버에서만 돌릴 때는 2절을 따른다. 양쪽에서 동시에 띄우면 포트가 겹친다.

운영 계정이 비공개 저장소와 Drive를 모두 읽을 수 있는지 확인한다. 다음은 조회만 한다. 이번 표의 커밋은 확인 시점의 기록이다. 최신판을 받을 때는 GitHub main과 Drive에 적힌 전체 커밋이 일치해야 한다.

```bash
R="${HWAX_DRIVE_REMOTE:-ApptainerImages}"
GIT_TERMINAL_PROMPT=0 git ls-remote --exit-code https://github.com/squall321/ComputerForge.git refs/heads/main
rclone cat "${R%%:*}:ComputerForge/dist/latest/RELEASE"
```

## 1. 분리 운영

- **포털 서버**의 `infra/.env`에 기존 [부품 앱 일곱 설정](2026-12-26.md)과 함께 `COMPUTERFORGE_ENABLED=0`을 적는다. 셸 환경에 있으면 그 값이 우선한다. 이 설정이면 설치와 기동을 모두 건너뛴다.
- **운영 노드**에서 기존 설치 폴더의 상위 경로로 이동한다. Git, Apptainer, rclone, Python 3.10 이상이 필요하다. Drive 별칭이 다르면 `RCLONE_REMOTE`에 별칭만 적는다. 설치 전에 실행 중인 작업을 마치고 이 앱의 자동 복구를 멈춘다. 설치에 실패해도 자동 복구는 재개한다.
- 첫 설치나 단독 갱신은 아래 한 줄로 한다. 서버의 `forges/install.sh`에서 다른 부품 앱을 받은 후 이 단계를 한 번 실행하면 함께 받는다. 이 명령은 현재 main을 사용한다. 기존처럼 특정 판을 고정하는 설치기는 위 조회에서 확인한 전체 커밋과 표의 앞자리를 맞추고 해당 판으로 전진시킨 뒤 그 폴더에서 `CPF_STANDALONE=1 bash deploy/hwax/update.sh`를 호출한다. 두 방식을 중복 실행하지 않는다.

```bash
if [ ! -e ComputerForge ]; then git clone --single-branch --branch main https://github.com/squall321/ComputerForge.git ComputerForge; fi && bash ComputerForge/deploy/hwax/update-all.sh
```

- 노드 담당자는 기존 `forges/heal.sh`에 8746의 `/api/health`와 `deploy/hwax/start.sh`를 추가한다. `forges/backup.sh`에는 DB와 첨부 파일, `.data/runs`를 포함한다. 이 세 파일은 포털 저장소 밖에 있으며 이번 포털 변경으로 수정되지 않는다.
- **포털 경로**에는 기존 부품 앱처럼 8746 통로와 로그인 확인이 돌아갈 길이 필요하다. 통로를 확인한 뒤 포털 서버의 ComputerForge 소스 사본에서 `HWAX_PORTAL_DIR=/path/to/HWAXPortal python3 scripts/register_hwax.py`를 실행해 설정을 확인한다. 맞으면 같은 명령에 `--apply`를 붙인 뒤 정규 갱신으로 포털과 nginx에 반영한다. 서버에서 PyYAML을 쓸 수 있어야 한다. 이 작업은 해당 호스트의 타일·권한·경로 설정만 추가한다.

운영 담당자에게는 설치기·감시·백업과 통로에 8746을 추가했는지, 노드와 포털 양쪽에서 3절의 같은 판이 보이는지 확인을 요청한다.

## 2. 포털과 같은 서버에서 실행

`COMPUTERFORGE_ENABLED=1`을 `infra/.env`에 적고 정규 `infra/scripts/update-all.sh`를 실행한다. 처음 등록할 때 운영 포털에서 일부만 갱신한다면 `infra/scripts/update-forges.sh computerforge portal` 순서로 앱을 설치하고 포털이 새 타일과 권한표를 다시 읽게 한다. 기존 설치의 앱만 갱신할 때는 `infra/scripts/update-forges.sh computerforge`를 쓴다. 스위치가 비어 있으면 서버 이름만 보고 새로 설치하지 않는다. 이미 설치한 경우 전체 갱신과 운영 장비의 인자 없는 `update-forges.sh`가 함께 갱신한다. 다른 앱 이름만 직접 지정한 명령은 그 앱만 받는다.

설치 위치는 환경 변수 `CPF_DIR`, `infra/.env`의 같은 키, 포털 옆의 ComputerForge 순서다. 개발 장비에서는 **설치용 사본**을 지정한 뒤 `bash infra/scripts/deploy-packageforge.sh ComputerForge`만 사용한다. 기존 직접 실행판에서 바꿀 때는 먼저 자료를 백업하고 이전 서비스를 내린다. 기존 `runs/` 결과도 `.data/runs/`에 빠짐없이 보존한다.

## 3. 확인과 복구

```bash
curl --noproxy '*' -fsS http://127.0.0.1:8746/api/health
```

`status`는 `ok`, `release`는 Drive에서 읽은 이름과 같아야 한다. 포털에 로그인하고 ComputerForge → 부품 포지에서 일곱 ZIP과 카메라·팬·스피커 예제를 확인한다. 포털에 로그인하지 않은 요청은 401이다. 게이트웨이의 MCP 목록에는 추가하지 않는다.

설치기는 일곱 판과 내장 부품을 대조하고 DB 사본에서 실행을 검사한다. 전환 직전에 기존 DB를 백업하며 기동 실패 시 직전 프로그램이 있으면 복구한다. 실행 중인 시뮬레이션의 메모리 상태는 유지되지 않는다. 설치한 판의 출처는 `deploy/hwax/publishers.lock`과 `.data/hwax/current/publishers/`에서 확인한다. DB 복구가 필요한 경우 ComputerForge의 `docs/deploy-hwax.md`를 따른다.
