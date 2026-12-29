#!/usr/bin/env bash
# ONE-SHOT cae00 deploy — for ALL services, in one command:
#   git pull  →  auto-fill the Drive remote in each .env  →  pull the prebuilt artifact from Google
#   Drive  →  START the service.  Nothing is built here (cae00 can't reach npm / Docker Hub).
#
#   ./infra/scripts/deploy-all-from-drive.sh                 # pull + start ALL (portal mxwp heax aidh signalforge kooremapper partmanager packageforge interconnectforge thermalforge magneticsforge dropforge pcbforge batteryforge computerforge housingforge)
#   ./infra/scripts/deploy-all-from-drive.sh portal heax     # only the named ones
#   ./infra/scripts/deploy-all-from-drive.sh --remote=MyDrive # use a specific rclone remote alias
#   MXWP_DIR=~/Projects/MXWhitePaper ./infra/scripts/deploy-all-from-drive.sh   # override a repo path
#   PACKAGEFORGE_ENABLED=0 또는 1 로 PackageForge 자동 설치 여부를 지정한다(기본은 cae00·기설치·명시 요청).
#       환경이 먼저, 없으면 포털 infra/.env 를 읽는다. 0 이면 「운영 노드에서 돈다」 를 찍고 건너뛴다(이름을 대고 불러도). 아래 여섯도 같다.
#   INTERCONNECTFORGE_ENABLED 는 InterconnectForge 에, THERMALFORGE_ENABLED 는 ThermalForge 에 같은 뜻이다.
#   MAGNETICSFORGE_ENABLED 는 MagneticsForge 에 같은 뜻이다.
#   DROPFORGE_ENABLED 는 DropForge 에, BATTERYFORGE_ENABLED 는 BatteryForge 에 같은 뜻이다.
#   PCBFORGE_ENABLED 는 PCBForge 에 같은 뜻이다.
#   SF_RESTORE_DB=1 ./infra/scripts/deploy-all-from-drive.sh signalforge  # 최초 시드/갱신 시에만 DB 복원
#   AGENT_RESTART_FORCE=1 ./infra/scripts/deploy-all-from-drive.sh portal # 도는·줄 선 심의가 있어도 포털·nginx 를 재기동(구독이 전부 끊긴다)
#       기본은 그 반대다 — 심의가 있으면 포털 구획(이미지 받기·재기동)·heax 구획(SIF 받기·허브 재기동)과 nginx 재기동을 건너뛰고 ○ 로 남긴다.
#       update-all 아래(HWAX_DELIB_GATE)면 SignalForge 재기동도 도는 심의를 한 번 기다리고(HWAX_DELIB_WAIT_S), 못 끝나면 건너뛴다(10-31 A25).
#   포털 infra/.env 에 KOORM_LOCAL_PARKED=1 — 이 박스의 KooRemapper 스택이 멈춰 둔 되돌림 사본이다(DynaForge 를 운영 노드로 옮긴 박스). 코드 · Drive
#       배포물만 받고 띄우기 · 이관 · 감시와 백업 크론은 하지 않는다(○ — lib/koorm-parked.sh). 다시 쓸 때는 그 줄을 지운다(0 도 멈춤으로 읽는다).
#
# Prereqs (once): an rclone remote configured on cae00 (likely ALREADY there from another project —
# we auto-detect ApptainerImages:, else the first remote, else pass --remote=). You do NOT need to
# hand-edit any .env — this fills *_DRIVE_REMOTE / *_IMAGES_REMOTE for you. The sub-path is already
# baked into each artifact (web.sif, HEAXHub dist) / handled by AIDH_ROOT_PATH.
set -euo pipefail
# 로컬 헬스체크(127.0.0.1)는 사내망 프록시를 타면 안 된다 — 프록시가 로컬에 못 닿아 curl 000
# 이 나고 서비스를 죽은 것으로 오판한다. 바깥용 http_proxy(git·rclone)는 그대로 두고 로컬만 우회.
# 두 철자(NO_PROXY·no_proxy)를 **합쳐** 같은 값으로 둔다 — 순서를 지키고 이미 있는 항목은 다시 붙이지 않는다. 종전엔 대문자만 읽어
# 소문자를 그 값으로 덮었다 — 소문자만 둔 박스에서는 운영자의 우회 목록이 이 실행 내내(이 실행이 띄운 서비스까지) 사라졌고,
# 이 머리를 지날 때마다(update-all 은 바깥 bash → 본문 → §1 재실행 → deploy-all 로 여러 번 지난다) 루프백 셋이 앞에 또 붙었다.
# read -a 로 쪼갠다 — 따옴표 없는 for 는 `*`(전부 우회)를 현재 디렉터리의 파일 이름으로 푼다. 같은 블록이 update-all ·
# deploy-all-from-drive · update-forges 머리에 있다(리포 위치를 알기 전이라 lib 를 소싱하지 않는다) — 고치면 셋 다 고친다.
_np=""; IFS=', ' read -ra _np_parts <<<"127.0.0.1,localhost,::1,${NO_PROXY:-},${no_proxy:-}"
for _h in ${_np_parts[@]+"${_np_parts[@]}"}; do
  [ -n "$_h" ] || continue
  case ",$_np," in *",$_h,"*) ;; *) _np="${_np:+$_np,}$_h" ;; esac
done
export NO_PROXY="$_np"; export no_proxy="$_np"; unset _np _np_parts _h
# apptainer rootless cgroups 는 D-Bus 사용자 세션 필요 — 비로그인 셸에 XDG_RUNTIME_DIR 가 비면
# 'couldn't create cgroup manager' 로 죽는다. 사용자 세션 버스가 있으면 잡아준다.
: "${XDG_RUNTIME_DIR:=/run/user/$(id -u)}"; export XDG_RUNTIME_DIR
[ -S "$XDG_RUNTIME_DIR/bus" ] && export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"

# ── Repo locations (override via env). Default: siblings of this repo, then ~/Projects. ─────────
SELF_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PARENT="$(dirname "$SELF_REPO")"
find_repo() {  # $1=env-override  $2=dirname → 없으면 빈 문자열(그리고 성공으로 끝난다)
  # ⚠ 마지막에 `return 0` 이 없으면 못 찾았을 때 for 루프 마지막 `[ -d ]` 의 실패(1)가
  # 함수 반환값이 된다. 이 파일은 set -e 라, 아래 `X="$(find_repo …)"` 대입에서 스크립트가
  # 그 자리에서 죽는다 — 아직 아무것도 출력하기 전이라 화면에 한 글자도 안 남는다.
  # cae00 에서 deploy-all 이 '로그 없이 즉시 종료'되던 실제 원인이다(레포 하나만 없어도 그렇다).
  # 못 찾는 것은 정상 상황이고(그 서비스만 skip 하면 된다), 호출부가 [ -n "$X" ] 로 판정한다.
  local v="$1" name="$2"
  [ -n "$v" ] && { printf '%s' "$v"; return 0; }
  for cand in "$PARENT/$name" "$HOME/Projects/$name" "$HOME/claude/$name"; do
    [ -d "$cand" ] && { printf '%s' "$cand"; return 0; }
  done
  return 0
}
PORTAL_DIR="${PORTAL_DIR:-$SELF_REPO}"
MXWP_DIR="$(find_repo "${MXWP_DIR:-}" MXWhitePaper)"
HEAX_DIR="$(find_repo "${HEAX_DIR:-}" HEAXHub)"
AIDH_DIR="$(find_repo "${AIDH_DIR:-}" AIDataHub)"
SF_DIR="$(find_repo "${SF_DIR:-}" SignalForge)"
KOOR_DIR="$(find_repo "${KOOR_DIR:-}" KooRemapper)"
PM_DIR="$(find_repo "${PM_DIR:-}" PartManager)"
PF_DIR="${PF_DIR:-$PARENT/PackageForge}"
ICF_DIR="${ICF_DIR:-$PARENT/InterconnectForge}"
MF_DIR="${MF_DIR:-$PARENT/MagneticsForge}"
DF_DIR="${DF_DIR:-$PARENT/DropForge}"
PCB_DIR="${PCB_DIR:-$PARENT/PCBForge}"
BTF_DIR="${BTF_DIR:-$PARENT/BatteryForge}"
TF_DIR="${TF_DIR:-$PARENT/ThermalForge}"

# Pick the rclone remote ALIAS: --remote=Name, else $RCLONE_REMOTE, else auto (ApptainerImages if
# present, else the first configured remote). cae00 likely already has it (another project set it up).
REMOTE_ALIAS=""
ARGS=()
for a in "$@"; do case "$a" in --remote=*) REMOTE_ALIAS="${a#*=}";; *) ARGS+=("$a");; esac; done
set -- "${ARGS[@]+"${ARGS[@]}"}"
RCLONE_BIN="$(command -v rclone || echo "$SELF_REPO/infra/bin/rclone")"
if [ -z "$REMOTE_ALIAS" ]; then REMOTE_ALIAS="${RCLONE_REMOTE:-}"; fi
if [ -z "$REMOTE_ALIAS" ] && [ -x "$RCLONE_BIN" ]; then
  if "$RCLONE_BIN" listremotes 2>/dev/null | grep -qx "ApptainerImages:"; then
    REMOTE_ALIAS="ApptainerImages"
  else
    # `| head -1` 은 pipefail 과 같이 쓰면 안 된다 — head 가 첫 줄만 읽고 파이프를 닫으면
    # 생산자(rclone)가 SIGPIPE(rc=141)를 받고, pipefail 이 그걸 파이프라인 실패로 만들어
    # set -e 가 여기서 스크립트를 죽인다. 출력이 한 줄도 없이 즉시 끝난다(실측 rc=141).
    # cae00 에서 deploy-all 이 '아무 로그 없이' 끝나던 증상이 이것이다(remote 이름이
    # ApptainerImages 가 아니면 이 줄을 탄다). 파이프 없이 첫 줄만 뽑는다.
    REMOTE_ALIAS="$("$RCLONE_BIN" listremotes 2>/dev/null || true)"
    REMOTE_ALIAS="${REMOTE_ALIAS%%$'\n'*}"
    REMOTE_ALIAS="${REMOTE_ALIAS%:}"
  fi
fi
[ -n "$REMOTE_ALIAS" ] && printf '\033[1;36mℹ rclone remote: %s:\033[0m\n' "$REMOTE_ALIAS" \
  || printf '\033[1;33m⚠ no rclone remote detected — configure one (rclone config / copy rclone.conf) or pass --remote=NAME\033[0m\n'

