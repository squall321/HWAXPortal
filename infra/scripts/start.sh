#!/usr/bin/env bash
# Start the HWAX stack: portal + nginx as Apptainer instances (host network, rootless).
# Order: build images → build SPA (host) → generate nginx conf → portal → nginx.
set -euo pipefail
# Rootless apptainer derives the cgroup/instance owner from XDG_RUNTIME_DIR; on bare SSH sessions
# it can be unset, which surfaces as "could not detect the OwnerUID". Provide a sane default.
: "${XDG_RUNTIME_DIR:=/run/user/$(id -u)}"
export XDG_RUNTIME_DIR

# Ensure apptainer exists (no-op if present; downloads/extracts it no-sudo otherwise).
# Runs BEFORE _common.sh so the freshly-extracted binary is picked up.
"$(dirname "$0")/bootstrap.sh"
. "$(dirname "$0")/_common.sh"
require_apptainer

"$(dirname "$0")/build.sh"

# 1. SPA must be present (built ONLINE, shipped via Drive). Skip if dist already there.
# On cae00 (corp TLS-intercept: npm unreachable) NEVER build here — pull the dist instead.
if [ ! -f "$REPO_ROOT/frontend/dist/index.html" ]; then
  if [ "${HWAX_NO_BUILD:-0}" != "1" ] && command -v pnpm >/dev/null 2>&1; then
    echo "→ building SPA (frontend/dist)…"
    ( cd "$REPO_ROOT/frontend" && pnpm install --frozen-lockfile=false && pnpm build ) \
      > "$LOG_DIR/spa-build.log" 2>&1 \
      || { echo "✗ SPA build failed (see $LOG_DIR/spa-build.log)"; exit 1; }
  else
    echo "✗ frontend/dist missing. Don't build on a corp-network server — fetch the prebuilt SPA"
    echo "  (built once on a machine that can reach npm, shipped via Google Drive):"
    echo "    ./infra/scripts/images-from-drive.sh    # pulls frontend/dist (+ the .sif images)"
    echo "  or copy frontend/dist here manually, then re-run start.sh."
    exit 1
  fi
fi
echo "✓ SPA ready (frontend/dist)"

# 2. Generate nginx conf from routes.env
"$(dirname "$0")/gen-nginx-conf.sh"

# 2b. 세션 서명 키 — 비었거나 공개됐거나 짧으면 새로 만들어 infra/.env 에 **저장**한다(재기동에도 유지).
# ⚠ infra/.env.example 을 복사한 그대로인 박스가 GitHub 에 공개된 키(change-me-infra-dev)로 세션에
#   서명하고 있었다(2026-09-16 dev 실측). 이 키를 알면 아무 사용자·관리자로 로그인 토큰을 위조한다.
#   예전엔 비어 있으면 그 공개 값으로 **조용히** 떴다. 포털도 이제 이런 키로는 기동을 거부한다
#   (backend/app/config.py startup_problems — 공개값 목록은 그쪽 PUBLIC_SESSION_SECRETS 와 같아야 한다).
_ss="${SESSION_SECRET:-}"
case "$_ss" in change-me-dev-only|change-me-infra-dev|REPLACE_WITH_openssl_rand_hex_32|@GENERATE_HEX32@) _ss="" ;; esac
if [ "${#_ss}" -lt 32 ]; then
  SESSION_SECRET="$(openssl rand -hex 32 2>/dev/null || od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
  export SESSION_SECRET
  if grep -q '^SESSION_SECRET=' "$REPO_ROOT/infra/.env"; then
    sed -i "s|^SESSION_SECRET=.*|SESSION_SECRET=${SESSION_SECRET}|" "$REPO_ROOT/infra/.env"
  else
    printf 'SESSION_SECRET=%s\n' "$SESSION_SECRET" >> "$REPO_ROOT/infra/.env"
  fi
  chmod 600 "$REPO_ROOT/infra/.env"   # 비밀이 든 파일이다 — 644 였다
  echo "⚠ SESSION_SECRET 이 비었거나 공개된 값이라 새 키를 만들어 infra/.env 에 저장했다 — 로그인은 다시 해야 한다"
  if instance_running "$INST_PORTAL"; then
    echo "  ⚠ 포털은 아직 옛 키로 떠 있다 — 재기동해야 새 키가 든다: apptainer instance stop $INST_PORTAL && ./infra/scripts/start.sh"
  fi
fi

