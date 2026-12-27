#!/usr/bin/env bash
# ONLINE build host: build every service for the HWAX portal sub-path and push the artifacts to
# Google Drive, so cae00 can deploy with `deploy-all-from-drive.sh` (no build there).
# Run on a machine that CAN reach npm + Docker Hub and has pnpm + apptainer + rclone.
#
#   ./infra/scripts/build-all-to-drive.sh                 # all
#   ./infra/scripts/build-all-to-drive.sh portal mxwp     # only named
set -euo pipefail
# apptainer rootless cgroups 는 D-Bus 사용자 세션이 필요하다 — 비로그인/스크립트 셸엔 XDG_RUNTIME_DIR
# 가 비어 'couldn't create cgroup manager: rootless cgroups require a D-Bus session' 로 죽는다
# (예: SF DB dump 의 apptainer exec pg_dump). 사용자 세션 버스가 있으면 잡아준다.
: "${XDG_RUNTIME_DIR:=/run/user/$(id -u)}"; export XDG_RUNTIME_DIR
[ -S "$XDG_RUNTIME_DIR/bus" ] && export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
SELF_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PARENT="$(dirname "$SELF_REPO")"
# 못 찾으면 빈 문자열 + 성공(0)으로 끝나야 한다. `return 0` 이 없으면 for 루프 마지막
# `[ -d ]` 의 실패(1)가 함수 반환값이 되고, set -e 라 아래 대입에서 스크립트가 그 자리에서
# 죽는다 — 출력 한 글자 없이. deploy-all-from-drive.sh 에서 실제로 그 사고가 났다
# (cae00 은 레포 하나가 없어 매번 즉시 종료 → DynaForge 가 배포된 적이 없었다).
find_repo() { local v="$1" n="$2"; [ -n "$v" ] && { printf '%s' "$v"; return 0; }
  for c in "$PARENT/$n" "$HOME/Projects/$n" "$HOME/claude/$n"; do [ -d "$c" ] && { printf '%s' "$c"; return 0; }; done
  return 0; }
PORTAL_DIR="${PORTAL_DIR:-$SELF_REPO}"
MXWP_DIR="$(find_repo "${MXWP_DIR:-}" MXWhitePaper)"
HEAX_DIR="$(find_repo "${HEAX_DIR:-}" HEAXHub)"
SF_DIR="$(find_repo "${SF_DIR:-}" SignalForge)"
KOOR_DIR="$(find_repo "${KOOR_DIR:-}" KooRemapper)"
PM_DIR="$(find_repo "${PM_DIR:-}" PartManager)"
PF_DIR="$(find_repo "${PF_DIR:-}" PackageForge)"
ICF_DIR="$(find_repo "${ICF_DIR:-}" InterconnectForge)"
MF_DIR="$(find_repo "${MF_DIR:-}" MagneticsForge)"
DF_DIR="$(find_repo "${DF_DIR:-}" DropForge)"
PCB_DIR="$(find_repo "${PCB_DIR:-}" PCBForge)"
BTF_DIR="$(find_repo "${BTF_DIR:-}" BatteryForge)"
CPF_DIR="$(find_repo "${CPF_DIR:-}" ComputerForge)"
TF_DIR="$(find_repo "${TF_DIR:-}" ThermalForge)"
STE_DIR="$(find_repo "${STE_DIR:-}" SmartTwinExplorer)"
WANT="${*:-portal mxwp heax signalforge kooremapper ste partmanager packageforge interconnectforge thermalforge magneticsforge dropforge pcbforge batteryforge computerforge}"
want() { printf '%s ' "$WANT" | grep -qiw "$1"; }
hr() { printf '\n\033[1;36m── %s ───────────────────────────────────────\033[0m\n' "$*"; }