# Robust git update: a plain `git pull --ff-only || true` silently leaves a repo on STALE code when
# the tree is dirty or diverged (that's how cae00 kept an old routes.env → wrong nginx routing). This
# stashes local junk and hard-resets to origin so the repo is ALWAYS current. Set NO_GIT_RESET=1 to
# only do a soft pull (and just warn if it can't fast-forward).
# ⚠ 이 함수는 항상 서브셸 ( cd "$DIR" … ) 안에서 불린다. 그래서 여기서 변수를 대입해도
# 부모 셸에는 절대 도달하지 않는다 — 실제로 GIT_STALE=1 이 그렇게 증발해 exit 3 이 죽은
# 코드였다. 표식은 파일로 남긴다(서브셸 경계를 넘는 유일한 수단).
GIT_STALE_FLAG="$(mktemp -u /tmp/.hwax-git-stale.XXXXXX)"
mark_stale() { : > "$GIT_STALE_FLAG"; }
git_update() {  # run inside the repo dir
  local branch; branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"
  # 실패 원인을 그대로 보여준다. 예전엔 2>/dev/null 로 삼키고 "(offline?)" 한 줄만 찍었는데,
  # 그 추측이 틀린 경우가 실제로 있었다 — cae00 은 github 에 정상 접속되는데도 이 줄이 떴고
  # (2026-08-19), 원인이 가려져 코드가 안 올라온 것을 한참 못 봤다. 오프라인은 여러 원인 중
  # 하나일 뿐이다: detached HEAD(branch 가 'HEAD' 가 되어 origin 에 없는 ref 를 요청),
  # origin 미설정, PAT 미입력, 프록시. 어느 쪽인지는 stderr 만이 안다.
  #
  # ⚠ 여기서 실패해도 배포는 계속한다(Drive 산출물은 받을 수 있으므로). 다만 그때는 소스가
  # 갱신되지 않는다 — 포털·HEAXHub 백엔드 코드는 SIF 에 굽지 않고 레포를 bind 하므로,
  # 이 줄이 뜨면 그날의 코드 변경은 하나도 반영되지 않는다. 그래서 크게 경고한다.
  local _fe; _fe="$(git fetch origin "$branch" --quiet 2>&1)" || {
    echo "  ✗ git fetch 실패 (branch=$branch) — 소스가 갱신되지 않는다"
    [ -n "$_fe" ] && printf '      %s\n' "$_fe" | head -5
    echo "      origin: $(git remote get-url origin 2>/dev/null || echo '(없음)')"
    echo "      → 이 상태로 진행하면 Drive 산출물(SIF·dist)만 새것이고 코드는 옛것이다."
    mark_stale
    return 0
  }
  if [ "${NO_GIT_RESET:-0}" = "1" ]; then
    git merge --ff-only "origin/$branch" 2>/dev/null \
      || echo "  ⚠ can't fast-forward (local changes/diverged) — NOT updated. Resolve, or unset NO_GIT_RESET."
  else
    local before after target _re
    before="$(git rev-parse --short HEAD 2>/dev/null)"
    target="$(git rev-parse --short "origin/$branch" 2>/dev/null)"
    git stash push -u -q -m "deploy-all auto-stash" 2>/dev/null || true
    _re="$(git reset --hard "origin/$branch" --quiet 2>&1)" || true
    after="$(git rev-parse --short HEAD 2>/dev/null)"
    # ⚠ before 와 after 만 비교하면 안 된다. reset 이 실패해도 둘이 같으므로 "up to date" 라는
    # 거짓말이 찍히고, 레포는 옛 코드인 채 배포가 계속된다 — fetch 쪽과 같은 병이었는데
    # 여기만 남아 있었다. 기준은 origin 과 같아졌는가다.
    # ⚠ target 이 비는 경우를 '정상'으로 넘기면 안 된다. origin/<branch> 를 못 읽는 상황
    # (--single-branch 클론, origin 을 config 로만 붙인 박스)은 곧 reset 이 반드시 실패하는
    # 상황이라, 하필 그때 "up to date" 거짓말이 그대로 살아난다 — 고치려던 것을 비껴갔다.
    if [ -z "$target" ]; then
      echo "  ✗ origin/$branch 를 읽을 수 없다 — 소스가 갱신되지 않았다"
      echo "      origin: $(git remote get-url origin 2>/dev/null || echo '(없음)')"
      mark_stale
    elif [ "$after" != "$target" ]; then
      echo "  ✗ git reset 실패 — HEAD($after) ≠ origin/$branch($target). 소스가 갱신되지 않았다"
      [ -n "$_re" ] && printf '      %s\n' "$_re" | head -3
      echo "      → 이 상태로 진행하면 Drive 산출물만 새것이고 코드는 옛것이다."
      mark_stale
    elif [ "$before" = "$after" ]; then
      echo "  · git: up to date ($after)"
    else
      echo "  · git: $before → $after (reset to origin/$branch)"
    fi
  fi
}

# Write KEY=<alias>:<path> into a repo's env file IF not already a non-empty value (idempotent).
set_remote() {  # $1=envfile  $2=KEY  $3=path
  local f="$1" key="$2" val="${REMOTE_ALIAS}:$3"
  [ -n "$REMOTE_ALIAS" ] || return 0
  [ -f "$f" ] || return 0
  if grep -qE "^${key}=.+" "$f" 2>/dev/null; then return 0; fi   # already set → respect it
  if grep -qE "^${key}=" "$f" 2>/dev/null; then
    sed -i "s#^${key}=.*#${key}=${val}#" "$f"
  else
    printf '\n%s=%s\n' "$key" "$val" >> "$f"
  fi
  printf '  · set %s=%s\n' "$key" "$val"
}

WANT="${*:-portal mxwp heax aidh signalforge kooremapper partmanager packageforge interconnectforge thermalforge magneticsforge dropforge pcbforge batteryforge computerforge housingforge}"
want() { printf '%s ' "$WANT" | grep -qiw "$1"; }
hr() { printf '\n\033[1;36m── %s ───────────────────────────────────────\033[0m [%s]\n' "$*" "$(date +%T)"; }   # 꼬리 시각 — SE-9(docs/request-1125)
ok() { printf '  \033[1;32m✓\033[0m %s\n' "$*"; }
# skip 은 노란 경고만 찍고 끝났고, 스크립트 마지막이 echo 라 종료코드는 늘 0 이었다.
# 그래서 update-all 의 `|| echo "⚠ deploy-all 일부 실패"` 가 실행될 수 없었다(18곳이 이걸 탄다).
#
# ⚠ 세는 자리는 파일이다. skip 은 절반이 ( cd "$DIR" … ) 서브셸 안에서 불리는데, 거기서
# 올린 변수는 부모에 절대 도달하지 않는다 — GIT_STALE 이 그렇게 증발해 exit 3 이 죽은
# 코드였던 것과 같은 부류다. 그때는 변수만 고치고 "원칙"으로 적어 뒀는데, 바로 옆의
# 이 카운터에는 적용하지 않았다. 한 줄 = 한 건으로 파일에 적는다.
# -u 가 아니라 실제로 만든다. 존재 여부가 아니라 줄 수가 신호이므로, 없으면 마지막
# 집계의 `wc -l <` 가 "No such file" 을 뱉는다 — 아무 실패도 없는 정상 배포에서.
DEPLOY_FAILED_FILE="$(mktemp /tmp/.hwax-deploy-failed.XXXXXX)"
# 정리는 trap 으로 건다. 마지막 집계에서 rm 하지만 이 파일은 set -e 로 중간에 죽을 수 있는
# 스크립트가 만드는 것이라(실제로 curl rc 로 중간사하는 경로가 있었다) 그 경로에서 그대로
# 남는다. GIT_STALE_FLAG 도 같은 이유로 함께 건다 — mktemp -u 라 없으면 rm -f 가 무해하다.
HWAX_RESTART_SKIPPED_FILE="$(mktemp)"; export HWAX_RESTART_SKIPPED_FILE
trap 'rm -f "$DEPLOY_FAILED_FILE" "$GIT_STALE_FLAG" "$HWAX_RESTART_SKIPPED_FILE"' EXIT
skip() { printf '  \033[1;33m⚠ skip:\033[0m %s\n' "$*"; printf '%s\n' "$*" >> "$DEPLOY_FAILED_FILE"; }

# 비치명 항목 — 경고는 하되 종료코드를 올리지 않는다. skip 과 같이 쓰면 "실패해도 배포는
# 진행된다"고 스스로 적어 둔 것까지 exit 4 가 되어, 호출자(update-all)가 멀쩡한 배포를
# 실패로 보고한다. 그러면 exit 4 가 아무 의미도 없어진다 — 늘 켜져 있는 경보는 경보가 아니다.
note() { printf '  \033[1;33m⚠\033[0m %s\n' "$*"; }
# 바뀌지 않은 서비스는 재기동하지 않는다 — 지문(git HEAD|아티팩트·설정)이 **마지막으로 띄운 시점**의 것과 같고 살아 있으면 생략.
# 기준을 '블록 전/후' 로 두면 update-all §1 의 git reset·§1c/1d/1e 의 .env·routes 기록·운영자 편집이 전부 블록 밖이라 안 보인다(검토 실측).
# 마지막 기동 지문은 <포털>/infra/.state/restart-fp/<서비스> 에 있고 기동이 성공한 뒤에만 적는다. HWAX_RESTART_ALL=1 이 종전 동작.
# 생략은 줄로 보이고 끝(Done)에 모아 다시 낸다. docs/update-all-skip-unchanged/.
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/change-detect.sh"
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/skip-ledger.sh"    # ○ 장부 — update-all 이 물려준 HWAX_SKIP_LEDGER 가 있으면 같은 파일에 적는다(단독 실행이면 화면에만)
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/delib-busy.sh"     # 도는·줄 선 심의가 있으면 포털·nginx·허브를 내리지 않는다(아래 _delib_hold)
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/koorm-busy.sh"     # 도는 DynaForge 로컬 작업이 있으면 KooRemapper 스택을 내리지 않는다(아래 KooRemapper 구역)
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/heax-frozen.sh"    # 동결한 허브 앱 SIF(infra/.env HEAX_FROZEN_SIFS)를 Drive 받기가 덮지 않게(아래 heax 구역)
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/koorm-parked.sh"   # 멈춰 둔 KooRemapper 되돌림 사본(infra/.env KOORM_LOCAL_PARKED)은 띄우지 않는다(아래 KooRemapper 구역)
HWAX_RESTART_STATE_DIR="${HWAX_RESTART_STATE_DIR:-$PORTAL_DIR/infra/.state/restart-fp}"; export HWAX_RESTART_STATE_DIR
_fp_git() { printf '%s|' "$(git rev-parse HEAD 2>/dev/null || echo nogit)"; }   # 서브셸 안에서: 지문 앞에 git HEAD
# .env 값 하나 — **정본 규칙**(update-all `_envfile_value` · services.py `_infra_value` · ste-doctor `envv` 와 글자 단위로 같다):
#   `export KEY=` 허용, 공백 뒤 `#` 이후 제거, 양끝 공백 제거, 따옴표(" ')·CR 제거, 마지막 활성 줄이 이긴다.
# 한 파일 안에서 표현을 따로 쓰면 두 자리가 다른 값을 읽는다 — HTTP_PORT="8088" 에서 포털 블록은 8088, nginx 블록은 `"8088"` 을
# 읽어 매 회 ✗ + skip + exit 4 였다(4라운드). 홑따옴표·인라인 주석에서도 같은 일이 난다(5라운드) → 넷이 이 함수를 쓴다.
_envv() {  # $1=파일 $2=키
  sed -n -E "s/^[[:space:]]*(export[[:space:]]+)?$2=//p" "$1" 2>/dev/null | tail -1 \
    | LC_ALL=C sed -E 's/[[:space:]]+#.*$//; s/^[[:space:]]+//; s/[[:space:]]+$//' | LC_ALL=C tr -d '"'"'"'\r'
}

_ngfp() {  # nginx 가 실제로 읽는 것 — conf 와 conf 가 경로로만 가리키는 인증서·키(내용이 바뀌어도 conf 는 한 글자 안 바뀐다)
  local c k; c="$(_envv "$PORTAL_DIR/infra/.env" TLS_CERT_PATH)"; k="$(_envv "$PORTAL_DIR/infra/.env" TLS_KEY_PATH)"
  hwax_fp "$PORTAL_DIR/infra/nginx/hwax.conf" "$PORTAL_DIR/${c:-infra/tls/hwax.crt}" "$PORTAL_DIR/${k:-infra/tls/hwax.key}"
}

# 도는·줄 선 심의가 있으면 포털·nginx 를 내리지 않는다(lib/delib-busy.sh) — update-all §4·§5 가 에이전트 서버에 하는 것과 같은 보호다.
# 웹 심의도 리스크 패널도 nginx → 포털 릴레이를 거쳐 에이전트 서버의 스트림을 구독한다. 둘 중 하나만 내려가도 구독이 전부 끊긴다 —
# 리스크 잡은 engine_stream_cut 으로 멈춰 사람이 재개해야 하고, 엔진은 끊긴 심의를 끝까지 돌리지만 그 결과는 원장에 못 들어가
# 패널을 처음부터 다시 돌린다. 에이전트 서버만 보호하던 동안에는 포털 커밋이 하나라도 있는 update-all 이 이 일을 했다(포털 지문의
# 맨 앞이 git HEAD 다). 그러고 나서 §4 는 구독자를 이미 잃은 심의를 보고 '재기동하면 전부 끊긴다' 며 에이전트 서버를 건너뛰었다.
#   _delib_hold <살아 있는지 볼 url> <장부 이름> <미뤄서 생기는 일> [내리면 생기는 일]   0 = 미뤘다(○ 를 찍고 장부에 적었다) · 1 = 그대로 진행한다.
#   넷째 인자가 없으면 포털·nginx 의 사유(구독이 끊긴다)를 쓴다. 허브는 다르다 — 리스크 앱이 같이 내려가 패널이 restart 로 닫힌다.
#   그 url 이 답하지 않으면 끊을 구독이 없다 — 그대로 띄운다. 심의 수를 모를 때(2·4)도 미루지 않는다(죽은·옛 서버를 영영 못 올린다).
#   강행은 AGENT_RESTART_FORCE=1 — 에이전트 서버 쪽과 같은 손잡이다. NO_RESTART=1(내리지 않고 띄우기만 한다)이면 끊을 것이 없어 묻지 않는다.
_delib_hold() {
  local _b _rc=0
  local _why="${4:-내리면 웹 심의와 리스크 패널의 구독이 전부 끊긴다(리스크 잡은 engine_stream_cut 으로 멈춰 사람이 재개해야 한다).}"
  [ "${RESTART:-0}" = 1 ] && return 1
  hwax_alive "$1" || return 1
  _b="$(hwax_delib_busy http://127.0.0.1:9009/health)" || _rc=$?
  [ "$_rc" = 0 ] || return 1
  hwax_skip "$2" "심의 ${_b% *}건 진행 중, ${_b#* }건 대기 — $_why $3" "심의가 끝난 뒤 update-all 을 다시 돌린다 · 지금 강행하려면 AGENT_RESTART_FORCE=1 을 주고 재실행"
  return 0
}