# 2c. ste 자격 중계 시크릿 — **없으면 만들어 infra/.env 에 저장한다**(SESSION_SECRET 과 같은 방식).
#
# 왜 만들어도 되나 — 이 값은 바깥이 정해 주는 것이 아니라 **우리 두 서비스(포털·ste) 사이에서만
# 쓰는 난수**다. 그런 값은 비워 두는 것보다 만들어 두는 편이 낫다. 비어 있으면 기능이 조용히
# 꺼지고(ste 는 404 로 답한다) 아무도 그 사실을 모른다.
#
# ⚠ 다만 **양쪽이 같아야 한다.** 그래서 여기서 만든 값을 ste 헤드노드로 옮기는 일까지가 한 벌이다
#   — cae00 에서 `SmartTwinExplorer/deploy/refresh-code.sh` 가 그 값을 헤드 .env 에 넣는다.
#   포털이 임의로 새 값을 만들어 덮으면 그 짝이 어긋나므로, **있으면 절대 건드리지 않는다.**
if [ -z "${STE_SSO_SECRET:-}" ]; then
  STE_SSO_SECRET="$(openssl rand -hex 32 2>/dev/null || od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
  export STE_SSO_SECRET
  if grep -q '^STE_SSO_SECRET=' "$REPO_ROOT/infra/.env"; then
    sed -i "s|^STE_SSO_SECRET=.*|STE_SSO_SECRET=${STE_SSO_SECRET}|" "$REPO_ROOT/infra/.env"
  else
    printf 'STE_SSO_SECRET=%s\n' "$STE_SSO_SECRET" >> "$REPO_ROOT/infra/.env"
  fi
  chmod 600 "$REPO_ROOT/infra/.env"
  echo "· STE_SSO_SECRET 이 없어 새로 만들어 infra/.env 에 저장했다"
  echo "  → ste 헤드노드에도 **같은 값**이 있어야 한다: (cae00) SmartTwinExplorer/deploy/refresh-code.sh"
fi

# 2d. RA·TestScope 사람별 위임 비밀(RA_SSO_SECRET·TESTSCOPE_SSO_SECRET, docs/sso-delegation) — **만들지 않는다**(2c 와 다른 점).
#   ste 는 우리가 같은 값을 헤드에 심지만 RA 는 남의 서버라 심을 수 없다. 그런데 이 박스에 비밀이 먼저 생기면
#   게이트웨이가 RA 를 사람별 위임으로만 불러, RA 쪽이 준비되기 전의 호출이 **전부 거부된다**. RA 담당이 켠 뒤
#   사람이 infra/.env 에 같은 값을 넣는다. 포털 프로세스도 쓴다(PPT 가져오기) — 아래 --env 로 넘긴다.
#   TestScope 도 같다(TESTSCOPE_SSO_SECRET — RA 와 다른 값, 그쪽 HEAX_SSO_SECRET 과 같은 값). 비면 종전 '토큰 등록', 있으면 위임.
#   포털은 TestScope 를 이 비밀로 부르지 않는다 — '외부 연결' 화면의 갈래(testscope_mode)를 정하는 데만 쓴다(그래서 넘긴다).

# 3. Portal (single-origin: serves SPA + API). All config via --env (overrides backend/.env).
if instance_running "$INST_PORTAL"; then
  echo "✓ $INST_PORTAL already running"