# 배포 빌드는 의존성을 **바꾸지 않는다**. 종전엔 --frozen-lockfile=false 라 package.json 과
# 락파일이 어긋나 있으면 빌드가 조용히 락파일을 고쳐 커밋되지 않은 의존성 변경이 산출물에
# 섞일 수 있었다(실제로 MXWhitePaper 의 recharts specifier 가 이 경로로 갱신됐다).
# 락파일이 있으면 --frozen-lockfile 로 고정하고, 어긋나면 빌드를 멈춰 사람이 보게 한다.
# 락파일이 아예 없는 프로젝트(pnpm-lock 을 커밋하지 않는 곳)는 멈추지 않되 경고를 남긴다.
pnpm_install() {  # $1=프로젝트 디렉터리(. 이면 현재)
  local d="${1:-.}"
  if [ -f "$d/pnpm-lock.yaml" ]; then
    pnpm --dir "$d" install --frozen-lockfile || {
      echo "✗ $d: 락파일이 package.json 과 불일치합니다." >&2
      echo "  배포 빌드에서 의존성을 임의로 바꾸지 않도록 여기서 멈춥니다." >&2
      echo "  해결: 해당 레포에서 'pnpm install' 로 락파일을 갱신·검토 후 커밋하고 다시 실행하세요." >&2
      return 1
    }
  else
    echo "  ⚠ $d: pnpm-lock.yaml 없음 — 의존성 고정 불가(해석 설치로 진행)" >&2
    pnpm --dir "$d" install
  fi
}

if want portal; then
  hr "HWAX Portal — build SPA + sif → Drive"
  ( cd "$PORTAL_DIR"
    # ⚠ `pnpm_install X && build` 로 쓰면 안 된다. && 리스트의 앞 명령 실패는 set -e 의
    # 예외라, 가드가 "여기서 멈춥니다" 를 찍고도 서브셸은 rc=0 으로 끝나고 아래
    # build.sh·images-to-drive.sh 가 그대로 돌아 옛 dist 가 Drive 로 올라간다(실측).
    # heax·signalforge 는 줄을 나눠 써서 멀쩡했다 — 이 두 블록만 && 였다.
    pnpm_install frontend
    pnpm --dir frontend build
    ./infra/scripts/build.sh                       # portal.sif + nginx.sif (skips if present)
    ./infra/scripts/images-to-drive.sh )
fi

if want mxwp && [ -n "$MXWP_DIR" ]; then
  hr "MX White Paper — build dist + bake web.sif → Drive"
  ( cd "$MXWP_DIR"
    pnpm_install .            # ⚠ && 로 잇지 않는다 — 위 portal 블록 주석 참고
    pnpm schema:gen
    VITE_BASE_PATH=/mx-white-paper/ pnpm --filter @mx/web build
    apptainer build --force infra/apptainer/web.sif infra/apptainer/web.def   # bakes dist
    ./infra/scripts/images-to-drive.sh )
fi

if want heax && [ -n "$HEAX_DIR" ]; then
  hr "HEAX Hub — build dist + app-data → Drive"
  ( cd "$HEAX_DIR"
    pnpm_install frontend
    # heax vite.config 는 VITE_BASE_PATH 를 읽는다(HEAX_BASE_PATH 아님 — 과거 이름 불일치로
    # 루트 base dist 가 배포돼 포털 서브패스에서 자산 404가 났던 원인). 둘 다 넘겨 견고하게.
    VITE_BASE_PATH=/heax-hub/ HEAX_BASE_PATH=/heax-hub/ pnpm --dir frontend build
    ./deploy/apptainer/dist-to-drive.sh
    # 앱 런타임 데이터(materialtwin 재료 DB 등) — 코드/dist엔 없는 표면. 비치명적(실패해도 계속).
    ./deploy/apptainer/appdata-to-drive.sh || echo "  ⚠ app-data 백업 생략(비치명적)"
    # 대용량 모델 가중치(voice_recorder TTS 등) — app-data tar 밖, 별도 models/ 로 증분 업로드.
    [ -f deploy/apptainer/models-to-drive.sh ] && bash deploy/apptainer/models-to-drive.sh || true )
fi