# 자동 파이프라인 박자 기다림(HWAXPortal docs/auto-pipeline AP-26) — 포털을 **내리기 직전**(_stop 안 — 재기동이 정해진 뒤에만)에 엔진의 새 박자를
# 멈추고 도는 박자(제출 기록 · RA 게시)가 실행 하나를 끝낸 자리에서 접히기를 기다린다. 해석 잡은 앱 쪽에서 계속 돌고 다시 뜬 포털이 같은 원장으로
# 이어서 묻는다 — 실행이 끝나기를 기다리지 않는다(몇 시간짜리다). 기다림은 관문이 아니다 — 무엇이 와도 포털은 내린다. 멈춤은 포털 메모리라
# 다시 뜨면 풀리고, 못 띄워도 ttl 뒤에 풀린다. 시크릿은 argv 에 싣지 않는다(curl -K -).
#   HWAX_AUTOPIPE_WAIT_S=300   도는 박자를 기다리는 상한(초, 최대 1800). 0 이면 멈춤만 세우고 기다리지 않는다.
#   _autopipe_quiesce <포털 health 주소> — 창구 주소는 그 주소의 /health 를 바꿔 짓는다(시험이 health 주소 하나만 바꿔 끼운다).
_autopipe_quiesce() {
  local _tok _w _ttl _out _code _sum _rc=0 _base="${1%/health}"
  hwax_alive "$1" || return 0                                     # 떠 있지 않으면 접을 박자도 없다
  _w="${HWAX_AUTOPIPE_WAIT_S:-300}"; case "$_w" in ''|*[!0-9]*) _w=300 ;; esac; [ "$_w" -le 1800 ] || _w=1800
  _ttl=$((_w + 900)); [ "$_ttl" -le 3600 ] || _ttl=3600
  _tok="$(_envv backend/.env GATEWAY_SHARED_TOKEN)"
  if [ -z "$_tok" ]; then        # 설정 빠짐이지 안 켠 기능이 아니다 — ○ 가 아니라 ⚠(게이트웨이 내부 조회도 같은 값으로 막혀 있다)
    printf '  \033[1;33m⚠\033[0m 자동 파이프라인 — 포털 backend/.env 에 GATEWAY_SHARED_TOKEN 이 없어 박자 기다림을 묻지 못했다. 그대로 내린다\n'
    return 0
  fi
  _out="$(printf 'header = "Authorization: Bearer %s"\n' "$_tok" \
          | curl -s -m $((_w + 30)) -K - -H 'Content-Type: application/json' -w '\n%{http_code}' \
                 -d "{\"ttl_s\": $_ttl, \"wait_s\": $_w, \"by\": \"update-all\"}" "$_base/internal/autopipe/quiesce" 2>/dev/null)" || _rc=$?
  _code="${_out##*$'\n'}"; _out="${_out%$'\n'*}"
  case "$_code" in
    200)
      _sum="$(B="$_out" python3 -c '
import json, os
d = json.loads(os.environ["B"])
if not d.get("enabled"): print("off")
elif d.get("idle"): print("idle\t%s\t%s" % ("busy" if d.get("was_busy") else "free", d.get("waited_s")))
else: print("timeout\t%s" % d.get("waited_s"))' 2>/dev/null)" || _sum="?"
      case "$_sum" in
        off) hwax_skip "자동 파이프라인 박자 기다림" "이 박스에서 꺼져 있다(AUTO_PIPELINE_ENABLED) — 기다릴 박자가 없다" \
               "포털 infra/.env 에 AUTO_PIPELINE_ENABLED=1 을 적는다(먼저 docs/auto-pipeline 의 게이트웨이 허용 목록 · 규칙)" ;;
        idle*free*) echo "  · 자동 파이프라인 — 새 박자를 멈췄다(도는 박자 없음). 다시 뜬 포털이 같은 원장으로 이어 간다" ;;
        idle*) echo "  · 자동 파이프라인 — 도는 박자가 접히기를 $(printf '%s' "$_sum" | cut -f3)초 기다렸다. 다시 뜬 포털이 이어 간다" ;;
        timeout*) printf '  \033[1;33m⚠\033[0m 자동 파이프라인 — 도는 박자가 %s초 안에 접히지 않았다. 그대로 내린다(낸 제출은 같은 idem_key 로 다시 묻고, 답을 잃은 RA 게시는 실행 상세에 ra_outcome_unknown 으로 남는다 — 늘리려면 HWAX_AUTOPIPE_WAIT_S)\n' "$_w" ;;
        *) printf '  \033[1;33m⚠\033[0m 자동 파이프라인 — 기다림 답을 읽지 못했다. 그대로 내린다\n' ;;
      esac ;;
    404) hwax_skip "자동 파이프라인 박자 기다림" "떠 있는 포털이 이 창구를 모르는 옛 판이다 — 기다림 없이 내린다" \
           "이번 실행이 포털을 새 판으로 올린다 — 다음 update-all 부터 저절로 기다린다" ;;
    *) printf '  \033[1;33m⚠\033[0m 자동 파이프라인 — 박자 기다림을 묻지 못했다(HTTP %s — 403 이면 GATEWAY_SHARED_TOKEN 이 포털이 띄울 때 읽은 값과 다르다). 그대로 내린다\n' "${_code:-000}" ;;
  esac
  return 0
}

# We RESTART each service (stop → start) so freshly pulled images / nginx conf / code actually take
# effect. `start.sh` alone skips already-running instances, leaving stale config live (that's what
# caused the 502 / JSON / CSS-MIME issues). Set NO_RESTART=1 to only start what's down.
RESTART="${NO_RESTART:-0}"

# 부품 앱과 ComputerForge의 <앱>_ENABLED — 환경이 먼저, 없으면 포털 infra/.env(다른 배포 옵션과 같은 차례). 앱이 운영 노드에서 도는 박스는 infra/.env 에 0 을
# 적어 둔다. 환경만 보던 때는 그 값이 없는 셸에서 돌리면 같은 앱을 이 서버에 다시 깔아 운영 노드 통로와 포트가 부딪혔다(docs/request-1226).
for _fk in PACKAGEFORGE INTERCONNECTFORGE MAGNETICSFORGE DROPFORGE PCBFORGE BATTERYFORGE THERMALFORGE COMPUTERFORGE HOUSINGFORGE; do
  _fk="${_fk}_ENABLED"
  [ -n "${!_fk:-}" ] || printf -v "$_fk" '%s' "$(_envv "$PORTAL_DIR/infra/.env" "$_fk")"
done

