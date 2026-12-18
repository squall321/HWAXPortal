#!/usr/bin/env bash
# PackageForge를 처음 가져오거나 main의 검증된 전진 갱신 후 앱에 Drive 전환을 맡긴다.
set -euo pipefail
[[ "${NO_RESTART:-0}" != 1 && "${PACKAGEFORGE_ENABLED:-1}" != 0 ]] || exit 0
export HWAX_PORTAL_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
repo="${PF_DIR:-$(dirname "$HWAX_PORTAL_DIR")/PackageForge}"
url="${PF_GIT_URL:-https://github.com/squall321/PackageForge.git}"
export GIT_TERMINAL_PROMPT=0
mkdir -p "$(dirname "$repo")"
exec 8>"$repo.update.lock"
flock -n 8 || { echo "PackageForge 갱신이 진행 중입니다." >&2; exit 1; }
if [ ! -e "$repo/.git" ]; then
  git clone --single-branch --branch main -- "$url" "$repo" || exit 3
fi
cd "$repo"
# 운영자가 수정한 브랜치와 파일은 덮어쓰지 않는다.
# Git은 기본적으로 무시 목록에 있는 파일도 병합 중 덮어쓸 수 있다.
check_data_path() {
  local tracked
  tracked="$(git ls-tree --name-only "$1" -- .data)" || return 1
  [ -z "$tracked" ] || { echo "PackageForge 운영 데이터 경로가 Git에 포함돼 갱신을 중단합니다." >&2; return 1; }
}
if ! { [ "$(git branch --show-current)" = main ] &&
       git diff --quiet HEAD -- &&
       git fetch --quiet origin refs/heads/main &&
       check_data_path HEAD && check_data_path FETCH_HEAD &&
       git merge --ff-only --no-overwrite-ignore FETCH_HEAD &&
       [ "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" ]; }; then
  echo "PackageForge main의 원격 접근 권한, 로컬 변경 및 분기 여부를 확인하세요." >&2
  exit 3
fi
bash deploy/hwax/update.sh 8>&-