# SignalForge: dist 는 frontend.sif 에 베이크되고(별도 dist 배송 없음), DATA(postgres) 까지 함께
# 나른다. scripts/sync-to-drive.sh 가 SF 의 통합 업로드 진입점 — DB 덤프 + SIF + env 를 한 번에 Drive 로.
if want signalforge && [ -n "$SF_DIR" ]; then
  hr "SignalForge — build dist→sif + DB dump → Drive"
  ( cd "$SF_DIR"
    VITE_BASE_PATH=/signalforge/ pnpm_install frontend
    VITE_BASE_PATH=/signalforge/ pnpm --dir frontend build   # frontend.sif 가 이 dist 를 베이크
    ./scripts/build.sh                                       # SIF 6종(있으면 skip)
    ./scripts/sync-to-drive.sh )                             # DB 덤프 + SIF + env → Drive(통합)
fi

# KooRemapper(DynaForge): compat 바이너리(glibc≤2.36, debian:12 빌더) + 듀얼 프론트
# (standalone+portal) + 서비스 SIF 를 빌드하고 Drive 로 통합 업로드. dist-to-drive 가
# bin+dist+*.sif 를 tar+checksum 후 publish 한다.
if want kooremapper && [ -n "$KOOR_DIR" ]; then
  hr "KooRemapper / DynaForge — compat 바이너리 + 듀얼 프론트 + SIF → Drive"
  ( cd "$KOOR_DIR"
    bash scripts/build_linux_compat.sh              # compat 바이너리 → platform/backend/bin
    bash platform/infra/scripts/build-frontend.sh   # 듀얼 프론트(standalone + index.portal.html)
    bash platform/infra/scripts/build.sh            # 서비스 SIF(api/mcp/postgres/nginx, skip if present)
    bash platform/infra/scripts/build-cli.sh || echo "  ⚠ cli.sif 생략(비치명)"
    bash platform/infra/scripts/dist-to-drive.sh )  # bin+dist+*.sif → Drive
fi