_pf_rc=
# 포털이 타일과 라우트의 변경을 읽기 전에 PackageForge를 등록한다.
if want packageforge; then
  if [ "${PACKAGEFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "PackageForge" "운영 노드에서 돈다(PACKAGEFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 PACKAGEFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "PackageForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${PACKAGEFORGE_ENABLED:-}" ] && [ "$PACKAGEFORGE_ENABLED" != 1 ]; then
    skip "PackageForge — PACKAGEFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${PACKAGEFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" packageforge "* ]] ||
       [ -e "$PF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "PackageForge  ($PF_DIR)"
    _pf_rc=0
    PF_DIR="$PF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" || _pf_rc=$?
    case "$_pf_rc" in
      0) ok "packageforge up" ;;
      3) echo "  ✗ git PackageForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "PackageForge 배포 실패(rc=$_pf_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "PackageForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh packageforge 로 실행한다"
  fi
fi

_icf_rc=
# InterconnectForge도 타일과 라우트를 등록하므로 포털보다 먼저 처리한다. 조건은 PackageForge와 같다.
if want interconnectforge; then
  if [ "${INTERCONNECTFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "InterconnectForge" "운영 노드에서 돈다(INTERCONNECTFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 INTERCONNECTFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "InterconnectForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${INTERCONNECTFORGE_ENABLED:-}" ] && [ "$INTERCONNECTFORGE_ENABLED" != 1 ]; then
    skip "InterconnectForge — INTERCONNECTFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${INTERCONNECTFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" interconnectforge "* ]] ||
       [ -e "$ICF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "InterconnectForge  ($ICF_DIR)"
    _icf_rc=0
    ICF_DIR="$ICF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" InterconnectForge || _icf_rc=$?
    case "$_icf_rc" in
      0) ok "interconnectforge up" ;;
      3) echo "  ✗ git InterconnectForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "InterconnectForge 배포 실패(rc=$_icf_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "InterconnectForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh interconnectforge 로 실행한다"
  fi
fi

_mf_rc=
# MagneticsForge도 타일과 라우트를 등록하므로 포털보다 먼저 처리한다. 조건은 PackageForge와 같다.
if want magneticsforge; then
  if [ "${MAGNETICSFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "MagneticsForge" "운영 노드에서 돈다(MAGNETICSFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 MAGNETICSFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "MagneticsForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${MAGNETICSFORGE_ENABLED:-}" ] && [ "$MAGNETICSFORGE_ENABLED" != 1 ]; then
    skip "MagneticsForge — MAGNETICSFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${MAGNETICSFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" magneticsforge "* ]] ||
       [ -e "$MF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "MagneticsForge  ($MF_DIR)"
    _mf_rc=0
    MF_DIR="$MF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" MagneticsForge || _mf_rc=$?
    case "$_mf_rc" in
      0) ok "magneticsforge up" ;;
      3) echo "  ✗ git MagneticsForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "MagneticsForge 배포 실패(rc=$_mf_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "MagneticsForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh magneticsforge 로 실행한다"
  fi
fi

_df_rc=
# DropForge도 타일과 라우트를 등록하므로 포털보다 먼저 처리한다. 조건은 PackageForge와 같다.
if want dropforge; then
  if [ "${DROPFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "DropForge" "운영 노드에서 돈다(DROPFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 DROPFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "DropForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${DROPFORGE_ENABLED:-}" ] && [ "$DROPFORGE_ENABLED" != 1 ]; then
    skip "DropForge — DROPFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${DROPFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" dropforge "* ]] ||
       [ -e "$DF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "DropForge  ($DF_DIR)"
    _df_rc=0
    DF_DIR="$DF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" DropForge || _df_rc=$?
    case "$_df_rc" in
      0) ok "dropforge up" ;;
      3) echo "  ✗ git DropForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "DropForge 배포 실패(rc=$_df_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "DropForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh dropforge 로 실행한다"
  fi
fi

_pcb_rc=
# PCBForge도 타일과 라우트를 등록하므로 포털보다 먼저 처리한다. 조건은 PackageForge와 같다.
if want pcbforge; then
  if [ "${PCBFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "PCBForge" "운영 노드에서 돈다(PCBFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 PCBFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "PCBForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${PCBFORGE_ENABLED:-}" ] && [ "$PCBFORGE_ENABLED" != 1 ]; then
    skip "PCBForge — PCBFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${PCBFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" pcbforge "* ]] ||
       [ -e "$PCB_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "PCBForge  ($PCB_DIR)"
    _pcb_rc=0
    PCB_DIR="$PCB_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" PCBForge || _pcb_rc=$?
    case "$_pcb_rc" in
      0) ok "pcbforge up" ;;
      3) echo "  ✗ git PCBForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "PCBForge 배포 실패(rc=$_pcb_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "PCBForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh pcbforge 로 실행한다"
  fi
fi

_btf_rc=
# BatteryForge도 타일과 라우트를 등록하므로 포털보다 먼저 처리한다. 조건은 PackageForge와 같다.
if want batteryforge; then
  if [ "${BATTERYFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "BatteryForge" "운영 노드에서 돈다(BATTERYFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 BATTERYFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "BatteryForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${BATTERYFORGE_ENABLED:-}" ] && [ "$BATTERYFORGE_ENABLED" != 1 ]; then
    skip "BatteryForge — BATTERYFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${BATTERYFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" batteryforge "* ]] ||
       [ -e "$BTF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "BatteryForge  ($BTF_DIR)"
    _btf_rc=0
    BTF_DIR="$BTF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" BatteryForge || _btf_rc=$?
    case "$_btf_rc" in
      0) ok "batteryforge up" ;;
      3) echo "  ✗ git BatteryForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "BatteryForge 배포 실패(rc=$_btf_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "BatteryForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh batteryforge 로 실행한다"
  fi
fi

# 기구 검토는 포털 로그인과 StepForge 권한을 쓴다. 설치가 확인되면 포털보다 먼저 경로를 등록한다.
_hf_rc=
if want housingforge; then
  HF_DIR="${HF_DIR:-$(_envv "$PORTAL_DIR/infra/.env" HF_DIR || true)}"
  HF_DIR="${HF_DIR:-$PARENT/HousingForge}"
  if [ "${HOUSINGFORGE_ENABLED:-}" = 0 ] || [ "$RESTART" = 1 ]; then
    hwax_skip "HousingForge" "자동 설치 또는 재기동이 꺼져 있다" "HOUSINGFORGE_ENABLED와 NO_RESTART를 확인한다"
  elif [ -n "${HOUSINGFORGE_ENABLED:-}" ] && [ "$HOUSINGFORGE_ENABLED" != 1 ]; then
    skip "HousingForge — HOUSINGFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${HOUSINGFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" housingforge "* ]] ||
       [ -e "$HF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "HousingForge  ($HF_DIR)"
    _hf_rc=0
    HF_DIR="$HF_DIR" HWAX_PORTAL_DIR="$PORTAL_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" RCLONE_BIN="$RCLONE_BIN" \
      HF_PORTAL_PORT="$(_envv "$PORTAL_DIR/infra/.env" PORTAL_PORT || true)" \
      bash "$SELF_REPO/infra/scripts/deploy-housingforge.sh" || _hf_rc=$?
    if [ "$_hf_rc" = 0 ]; then ok "housingforge up"; else skip "HousingForge 배포 실패(rc=$_hf_rc)"; fi
  else
    hwax_skip "HousingForge" "이 서버에 설치 이력이 없다" "최초 설치는 deploy-all-from-drive.sh housingforge 로 실행한다"
  fi
fi

# 일곱 발행기는 ComputerForge가 같은 판으로 전환한다. 분리 운영을 위해 호스트 이름만으로 처음 설치하지 않는다.
_cpf_rc=
if want computerforge; then
  CPF_DIR="${CPF_DIR:-$(_envv "$PORTAL_DIR/infra/.env" CPF_DIR || true)}"
  CPF_DIR="${CPF_DIR:-$PARENT/ComputerForge}"
  if [ "${COMPUTERFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "ComputerForge" "운영 노드에서 돈다(COMPUTERFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 COMPUTERFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "ComputerForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${COMPUTERFORGE_ENABLED:-}" ] && [ "$COMPUTERFORGE_ENABLED" != 1 ]; then
    skip "ComputerForge — COMPUTERFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${COMPUTERFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" computerforge "* ]] ||
       [ -e "$CPF_DIR/.data/hwax/current" ]; then
    hr "ComputerForge  ($CPF_DIR)"
    _cpf_rc=0
    CPF_DIR="$CPF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" ComputerForge || _cpf_rc=$?
    case "$_cpf_rc" in
      0) ok "computerforge up" ;;
      3) echo "  ✗ git ComputerForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "ComputerForge 배포 실패(rc=$_cpf_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "ComputerForge" "설치 이력이 없다. 운영 노드와 포털이 같은지 확인한다" "최초 설치는 deploy-all-from-drive.sh computerforge 로 실행한다"
  fi
fi

_tf_rc=
# ThermalForge도 같은 순서와 조건으로 처리한다.
if want thermalforge; then
  if [ "${THERMALFORGE_ENABLED:-}" = 0 ]; then
    hwax_skip "ThermalForge" "운영 노드에서 돈다(THERMALFORGE_ENABLED=0)" "이 서버에서 운영하려면 infra/.env(또는 환경)의 THERMALFORGE_ENABLED 를 1 로 둔다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "ThermalForge" "NO_RESTART=1 로 배포를 미뤘다" "NO_RESTART 없이 다시 실행한다"
  elif [ -n "${THERMALFORGE_ENABLED:-}" ] && [ "$THERMALFORGE_ENABLED" != 1 ]; then
    skip "ThermalForge — THERMALFORGE_ENABLED 는 0 또는 1만 허용한다"
  elif [ "${THERMALFORGE_ENABLED:-}" = 1 ] || [[ " $* " == *" thermalforge "* ]] ||
       [ -e "$TF_DIR/.data/hwax/current" ] || [ "$(hostname -s)" = cae00 ]; then
    hr "ThermalForge  ($TF_DIR)"
    _tf_rc=0
    TF_DIR="$TF_DIR" RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" \
      bash "$SELF_REPO/infra/scripts/deploy-packageforge.sh" ThermalForge || _tf_rc=$?
    case "$_tf_rc" in
      0) ok "thermalforge up" ;;
      3) echo "  ✗ git ThermalForge — 코드 갱신 실패(배포 보류)"; mark_stale ;;
      *) skip "ThermalForge 배포 실패(rc=$_tf_rc) — 위 로그를 확인한다" ;;
    esac
  else
    hwax_skip "ThermalForge" "이 서버에 운영 배포 이력이 없다" "최초 설치는 deploy-all-from-drive.sh thermalforge 로 실행한다"
  fi
fi

# ── 1. Portal (the hub) ─────────────────────────────────────────────────────
if want portal; then
  hr "HWAX Portal  ($PORTAL_DIR)"
  _prc=0
  ( cd "$PORTAL_DIR"
    git_update
    [ -f infra/.env ] || cp infra/.env.example infra/.env
    set_remote infra/.env HWAX_DRIVE_REMOTE HWAXPortal/images
    # 도는·줄 선 심의가 있으면 여기서 멈춘다(위 _delib_hold). 묻는 자리는 images-from-drive **앞**이어야 한다 — 그 스크립트는 떠 있는
    # 인스턴스 밑의 SIF 를 제자리에서 덮어쓰고 frontend/dist 를 푼다. 받아 놓고 재기동만 미루면 포털이 몇 시간을 덮어쓴 squashfs
    # 위에서 돌고, 옛 백엔드가 새 SPA 를 낸다. 지문도 적지 않는다 — 다음 실행이 같은 차이를 다시 본다.
    if _delib_hold http://127.0.0.1:8723/health "포털·nginx 재기동 건너뜀" "새 이미지·frontend/dist 를 받지 않았다. 리포의 코드는 당겼지만 떠 있는 포털은 옛 프로세스 그대로다"; then exit 3; fi
    ./infra/scripts/images-from-drive.sh || exit 1      # portal.sif + nginx.sif + frontend/dist (영구 캐시). 설치 실패는 여기서 끊는다 — 서브셸 안은 set -e 가 꺼져 있다
    # 지문은 받은 **뒤** 한 번 — 마지막 기동 지문과 비교한다(§1 이 이미 당긴 커밋·§1c/1d/1e 가 쓴 .env·routes 도 여기 들어간다)
    # systems.local.yaml — 외부 타일 주소(gitignore). 빠뜨리면 만들어 넣어도 재기동이 생략돼 타일이 '곧 공개' 로 남는다(검토 1차).
    _cur="$(_fp_git; hwax_fp infra/apptainer/*.sif frontend/dist infra/.env backend/.env backend/config/routes.local.env backend/config/systems.local.yaml)"
    _hp="$(_envv infra/.env HTTP_PORT)"
    _stop()  { _autopipe_quiesce http://127.0.0.1:8723/health; ./infra/scripts/stop.sh 2>/dev/null || true; }   # stop → start = pick up new conf/images(내리기 전에 자동 파이프라인 박자를 접는다)
    _start() { HWAX_NO_BUILD=1 ./infra/scripts/start.sh; }
    hwax_restart_cycle portal "$_cur" _stop _start http://127.0.0.1:8723/health "http://127.0.0.1:${_hp:-8088}/health" || exit 1
    [ "${HWAX_RESTARTED:-0}" = 1 ] && hwax_mark_started nginx "$(_ngfp)"   # start.sh 가 nginx 도 새 conf 로 띄웠다
    true ) || _prc=$?
  # 3 = 심의 때문에 미뤘다(○ 를 이미 찍었다). 실패가 아니라 skip 으로 세지 않고(exit 4 가 된다), 올라왔다고도 말하지 않는다.
  case "$_prc" in 0) ok "portal up" ;; 3) ;; *) skip "portal failed (see above)" ;; esac
fi

# ── 2. MX White Paper (web.sif has the prebuilt dist baked in) ───────────────
if want mxwp; then
  if [ -n "$MXWP_DIR" ]; then
    hr "MX White Paper  ($MXWP_DIR)"
    ( cd "$MXWP_DIR"
      git_update
      [ -f .env ] || cp .env.example .env
      set_remote .env MXWP_IMAGES_REMOTE MXWhitePaper/images
      ./infra/scripts/images-from-drive.sh || exit 1    # web.sif (dist baked) — postgres/meili/minio already present
      # Force-bounce the web instance so the NEW web.sif (baked dist) replaces the running one.
      # Resolve an extracted (no-D-Bus) apptainer directly (don't source _common — its set -e can
      # abort under odd shells); fall back to system apptainer.
      _appt="apptainer"
      for _c in infra/apptainer/bin-*/usr/bin/apptainer \
                ../HWAXPortal/infra/apptainer/bin-*/usr/bin/apptainer \
                "$HOME"/Projects/HWAXPortal/infra/apptainer/bin-*/usr/bin/apptainer \
                "$HOME"/claude/HWAXPortal/infra/apptainer/bin-*/usr/bin/apptainer; do
        [ -x "$_c" ] && { _appt="$_c"; break; }
      done
      # Bounce EVERY instance whose SIF may have been replaced by images-from-drive (it copies
      # *.sif). A live instance whose SIF is overwritten underneath keeps a broken squashfs
      # mount — every exec inside dies with "error while loading shared libraries: libc.so.6"
      # (bit cae00's mxwp_api → mxwp-mcp). start.sh re-creates them cleanly from the new SIFs.
      _cur="$(_fp_git; hwax_fp infra/apptainer/*.sif .env)"
      # 위키 워커(mxwp_wiki · wiki.sif — MXWhitePaper docs/llm-wiki W3)도 같다. 빠지면 start.sh 가 '이미 떠 있다' 로 건너뛰어 갈아 끼운
      # SIF 위에서 깨진 마운트로 남는다(HWAXPortal docs/mxwp-wiki P9). 순서는 MXWP stop.sh 와 같다(web · wiki · api).
      _stop()  { local _i; for _i in mxwp_web mxwp_wiki mxwp_api; do "$_appt" instance stop "$_i" 2>/dev/null || true; done; }
      # 이관 실패는 실패로 센다(skip → exit 4) — 인스턴스는 그대로 둔다. 새 코드는 새 칸(users.portal_* 등)을 요청마다 읽어 이관이 안 되면
      # 로그인한 요청이 전부 500 인데, MX 백서 /healthz 는 DB 를 안 봐서 아래 판정이 'mxwp up' 으로 끝났다(10-25 cae00 업데이트 점검).
      _start() { ./infra/scripts/start.sh && { ./infra/scripts/migrate.sh || skip "mxwp migrate 실패 — 새 코드가 새 칸을 읽어 로그인한 요청이 500 이 된다. 수동: (mxwp) ./infra/scripts/migrate.sh"; }; }
      hwax_restart_cycle mxwp "$_cur" _stop _start http://127.0.0.1:8800/api/v1/healthz http://127.0.0.1:5173/ || exit 1   # api 와 web 둘 다
      true ) && ok "mxwp up" || skip "mxwp failed (see above)"
      # mxwp_api 를 재기동했으면 그 안에서 돌던 mxwp-mcp 도 다시 올린다(있으면).
      [ -x "$PORTAL_DIR/infra/scripts/services.sh" ] && \
        "$PORTAL_DIR/infra/scripts/services.sh" up mxwp-mcp 2>/dev/null | tail -2 || true
  else skip "MXWhitePaper repo not found (set MXWP_DIR=)"; fi
fi

# ── 3. HEAX Hub (Caddy serves the pulled dist) ──────────────────────────────
if want heax; then
  if [ -n "$HEAX_DIR" ]; then
    hr "HEAX Hub  ($HEAX_DIR)"
    _hrc=0
    ( cd "$HEAX_DIR"
      git_update
      [ -f .env ] || { [ -f .env.example ] && cp .env.example .env; }
      set_remote .env HEAX_DRIVE_REMOTE HEAXHub/dist
      # 도는·줄 선 심의가 있으면 여기서 멈춘다(위 _delib_hold) — 리스크 앱과 좌석이 부르는 허브 앱 도구가 전부 이 허브에 산다.
      # 묻기는 두 번이다. 여기(아무것도 받기 전)와 아래 dist-from-drive 바로 앞 — 그 스크립트가 떠 있는 인스턴스 밑의 앱 SIF 를 제자리에서
      # 덮어쓰고, 덮은 뒤에는 미룰 수 없다(덮인 squashfs 위에서 허브가 돈다). 종전엔 여기서 한 번만 묻고 받기·미러·병합·모델(수 분~수십 분)을
      # 다 돈 뒤 허브를 내려, 그 사이 시작한 심의와 리스크 패널이 restart 로 닫혔다(검토 P-5). 그래서 떠 있는 허브를 내리지 않아도 되는 일
      # (미러·앱 데이터 병합·모델)을 먼저 하고, 덮기와 재기동 바로 앞에서 한 번 더 묻는다. 남는 창은 dist-from-drive 의 받기 시간(바뀐 SIF)
      # 하나다 — 받기와 덮기를 가르려면 HEAXHub 의 dist-from-drive 를 나눠야 한다. 지문도 적지 않는다 — 다음 실행이 같은 차이를 다시 본다.
      if _delib_hold http://localhost:4180/health "heax 재기동 건너뜀" \
           "새 앱 SIF·frontend/dist 를 받지 않았고 앱 데이터 병합도 하지 않았다. 리포의 코드는 당겼지만 허브와 앱은 옛 것 그대로다" \
           "내리면 리스크 앱이 같이 내려가 도는 패널이 restart 로 닫히고(사람이 재개해야 한다) 좌석이 부르는 허브 앱 도구가 그 순간 실패한다."; then exit 3; fi
      # 폐쇄망 pip/npm 미러(var/pkg-mirror) — 서버가 SIF 를 직접 빌드할 때의 의존성 소스.
      # 미리 받은 SIF(dist-from-drive)로 도는 앱엔 불필요하나, git 소스 빌드 앱엔 필요. 비치명적.
      # 가드는 -f 다 — 어차피 `bash <파일>` 로 부르므로 실행비트는 무의미하고, -x 로 두면
      # 레포에 644 로 커밋된 순간 호출이 통째로 사라진다(실제로 models-from-drive 가 그랬다).
      # 미러가 없으면 HEAXHub 가 ○ 와 3 으로 말한다(HEAX_MIRROR_OPTIONAL=1 — 옛 판은 ✗ 와 1). 사유 줄은 거기서 이미 찍었으니 장부에만 적는다.
      _mrc=0
      [ -f deploy/apptainer/mirror-from-drive.sh ] && { HEAX_MIRROR_OPTIONAL=1 bash deploy/apptainer/mirror-from-drive.sh || _mrc=$?; }
      [ "$_mrc" = 3 ] && hwax_skip_record "HEAX pip·npm 미러" "Drive 에 미러가 없다 — 미리 받은 SIF 로 도는 앱에는 필요 없다" \
        "소스로 SIF 를 빌드할 박스라면 온라인 박스에서 HEAXHub deploy/apptainer/mirror-to-drive.sh"
      # 앱 데이터(materialtwin 재료 DB 등) MERGE(비파괴 — dev 신규 추가 + cae00 데이터 보존).
      # merge 스크립트 있으면 그것, 없으면 기존 보존 복원으로 폴백. 둘 다 비치명적.
      # ⚠ 이 병합은 앱 기동보다 **먼저** 돈다. 그래서 dev 데이터가 새 스키마를 요구하면
      # (새 CHECK 허용값·새 표) 반드시 여기서 실패한다 — 그 스키마를 만드는 마이그레이션은
      # 아래 start.sh 에서 앱이 새 SIF 로 뜰 때 비로소 돌기 때문이다. 실제로 두 번 겪었다:
      # 시험장비 두 표가 없어 750행이 통째로 건너뛰어졌고, method='digitized' 95행이
      # 옛 CHECK 에 걸려 병합 전체가 중단됐다(2026-08-18~19).
      # 그래서 실패를 기억해 두고 기동 뒤 한 번 더 시도한다. 사람에게 'update-all 을 두 번
      # 돌려라'라고 시키는 건 계약이 아니다 — 아무도 기억하지 않는다.
      # 가드는 -f 다(-x 로 두면 레포에 644 로 커밋되는 순간 호출이 조용히 사라진다).
      _appdata_rc=0
      if [ -f deploy/apptainer/appdata-merge-from-drive.sh ]; then
        bash deploy/apptainer/appdata-merge-from-drive.sh || _appdata_rc=$?
      else
        bash deploy/apptainer/appdata-from-drive.sh || true
      fi
      # 대용량 앱 모델 가중치(voice_recorder TTS 등)는 app-data tar 밖(별도 Drive models/) —
      # 각 앱 런타임 모델 dir 로 증분 동기(비치명).
      [ -f deploy/apptainer/models-from-drive.sh ] && bash deploy/apptainer/models-from-drive.sh || true
      # 두 번째 묻기 — 위의 받기·병합이 도는 동안 시작한 심의가 있으면 덮기 전에 멈춘다(위 첫 묻기의 주석).
      if _delib_hold http://localhost:4180/health "heax 재기동 건너뜀" \
           "앱 데이터 병합·모델·미러는 받았지만(받는 사이에 심의가 시작됐다) 새 앱 SIF·frontend/dist 는 받지 않았고 허브도 내리지 않았다. 허브와 앱은 옛 것 그대로다" \
           "내리면 리스크 앱이 같이 내려가 도는 패널이 restart 로 닫히고(사람이 재개해야 한다) 좌석이 부르는 허브 앱 도구가 그 순간 실패한다."; then exit 3; fi
      # 동결한 앱 SIF(포털 infra/.env 의 HEAX_FROZEN_SIFS)는 받기가 바꾸지 않게 앞에서 쥐고 뒤에서 되돌린다 — 바뀌었던 앱은 ○(lib/heax-frozen.sh).
      # cae00 11-23 라운드에서 운영 노드로 넘긴 StepForge 의 되돌림용 사본이 새 판으로 덮였다. 쥐지 못하면 받지 않는다(받으면 덮인다).
      IFS=', ' read -ra _frz <<<"${HEAX_FROZEN_SIFS:-$(_envv "$PORTAL_DIR/infra/.env" HEAX_FROZEN_SIFS)}"
      if ! hwax_frozen_hold var/sifs var/sifs/.frozen-hold ${_frz[@]+"${_frz[@]}"}; then
        hwax_frozen_restore var/sifs var/sifs/.frozen-hold
        echo "  ✗ 동결한 앱 SIF(HEAX_FROZEN_SIFS)를 쥐지 못해 Drive 받기를 하지 않았다 — var/sifs 의 쓰기 권한 · 디스크를 본다"; exit 1
      fi
      _ddrc=0; ./deploy/apptainer/dist-from-drive.sh || _ddrc=$?   # frontend/dist + 런타임 + base/서비스 + per-app SIF — 떠 있는 인스턴스 밑에서 덮는다
      hwax_frozen_restore var/sifs var/sifs/.frozen-hold
      [ "$_ddrc" = 0 ] || exit 1
      # SIF_DIR 판독은 dist-from-drive 의 env_get 과 같게(큰·작은따옴표 둘 다). 캐시 디렉터리(.drive-dist)는 지문에 넣지 않는다 — 원격 재업로드만으로 바뀐다.
      _sd="$(_envv .env SIF_DIR)"; _sd="${_sd:-$HOME/serviceApptainers}"
      # var/sifs 는 SIF 와 그 해시만 센다 — 같은 폴더의 빌드 잠금(.lock) · 정의(.def)는 허브 스캐너가 만지기만 해도 바뀌어 허브 전체 재기동이
      # 한 번 더 났다(10-25 cae00 업데이트 점검).
      _cur="$(_fp_git; hwax_fp frontend/dist var/sifs/*.sif var/sifs/*.sif.hash .env deploy/apptainer/cache/*.deb deploy/apptainer/cache/python-*-x86_64-linux.tar.gz deploy/apptainer/cache/node-*.tar.gz "$_sd"/heaxhub_*.sif "$_sd"/base_*.sif)"
      _stop()  { bash deploy/apptainer/stop.sh 2>/dev/null || true; }
      _start() { if ! HEAX_NO_BUILD=1 bash deploy/apptainer/start.sh; then
                   echo "  ── last lines of var/logs/postgres-start.log (the hidden error) ──"
                   tail -15 var/logs/postgres-start.log 2>/dev/null | sed 's/^/    /'; return 1; fi; }
      hwax_restart_cycle heax "$_cur" _stop _start http://localhost:4180/health || exit 1
      # 앱이 새 코드로 떴으니 마이그레이션이 적용됐다 — 스키마 때문에 실패했던 병합을 다시 한다.
      if [ "${_appdata_rc:-0}" != 0 ] && [ -f deploy/apptainer/appdata-merge-from-drive.sh ]; then
        echo "  · app-data 병합 재시도 — 앱 기동으로 마이그레이션이 적용된 뒤다"
        bash deploy/apptainer/appdata-merge-from-drive.sh \
          || echo "  ⚠ 재시도도 실패 — 스키마 말고 다른 원인이다(위 로그 확인)"
      fi
      true ) || _hrc=$?
    # 3 = 심의 때문에 미뤘다(○ 를 이미 찍었다). 실패가 아니라 skip 으로 세지 않고(exit 4 가 된다), 올라왔다고도 말하지 않는다.
    case "$_hrc" in 0) ok "heax up" ;; 3) ;; *) skip "heax failed (see the log lines above)" ;; esac
  else skip "HEAXHub repo not found (set HEAX_DIR=)"; fi
