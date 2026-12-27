#!/usr/bin/env bash
# PackageForge(기본)나 이름을 준 앱(아래 case)을 처음 가져오거나 main의 검증된 전진 갱신 후 앱에 Drive 전환을 맡긴다.
set -euo pipefail
app="${1:-PackageForge}"
case "$app" in
  PackageForge)      on=PACKAGEFORGE_ENABLED;      key=PF_DIR;  url="${PF_GIT_URL:-}" ;;
  InterconnectForge) on=INTERCONNECTFORGE_ENABLED; key=ICF_DIR; url="${ICF_GIT_URL:-}" ;;
  MagneticsForge)    on=MAGNETICSFORGE_ENABLED;    key=MF_DIR;  url="${MF_GIT_URL:-}" ;;
  DropForge)         on=DROPFORGE_ENABLED;         key=DF_DIR;  url="${DF_GIT_URL:-}" ;;
  PCBForge)          on=PCBFORGE_ENABLED;          key=PCB_DIR; url="${PCB_GIT_URL:-}" ;;
  BatteryForge)      on=BATTERYFORGE_ENABLED;      key=BTF_DIR; url="${BTF_GIT_URL:-}" ;;
  ComputerForge)     on=COMPUTERFORGE_ENABLED;     key=CPF_DIR; url="${CPF_GIT_URL:-}" ;;
  ThermalForge)      on=THERMALFORGE_ENABLED;      key=TF_DIR;  url="${TF_GIT_URL:-}" ;;
  *) echo "모르는 앱입니다: $app" >&2; exit 2 ;;
esac
[ "${NO_RESTART:-0}" != 1 ] || exit 0
export HWAX_PORTAL_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
# 켜고 끄기와 앱 폴더 — 환경 > infra/.env > 기본(켬 · 형제 폴더). services.py 와 같은 차례라야 깐 자리와 다시 살리는 자리가 같다.
val() {
  if [ -n "${!1:-}" ] || [ ! -e "$HWAX_PORTAL_DIR/infra/.env" ]; then printf '%s' "${!1:-}"; return; fi
  py="$HWAX_PORTAL_DIR/backend/.venv/bin/python"; [ -x "$py" ] || py=python3       # services.sh 와 같은 파이썬(PyYAML)
  "$py" - "$HWAX_PORTAL_DIR/infra/scripts" "$1" <<'PY'
import sys; sys.path.insert(0, sys.argv[1])
import services; print(services._infra_value(sys.argv[2]) or "")
PY
}
state="$(val "$on")" && repo="$(val "$key")" || { echo "infra/.env 를 읽지 못해 $app 의 켜고 끄기 · 폴더를 알 수 없습니다." >&2; exit 3; }
[ "$state" != 0 ] || { echo "$app — 운영 노드에서 돈다($on=0)."; exit 0; }
repo="${repo:-$(dirname "$HWAX_PORTAL_DIR")/$app}"
url="${url:-https://github.com/squall321/$app.git}"
export GIT_TERMINAL_PROMPT=0
mkdir -p "$(dirname "$repo")"
exec 8>"$repo.update.lock"
flock -n 8 || { echo "$app 갱신이 진행 중입니다." >&2; exit 1; }
if [ ! -e "$repo/.git" ]; then
  git clone --single-branch --branch main -- "$url" "$repo" || exit 3
fi
cd "$repo"
# 운영자가 수정한 브랜치와 파일은 덮어쓰지 않는다.
# Git은 기본적으로 무시 목록에 있는 파일도 병합 중 덮어쓸 수 있다.
check_data_path() {
  local tracked
  tracked="$(git ls-tree --name-only "$1" -- .data)" || return 1
  [ -z "$tracked" ] || { echo "$app 운영 데이터 경로가 Git에 포함돼 갱신을 중단합니다." >&2; return 1; }
}
if ! { [ "$(git branch --show-current)" = main ] &&
       git diff --quiet HEAD -- &&
       git fetch --quiet origin refs/heads/main &&
       check_data_path HEAD && check_data_path FETCH_HEAD &&
       git merge --ff-only --no-overwrite-ignore FETCH_HEAD &&
       [ "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" ]; }; then
  echo "$app main의 원격 접근 권한, 로컬 변경 및 분기 여부를 확인하세요." >&2
  exit 3
fi
bash deploy/hwax/update.sh 8>&-