if want partmanager; then
  if [ -n "$PM_DIR" ] && [ -f "$PM_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "PartManager — 본 화면과 TF 화면 + 앱·DB 이미지 → Drive"
    ( # 포털 설정을 소싱하지 않고 원격 별칭만 빌린다. PartManager 가 자체 경로를 정한다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$PM_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ PartManager 빌드 생략 — PartManager 리포와 deploy/hwax/build-to-drive.sh 확인(PM_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want packageforge; then
  if [ "${PACKAGEFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ PackageForge 빌드 생략 — PACKAGEFORGE_ENABLED=0"
  elif [ -n "$PF_DIR" ] && [ -f "$PF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "PackageForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$PF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ PackageForge 빌드 생략 — PackageForge 리포와 deploy/hwax/build-to-drive.sh 확인(PF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want interconnectforge; then
  if [ "${INTERCONNECTFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ InterconnectForge 빌드 생략 — INTERCONNECTFORGE_ENABLED=0"
  elif [ -n "$ICF_DIR" ] && [ -f "$ICF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "InterconnectForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$ICF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ InterconnectForge 빌드 생략 — InterconnectForge 리포와 deploy/hwax/build-to-drive.sh 확인(ICF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want magneticsforge; then
  if [ "${MAGNETICSFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ MagneticsForge 빌드 생략 — MAGNETICSFORGE_ENABLED=0"
  elif [ -n "$MF_DIR" ] && [ -f "$MF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "MagneticsForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$MF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ MagneticsForge 빌드 생략 — MagneticsForge 리포와 deploy/hwax/build-to-drive.sh 확인(MF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want dropforge; then
  if [ "${DROPFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ DropForge 빌드 생략 — DROPFORGE_ENABLED=0"
  elif [ -n "$DF_DIR" ] && [ -f "$DF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "DropForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$DF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ DropForge 빌드 생략 — DropForge 리포와 deploy/hwax/build-to-drive.sh 확인(DF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want pcbforge; then
  if [ "${PCBFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ PCBForge 빌드 생략 — PCBFORGE_ENABLED=0"
  elif [ -n "$PCB_DIR" ] && [ -f "$PCB_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "PCBForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$PCB_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ PCBForge 빌드 생략 — PCBForge 리포와 deploy/hwax/build-to-drive.sh 확인(PCB_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want batteryforge; then
  if [ "${BATTERYFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ BatteryForge 빌드 생략 — BATTERYFORGE_ENABLED=0"
  elif [ -n "$BTF_DIR" ] && [ -f "$BTF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "BatteryForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$BTF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ BatteryForge 빌드 생략 — BatteryForge 리포와 deploy/hwax/build-to-drive.sh 확인(BTF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want computerforge; then
  if [ "${COMPUTERFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ ComputerForge 빌드 생략 — COMPUTERFORGE_ENABLED=0"
  elif [ -n "$CPF_DIR" ] && [ -f "$CPF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "ComputerForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      export HWAX_PORTAL_DIR="$PORTAL_DIR"
      cd "$CPF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ ComputerForge 빌드 생략 — ComputerForge 리포와 deploy/hwax/build-to-drive.sh 확인(CPF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

if want thermalforge; then
  if [ "${THERMALFORGE_ENABLED:-}" = 0 ]; then
    echo "  ○ ThermalForge 빌드 생략 — THERMALFORGE_ENABLED=0"
  elif [ -n "$TF_DIR" ] && [ -f "$TF_DIR/deploy/hwax/build-to-drive.sh" ]; then
    hr "ThermalForge — 화면과 실행 이미지 → Drive"
    ( # 앱이 배포 경로를 정한다. 포털에서는 원격 별칭만 읽는다.
      if [ -z "${RCLONE_REMOTE:-}" ] && [ -r "$PORTAL_DIR/infra/.env" ]; then
        RCLONE_REMOTE="$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?HWAX_DRIVE_REMOTE=[[:space:]]*//p' "$PORTAL_DIR/infra/.env" |
          tail -1 | cut -s -d: -f1 | tr -d "\"'")"
        export RCLONE_REMOTE
      fi
      export PATH="$PATH:$PORTAL_DIR/infra/bin"
      cd "$TF_DIR"
      bash deploy/hwax/build-to-drive.sh )
  else
    echo "  ○ ThermalForge 빌드 생략 — ThermalForge 리포와 deploy/hwax/build-to-drive.sh 확인(TF_DIR)"
    [ "$#" = 0 ] || exit 1
  fi
fi

# ste(SmartTwinExplorer): 에어갭 헤드노드라 코드가 github 이 아니라 **Drive 스테이징**으로 간다
# (cae00 의 deploy-ste.sh 가 받는다). 종전엔 이 채널에 없어서 사람이 pack+push 를 기억해야 했고,
# 잊으면 cae00 은 낡은 스테이징을 배포하고도 초록이었다(2026-09-24 조사). pack-staging 은 clean tree
# 가 아니면 죽는다 — 반입본과 저장소가 어긋나면 나중에 추적이 안 되기 때문이고, 그 규칙은 그대로 둔다.
if want ste && [ -n "$STE_DIR" ]; then
  hr "SmartTwinExplorer(ste) — pack-staging(코드 번들+에이전트+dist) → Drive"
  ( cd "$STE_DIR"
    bash deploy/pack-staging.sh                      # var/staging: ste-code.bundle·.commit·dist tar·agent·wheel
    STE_BUNDLE_DIR="$STE_DIR/var/staging" bash deploy/push-to-drive.sh --path SmartTwinExplorer/staging )
fi

# 올렸다고 끝이 아니다 — 부분 실행(이름 지정)이나 중간 실패로 Drive 가 dev 보다 뒤처진 채
# 끝날 수 있고, 그건 cae00 에서 '옛 앱이 도는데 checksums 는 OK' 로 나타난다. 여기서 대조한다.
hr "publish 확인 — Drive 가 이 박스와 일치하는가"
bash "$SELF_REPO/infra/scripts/drive-drift.sh" || \
  echo "  ⚠ 위 항목이 아직 Drive 에 없다 — cae00 은 그만큼 옛것을 받는다"

hr "Done — AIDataHub has no build (cae00 just git pulls). Now on cae00: deploy-all-from-drive.sh"