fi

# ── 3b. SignalForge (SIF + DATA) — sync-from-drive pulls SIF+DB dump, up.sh starts, DB 는 안전하게 ──
# ⚠ 데이터: cae00 가 크롤로 축적한 DB 를 재배포가 덮어쓰지 않도록, DB 복원은 기본적으로 하지 않는다.
#   · 최초 시드/명시적 갱신:  SF_RESTORE_DB=1 deploy-all-from-drive.sh signalforge
#     → drive-sync/sync-from-drive.sh 가 Drive 최신 덤프를 sha256 검증 후 restore(직전 상태는 자동 안전백업).
#   · 기본(재배포):  DB 손대지 않음 — 축적 데이터 보존.
if want signalforge; then
  if [ -n "$SF_DIR" ]; then
    hr "SignalForge  ($SF_DIR)"
    _src=0
    ( cd "$SF_DIR"
      git_update
      [ -f .env ] || { [ -f .env.example ] && cp .env.example .env; }   # 최초엔 example → 시크릿은 별도 채움
      _sif0="$(hwax_fp apptainer/sif)"                # 받기 전 SIF — 아래 심의 기다림이 '받기가 SIF 를 갈았나' 를 본다
      ./scripts/sync-from-drive.sh || exit 1          # SIF(+.env.example) — Drive→apptainer/sif/ (SF 자체 remote 자동감지)
      _cur="$(_fp_git; hwax_fp apptainer/sif .env)"
      _stop()  { bash scripts/down.sh 2>/dev/null || true; }
      _start() { SF_MIGRATE=1 ./scripts/up.sh; }        # SIF 있으면 build skip; 배포라 alembic 멱등 실행
      # 도는 심의가 있으면 내리기 전에 한 번 기다린다 — update-all 아래(HWAX_DELIB_GATE)만(docs/delib-ops O1 · 10-31 A25, 사용자 결정 (가)).
      # down.sh 는 MCP 까지 내린다 — 도는 좌석의 VOC 도구 호출이 그 순간 실패한다. 기다림은 그 실행에 하나다(§4 의 signalforge-mcp · 게이트웨이 ·
      # 에이전트 서버와 함께 — lib/delib-busy.sh 의 hwax_delib_gate). 못 끝나면 내리지 않고 ○ 로 미룬다(DB 병합도 하지 않는다 — 다음 실행이 한다).
      # 미룬 장부 줄의 이름('signalforge 재기동 건너뜀')은 계약이다 — §4 의 update-sites 가 그 줄을 보고 signalforge-mcp 도 함께 미룬다(옛 백엔드 ·
      # 이관 안 된 DB 위에 새 sf-mcp 만 뜨지 않게).
      # 재기동이 정해졌을 때만 묻는다(묻기의 장부 줄은 아래 cycle 이 한 번만 적게 비운다 — kooremapper 구역과 같은 꼴). 받기가 SIF 를 갈았으면
      # 묻지 않는다 — 떠 있는 인스턴스 밑을 이미 덮어 미루면 깨진 squashfs 위에서 돈다(기다리는 동안도 그렇다). NO_RESTART=1 이면 내리지 않으니 묻지 않는다.
      if [ -n "${HWAX_DELIB_GATE:-}" ] && [ "${RESTART:-0}" != 1 ] \
         && HWAX_RESTART_SKIPPED_FILE= hwax_restart_needed signalforge "$_cur" http://127.0.0.1:18000/health http://127.0.0.1:17370/ >/dev/null; then
        if [ "$(hwax_fp apptainer/sif)" != "$_sif0" ]; then
          echo "  · signalforge: 받기가 떠 있는 인스턴스 밑의 SIF 를 갈았다 — 도는 심의를 묻지 않고 지금 재기동한다(기다리거나 미루면 깨진 마운트로 돈다)"
        elif hwax_alive http://127.0.0.1:18000/health; then
          _g=0; hwax_delib_gate signalforge "" "${HWAX_DELIB_PAUSE_BY:-update-all}" || _g=$?
          if [ "$_g" = 3 ]; then
            _b="$HWAX_DELIB_GATE_BUSY"
            hwax_skip "signalforge 재기동 건너뜀" "심의 ${_b% *}건 진행 중, ${_b#* }건 대기 — SignalForge 를 내리면(MCP 도 함께 내린다) 좌석의 VOC 도구 호출이 그 순간 실패한다. 리포의 코드는 당겼지만(Drive 의 SIF 는 그대로였다) 떠 있는 SignalForge 는 옛 프로세스 그대로고 DB 병합도 하지 않았다" \
              "심의가 끝난 뒤 update-all 을 다시 돌린다 · 지금 강행하려면 AGENT_RESTART_FORCE=1 을 주고 재실행"
            exit 3
          fi
        fi
      fi
      hwax_restart_cycle signalforge "$_cur" _stop _start http://127.0.0.1:18000/health http://127.0.0.1:17370/ || exit 1   # API 와 프론트 둘 다
      # ── DATA: 기본 = 비파괴 MERGE(dev 신규 VOC 반영 + cae00 축적 유지, DROP 안 함).
      #    SF_RESTORE_DB=1 은 파괴적 통짜 복원(최초 시드/재구축용 오버라이드). ──
      if [ "${SF_RESTORE_DB:-0}" = "1" ]; then
        echo "  · SF_RESTORE_DB=1 → Drive 최신 DB 덤프 통짜 복원(파괴적·직전 상태 안전백업)"
        bash scripts/drive-sync/sync-from-drive.sh || echo "  ⚠ DB 복원 실패 — backups/ 안전백업 확인"
      elif [ -x scripts/drive-sync/merge-from-drive.sh ]; then
        # dev 가 backup-to-drive 로 올린 덤프가 있으면 병합(없으면 조용히 생략=보존).
        # dev 검증: insert/멱등/additive 무손실(363k행), cae00 축적분·미참조행 안전.
        # 위 받기(sync-from-drive)가 받은 덤프를 그대로 넘긴다 — 안 넘기면 병합이 Drive 최신을 다시 받아, 두 단계 사이에 새 덤프가 올라온 실행은
        # 다른 덤프 둘을 받았다(docs/request-1125 SE-7 ①). 마지막으로 병합한 덤프(이름 · sha256 — 포털 infra/.state/sf-merge-last)와 같으면 사전
        # 스냅숏 · 적재 · 뷰 새로 고침을 건너뛴다(②). 병합이 '완료' 줄로 끝났을 때만 적는다 — 다른 병합이 돌아 건너뛴 회차 · 덤프 없음은 적지 않는다.
        # 다시 하려면 SF_MERGE_FORCE=1.
        _sfd="$(readlink -f backups/sf-db-latest.sql.gz 2>/dev/null || true)"; [ -f "$_sfd" ] || _sfd=""
        _sfmark="$PORTAL_DIR/infra/.state/sf-merge-last"; _sfid=""
        [ -n "$_sfd" ] && _sfid="$(basename "$_sfd") $(sha256sum "$_sfd" | cut -d' ' -f1)"
        if [ -n "$_sfid" ] && [ "${SF_MERGE_FORCE:-0}" != 1 ] && [ "$(cat "$_sfmark" 2>/dev/null)" = "$_sfid" ]; then
          echo "  · DB MERGE 건너뜀 — 마지막으로 병합한 덤프와 같다($(basename "$_sfd")) · 다시 하려면 SF_MERGE_FORCE=1"
        else
          echo "  · DB MERGE(비파괴) — dev 신규 VOC 반영 + cae00 축적 유지${_sfd:+ (받은 덤프 $(basename "$_sfd"))}"
          _mlog="$(mktemp)"
          if SF_MERGE_DUMP="$_sfd" bash scripts/drive-sync/merge-from-drive.sh 2>&1 | tee "$_mlog"; then
            if [ -n "$_sfid" ] && grep -q '✓ SF merge 완료' "$_mlog"; then
              mkdir -p "$(dirname "$_sfmark")" && printf '%s\n' "$_sfid" > "$_sfmark"
            fi
          else
            echo "  ⚠ SF merge 실패 — 사전 스냅샷으로 롤백 가능(운영 무손상)"
          fi
          rm -f "$_mlog"
        fi
      else
        echo "  · DB 보존(merge 스크립트 없음)."
      fi
      true ) || _src=$?
    # 3 = 심의 때문에 미뤘다(○ 를 이미 찍었다) — 허브 구역과 같은 꼴로 실패로 세지 않고, 올라왔다고도 말하지 않는다.
    case "$_src" in 0) ok "signalforge up" ;; 3) ;; *) skip "signalforge failed (see above)" ;; esac
  else skip "SignalForge repo not found (set SF_DIR=)"; fi