else
  echo "→ start $INST_PORTAL (:$PORTAL_PORT)"
  # 업로드 스테이징 — 호스트 영속 경로를 컨테이너 /var/upload-staging 에 바인드.
  # 파일은 여기 잠깐 머물다 확정 후·TTL 후 삭제된다(레포 안에 두지 않는다).
  STAGING_HOST="${HWAX_UPLOAD_STAGING:-$HOME/.hwax/upload-staging}"
  mkdir -p "$STAGING_HOST"
  # /data 레지스트리 바인드(docs/data-migration D9) — 컨테이너는 호스트 /data 를 못 본다(실측). 대상 디렉터리가
  # **존재하면** 동일경로로 바인드한다(env 조건 없이 — 이관 도구가 디렉터리를 만든 뒤 재기동해 가시성을 확인한다).
  # 없으면 바인드 0개·env 0개 = 종전과 동일. 레지스트리가 주입한 경로 env 는 있을 때만 컨테이너에 전달.
  DATA_BINDS=(); DATA_ENVS=()
  _DR="${HWAX_DATA_ROOT:-/data}"; case "$_DR" in /*) ;; *) _DR=/data ;; esac   # 상대값('data')이면 apptainer 가 --bind 를 거부해 기동 자체가 죽는다(cae00 실사고)
  for d in "$_DR/svc/portal" "$_DR/hwax/secrets/portal" "$_DR/delib-runs"; do
    [ -d "$d" ] && DATA_BINDS+=(--bind "$d:$d")
  done
  # >>> docforge-bind — DocForge 정밀 변환 패키지를 읽을 데이터 루트. $HOME 은 자동 마운트라 링크 자체는 보이지만, /data 이관 뒤엔 그것이
  # /data/appdata/doc_forge 로 가는 심링크라 끝이 컨테이너에 없었다 — 모든 배달이 '패키지를 찾지 못했다' 였다(10-25 cae00 점검 · dev 실측).
  # 링크 끝이 $HOME 밖이면 같은 경로로 **읽기 전용** 바인드한다. 없으면(DocForge 를 안 쓰는 박스) 바인드하지 않는다.
  DOCFORGE_ROOT="${HWAX_DOCFORGE_DATA:-$(cd "$REPO_ROOT/.." && pwd)/HEAXHub/var/app_data/doc_forge}"
  _dfr="$(readlink -f "$DOCFORGE_ROOT" 2>/dev/null || true)"
  case "$_dfr" in
    ""|"$HOME"/*) ;;
    *) [ -d "$_dfr" ] && DATA_BINDS+=(--bind "$_dfr:$_dfr:ro") ;;
  esac
  # <<< docforge-bind
  for k in USER_STORE_PATH CONV_STORE_PATH TOKEN_STORE_PATH AGENT_AUDIT_LOG_PATH JWT_KEYS_DIR DELIB_ARCHIVE_ROOT \
           PROCEDURES_STORE_PATH PROCEDURES_ARTIFACT_ROOT INTERACTIONS_STORE_PATH; do
    [ -n "${!k:-}" ] && DATA_ENVS+=(--env "$k=${!k}")
  done
  # SAML_* 는 **명시해서** 넘긴다 — 호스트 env 상속에만 기대면 --cleanenv 나 다른 기동 경로에서 운영 SAML 설정이 통째로
  # 코드 기본값(mock IdP 메타데이터·entityId .../sp·추적 sp.crt)으로 조용히 되돌아간다(4차 변경 요청 §4(2)).
  # SAML_MOCK_IDP_ENABLED 는 아래에서 false 로 고정하므로 뺀다.
  SAML_ENVS=()
  for k in $(compgen -e | grep '^SAML_' || true); do
    [ "$k" = SAML_MOCK_IDP_ENABLED ] || SAML_ENVS+=(--env "$k=${!k}")
  done
  # 신원·권한 설정도 **명시해서** 넘긴다 — 위 SAML 과 같은 이유다(8·9·10차 요청 #1·#5). 접두가 SAML_ 이 아니라 위 순회에 걸리지 않는다.
  # 상속이 끊기면 고정 관리자(PORTAL_ADMIN_EMAILS)가 조용히 일반 사용자가 되고 SSO 기본 소속(SSO_DEFAULT_AFFILIATION)이 조용히 꺼진다 —
  # infra/.env 에는 값이 적혀 있어 켜진 줄 안다. **값이 있을 때만** 넘긴다(위 DATA_ENVS 와 같다) — `--env` 는 backend/.env 를 이기므로
  # 빈 값을 명시하면 그 파일에 적어 둔 값까지 덮어 끈다.
  IDENT_ENVS=()
  for k in PORTAL_ADMIN_EMAILS SSO_DEFAULT_AFFILIATION; do
    [ -n "${!k:-}" ] && IDENT_ENVS+=(--env "$k=${!k}")
  done
  # 챗·심의 경로의 시간 한도 넷도 **명시해서** 넘긴다 — 같은 이유다. 상속이 끊기면 infra/.env 에 늘려 적은 값이 조용히 코드 기본값으로
  # 돌아가고, 몇 시간 돈 심의가 그 한도에 걸린 뒤에야 안다. **값이 있을 때만** 넘긴다(빈 값은 backend/.env 의 값을 덮어 끈다).
  # 넷 다 코드 기본값이 넉넉하다(릴레이 침묵 46800초 · 도우미 600초 · chat PAT 24시간 · 대화 저장 잠금 30초) — 안 적어도 된다.
  TIME_ENVS=()
  for k in AGENT_STREAM_IDLE_TIMEOUT_S AGENT_UNARY_TIMEOUT_S CHAT_PAT_TTL_S CONV_STORE_BUSY_TIMEOUT_S; do
    [ -n "${!k:-}" ] && TIME_ENVS+=(--env "$k=${!k}")
  done
  # PC 에이전트 GLM 길(docs/local-workspace §3.2) — 박스 스위치도 같은 까닭으로 **값이 있을 때만** 명시해서 넘긴다. 없으면 꺼짐(지금과 같다).
  PCLLM_ENVS=()
  for k in PC_LLM_ENABLED; do
    [ -n "${!k:-}" ] && PCLLM_ENVS+=(--env "$k=${!k}")
  done
  # LLM/GPU 현황 수집기(docs/ops-dashboard) — infra/.env 에 LLM_STATUS 가 **있을 때만** 그 주소를 넘긴다(관리자 화면이 수집기를 대신 묻는다).
  #   켜는 줄 하나(LLM_STATUS)로 수집기와 화면이 함께 켜진다 — backend/.env 에 주소를 따로 적지 않는다(적은 값은 LLM_STATUS 가 없을 때만 산다).
  #   포트는 수집기와 같은 값이다(LLM_STATUS_PORT, 기본 8760). 수가 아니면 넘기지 않는다 — 화면은 '꺼져 있다'(503), 수집기는 그 값으로 뜨지 않는다.
  LLMST_ENVS=()
  if [ -n "${LLM_STATUS:-}" ]; then
    case "${LLM_STATUS_PORT:-8760}" in
      ''|*[!0-9]*) echo "  ⚠ infra/.env 의 LLM_STATUS_PORT 가 포트 번호가 아니라 관리자 화면에 LLM/GPU 현황 수집기 주소를 넘기지 않는다(기본 8760)" ;;
      *) LLMST_ENVS+=(--env "LLM_STATUS_URL=http://127.0.0.1:${LLM_STATUS_PORT:-8760}") ;;
    esac
  fi
  # 상호작용 기록(docs/interaction-data contract §1) — 박스 스위치 · 수집기 주기 · 가공층 밤 배치 주기와 창(M5)도 **값이 있을 때만** 명시해서 넘긴다(위 TIME_ENVS 와 같은 까닭 —
  #   상속이 끊기면 infra/.env 에 켠 스위치가 조용히 꺼진다. 빈 값은 backend/.env 의 값을 덮어 끈다). 없으면 꺼짐(지금과 같다).
  IX_ENVS=()
  for k in INTERACTIONS_ENABLED INTERACTIONS_INGEST_S INTERACTIONS_PROCESS_S INTERACTIONS_PROCESS_HOURS; do
    [ -n "${!k:-}" ] && IX_ENVS+=(--env "$k=${!k}")
  done
  # 웹 챗 「내 PC 폴더」(docs/local-workspace) — 박스 스위치도 같은 까닭으로 **값이 있을 때만** 명시해서 넘긴다. 없으면 코드 기본값(켬)이다.
  LF_ENVS=()
  for k in LOCAL_FOLDER_ENABLED; do
    [ -n "${!k:-}" ] && LF_ENVS+=(--env "$k=${!k}")
  done
  # 자동 파이프라인(docs/auto-pipeline) — 박스 스위치와 손잡이도 같은 까닭으로 **값이 있을 때만** 명시해서 넘긴다. 없으면 꺼짐(지금과 같다).
  AP_ENVS=()
  for k in AUTO_PIPELINE_ENABLED AUTO_PIPELINE_TICK_S AUTO_PIPELINE_MAX_CONCURRENT AUTO_PIPELINE_NIGHT AUTO_PIPELINE_POLL_S AUTO_PIPELINE_SOURCES AUTO_PIPELINE_REVISION_FOLLOW; do
    [ -n "${!k:-}" ] && AP_ENVS+=(--env "$k=${!k}")
  done
  # DocForge 옵션 셋(docs/request-1125 IR-08) — 길(이 대화에서 분석 · 정밀 변환)마다 그림 판독 · 쪽 그림 · 판단. 같은 까닭으로 **값이 있을 때만**
  #   명시해서 넘긴다. 없으면 코드 기본값(모두 켬)이다 — 챗 모델이 바쁜 날 infra/.env 에 DOCFORGE_CHAT_VLM=false 한 줄 + 포털 재기동으로 끈다.
  DF_ENVS=()
  for k in DOCFORGE_CHAT_VLM DOCFORGE_CHAT_SNAPSHOT_PAGE DOCFORGE_CHAT_LLM DOCFORGE_PRECISE_VLM DOCFORGE_PRECISE_SNAPSHOT_PAGE DOCFORGE_PRECISE_LLM; do
    [ -n "${!k:-}" ] && DF_ENVS+=(--env "$k=${!k}")
  done
  # 사내 프록시(HWAX_FALLBACK_PROXY) — 토큰 화면이 만드는 설치 배치의 npm 레지스트리 폴백 주소를 포털이 PAT 발급 응답으로 준다.
  #   공개 리포에 실제 주소를 두지 않는다(사용자 결정 11-24). 위와 같은 이유로 **값이 있을 때만** 명시해서 넘긴다. 값은 찍지 않는다.
  PROXY_ENVS=()
  [ -z "${HWAX_FALLBACK_PROXY:-}" ] || PROXY_ENVS+=(--env "HWAX_FALLBACK_PROXY=${HWAX_FALLBACK_PROXY}")
  # NO_PROXY 도 **명시해서** 넘긴다 — 위 SAML 과 같은 이유다(9차 변경 요청 §4-(5)). 상속이 끊기면 포털의 RA·TestScope 호출이 사내
  # 프록시를 타고 상대의 IP 허용목록에 걸린다(게이트웨이는 그 모양으로 사람별 위임이 403 이었다 — 2026-10-03 실측).
  # 두 철자를 **합쳐**(중복 없이) 같은 값으로 넘긴다 — 대문자만 읽어 넘기면 소문자(no_proxy)만 둔 박스에서 빈 값이 넘어가고,
  # apptainer 는 명시한 값이 있으면 호스트 값을 물려주지 않아(실측 1.3.6) 있던 우회까지 지운다.
  # APPTAINERENV_NO_PROXY 로 컨테이너용 값을 따로 주던 박스도 합친다 — apptainer 는 `--env` > `APPTAINERENV_*` > 호스트 env 순이라
  # (실측 1.3.6) 합치지 않으면 여기서 명시한 값이 그 박스의 값을 조용히 덮는다.
  # read -a 로 쪼갠다 — 따옴표 없는 for 는 `*`(전부 우회)를 현재 디렉터리의 파일 이름으로 푼다.
  # RA_HOST·ARP_HOST(infra/.env — _common.sh 가 소싱했다)도 여기서 더한다. update-all 은 1g 에서 더해 물려주지만, restart.sh·부팅
  # 유닛으로 띄운 포털은 그 export 를 못 받는다 — 운영자 셸에 두 주소가 없으면 RA 호출이 다시 프록시를 탄다(9차 요청 §4-(2)).
  # 루프백도 여기서 더한다 — update-all·deploy-all 의 머리는 더해서 물려주지만 restart.sh·부팅 유닛은 그 머리를 지나지 않는다. 운영자 셸에
  # http_proxy 만 있고 NO_PROXY 에 루프백이 없으면 포털이 에이전트서버(:9009)·게이트웨이(:9110)를 사내 프록시로 부른다(프록시는 이 박스의
  # 루프백에 닿지 못한다) — 띄운 길에 따라 챗이 되고 안 되고가 갈린다. 그 머리와 같은 셋을 같은 자리(앞)에 둔다.
  # ⚠ 두 주소는 **모양을 보고** 더한다. update-all 1e·1f 는 주소 모양이 아닌 값을 ✗ 로 거부하고 제 변수에서 비우지만, 여기는
  #   _common.sh 가 infra/.env 를 다시 소싱해 그 값이 그대로 돌아온다. httpx 는 NO_PROXY 의 항목 하나를 못 읽으면 클라이언트를
  #   만들 때 던지고(`[fd00::7]` · 쌍점이 둘 · 폭 없는 공백 — InvalidURL), 포털은 기동하면서 클라이언트를 만든다(main.py agent_client).
  #   주소 한 줄의 오타로 포털이 아예 안 떴고, 로그의 httpx.InvalidURL 은 NO_PROXY 도 RA_HOST 도 말하지 않는다. NO_PROXY 에 더하기
  #   전에는 1e 의 ✗ 하나로 끝나던 값이다. 식은 1e(_ra_shape)·1f(_arp_shape)와 같은 글자다(IPv4 또는 점으로 이은 호스트명).
  #   쪼개기 **전에** 값 통째로 본다 — 쪼갠 뒤에는 `호스트 (설명)` 이 이미 여러 항목으로 흩어져 있다. 값은 찍지 않는다(주소다).
  #   운영자 셸의 NO_PROXY·APPTAINERENV_NO_PROXY 는 거르지 않는다 — 이 변경 전부터 물려주던 값이다.
  _np_shape='^([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)*[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$'
  _np_hosts=""
  for _k in RA_HOST ARP_HOST; do
    _h="${!_k:-}"
    [ -n "$_h" ] || continue
    if [[ "$_h" =~ $_np_shape ]]; then
      _np_hosts="$_np_hosts,$_h"
    else
      echo "  ⚠ infra/.env 의 $_k 가 IPv4 주소·호스트명 모양이 아니라 NO_PROXY 에 더하지 않는다 — 그 서버로 가는 호출은 프록시 설정을 그대로 따른다(스킴·포트·주석 없이 주소만 적는다)"
    fi
  done
  _np=""
  IFS=', ' read -ra _np_parts <<<"127.0.0.1,localhost,::1,${APPTAINERENV_NO_PROXY:-},${APPTAINERENV_no_proxy:-},${NO_PROXY:-},${no_proxy:-}${_np_hosts}"
  for _h in ${_np_parts[@]+"${_np_parts[@]}"}; do
    [ -n "$_h" ] || continue
    case ",$_np," in *",$_h,"*) ;; *) _np="${_np:+$_np,}$_h" ;; esac
  done
  "$APPTAINER" instance start \
    ${DATA_BINDS[@]+"${DATA_BINDS[@]}"} ${DATA_ENVS[@]+"${DATA_ENVS[@]}"} ${SAML_ENVS[@]+"${SAML_ENVS[@]}"} \
    ${LF_ENVS[@]+"${LF_ENVS[@]}"} \
    ${IDENT_ENVS[@]+"${IDENT_ENVS[@]}"} ${TIME_ENVS[@]+"${TIME_ENVS[@]}"} ${LLMST_ENVS[@]+"${LLMST_ENVS[@]}"} \
    ${PROXY_ENVS[@]+"${PROXY_ENVS[@]}"} ${IX_ENVS[@]+"${IX_ENVS[@]}"} ${AP_ENVS[@]+"${AP_ENVS[@]}"} ${DF_ENVS[@]+"${DF_ENVS[@]}"} \
    ${PCLLM_ENVS[@]+"${PCLLM_ENVS[@]}"} \
    --bind "$REPO_ROOT:/workspace" \
    --bind "$STAGING_HOST:/var/upload-staging" \
    --env "UPLOAD_STAGING_DIR=/var/upload-staging" \
    `# 같은 스테이징의 호스트 경로 — 다른 컨테이너(StepForge)에 파일을 넘길 때 필요하다.` \
    `# MCP upload_step/intake 는 "서버가 읽을 수 있는 절대경로"를 받는데, 컨테이너 경로를` \
    `# 그대로 주면 상대는 못 읽는다. apptainer 가 $HOME 을 자동 마운트해 호스트 경로는` \
    `# 양쪽에서 같게 보인다(heax_app_step_forge 인스턴스에서 실측 확인, 2026-09-01).` \
    --env "UPLOAD_STAGING_HOST_DIR=$STAGING_HOST" \
    `# DocForge 정밀 변환 — 패키지를 읽을 DocForge 데이터 루트(형제 리포 HEAXHub 의 앱 데이터, $HOME 밑이라 같은 경로로 보인다 — DF-D17).` \
    --env "DOCFORGE_PACKAGE_ROOT=$DOCFORGE_ROOT" \
    --env "APP_ENV=${APP_ENV:-prod}" \
    --env "SERVE_FRONTEND=true" \
    --env "JWT_AUTOGEN_KEYS=true" \
    --env "FRONTEND_DIST=../frontend/dist" \
    --env "PORT=${PORTAL_PORT}" \
    --env "PUBLIC_BASE_URL=${PUBLIC_BASE_URL}" \
    --env "FRONTEND_URL=${PUBLIC_BASE_URL}" \
    --env "COOKIE_SECURE=${COOKIE_SECURE:-false}" \
    --env "SESSION_SECRET=${SESSION_SECRET}" \
    --env "STE_SSO_SECRET=${STE_SSO_SECRET:-}" \
    --env "RA_SSO_SECRET=${RA_SSO_SECRET:-}" \
    --env "TESTSCOPE_SSO_SECRET=${TESTSCOPE_SSO_SECRET:-}" \
    --env "AUTH_PROVIDER=${AUTH_PROVIDER:-mock}" \
    --env "MOCK_USER_EMAIL=${MOCK_USER_EMAIL:-demo@example.com}" \
    --env "MOCK_USER_NAME=${MOCK_USER_NAME:-HWAX Demo User}" \
    --env "MOCK_USER_GROUPS=${MOCK_USER_GROUPS:-portal-admin}" \
    --env "ROUTES_PATH=${ROUTES_PATH}" \
    --env "NO_PROXY=${_np}" \
    --env "no_proxy=${_np}" \
    --env "SAML_MOCK_IDP_ENABLED=false" \
    "$PORTAL_SIF" "$INST_PORTAL"
fi

# 안 뜬 이유를 배포 출력에 바로 보인다 — 종전엔 "로그를 보라" 로 끝나 사람이 로그 위치를 찾아야 했고, deploy-all 에는
# 'portal failed (see above)' 한 줄만 남았다(SAML_ACS_PATH 오입력으로 기동 거부된 cae00 2026-09-29).
# apptainer 인스턴스 로그: ~/.apptainer/instances/logs/<호스트>/<사용자>/<인스턴스>.err
_instance_log_tail() {  # $1=인스턴스 이름 $2=줄 수(기본 25)
  local f
  f="$(ls -t "$HOME"/.apptainer/instances/logs/*/"$(id -un)"/"$1".err 2>/dev/null | head -1 || true)"
  if [ -n "$f" ] && [ -s "$f" ]; then
    echo "    ── $f 끝 ${2:-25}줄 ──"
    tail -n "${2:-25}" "$f" | sed 's/^/    /'
  else
    echo "    (인스턴스 로그를 못 찾았다: ~/.apptainer/instances/logs/*/$(id -un)/$1.err)"
  fi
}

