#!/usr/bin/env bash
# 고정한 Drive 실행본을 검증하고 정상 기동한 뒤에만 포털의 기구 검토 경로를 등록한다.
set -euo pipefail
umask 077
release=HousingForge-bd98b92d-df1745ee-portal
sha=07e7b797e6498e3e0aa7c0603e8de692f24099f1f7eee7722f3e94e7d6acd287
portal="$(cd "${HWAX_PORTAL_DIR:?}" && pwd -P)"
store="${HF_DIR:?}/.data/hwax"
port="${HF_PORTAL_PORT:-8723}"
[[ $port =~ ^[0-9]{1,5}$ && $port -gt 0 && $port -le 65535 ]] || { echo "잘못된 PORTAL_PORT" >&2; exit 1; }
mkdir -p "$store/releases"
store="$(cd "$store" && pwd -P)"
exec 8>"$store/update.lock"
flock -n 8 || { echo "HousingForge 갱신 중" >&2; exit 1; }
routes="$portal/backend/config/routes.local.env"
route="housingforge=http://127.0.0.1:8759/"
check_route() {
  python3 - "$routes" "$route" "$1" <<'PY'
from pathlib import Path
import sys
local, expected, mode = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
if local.is_symlink():
    sys.exit("routes.local.env 경로를 확인하세요.")
found = []
for path in (local.with_name("routes.env"), local):
    if path.exists():
        for line in path.read_text().splitlines():
            if line.partition("=")[0].strip().split("/")[0] == "housingforge":
                found.append(line.strip())
if found and found != [expected]:
    sys.exit("HousingForge 경로가 다른 서버로 연결되어 있어 기존 경로를 보존합니다.")
if mode == "apply" and not found:
    with local.open("a") as f:
        f.write("\n"+expected+"\n")
PY
}
check_route check
target="$store/releases/$release"
if [[ ! -d $target ]]; then
  work="$(mktemp -d "$store/.stage.XXXXXXXX")"
  trap 'rm -rf -- "$work"' EXIT
  "${RCLONE_BIN:?}" copyto "${RCLONE_REMOTE:?}:HousingForge/dist/$release/HousingForge.tar.gz" "$work/app.tar.gz"
  printf '%s  %s\n' "$sha" "$work/app.tar.gz" | sha256sum --check --quiet -
  mkdir "$work/app"
  tar --no-same-owner -xzf "$work/app.tar.gz" -C "$work/app"
  test -f "$work/app/service.py" && test -f "$work/app/python.sif" || exit 1
  mv -T "$work/app" "$target"
fi
if [[ -e "$store/portal" && ! -L "$store/portal" ]]; then echo "포털 연결 경로를 확인하세요." >&2; exit 1; fi
ln -sfnT "$portal" "$store/portal"
if [[ ! -f "$store/portal-port" || $(cat "$store/portal-port") != "$port" ]]; then
  printf '%s\n' "$port" > "$store/portal-port"
  export HWAX_RESTART_ALL=1
fi
python3 "$target/service.py" update
check_route apply