fi

# ── 4. AI Data Hub (no build, no Drive artifact — git pull + root_path) ──────
# boot.sh restarts uvicorn itself, so the redirect/root_path code is picked up.
if want aidh; then
  if [ -n "$AIDH_DIR" ]; then
    hr "AI Data Hub  ($AIDH_DIR)"
    # --force restarts even if the port is busy (start_api.sh kills the old api.pid + relaunches),
    # so the new redirect/root_path code is picked up.
    #
    # ⚠ 헬스 대기를 600초로 늘린다(기본 120초). entrypoint 가 `alembic upgrade head` 를
    #   **uvicorn 보다 먼저** 돌리므로, 스키마 마이그레이션이 도는 동안 헬스 엔드포인트가
    #   아예 없다. 0031(record_sections 100만 행에 GIN 표현식 인덱스 CONCURRENTLY 생성)
    #   같은 무거운 것이 120초를 넘기면 update-all 이 'aidh failed' 로 오판한다 —
    #   실제로는 멀쩡하고 인덱스가 계속 만들어지고 있는 중이다.
    #   호출자가 이미 정했으면 그 값을 존중한다.
    ( cd "$AIDH_DIR"
      git_update
      _cur="$(_fp_git; hwax_fp deploy/apptainer/.env)"     # 실제 설정은 deploy/apptainer/.env — api_server/.env 는 boot.sh 가 기동 때 다시 쓴다
      _start() { AIDH_ROOT_PATH=/ai-data-hub AIDH_BOOT_HEALTH_TIMEOUT="${AIDH_BOOT_HEALTH_TIMEOUT:-600}" ./boot.sh --force; }
      # update-all §1b 가 AIDataHub 덤프를 뒤에서 뜨고 있으면(HWAX_AIDH_BACKUP_RC — docs/request-1125 SE-2 ①) 다시 띄우기 전에 끝나기를 기다린다 —
      # boot.sh 가 alembic 이행을 돌리므로 이행 전 롤백 지점이 있어야 한다. 실패 · 시한(HWAX_AIDH_BACKUP_WAIT_S, 기본 3600초)이면 다시 띄우지 않는다.
      # 재기동이 정해졌을 때만 기다린다(지문이 같으면 덤프와 상관없다). 묻기 줄은 아래 cycle 이 한 번만 적게 장부 파일을 비운다(SF 구역과 같은 꼴).
      if [ -n "${HWAX_AIDH_BACKUP_RC:-}" ] && [ "${RESTART:-0}" != 1 ] \
         && HWAX_RESTART_SKIPPED_FILE= hwax_restart_needed aidh "$_cur" http://localhost:8001/ >/dev/null; then
        _bw="${HWAX_AIDH_BACKUP_WAIT_S:-3600}"; [[ "$_bw" =~ ^[0-9]+$ ]] || _bw=3600
        if [ ! -f "$HWAX_AIDH_BACKUP_RC" ]; then
          echo "  · AIDataHub 사전 덤프(§1b — 뒤에서 도는 중)가 끝나기를 기다린 뒤 다시 띄운다(상한 ${_bw}초)"
        fi
        _t0="$(date +%s)"
        while [ ! -f "$HWAX_AIDH_BACKUP_RC" ] && [ "$(( $(date +%s) - _t0 ))" -lt "$_bw" ]; do sleep 5; done
        if [ ! -f "$HWAX_AIDH_BACKUP_RC" ]; then
          echo "  ✗ AIDataHub 사전 덤프가 ${_bw}초 안에 끝나지 않았다 — 이행 전 롤백 지점이 없어 다시 띄우지 않았다(로그 ${HWAX_AIDH_BACKUP_LOG:-?})"
          exit 1
        elif [ "$(cat "$HWAX_AIDH_BACKUP_RC")" != 0 ]; then
          echo "  ✗ AIDataHub 사전 덤프가 실패했다(rc $(cat "$HWAX_AIDH_BACKUP_RC")) — 이행 전 롤백 지점이 없어 다시 띄우지 않았다(로그 ${HWAX_AIDH_BACKUP_LOG:-?})"
          exit 1
        fi
      fi
      # 정지 함수는 `:` — boot.sh --force 가 스스로 옛 uvicorn 을 죽이고 다시 띄운다(내려감 대기 없음). 정말 갈렸는지는 :8001 리스너 pid 로 본다.
      hwax_restart_cycle aidh "$_cur" : _start http://localhost:8001/ || exit 1
      true ) && ok "aidh up" || skip "aidh failed (see above)"
    # VSCode extension(vsix) — 빌드 산출물이라 git 미추적 + cae00 은 npm 없어 빌드 불가.
    # dev 의 publish-ext.sh 가 Drive ext-downloads 에 게시한 것을 받아온다 (없으면 조용히 생략·비치명).
    if [ -n "$REMOTE_ALIAS" ] && [ -x "$RCLONE_BIN" ]; then
      AIDH_EXT_SRC="${AIDH_EXT_DRIVE_REMOTE:-$REMOTE_ALIAS:AIDataHub/ext-downloads}"
      AIDH_DL_DIR="$AIDH_DIR/api_server/static/downloads"
      if "$RCLONE_BIN" lsf "$AIDH_EXT_SRC/" >/dev/null 2>&1; then
        mkdir -p "$AIDH_DL_DIR"
        "$RCLONE_BIN" copy "$AIDH_EXT_SRC/" "$AIDH_DL_DIR/" 2>/dev/null \
          && ok "aidh extension synced from Drive ($AIDH_EXT_SRC)" \
          || note "aidh extension sync 실패(비치명) — 확장 다운로드만 옛 버전이다"
      else
        note "aidh extension: Drive ext-downloads 없음 — dev 에서 publish-ext.sh 먼저"
      fi
    fi
  else skip "AIDataHub repo not found (set AIDH_DIR=)"; fi
fi