echo "→ waiting for portal…"
ok=0
for _ in $(seq 1 30); do
  if curl -fsS -m 2 "http://127.0.0.1:${PORTAL_PORT}/health" >/dev/null 2>&1; then
    ok=1; echo "✓ portal ready"; break
  fi
  sleep 1
done
[ "$ok" = 1 ] || { echo "  ⚠ portal not ready in 30s — check: $APPTAINER instance list / logs $INST_PORTAL"
                   _instance_log_tail "$INST_PORTAL" 25; }

# 4. nginx (path-routing). When TLS is on: ensure the cert exists and that :HTTPS_PORT is
#    bindable rootless (else print the one-time sudo hint instead of a cryptic nginx failure).
if [ "${ENABLE_TLS:-false}" = "true" ]; then
  [ -f "$REPO_ROOT/${TLS_CERT_PATH:-infra/tls/hwax.crt}" ] || "$(dirname "$0")/gen-tls-cert.sh"
  hp="${HTTPS_PORT:-443}"
  ups="$(cat /proc/sys/net/ipv4/ip_unprivileged_port_start 2>/dev/null || echo 1024)"
  if [ "$hp" -lt "$ups" ]; then
    echo "  ⚠ rootless can't bind :$hp yet (unprivileged ports start at $ups)."
    echo "    Run ONCE:  sudo ./infra/scripts/grant-net-bind.sh $hp   then re-run start.sh"
  fi
fi

if instance_running "$INST_NGINX"; then
  echo "✓ $INST_NGINX already running"
else
  echo "→ start $INST_NGINX (:$HTTP_PORT${ENABLE_TLS:+, TLS :${HTTPS_PORT:-443}})"
  "$APPTAINER" instance start --bind "$REPO_ROOT:/workspace" "$NGINX_SIF" "$INST_NGINX"
fi

echo
echo "✓ HWAX up"
echo "  portal (direct) : http://127.0.0.1:${PORTAL_PORT}"
echo "  via nginx       : http://127.0.0.1:${HTTP_PORT}"
[ "${ENABLE_TLS:-false}" = "true" ] && echo "  TLS (https)     : https://127.0.0.1:${HTTPS_PORT:-443}   (public: ${PUBLIC_BASE_URL})"
echo "  routes          : edit backend/${ROUTES_PATH} → ./infra/scripts/restart.sh"
