# PartManager 첫 설치와 확인

두 저장소를 같은 상위 폴더에 `HWAXPortal` 과 `PartManager` 로 둔다. 명령은 HWAXPortal 루트 기준이다.
포털은 타일과 로그인을 중개하고, PartManager 가 계정·권한·DB를 관리한다.
공용 dev 반영, Drive 전송과 운영 설치는 각각 승인된 시점에 진행한다.

## 1. dev 에서 배포물 만들기

두 저장소의 배포할 커밋을 확인한다. 포털 화면을 바꾼 첫 배포에는 포털 빌드도 포함한다.
PartManager 화면 둘은 `PM_BASE_PATH=/partmanager/` 로 빌드된다. 코드는 git으로, 화면과 Apptainer 이미지는 Drive로 보낸다.

```bash
./infra/scripts/build-all-to-drive.sh portal partmanager
```

앱만 다시 보낼 때는 `partmanager` 만 지정한다. 두 저장소의 상위 폴더가 다르면 빌드·배포 명령에 `PM_DIR` 로 PartManager 저장소를 지정한다.

빌드 시 PartManager의 `PM_DRIVE_REMOTE`, 셸의 `RCLONE_REMOTE`, 포털 `infra/.env` 의 `HWAX_DRIVE_REMOTE` 에 적힌 별칭 순으로 사용한다. 포털 설정이 `Demo:HWAXPortal/images` 이면 앱 배포물은 `Demo:PartManager/dist` 로 간다.

## 2. cae00 준비

포털 저장소에서 먼저 읽기 전용 사전 점검을 한다. 실패하면 원인을 해소한 뒤 다시 진행한다.

```bash
git fetch -q origin main && git show origin/main:infra/scripts/update-preflight.py | python3 -
```

1. Apptainer와 rclone, 두 저장소의 git 읽기 권한을 확인한다. PartManager 저장소는 추적 파일에 수정이 없는 `main` 을 사용한다.
2. `ss -ltn` 으로 8040과 5438을 다른 서비스가 쓰지 않는지 확인한다. 두 포트 모두 127.0.0.1 에만 연다.
3. 새 설치에서만 다음 명령으로 설정을 만든다. 기존 설정이나 데이터를 덮어쓰지 않는다.

```bash
# 두 저장소가 같은 GitHub 소유자 아래에 있는 기본 구성에서 실행한다.
(
  set -eu
  if [ ! -e ../PartManager ]; then
    origin="$(git remote get-url origin)"
    git clone --branch main "${origin%/*}/PartManager.git" ../PartManager
  fi
  test -d ../PartManager/deploy/hwax
  test -e ../PartManager/deploy/hwax/.env || \
    install -m 600 ../PartManager/deploy/hwax/.env.example ../PartManager/deploy/hwax/.env
)
```

- `SIGNUP_CODE` 는 첫 로그인 때 비밀번호를 정하는 데 쓴다. 비워 두면 처음 기동할 때 임의로 생성한다.
- 첫 계정 명단은 `$PM_DATA_DIR/app/users.yaml` 에만 둔다. 예시 계정은 자동으로 만들지 않는다. 비공개 명단을 저장소에 넣지 않는다.
- `PM_DATA_DIR` 은 저장소 밖의 지속되는 경로로 둔다. 기본은 `../partmanager-data` 이다. 앱 DB·비밀키·녹음과 전용 TF PostgreSQL 데이터를 함께 보존한다. 기존 자료 이관은 PartManager의 운영 문서에 따라 별도로 진행한다.
- `PORTAL_JWKS_URL=http://127.0.0.1:8723/.well-known/jwks.json`, `PORTAL_AUDIENCE=partmanager`, `PM_BASE_PATH=/partmanager/` 를 확인한다. 포털 백엔드 포트가 바뀌면 JWKS 주소도 맞춘다.
- `PM_DRIVE_REMOTE` 에 rclone 원격 별칭 또는 전체 경로(`Drive:PartManager/dist` 등)를 지정한다. 비워 두면 `RCLONE_REMOTE` 로 지정한 별칭을 사용한다. 포털 배포 명령은 선택한 원격을 이 변수로 전달한다.
- 앱 설정을 마쳤으면 PartManager 루트에서 `./deploy/hwax/update.sh` 한 번으로 받기·이행 리허설·기동을 진행할 수 있다. 아래 포털 일괄 배포도 같은 스크립트를 호출한다. 두 번 실행할 필요는 없다.

- 포털이 별도의 `CATALOG_PATH` 를 사용하면, 실제 카탈로그에도 새 판 `backend/config/systems.yaml` 의
  `partmanager` 항목이 있어야 한다. 이 항목은 JWT 자동 전송이 필요해 외부 링크용 `systems.local.yaml` 로는 등록할 수 없다.
  기존 카탈로그의 다른 항목은 유지한다.

## 3. 운영 업데이트

**cae00 에서만** 실행한다. [사고 기록](../gotchas.md) 3절과 [배포 안내](../cae00-deploy-guide.md)를 먼저 확인한다.
포털 자체를 포함한 첫 배포와 이후 전체 업데이트는 HWAXPortal에서 `./infra/scripts/update-all.sh` 를 사용한다.
다른 서비스의 업데이트를 함께 진행하기 어려우면 포털 저장소가 최신 main이고 사전 점검이 통과한 상태에서
`./infra/scripts/deploy-all-from-drive.sh portal partmanager` 로 두 항목만 배포할 수 있다.
포털에 새 타일과 경로가 이미 반영된 뒤 앱만 업데이트할 때는 아래 명령을 쓴다. nginx 설정도 다시 적용된다.

```bash
./infra/scripts/deploy-all-from-drive.sh partmanager
../PartManager/deploy/hwax/status.sh
```

설정이 없거나 `NO_RESTART=1` 이면 앱 배포를 건너뛴다. `git merge --ff-only` 로 최신 커밋을 받을 수 없거나 수정된 추적 파일이 있으면 배포를 보류한다.
이행 리허설이 실패하면 재기동을 강행하지 않는다. git 상태, 앱 로그, DB 백업, 배포물의 버전과 체크섬을 먼저 대조한다.

## 4. 배포 후 확인

```bash
curl -fsS http://127.0.0.1:8040/api/health
curl -fsS http://127.0.0.1:8088/partmanager/api/health
```

- 두 응답이 앱의 같은 상태를 보여 주는지 확인한다. 포털 HTML이 보이면 nginx 경로와 `routes.env` 의 끝 `/` 를 점검한다.
- `plat:partmanager` 권한이 있는 계정에 타일이 보이고, 없는 계정은 열 수 없어야 한다. 포털의 기존 전체 허가 규칙도 적용된다. PartManager 내부 권한은 그대로 유지한다.
- 포털 이메일과 일치하는 활성 계정으로 타일을 열어 홈·TF와 새로고침을 확인한다. 미등록 계정과 비활성 계정은 안내 화면을 확인한다.
- 포털 로그아웃 후 열었던 화면으로 돌아가 재인증을 확인한다. 브라우저 저장 정보는 삭제되고 이미 복사한 토큰은 만료 시점까지 유효하다. 직접 로그인은 `/partmanager/login` 에서 별도로 확인한다.