# ── 3d. KooRemapper (DynaForge) — LS-DYNA K파일 전처리 플랫폼 ──────────────────
#    HEAX 하위앱(/apps/kooremapper, portal_auth SSO)으로 노출되므로 별도 포탈 서브패스
#    라우팅은 없다(HEAX 가 /apps 를 이미 라우팅). 여기서는 서버 자체(koorm_api :8700 /
#    koorm_mcp :8701)를 prod 에 띄워 HEAX Caddy 가 127.0.0.1 로 프록시할 수 있게 한다.
#    바이너리·frontend dist·서비스 SIF 는 gitignore 라 Drive 로 조달(dist-from-drive).
if want kooremapper; then
  # 멈춰 둔 되돌림 사본(포털 infra/.env 의 KOORM_LOCAL_PARKED — lib/koorm-parked.sh)인가. 아래 서브셸 · 업스트림 확인 · 끝의 Health 가 같은 값을 본다.
  _KPARK=0; if hwax_koorm_parked "$PORTAL_DIR"; then _KPARK=1; fi
  # 레포가 없으면 통째로 건너뛰던 자리다. DynaForge 는 SIF 없이 이 레포가 띄우는 서버(:8700/:8701)로
  # 프록시만 하는데, 앱 등록은 HEAXHub 쪽 매니페스트에서 나온다 — 그래서 레포가 없어도 목록엔
  # 멀쩡히 '안정'으로 뜨고 열면 502 가 난다. 조용한 skip 이 이 증상의 원인이다(cae00 실측).
  # update-sites.sh 는 이미 같은 상황에서 자동 clone 한다. 같은 방식으로 맞춘다.
  if [ -z "$KOOR_DIR" ] && [ -n "${PARENT:-}" ]; then
    hr "KooRemapper 레포 없음 — clone 시도 ($PARENT/KooRemapper)"
    if git clone --quiet https://github.com/squall321/KooRemapper.git "$PARENT/KooRemapper"; then
      KOOR_DIR="$PARENT/KooRemapper"; ok "KooRemapper clone 완료 → $KOOR_DIR"
    else
      skip "KooRemapper clone 실패 — 수동 clone 후 재실행하거나 KOOR_DIR= 로 경로를 지정하라."
    fi
  fi
  if [ -n "$KOOR_DIR" ]; then
    hr "KooRemapper / DynaForge  ($KOOR_DIR)"
    _krc=0
    ( cd "$KOOR_DIR"
      git_update
      [ -f platform/.env ] || { [ -f platform/.env.example ] && cp platform/.env.example platform/.env; }
      set_remote platform/.env KOORM_DRIVE_REMOTE KooRemapper/dist
      # 바이너리+dist+서비스 SIF 반입. 실패는 실패로 센다(skip → exit 4) — 경고만 하면 새 파이썬 코드가 옛 바이너리 · 화면 위에서 다시 뜨고
      # update-all 은 초록으로 끝났다(10-25 cae00 업데이트 점검). 진행은 종전처럼 한다(로컬 아티팩트로).
      bash platform/infra/scripts/dist-from-drive.sh || skip "koorm dist-from-drive 실패 — 새 코드가 옛 바이너리 · 화면으로 뜬다(Drive KooRemapper/dist/latest · KOORM_DRIVE_REMOTE 확인)"
      # 멈춰 둔 되돌림 사본이면 여기서 멈춘다(5) — 코드 · 배포물은 위에서 받았고(덮어도 내려가 있는 인스턴스라 깨질 마운트가 없다 · 다시 쓸 때 같은 판이다)
      # 띄우기 · 이관(start.sh) · 감시와 백업 크론(install-autostart.sh)은 하지 않는다. 11-23 라운드에 이 자리가 그 스택을 21:31 에 띄웠다(HP-66 · HP-67).
      if [ "$_KPARK" = 1 ]; then hwax_koorm_parked_skip; exit 5; fi
      _cur="$(_fp_git; hwax_fp platform/backend/bin platform/frontend/dist platform/infra/apptainer/*.sif platform/.env)"
      # 배포 표지 — 내렸다 올리는 사이 1분 감시(supervisor.sh)가 start.sh 를 겹쳐 돌려 'koorm_postgres already exists' · PG 18시간 정지가
      # 났다(docs/request-1027 HP-01). 내리기 직전에 만들고 올린 뒤 지운다 — 실패 · 미룸(exit 3)에도 이 서브셸의 EXIT 가 지운다.
      # 감시가 이 표지(살아 있는 pid)를 보면 건너뛰는 쪽은 KooRemapper 몫(KR-04). 이름 · 꼴은 두 쪽이 맞춘다 — pid 파일 "<pid> <epoch> deploy-all".
      _dl="platform/infra/data/deploy.lock.d"
      _unmark() { rm -rf "$_dl" 2>/dev/null || true; }
      trap _unmark EXIT
      # stop.sh 는 인스턴스가 상한(KooRemapper KOORM_STOP_WAIT_S, 기본 60초) 안에 사라지지 않으면 rc≠0 으로 멈춘다(그쪽 R-04 — 내려가는 중인
      # 인스턴스 위에 start 가 `already exists` 로 실패해 52분 멈췄다). 그 rc 와 ✗ 줄을 버리면 사이클이 그 위에 start 를 부르고 원인 없이 'failed'
      # 만 남는다 — 그래서 줄은 보이고(2>/dev/null 없음) 띄우지 않고 6 으로 끝낸다(EXIT 가 표지를 지워 감시가 있으면 다음 회차에 다시 본다).
      _stop()  { mkdir -p "$_dl" 2>/dev/null && printf '%s %s deploy-all\n' "${BASHPID:-$$}" "$(date +%s)" > "$_dl/pid"
                 local _sr=0; bash platform/infra/scripts/stop.sh || _sr=$?
                 [ "$_sr" = 0 ] || { echo "  ✗ kooremapper: stop.sh rc=$_sr — 인스턴스가 상한 안에 내려가지 않았다. 그 위에 띄우지 않는다" >&2; exit 6; }; }
      _start() { local _r=0; bash platform/infra/scripts/start.sh || _r=$?; _unmark; return "$_r"; }
      # 도는 로컬 작업이 있으면 재기동을 미룬다 — 내리면 SIGKILL 로 끊기고 다시 뜰 때 실패로 적힌다(줄 선 작업 · stcx 외부 잡은 넘긴다).
      # 재기동이 필요할 때만 센다(묻기의 장부 줄은 아래 cycle 이 한 번만 적게 비운다). 셀 수 없으면(빈 값) 막지 않는다. 강제는 KOORM_RESTART_FORCE=1.
      if [ "${KOORM_RESTART_FORCE:-0}" != 1 ] \
         && HWAX_RESTART_SKIPPED_FILE= hwax_restart_needed kooremapper "$_cur" http://127.0.0.1:8700/api/health http://127.0.0.1:8701/mcp >/dev/null; then
        _kr="$(hwax_koorm_running_jobs "$KOOR_DIR")"
        if [ -n "$_kr" ] && [ "$_kr" != 0 ]; then
          hwax_skip "kooremapper 재기동" "도는 DynaForge 로컬 작업 ${_kr}건 — 내리면 끊기고 실패로 적힌다. 코드 · 배포물은 받았고 서버는 옛 것 그대로다" \
            "작업이 끝난 뒤 update-all 을 다시 돌린다(지금 내리려면 KOORM_RESTART_FORCE=1)"
          exit 3
        fi
      fi
      # :8701 은 MCP 서버라 루트가 404 다 — /mcp(406) 로 산 것을 본다(services.yaml 도 같은 말을 적었다). 루트로 두면 매 회 '죽었다 → 기동' 이었다(2라운드).
      hwax_restart_cycle kooremapper "$_cur" _stop _start http://127.0.0.1:8700/api/health http://127.0.0.1:8701/mcp || exit 1
      # 자동 재기동 편입(리포트 2026-09-04 §4-①) — 감독자가 없으면 죽어도 되살릴 주체가
      # 없어 간헐 접속 불가가 된다. @reboot 크론 + supervisor 감시를 멱등 설치한다.
      bash platform/infra/scripts/install-autostart.sh || echo "  ⚠ autostart 설치 실패(비치명)"
    ) || _krc=$?
    # 3 = 도는 작업 때문에 미뤘다(○ 를 이미 찍었다) — 허브 구역과 같은 꼴로 실패로 세지 않고, 올라왔다고도 말하지 않는다.
    # 5 = 멈춰 둔 되돌림 사본이라 띄우지 않았다(○ 를 이미 찍었다) — 같은 꼴이다.
    # 6 = stop.sh 가 상한 안에 인스턴스를 내리지 못해 띄우지 않았다(위 ✗ 줄) — 실패로 센다.
    case "$_krc" in 0) ok "kooremapper up" ;; 3) ;; 5) ;;
      6) skip "kooremapper stop 실패 — 인스턴스가 상한(KooRemapper KOORM_STOP_WAIT_S) 안에 내려가지 않아 띄우지 않았다. 감시(supervisor)가 있으면 다음 회차에 다시 띄우고, 없으면 내려간 것을 본 뒤 update-all 을 다시 돌린다 — 위 ✗ 줄 · apptainer instance list 를 본다" ;;
      *) skip "kooremapper failed (see above)" ;; esac
    # start.sh 가 0 으로 끝나도 업스트림이 안 떠 있으면 DynaForge 는 502 다. 여기서 못 박아 둔다 —
    # 이 두 줄이 없으면 긴 배포 로그 어디에도 '왜 502 인지'가 남지 않는다.
    # 멈춰 둔 사본은 보지 않는다 — 일부러 내려 둔 것을 '무응답' skip 으로 세면 deploy-all 이 4 로 끝나고 update-all 이 실패로 적는다.
    [ "$_KPARK" = 1 ] || for _p in 8700 8701; do
      # `|| echo 000` 을 붙이면 안 된다 — curl 은 연결 실패에도 -w 로 이미 '000' 을 찍고
      # 종료코드만 0 이 아니다. 그래서 폴백이 덧붙어 '000000' 이 되고 case 000) 을 비껴가
      # 무응답이 초록 ✓ 로 보고된다(실측). 종료코드가 아니라 출력값으로만 판정한다.
      # rc 는 삼키고 값만 쓴다 — 아래 probe() 와 같은 이유다. 이 대입의 종료코드가 곧
      # curl 의 rc(무응답이면 7)라 set -e 아래서 스크립트가 여기서 끊긴다. 즉 이 검사가
      # 존재하는 바로 그 상황(:8700 무응답)에서 진단 한 줄을 못 찍고 죽는다.
      _c="$(curl -s -o /dev/null -w '%{http_code}' -m 4 "http://127.0.0.1:$_p/" 2>/dev/null)" || true
      case "${_c:-000}" in
        000) skip "DynaForge 업스트림 :$_p 무응답 — /apps/kooremapper* 는 502 가 된다(위 로그에서 원인 확인)." ;;
        *)   ok "DynaForge 업스트림 :$_p → $_c" ;;
      esac
    done
  else skip "KooRemapper repo not found — DynaForge(/apps/kooremapper*)는 502 가 된다. KOOR_DIR= 로 경로 지정 가능."; fi
fi

# ── 3e. PartManager — 최초 설정은 운영자가 한다. DB 리허설·재기동은 앱이 맡는다.
if want partmanager; then
  if [ -z "$PM_DIR" ] || [ ! -f "$PM_DIR/deploy/hwax/.env" ]; then
    hwax_skip "PartManager" "리포 또는 deploy/hwax/.env 가 없다" "docs/partmanager/server-setup.md 에 따라 첫 설치를 한다"
  elif [ "$RESTART" = 1 ]; then
    hwax_skip "PartManager" "NO_RESTART=1 로 코드 교체와 재기동을 미뤘다" "NO_RESTART 없이 다시 실행한다"
  else
    hr "PartManager  ($PM_DIR)"
    # 운영 코드에 로컬 변경이 있거나 최신화가 실패하면 옛 코드에 새 배포물을 섞지 않는다.
    if ! ( cd "$PM_DIR" && [ -e .git ] && [ "$(git rev-parse --abbrev-ref HEAD)" = main ] &&
           git diff --quiet HEAD -- && git fetch --quiet origin main && git merge --ff-only FETCH_HEAD &&
           [ "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" ] ); then
      echo "  ✗ git PartManager — main 을 업데이트할 수 없다. 로컬 변경과 origin 을 확인한다(배포 보류)"
      mark_stale
    elif ( cd "$PM_DIR" && RCLONE_REMOTE="${REMOTE_ALIAS%:}" PATH="$PATH:$(dirname "$RCLONE_BIN")" bash deploy/hwax/update.sh ); then
      ok "partmanager up"
    else
      skip "PartManager 업데이트 실패 — 위 로그와 deploy/hwax/status.sh 를 확인한다"
    fi
  fi
fi

# ── Always refresh the portal routing: regenerate nginx conf + restart nginx so the per-service
#    strip/proxy rules are live (a service deploy that didn't touch the portal would otherwise leave
#    nginx on a stale conf → /mx-white-paper/assets etc. served wrong). Cheap; nginx-only bounce.
if [ "${NO_NGINX_REFRESH:-0}" != "1" ] && [ -d "$PORTAL_DIR" ]; then
  hr "Portal routing refresh (nginx)"
  # 서브셸의 마지막 명령이 `|| true` 면 서브셸 rc 가 항상 0 이라 `&&` 쪽이 반드시 실행된다 —
  # 즉 이 블록은 무엇이 실패하든 'nginx reloaded' 를 찍었다. 게다가 세 명령의 출력을 모두
  # /dev/null 로 버려서 '왜 실패했는지'가 배포 로그에 남지도 않았다.
  # 종료코드 대신 실제 상태로 판정한다 — 다시 뜬 nginx 가 /health 에 200 을 주는가.
  NG_LOG="$(mktemp)"
  # `tr -d ' "'` 는 위 포털 블록의 _hp 와 **같은 표현**이다 — 한쪽만 인용을 벗기면 HTTP_PORT="8088" 에서 두 자리가 다른 포트를 본다
  # (실측: nginx 사이클이 http://127.0.0.1:"8088"/health 를 두드려 매 회 ✗ + skip + exit 4, 같은 실행의 포털 블록은 정상. 4라운드)
  NG_PORT="$(_envv "$PORTAL_DIR/infra/.env" HTTP_PORT)"
  # conf 가 그대로고 nginx 가 살아 있으면 bounce 하지 않는다 — 종전엔 무조건 내렸다 올렸다(docs/update-all-skip-unchanged D-6)
  # conf 생성 rc 를 버리면 안 된다 — 실패하면 옛 conf 가 그대로 남고, 그 지문은 '마지막으로 띄운 시점' 과 **같아서** 사이클이 생략하고
  # /health 200 이라 "reloaded with current routes" 초록으로 끝난다. 유일한 사유가 NG_LOG 인데 성공 갈래는 그것을 tail 하지 않고 지운다
  # (4라운드 실측: 새 라우트가 반영되지 않았는데 배포 로그에 원인이 전무). 포털 블록이 도는 실행에서는 start.sh 가 같은 실패로 죽어 잡히지만,
  # 포털 블록이 안 도는 실행(`deploy-all-from-drive.sh <다른 서비스>`)과 권한·디스크 원인에는 그 그물이 없다.
  _genrc=0
  ( cd "$PORTAL_DIR" && ./infra/scripts/gen-nginx-conf.sh ) >"$NG_LOG" 2>&1 || _genrc=$?
  _ngcur="$(_ngfp)"    # 새로 만든 conf + 인증서·키 — 마지막으로 nginx 를 띄운 시점의 것과 비교
  _ngrc=0
  # 도는·줄 선 심의가 있으면 nginx 도 내리지 않는다(위 _delib_hold) — 리스크 앱은 nginx 를 거쳐 포털에 붙는다. conf 는 위에서 이미
  # 만들어 뒀고(nginx 는 뜰 때만 읽는다) 지문은 적지 않는다. 묻는 것은 **정말 갈아 끼울 때만**이다 — conf 가 그대로면 아래
  # 사이클이 스스로 생략하므로, 그때까지 ○ 를 찍으면 심의가 도는 동안의 모든 실행이 '미뤘다' 고 말한다.
  _nghold=0
  if [ "$_genrc" = 0 ] && { [ "${HWAX_RESTART_ALL:-0}" = 1 ] || [ "$(hwax_last_fp nginx)" != "$_ngcur" ]; } \
     && _delib_hold "http://127.0.0.1:${NG_PORT:-8088}/health" "nginx 재기동 건너뜀" "새 라우팅 conf 는 만들어 뒀지만 nginx 는 옛 conf 로 돈다"; then
    _nghold=1
  fi
  # gen 이 실패했으면 사이클을 **돌리지 않는다** — conf 를 잘라 낸 갈래(리다이렉션이 열린 뒤 실패)에서는 지문이 달라져
  # 살아 있는 nginx 를 깨진 conf 로 갈아 끼우게 된다(5라운드).
  if [ "$_genrc" = 0 ] && [ "$_nghold" = 0 ]; then
  ( cd "$PORTAL_DIR"
    APPT="apptainer"; for c in infra/apptainer/bin-*/usr/bin/apptainer; do [ -x "$c" ] && { APPT="$c"; break; }; done
    _stop()  { "$APPT" instance stop hwax_nginx >>"$NG_LOG" 2>&1 || true; }
    _start() { HWAX_NO_BUILD=1 ./infra/scripts/start.sh >>"$NG_LOG" 2>&1; }
    # 생략했는지는 이 사이클의 표지로 본다 — 사이클은 생략해도 0 이라, 그 뒤 /health 200 만 보고 'reloaded' 라고 찍었다(10-17 리뷰 P5).
    HWAX_RESTART_SKIPPED_FILE="$NG_LOG.skipped" hwax_restart_cycle nginx "$_ngcur" _stop _start "http://127.0.0.1:${NG_PORT:-8088}/health" ) || _ngrc=$?
  fi
  _ngskipped=0
  if [ -s "$NG_LOG.skipped" ]; then
    _ngskipped=1
    [ -n "${HWAX_RESTART_SKIPPED_FILE:-}" ] && cat "$NG_LOG.skipped" >> "$HWAX_RESTART_SKIPPED_FILE"   # 끝 요약의 '재기동 생략' 목록에도 든다
  fi
  rm -f "$NG_LOG.skipped"
  # rc 를 변수로 받는다(`|| true` 로 버리지 않는다) — 이 파일은 set -e 라 서브셸 실패가 여기서 배포 전체를 끊으면 아래 skip·로그·
  # Health 요약·종료코드 집계가 통째로 빠지고, 반대로 버리면 "같은 프로세스가 답한다(stop 실패)" 인데 /health 200 만 보고
  # "reloaded" 초록이 됐다(3라운드 실측: 옛 conf 로 돌면서 exit 0). /health 200 은 '떠 있다' 일 뿐 '새 conf 로 떴다' 가 아니다.
  NG_CODE="$(curl -s -o /dev/null -w '%{http_code}' -m 5 "http://127.0.0.1:${NG_PORT:-8088}/health" 2>/dev/null)" || true
  if [ "$_genrc" != 0 ]; then
    # '옛 conf 로 돈다' 고 단정하지 않는다 — gen 이 conf 를 잘라 낸 갈래도 있다. 아는 것만 말한다: 갱신 못 했다 + 지금 /health 코드.
    skip "nginx conf 생성 실패(rc=$_genrc) — 라우팅을 갱신하지 못했다. nginx 는 건드리지 않았다(지금 /health → ${NG_CODE:-000}). 아래는 사유다."
    tail -12 "$NG_LOG" | sed 's/^/      /'
  elif [ "$_nghold" = 1 ]; then
    # 미뤘다(○ 를 이미 찍었다) — 'reloaded' 라고 말하지 않는다. 생성기가 남긴 ✗·⚠ 는 conf 를 만든 이상 여기서도 보여 준다.
    grep -E '^[[:space:]]*(✗|⚠)' "$NG_LOG" | sed 's/^/      /' || true
  elif [ "$_ngrc" != 0 ]; then
    skip "nginx 재기동 실패(rc=$_ngrc) — 같은 프로세스가 답하거나 뜨지 않았다. 옛 라우팅 conf 로 돌고 있을 수 있다. 아래는 마지막 로그다."
    tail -12 "$NG_LOG" | sed 's/^/      /'
  elif [ "${NG_CODE:-000}" = "200" ]; then
    if [ "$_ngskipped" = 1 ]; then ok "nginx conf 그대로 · 살아 있음 — 재기동 생략 (/health → 200)"
    else ok "nginx reloaded with current routes (/health → 200)"; fi
    # conf 는 만들어졌어도 생성기가 남긴 ✗·⚠ 는 사람이 봐야 한다(모양이 틀려 버린 NGINX_*_READ_TIMEOUT · 침묵 한도의 순서가 뒤집혔다 ·
    # 중복 라우트). 이 갈래는 NG_LOG 를 그대로 지워, update-all 로만 도는 박스에서는 그 줄들이 한 번도 화면에 안 나왔다.
    grep -E '^[[:space:]]*(✗|⚠)' "$NG_LOG" | sed 's/^/      /' || true
  else
    skip "nginx refresh 실패 — /health → ${NG_CODE:-000}. 아래는 마지막 로그다."
    tail -12 "$NG_LOG" | sed 's/^/      /'
  fi
  rm -f "$NG_LOG"
fi

# ── Health summary (everything that was started) ────────────────────────────
hr "Health"
probe() {  # $1=label  $2=url
  # `|| echo 000` 은 두 가지 일을 한꺼번에 하고 있었고, 그래서 둘 다 어설펐다.
  #   (a) set -e 방어 — 이게 진짜 목적이다. curl 은 연결 실패에 rc 7 을 내고,
  #       `code="$(curl …)"` 의 종료코드가 곧 curl 의 rc 라 무응답 서비스 하나가
  #       스크립트를 통째로 끊는다(실측: 이 폴백을 떼자 Health 첫 줄에서 exit 7).
  #   (b) 값 폴백 — 이건 필요 없다. curl 은 실패해도 -w 로 이미 '000' 을 찍는다.
  #       그래서 폴백이 덧붙어 '000000' 이 됐다(실측). 30줄 위 DynaForge 검사에
  #       똑같은 주석을 달아 놓고 이 함수에는 적용하지 않은 자리다.
  # 둘을 갈라 놓는다 — rc 는 `|| true` 로 삼키고, 값은 curl 이 찍은 것을 그대로 쓴다.
  local code; code="$(curl -sk -m4 -o /dev/null -w '%{http_code}' "$2" 2>/dev/null)" || true
  code="${code:-000}"
  if [ "$code" = 200 ] || [ "$code" = 401 ] || [ "$code" = 302 ]; then ok "$1 → $code  ($2)"
  else skip "$1 → $code  ($2)"; fi
}
want portal && { probe "portal /health   " "http://127.0.0.1:8723/health"
                 probe "nginx  /health   " "http://127.0.0.1:8088/health"; }
want mxwp        && probe "mxwp   web      " "http://127.0.0.1:5173/"
want heax        && probe "heax   :4180    " "http://127.0.0.1:4180/"
want aidh        && probe "aidh   /health  " "http://127.0.0.1:8001/api/system/health"
want signalforge && probe "sf     :17370   " "http://127.0.0.1:17370/"
# /health 는 이 서버에 없다 — SPA 라우터가 어떤 경로든 같은 index.html 을 200 으로 준다
# (/, /health, /zzz 의 md5 가 동일). 즉 API 라우터가 통째로 빠져도 초록이었다.
# 실제 엔드포인트는 /api/health 다({"success":true,...,"binary_present":true}).
want kooremapper && [ "${_KPARK:-0}" != 1 ] && probe "koorm  /api/health" "http://127.0.0.1:8700/api/health"   # 멈춰 둔 사본은 보지 않는다(위 ○)

if [ "${_pf_rc:-}" = 0 ]; then probe "packageforge /api/health" "http://127.0.0.1:8741/api/health"; fi
if [ "${_icf_rc:-}" = 0 ]; then probe "interconnectforge /api/health" "http://127.0.0.1:8742/api/health"; fi
if [ "${_mf_rc:-}" = 0 ]; then probe "magneticsforge /api/health" "http://127.0.0.1:8744/api/health"; fi
if [ "${_df_rc:-}" = 0 ]; then probe "dropforge /api/health" "http://127.0.0.1:8752/api/health"; fi
if [ "${_pcb_rc:-}" = 0 ]; then probe "pcbforge /api/health" "http://127.0.0.1:8745/api/health"; fi
if [ "${_btf_rc:-}" = 0 ]; then probe "batteryforge /api/health" "http://127.0.0.1:8751/api/health"; fi
if [ "${_hf_rc:-}" = 0 ]; then probe "housingforge /api/health" "http://127.0.0.1:8759/api/health"; fi
if [ "${_cpf_rc:-}" = 0 ]; then probe "computerforge /api/health" "http://127.0.0.1:8746/api/health"; fi
if [ "${_tf_rc:-}" = 0 ]; then probe "thermalforge /api/health" "http://127.0.0.1:8743/api/health"; fi

if want partmanager && [ -n "$PM_DIR" ] && [ -f "$PM_DIR/deploy/hwax/.env" ]; then
  _pm_port="$(_envv "$PM_DIR/deploy/hwax/.env" PM_API_PORT)" || _pm_port=
  probe "partmanager /api/health" "http://127.0.0.1:${_pm_port:-8040}/api/health"
fi

hr "Done"
if [ -s "$HWAX_RESTART_SKIPPED_FILE" ]; then
  echo "  · 재기동 생략(마지막 기동 뒤 변경 없음·살아 있음): $(tr '\n' ' ' < "$HWAX_RESTART_SKIPPED_FILE")— 전부 재기동하려면 HWAX_RESTART_ALL=1 (기준 지문: $HWAX_RESTART_STATE_DIR)"
fi
# 소스 갱신이 실패했으면 여기서 크게 말하고 종료코드로도 알린다. 화면에 한 줄 찍고
# '✓ up / exit 0' 으로 끝내면 "up to date" 거짓말을 한 단계 위로 옮긴 것일 뿐이다 —
# 호출자(update-all)는 종료코드를 보고 다음 단계를 정한다.
if [ -e "$GIT_STALE_FLAG" ]; then
  echo
  echo "  ✗ 소스가 갱신되지 않은 레포가 있다 — Drive 산출물만 새것이고 코드는 옛것이다."
  echo "    위의 '✗ git' 줄을 보고 원인을 먼저 해결하라. 서비스는 떠 있어도 옛 코드다."
fi
echo "  Portal:  https://hwax.sec.samsung.net/   (tiles: /heax-hub/ /ai-data-hub/ /mx-white-paper/ /signalforge/ /partmanager/ /packageforge/ /interconnectforge/ /thermalforge/ /magneticsforge/ /dropforge/ /pcbforge/ /batteryforge/ /computerforge/ /housingforge/)"
echo "  DynaForge(KooRemapper): HEAX 하위앱 /apps/kooremapper/ (portal_auth SSO), MCP /apps/kooremapper_mcp/"
echo "  If a service shows a non-2xx above, re-run just it:  $0 <portal|mxwp|heax|aidh|signalforge|kooremapper|partmanager|packageforge|interconnectforge|thermalforge|magneticsforge|dropforge|pcbforge|housingforge|batteryforge|computerforge>"

# 종료코드로 무엇이 잘못됐는지 구분해 낸다. DEPLOY_FAILED 는 18곳에서 올라가기만 하고
# 아무도 읽지 않아, 배포 항목이 통째로 skip 돼도 exit 0 이었다 — 호출자(update-all)가
# 알 방법이 없었다. 소스 갱신 실패가 더 위험하므로 그쪽을 우선 알린다.
_stale=0
[ -e "$GIT_STALE_FLAG" ] && { _stale=1; rm -f "$GIT_STALE_FLAG"; }
DEPLOY_FAILED="$(wc -l < "$DEPLOY_FAILED_FILE" 2>/dev/null || echo 0)"
DEPLOY_FAILED="${DEPLOY_FAILED// /}"
rm -f "$DEPLOY_FAILED_FILE"
if [ "$DEPLOY_FAILED" -gt 0 ]; then
  echo
  echo "  ✗ 배포 항목 ${DEPLOY_FAILED}건이 skip/실패했다 — 위 '⚠ skip:' 줄을 보라."
fi
[ "$_stale" = 1 ] && exit 3
[ "$DEPLOY_FAILED" -gt 0 ] && exit 4
exit 0
