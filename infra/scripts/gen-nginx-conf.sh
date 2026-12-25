#!/usr/bin/env bash
# Generate infra/nginx/hwax.conf from the template + routes.env.
# Each `system-id=URL` line → a `location /system-id/ { proxy_pass URL/; }`.
# URLs are used as-is: localhost, another server's IP, or a domain all work.
set -euo pipefail
. "$(dirname "$0")/_common.sh"

ROUTES_FILE="$REPO_ROOT/backend/${ROUTES_PATH}"
TMPL="$NGINX_DIR/hwax.conf.tmpl"
OUT="$NGINX_DIR/hwax.conf"
# 접근 로그 디렉터리 — nginx 는 디렉터리를 만들어 주지 않는다. conf 가 가리키는 자리를 보장.
mkdir -p "$(dirname "$NGINX_DIR")/data"

# Per-route extra directives. Most services need nothing; a few have traffic the defaults
# break. Keyed by the FULL id so a nested id (e.g. "svc/api") can differ from its parent.
#   ste — CAE decks are uploaded through this proxy. nginx's default client_max_body_size is
#         1m, so a 50MB deck would 413 before ever reaching the backend (whose own cap is
#         STE_MAX_UPLOAD_MB — default 10240 since SmartTwinExplorer c588bb0, 2026-10-24; was 2048).
#         request_buffering off streams the upload instead of spooling it to disk first, which
#         is also what makes the browser's XHR progress bar track reality. buffering off keeps
#         log tails and result downloads from being held whole in nginx.
#   apps / heax-hub — heax-hub 에 등록된 앱들이 사는 경로다(/apps/<id>/, /heax-hub/ 는 허브 UI
#         이자 같은 업스트림으로 벗겨져 들어간다). 여기로 시뮬레이션 모델 파일이 올라간다 —
#         MaterialTwin 물성 원본, DynaForge K파일·메시가 수십~수백 MB 다. ste 와 사정이 같은데
#         상한만 안 걸려 있었다: nginx 기본 1m 이라 3MB 로도 413 이 났다(실측). 백엔드가 아무리
#         큰 걸 받아도 여기서 먼저 잘린다. 업로드 실패가 앱 버그로 보이는 전형적인 자리다.
loc_extras() { # $1=id
  case "$1" in
    # report-archive: 첨부 동영상 1GB·AI 작성 최대 10분·스트리밍 응답 — 없으면 413·504·「중단」 불능(RA 요청서 §3-3)
    # odb-hub: ODB++ 수십~수백 MB · MCP streamable-http 스트리밍 · 뷰어 기하 요청 수십 초
    # 상한 없음(0) — 템플릿의 전역 값과 같다(사용자 결정 12-01 — docs/local-workspace LW-13, 종전 10240m · 그 앞 2048m). 이 묶음은
    # request_buffering off 라 본문을 /tmp 에 쌓지 않고 흘린다. 뒤쪽 서비스가 따로 거는 상한(ste 의 STE_MAX_UPLOAD_MB · RA 의 업로드 상한 등)은
    # 그쪽 몫이다 — 여기서 걷지 못한다.
    # ste 는 묶음과 같되 읽기 시한만 손잡이다(NGINX_STE_READ_TIMEOUT, 기본 600s — 아래 _nginx_time). cae00 은 3600s 를 conf 를 다시
    #만들 때마다 손으로 다시 넣고 있었다(docs/request-1027 HP-12). 결과 파일 제한 두 줄은 손잡이가 있을 때만 생긴다(HP-47 · 기본 끔).
    ste)
      cat <<'EOF'
            client_max_body_size 0;
            proxy_request_buffering off;
            proxy_buffering off;
            proxy_read_timeout {{STE_READ_TIMEOUT}};
EOF
      if [ -n "$STE_RESULT_RATE" ]; then printf '            limit_rate $ste_result_rate;\n'; fi
      if [ -n "$STE_RESULT_CONN" ]; then printf '            limit_conn ste_result %s;\n            limit_conn_status 429;\n' "$STE_RESULT_CONN"; fi
      ;;
    # PartManager 회의 녹음(최대 1GB)은 임시 디스크에 쌓지 않고 TF 실시간 응답도 바로 보낸다.
    # InterconnectForge는 수백 MB 덱과 ODB++ 묶음을, ThermalForge는 STEP과 덱을, DropForge는 1 GB까지의 덱 묶음을, BatteryForge는 폰 덱을 올리고 내린다.
    # PCBForge는 4 GB까지의 ODB++ 묶음을 올리고, 한 번에 바꾸기는 답을 9분까지 미룬다.
    apps|heax-hub|report-archive|odb-hub|partmanager|interconnectforge|thermalforge|dropforge|pcbforge|batteryforge)
      cat <<'EOF'
            client_max_body_size 0;
            proxy_request_buffering off;
            proxy_buffering off;
            proxy_read_timeout 600s;
EOF
      ;;
    # simflow: 입력 묶음 업로드(파트너 타일 T3) · /simflow/mcp 스트리밍 — 버퍼링을 끄지 않으면 큰 묶음이 nginx 임시 디스크에 통째로
    # 쌓이고 스트리밍이 60초 침묵에 끊긴다(docs/request-1027 HP-13). aireadyportal 과 같은 처리. 본문 크기 상한은 두지 않는다 — SimFlow 가
    # 스스로 거는 상한(종전 600MB 를 여기 베껴 두었다)이 그대로 막는다(사용자 결정 12-01 「파일 용량 제한 모두 없애라」, docs/local-workspace LW-13).
    simflow)
      cat <<'EOF'
            client_max_body_size 0;
            proxy_request_buffering off;
            proxy_buffering off;
            proxy_read_timeout 3600s;
EOF
      ;;
    # stcx-llm: 비스트리밍 생성이 60초를 넘는다(실측 60.1초에 504) · 요청 본문이 그림 base64 라 수십 MB 다(HP-13). 본문 크기 상한은 두지
    # 않는다(종전 200m — 사용자 결정 12-01, docs/local-workspace LW-13).
    stcx-llm)
      cat <<'EOF'
            client_max_body_size 0;
            proxy_buffering off;
            proxy_read_timeout 3600s;
EOF
      ;;
    # aireadyportal: 해석결과 업로드 최대 6GB · Abaqus 추출 동기 요청 최대 40분.
    # ⚠ proxy_request_buffering off 가 핵심이다 — 없으면 6GB 가 /tmp 에 쌓여 디스크를 채운다.
    # 상한 0(무제한)은 이제 템플릿의 전역 값과 같다(사용자 결정 12-01 — LW-13, 종전엔 이 location 에서만 풀었다). 버퍼링이 켜진 다른 경로
    # (/agent/ · /mcp-gw/ · 포털 `/` · arm 이 없는 라우트)의 본문도 제한 없이 /tmp 에 쌓인다 — / 파티션이 95% 찬 박스가 있었다(server-setup).
    aireadyportal)
      cat <<'EOF'
            client_max_body_size 0;
            proxy_request_buffering off;
            proxy_buffering off;
            proxy_read_timeout 3600s;
EOF
      ;;
    # *-mcp: 플랫폼마다의 MCP streamable-http 입구(routes.local.env — cae00 열 경로). /mcp-gw/ 와 같은 스트리밍 묶음이 없으면 전역 gzip ·
    # 버퍼링이 SSE 를 붙잡고 침묵 한도에 끊긴다. 침묵 한도는 /mcp-gw/ 와 같은 손잡이(NGINX_MCP_READ_TIMEOUT, 기본 1h) — cae00 이 conf 를 다시
    # 만들 때마다 손으로 넣던 값(docs/request-1123 HP-73). 위 이름들보다 뒤에 둔다 — 이름이 정해진 갈래가 먼저다.
    *-mcp)
      cat <<'EOF'
            proxy_buffering off;
            proxy_cache off;
            gzip off;
            proxy_read_timeout {{MCP_READ_TIMEOUT}};
            proxy_send_timeout {{MCP_READ_TIMEOUT}};
EOF
      ;;
  esac
  # 큰 응답 버퍼 — NGINX_LARGE_BUFFER_ROUTES 에 적은 라우트만(기본 끔 — docs/request-1123 HP-81). 큰 JSON 을 돌려주는 데이터허브 웹 경로는 응답이
  # 기본 버퍼(4k · 8k 여덟)를 넘어 /tmp 임시 파일에 쓰였다(cae00 7일 10만 건 남짓 — 끊김은 아니고 느려지며 / 파티션을 쓴다). 응답 하나가 버퍼를
  # 최대 2MB(64k × 32) 쓴다 — 도는 응답 수만큼 메모리를 쓰니 큰 응답을 내는 라우트에만 붙인다. 버퍼링을 끈 갈래에는 뜻이 없다.
  case " $LARGE_BUFFER_ROUTES " in
    *" $1 "*)
      cat <<'EOF'
            proxy_buffer_size 64k;
            proxy_buffers 32 64k;
            proxy_busy_buffers_size 128k;
EOF
      ;;
  esac
}

loc_block() {  # $1=id  $2=url  $3=plain(1 = 평문 HTTP 서버 블록)  (unquoted heredoc: ${} expands, \$ stays literal for nginx)
  local id="$1" url="$2" plain="${3:-0}"
  # Host — 기본은 받은 Host($host). NGINX_UPSTREAM_HOST_ROUTES 에 적은 라우트는 업스트림 주소의 Host($proxy_host) — 루프백에 묶은 FastMCP 앱
  # (데이터허브 셋 · MX 백서)은 DNS rebinding 막이로 포털 도메인 Host 를 421 로 거절해, 박스가 Host 만 바꾸는 중계를 따로 띄웠다(docs/request-1125 HP-72).
  # 공개 주소를 다시 짓는 앱은 X-Forwarded-Host 를 본다 — 그 줄은 그대로다.
  local host_var='$host'
  case " $UPSTREAM_HOST_ROUTES " in *" $id "*) host_var='$proxy_host' ;; esac
  # 평문(HTTP_PORT) 서버에서 TLS 로만 낼 라우트 — 루프백(이 박스의 게이트웨이 · 점검)만 받고 나머지는 403(docs/request-1125 HP-75).
  # MCP 클라이언트는 Authorization: Bearer 를 매 요청에 실어 http 주소를 등록하면 개인 토큰이 사내망에 평문으로 흐른다.
  local plain_only=""
  if [ "$plain" = 1 ] && _tls_only "$id"; then
    plain_only=$'            allow 127.0.0.1;\n            allow ::1;\n            deny all;\n'
  fi
  # X-Forwarded-Prefix = the SERVICE root prefix (first path segment of the id), so a prefix-aware
  # backend (e.g. HEAXHub's agent manifest building absolute installer/download URLs) can prepend it
  # and emit https://<host>/<id>/... rather than a prefix-less URL the portal would 404. For a nested
  # id like "mx-white-paper/api" the prefix is still the service root "/mx-white-paper".
  local svc="/${id%%/*}"
  # ⚠️ nginx inheritance: proxy_set_header is inherited from the outer level ONLY when the current
  # level declares NO proxy_set_header of its own. Declaring X-Forwarded-Prefix here therefore DROPS
  # every outer header — Host, X-Real-IP, X-Forwarded-For/-Proto/-Host, and (worst) Upgrade/
  # Connection. Measured effect: a WebSocket upgrade to /heax-hub/…/_stcore/stream came back 200
  # instead of 101 (streamlit never connects), and prefix-aware backends lost the X-Forwarded-Host
  # they use to rebuild public URLs. So re-declare the full set in every generated location.
  cat <<EOF
        location /${id}/ {
${plain_only}            proxy_set_header Host              ${host_var};
            proxy_set_header X-Real-IP         \$remote_addr;
            proxy_set_header X-Forwarded-For   \$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto \$scheme;
            proxy_set_header X-Forwarded-Host  \$http_host;
            proxy_set_header Upgrade           \$http_upgrade;
            proxy_set_header Connection        \$connection_upgrade;
            proxy_set_header X-Forwarded-Prefix ${svc};
$(loc_extras "${id}")
            proxy_pass ${url};
        }
EOF
  # Slashless entry point, OPT-IN per id. `location /id/` does not match a bare `/id`, so
  # without this the request falls to the portal catch-all and returns the portal SPA with
  # HTTP 200 — the user sees the portal home instead of the service, with nothing signalling why.
  #
  # Not enabled for everyone on purpose: a 301 changes what already-working clients see, and
  # some turn a POST /id into GET /id/ when they follow it. Existing services have shipped
  # without it, so opting them in is their owners' call, not a side effect of adding STE.
  # To enable another service, add its id to this list.
  case " ste " in
    *" $id "*) printf '        location = /%s { return 301 /%s/; }\n' "$id" "$id" ;;
  esac
  # *-mcp 의 끝 슬래시 — 앱 MCP 는 '/mcp/' 에 '/mcp' 로 307 을 내는데 Location 이 포털 접두(/<id>/)를 모르고(셋은 443 으로 불러도 http:// 로
  # 내려갔다 — 11-13 실측) 포털 루트 /mcp(SPA)로 샜다. 접두를 아는 상대 주소로 308(POST 본문을 그대로 다시 보낸다 — docs/request-1125 HP-74).
  # 업스트림이 루트를 가리킬 때만이다 — 길이 있는 주소(…/mcp/)를 적은 라우트는 이미 그 길로 간다.
  case "$id" in
    *-mcp)
      if [[ "$url" =~ ^https?://[^/]+/$ ]]; then
        printf '        location = /%s/mcp/ {\n%s            return 308 /%s/mcp;\n        }\n' "$id" "$plain_only" "$id"
      fi ;;
  esac
  # 반대 경우 — 포털이 **같은 이름의 자기 SPA 페이지**를 가진 id. nginx 는 prefix location
  # (`/id/`)에 대해 슬래시 없는 `/id` 를 자동으로 301 `/id/` 한다(실측: /apps·/heax-hub·
  # /report-archive 모두). 그래서 포털의 /apps(플랫폼 타일)는 주소로 들어가거나 새로고침하면
  # HEAX Hub 의 앱 호스팅으로 넘어갔다 — 링크 클릭(SPA 내부 이동)만 멀쩡해 발견이 늦었다.
  # 정확일치 location 이 prefix 보다 먼저 매치되므로 그 한 줄로 포털에 되돌린다.
  # `= /apps/` 까지 되돌리는 이유 — 301 은 브라우저가 **영구 캐시**한다. 이미 한 번 넘어간
  # 사람은 conf 를 고쳐도 계속 /apps/ 로 간다. 앱 호스팅이 실제로 쓰는 건 /apps/<id>/ 라
  # 빈 /apps/ 를 포털로 돌려도 잃는 게 없다(prefix 는 그대로 Caddy 로 간다).
  case " apps " in
    *" $id "*)
      printf '        location = /%s { proxy_pass http://127.0.0.1:{{PORTAL_PORT}}; }\n' "$id"
      printf '        location = /%s/ { proxy_pass http://127.0.0.1:{{PORTAL_PORT}}; }\n' "$id" ;;
  esac
}

# 박스별 오버레이 — routes.env 는 git 추적이라 dev·cae00 이 같은 파일을 쓴다. 그런데 ste 처럼
# 박스마다 주소가 다른 항목이 있고, deploy 의 git_update 가 `git reset --hard` 를 걸어 로컬
# 수정을 매번 지운다(stash 로 치워진다). 그래서 손으로 고칠 방법이 아예 없었다.
# routes.local.env(gitignore)가 있으면 같은 키를 덮어쓴다 — 없는 키는 base 그대로다.
ROUTES_LOCAL="$REPO_ROOT/backend/config/routes.local.env"
ROUTES_MERGED="$ROUTES_FILE"
if [ -f "$ROUTES_LOCAL" ]; then
  _merged="$(mktemp)"; trap 'rm -f "$_merged"' EXIT
  # local 이 정의한 키 목록(주석·빈 줄 제외)
  _lkeys="$(sed -n 's/^[[:space:]]*\([A-Za-z0-9_/-][A-Za-z0-9_/-]*\)[[:space:]]*=.*/\1/p' "$ROUTES_LOCAL")"
  # base 에서 그 키들만 빼고 복사한 뒤 local 을 덧붙인다(= local 이 이긴다).
  # xargs 는 쓰지 않는다 — 주석 줄의 홑따옴표에 걸려 죽는다(실측).
  while IFS= read -r _l || [ -n "$_l" ]; do
    _k="${_l%%=*}"; _k="${_k#"${_k%%[![:space:]]*}"}"; _k="${_k%"${_k##*[![:space:]]}"}"
    case "$_l" in ''|\#*) printf '%s\n' "$_l"; continue ;; esac
    if printf '%s\n' "$_lkeys" | grep -qxF "$_k"; then continue; fi
    printf '%s\n' "$_l"
  done < "$ROUTES_FILE" > "$_merged"
  cat "$ROUTES_LOCAL" >> "$_merged"
  ROUTES_MERGED="$_merged"
  echo "  · routes.local.env 오버레이: $(printf '%s\n' "$_lkeys" | grep -c .)개 키 재정의"
fi

# 같은 키가 **한 파일 안에서** 중복돼도 마지막 값이 이기게 최종 dedupe 한다 — 중복을 그대로
# 흘리면 location 이 두 번 생성돼 nginx 가 [emerg] duplicate location 으로 즉사한다
# (cae00 실사고 2026-09-04: routes.local.env 에 ste= 두 줄 → /health 000).
_dedup="$(mktemp)"
awk '
  /^[[:space:]]*(#|$)/ { next }
  /=/ {
    key=$0; sub(/=.*/, "", key); gsub(/^[ \t]+|[ \t]+$/, "", key)
    if (!(key in seen)) order[++n]=key
    seen[key]=$0
  }
  END { for (i=1; i<=n; i++) print seen[order[i]] }
' "$ROUTES_MERGED" > "$_dedup"
# 주석 줄에도 '=' 가 흔하다(예시 URL) — 실키 줄만 센다. 안 그러면 매번 가짜 '접음' 경고가 뜬다.
_before="$(grep -vE '^[[:space:]]*(#|$)' "$ROUTES_MERGED" | grep -c '=' || true)"
_after="$(grep -c '=' "$_dedup" 2>/dev/null || echo 0)"
[ "$_before" != "$_after" ] && echo "  ⚠ 중복 라우트 키 $((_before - _after))건 접음(마지막 값 승) — 라우트 파일 정리 권장"
ROUTES_MERGED="$_dedup"

# STE 주소는 박스마다 다르다. 오버레이가 없는데 base 에 (사설망) ste 주소가 살아 있으면 그 박스는
# 남의 dev VM 주소를 물려받아 죽은 upstream 라우트가 생긴다(cae00 이 정확히 그 상태였다). 경고한다.
if [ ! -f "$ROUTES_LOCAL" ]; then
  _ste_host="$(sed -n 's|^[[:space:]]*ste=[[:space:]]*http://\([^:/]*\).*|\1|p' "$ROUTES_MERGED" 2>/dev/null | head -1)"
  case "$_ste_host" in
    10.*|192.168.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*)
      echo "  ⚠ routes.local.env 없음 + base ste= 가 사설망 주소($_ste_host) — 이 박스 전용 STE 주소를 routes.local.env 에 두거나 base 의 ste= 를 비활성화하세요(안 그러면 죽은 /ste/ upstream 이 생깁니다)." >&2 ;;
  esac
fi

# /ste/ 결과 파일 제한 — 기본 끔(docs/request-1027 HP-47 · 사용자 결정 D-6). 사내 클라이언트 한 대가 d3hsp(수 GB)를 처음부터 되풀이해
# 받아 하루 수 TB 를 끌어간 적이 있다 — 다른 /ste/ 사용자가 느려지면 infra/.env 한 줄로 켠다. 결과 파일(result.zip · result/file/…)에만
# 걸린다 — 화면 API · 업로드는 그대로다(http 레벨 map 으로 고르고, 키가 빈 요청은 limit_conn 이 세지 않는다).
#   NGINX_STE_RESULT_RATE  연결 하나의 내려받기 속도(바이트/초, k·m) — 예 20m
#   NGINX_STE_RESULT_CONN  한 주소에서 동시에 받는 결과 파일 수 — 예 2(넘으면 429)
STE_RESULT_RATE="${NGINX_STE_RESULT_RATE:-}"; STE_RESULT_CONN="${NGINX_STE_RESULT_CONN:-}"
if [ -n "$STE_RESULT_RATE" ] && [[ ! "$STE_RESULT_RATE" =~ ^[1-9][0-9]*[kKmM]?$ ]]; then
  echo "  ✗ NGINX_STE_RESULT_RATE 값('$STE_RESULT_RATE')을 쓰지 않는다 — 숫자에 k·m 하나(예 20m). 속도 제한 없이 만든다" >&2; STE_RESULT_RATE=""
fi
if [ -n "$STE_RESULT_CONN" ] && [[ ! "$STE_RESULT_CONN" =~ ^[1-9][0-9]*$ ]]; then
  echo "  ✗ NGINX_STE_RESULT_CONN 값('$STE_RESULT_CONN')을 쓰지 않는다 — 1 이상의 정수(예 2). 연결 제한 없이 만든다" >&2; STE_RESULT_CONN=""
fi
# 큰 응답 버퍼를 붙일 라우트 — 기본 비움(끔, docs/request-1123 HP-81). 라우트 이름(routes.env · routes.local.env 의 키)을 쉼표(또는 따옴표 안
# 빈칸)로 가른다 — infra/.env 는 셸이 읽으니 따옴표 없는 빈칸은 뒤 낱말을 명령으로 돌린다.
#   NGINX_LARGE_BUFFER_ROUTES  예 failuretrace,rootdesign
# 이름 꼴이 아닌 것은 버리고, 라우트에 없는 이름은 아래(라우트를 다 만든 뒤) 알린다 — 오타가 조용히 '안 붙음' 이 되지 않게.
LARGE_BUFFER_ROUTES=""
for _r in $(printf '%s' "${NGINX_LARGE_BUFFER_ROUTES:-}" | tr ',' ' '); do
  if [[ "$_r" =~ ^[A-Za-z0-9_][A-Za-z0-9_/-]*$ ]]; then LARGE_BUFFER_ROUTES+="$_r "
  else echo "  ✗ NGINX_LARGE_BUFFER_ROUTES 의 '$_r' 는 라우트 이름 꼴이 아니라 버렸다(routes.env 의 키 — 예 failuretrace)" >&2; fi
done
LARGE_BUFFER_ROUTES="${LARGE_BUFFER_ROUTES% }"
# 라우트 이름 목록 손잡이를 읽는다 — 위 NGINX_LARGE_BUFFER_ROUTES 와 같은 꼴(쉼표 · 이름 꼴만, 틀린 것은 버리고 알린다). $2 는 받는 특수 낱말.
_route_list() {  # $1=손잡이 이름 [$2=특수 낱말] → 공백으로 가른 이름들
  local out="" r parts=()
  IFS=', ' read -ra parts <<<"${!1:-}"     # read -a 로 쪼갠다 — 따옴표 없는 for 는 '*-mcp' 를 현재 폴더의 파일 이름으로 푼다
  for r in ${parts[@]+"${parts[@]}"}; do
    if [ -n "${2:-}" ] && [ "$r" = "$2" ]; then out+="$r "
    elif [[ "$r" =~ ^[A-Za-z0-9_][A-Za-z0-9_/-]*$ ]]; then out+="$r "
    else echo "  ✗ $1 의 '$r' 는 라우트 이름 꼴이 아니라 버렸다(routes.env 의 키 — 예 failuretrace-mcp)" >&2; fi
  done
  printf '%s' "${out% }"
}
# 업스트림 주소의 Host 를 보낼 라우트 — 기본 비움(끔, docs/request-1125 HP-72). 예 NGINX_UPSTREAM_HOST_ROUTES=failuretrace-mcp,mx-white-paper-mcp
UPSTREAM_HOST_ROUTES="$(_route_list NGINX_UPSTREAM_HOST_ROUTES)"
# 평문 서버에서는 루프백만 받을 라우트(TLS 로만 낸다, HP-75). '*-mcp' 한 낱말은 이름이 -mcp 로 끝나는 라우트 전부다. 기본은 '*-mcp' 다(사용자 결정
# 11-28 — 개인 토큰이 평문으로 흐르지 않게). 비우거나 줄이 없으면 기본, 박스가 끄려면 'none'.
# TLS 가 꺼진 박스(ENABLE_TLS 가 true 가 아님)에서는 버린다 — 켜면 그 라우트를 밖에서 아예 못 쓰게 된다. 박스가 적은 값이면 ⚠, 기본값이면 알리기만.
TLS_ONLY_DEFAULT=0
case "${NGINX_TLS_ONLY_ROUTES:-}" in
  none) TLS_ONLY_ROUTES="" ;;
  '')   TLS_ONLY_ROUTES='*-mcp'; TLS_ONLY_DEFAULT=1 ;;
  *)    TLS_ONLY_ROUTES="$(_route_list NGINX_TLS_ONLY_ROUTES '*-mcp')" ;;
esac
if [ -n "$TLS_ONLY_ROUTES" ] && [ "${ENABLE_TLS:-false}" != "true" ]; then
  if [ "$TLS_ONLY_DEFAULT" = 1 ]; then
    echo "  · 평문 막기(NGINX_TLS_ONLY_ROUTES 기본 *-mcp)는 쓰지 않는다 — TLS 가 꺼진 박스다(ENABLE_TLS)"
  else
    echo "  ⚠ NGINX_TLS_ONLY_ROUTES 를 쓰지 않는다 — TLS 가 꺼진 박스다(ENABLE_TLS). 켜면 그 라우트를 밖에서 아예 못 쓴다" >&2
  fi
  TLS_ONLY_ROUTES=""
fi
_tls_only() {  # $1=id → 0 = 평문 서버에서 루프백만
  case " $TLS_ONLY_ROUTES " in *" $1 "*) return 0 ;; esac
  case "$1" in *-mcp) case " $TLS_ONLY_ROUTES " in *" *-mcp "*) return 0 ;; esac ;; esac
  return 1
}
_ste_result_re='"~^/ste/api/jobs/[^/]+/result(\.zip|/file/)"'
http_extras=""
if [ -n "$STE_RESULT_RATE" ]; then
  http_extras+="    map \$uri \$ste_result_rate { ${_ste_result_re} ${STE_RESULT_RATE}; default 0; }"$'\n'
fi
if [ -n "$STE_RESULT_CONN" ]; then
  http_extras+="    map \$uri \$ste_result_key { ${_ste_result_re} \$binary_remote_addr; default \"\"; }"$'\n'
  http_extras+="    limit_conn_zone \$ste_result_key zone=ste_result:10m;"$'\n'
fi

locations=""          # 평문(HTTP_PORT) 서버 — 템플릿의 {{LOCATIONS}}
locations_tls=""      # TLS 서버 — 평문 서버와 같되 TLS 로만 낼 라우트의 루프백 제한이 없다(HP-75)
count=0
_route_ids=""
if [ -f "$ROUTES_MERGED" ]; then
  while IFS= read -r raw || [ -n "$raw" ]; do
    line="$(printf '%s' "$raw" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    case "$line" in ''|\#*) continue ;; esac
    case "$line" in *=*) ;; *) continue ;; esac
    id="$(printf '%s' "${line%%=*}" | xargs)"
    url="$(printf '%s' "${line#*=}" | xargs)"
    [ -n "$id" ] && [ -n "$url" ] || continue
    # proxy_pass semantics: a trailing-slash/path URI makes nginx STRIP the /<id>/ prefix; a bare
    # host PASSES it through. Our proxied services all serve at their root (Caddy / FastAPI / `serve`)
    # and bake the base into their assets, so we always want STRIP. Normalize: if the URL is just a
    # host with NO path (e.g. http://h:5173), append "/" so the prefix is stripped — regardless of
    # whether routes.env had the slash. A URL that already has a path (…/api/, …/dashboard/) is left
    # as-is (it maps /<id>/ → that path).
    case "$url" in
      http://*/*|https://*/*) : ;;                 # already has a path → leave as-is
      http://*|https://*)     url="${url%/}/" ;;    # bare host → force trailing slash (strip)
    esac
    locations="${locations}$(loc_block "$id" "$url" 1)"$'\n'
    locations_tls="${locations_tls}$(loc_block "$id" "$url" 0)"$'\n'
    count=$((count + 1))
    _route_ids+=" $id"
  done < "$ROUTES_MERGED"
fi
for _r in $LARGE_BUFFER_ROUTES; do
  case "$_route_ids " in *" $_r "*) ;; *) echo "  ⚠ NGINX_LARGE_BUFFER_ROUTES 의 '$_r' 는 라우트에 없다 — 큰 응답 버퍼가 아무 데도 붙지 않았다(routes.env · routes.local.env 의 키를 본다)" >&2 ;; esac
done
for _r in $UPSTREAM_HOST_ROUTES; do
  case "$_route_ids " in *" $_r "*) ;; *) echo "  ⚠ NGINX_UPSTREAM_HOST_ROUTES 의 '$_r' 는 라우트에 없다 — 업스트림 Host 가 아무 데도 붙지 않았다(routes.env · routes.local.env 의 키를 본다)" >&2 ;; esac
done
for _r in $TLS_ONLY_ROUTES; do
  [ "$_r" = '*-mcp' ] && continue
  case "$_route_ids " in *" $_r "*) ;; *) echo "  ⚠ NGINX_TLS_ONLY_ROUTES 의 '$_r' 는 라우트에 없다 — 평문 막기가 아무 데도 붙지 않았다(routes.env · routes.local.env 의 키를 본다)" >&2 ;; esac
done
if [ -n "$TLS_ONLY_ROUTES" ]; then
  _tls_n=0; for _r in $_route_ids; do _tls_only "$_r" && _tls_n=$((_tls_n + 1)); done
  echo "  · 평문 서버(:${HTTP_PORT})에서 루프백만 받는 라우트 ${_tls_n}개 — 밖에서는 https 로만(NGINX_TLS_ONLY_ROUTES=${TLS_ONLY_ROUTES// /,}$([ "$TLS_ONLY_DEFAULT" = 1 ] && echo ' — 기본') · 끄기 none)"
fi

# 스트리밍 두 경로의 침묵 한도(proxy_read_timeout) — infra/.env 의 손잡이 둘. 템플릿(HTTP 서버)과 아래 TLS 사본은 같은 토큰을
# 쓰고 값은 맨 끝의 sed 한 곳에서 들어간다. 종전엔 `1h` 리터럴이 두 파일에 따로 박혀 손으로 맞췄다.
#   NGINX_AGENT_READ_TIMEOUT (기본 50400s = 14시간) — /agent/ (챗·심의 SSE). 침묵 한도라 신호를 내는 심의는 끊지 않는다. 1시간이던
#     동안은 좌석 20석 넘는 패널의 LLM 호출 한 번(재시도 포함 3608초)이 조용한 사이에 끊겼고, 심의는 서버에서 계속 도는데
#     화면의 '다시 시도' 가 두 번째 심의를 나란히 돌렸다. 포털 릴레이(AGENT_STREAM_IDLE_TIMEOUT_S, 기본 46800초)보다 커야 한다.
#   NGINX_MCP_READ_TIMEOUT   (기본 1h) — /mcp-gw/ (개인 Claude 의 MCP). 게이트웨이의 도구 호출 1건 바깥 기한(660초)보다 커야 한다.
# 값은 숫자에 단위 하나(s·m·h·d, 없으면 초)만 받는다. 모양이 틀린 값을 그대로 넣으면 nginx 가 [emerg] 로 즉사해 정문이 000 이 되고,
# `/`·`&` 가 섞이면 맨 끝의 sed 치환부터 깨진다 — 버리고 기본값으로 만든다(손잡이 한 줄의 오타로 정문이 내려가지 않게).
# ⚠ 0 은 '끔' 이 아니다 — nginx 는 0 을 '즉시 끊는다' 로 읽는다(다른 손잡이들의 0=끔 과 반대다). 끄는 값은 없다 — 크게 적는다.
_nginx_time() {  # $1=손잡이 이름 $2=기본값 → 쓸 값
  local v="${!1:-}"
  if [ -z "$v" ]; then printf '%s' "$2"; return; fi
  if [[ "$v" =~ ^[0-9]+[smhd]?$ ]] && [[ ! "$v" =~ ^0+[smhd]?$ ]]; then printf '%s' "$v"; return; fi
  echo "  ✗ $1 값('$v')을 쓰지 않는다 — 숫자에 단위 하나(s·m·h·d)만 받고 0 은 받지 않는다(nginx 의 0 은 '끔' 이 아니라 '즉시 끊는다'). 기본값 $2 로 만든다" >&2
  printf '%s' "$2"
}
_nginx_secs() {  # $1=위 모양의 값 → 초(10# — 앞자리 0 을 8진수로 읽지 않게)
  local n="${1%[smhd]}"
  case "$1" in *m) echo $((10#$n * 60)) ;; *h) echo $((10#$n * 3600)) ;; *d) echo $((10#$n * 86400)) ;; *) echo $((10#$n)) ;; esac
}
AGENT_READ_TIMEOUT="$(_nginx_time NGINX_AGENT_READ_TIMEOUT 50400s)"
MCP_READ_TIMEOUT="$(_nginx_time NGINX_MCP_READ_TIMEOUT 1h)"
STE_READ_TIMEOUT="$(_nginx_time NGINX_STE_READ_TIMEOUT 600s)"
# 모든 라우트의 기본 침묵 한도(http 레벨 — location 이 정한 값이 앞선다, docs/request-1123 HP-79). 읽기 · 쓰기 둘 다 이 값이다.
#   NGINX_PROXY_READ_TIMEOUT (기본 600s) — 없으면 nginx 기본 60s 라 데이터허브 웹 경로 · 포털 `/` 의 긴 요청이 504 로 끊겼다.
PROXY_READ_TIMEOUT="$(_nginx_time NGINX_PROXY_READ_TIMEOUT 600s)"
# worker 의 열린 파일 한도(docs/request-1123 HP-80).
#   NGINX_WORKER_RLIMIT_NOFILE (기본 65536) — 1 이상의 정수. 이 셸의 hard 한도(nginx 를 띄우는 start.sh · update-all 이 같은 셸에서 이 생성기를
#     부른다)보다 크면 hard 로 낮춘다 — 넘는 값은 nginx 가 기동 때 알림만 남기고 soft 를 그대로 둬, 적은 값이 먹었다고 오해하게 된다.
WORKER_RLIMIT_NOFILE="${NGINX_WORKER_RLIMIT_NOFILE:-65536}"
if [[ ! "$WORKER_RLIMIT_NOFILE" =~ ^[1-9][0-9]{0,8}$ ]]; then
  echo "  ✗ NGINX_WORKER_RLIMIT_NOFILE 값('$WORKER_RLIMIT_NOFILE')을 쓰지 않는다 — 1 이상의 정수(예 65536). 기본값 65536 으로 만든다" >&2
  WORKER_RLIMIT_NOFILE=65536
fi
_nofile_hard="$(ulimit -Hn 2>/dev/null || true)"
if [[ "$_nofile_hard" =~ ^[0-9]+$ ]] && [ "$WORKER_RLIMIT_NOFILE" -gt "$_nofile_hard" ]; then
  echo "  ⚠ NGINX_WORKER_RLIMIT_NOFILE($WORKER_RLIMIT_NOFILE)이 이 셸의 열린 파일 hard 한도($_nofile_hard)보다 커서 $_nofile_hard 로 만든다" >&2
  WORKER_RLIMIT_NOFILE="$_nofile_hard"
fi
# 침묵 한도의 순서 — 포털 릴레이 < nginx /agent/. 뒤집히면 nginx 가 먼저 끊어, 포털이 낼 문구(손잡이 이름·'심의는 계속 돈다')
# 대신 화면에 사유 없는 'network error' 만 남는다. 포털 값은 start.sh 가 넘기는 infra/.env 가 먼저고 없으면 backend/.env, 그것도
# 없으면 코드 기본값이다. 포털 쪽을 0(끔)으로 둔 박스는 nginx 가 유일한 한도라 보지 않는다. 알리기만 한다(conf 는 그대로 만든다).
_idle="${AGENT_STREAM_IDLE_TIMEOUT_S:-}"
if [ -z "$_idle" ] && [ -f "$REPO_ROOT/backend/.env" ]; then
  # 못 읽어도(권한) 생성은 계속한다 — 이 스크립트는 set -e·pipefail 이라 맨 대입이면 여기서 조용히 끝나 정문 conf 가 안 만들어진다.
  _idle="$(sed -n 's/^[[:space:]]*AGENT_STREAM_IDLE_TIMEOUT_S=[[:space:]]*//p' "$REPO_ROOT/backend/.env" 2>/dev/null | tail -1 | sed 's/[[:space:]]*#.*$//' | tr -d '"'"'"' \r')" || _idle=""
fi
_idle="${_idle:-46800}"; _idle="${_idle%%.*}"
if [[ "$_idle" =~ ^[0-9]+$ ]] && [ "$((10#$_idle))" -gt 0 ] && [ "$(_nginx_secs "$AGENT_READ_TIMEOUT")" -le "$((10#$_idle))" ]; then
  echo "  ⚠ NGINX_AGENT_READ_TIMEOUT($AGENT_READ_TIMEOUT)이 포털의 AGENT_STREAM_IDLE_TIMEOUT_S(${_idle}초)보다 크지 않다 — 조용한 심의를 nginx 가 먼저 끊어 화면에 사유가 안 나간다. nginx 값을 더 크게 적는다(infra/.env)" >&2
fi

# Streaming locations (chat SSE + MCP streamable-http). The HTTP server has these hardcoded in
# the template; the TLS server (built here) MUST carry the same, or /agent (chat) and /mcp-gw
# (personal-Claude MCP) would fall through to the buffered catch-all over HTTPS. Keep in sync
# with hwax.conf.tmpl. proxy_pass with a trailing slash STRIPs the /<loc>/ prefix.
stream_locations="$(cat <<'EOF'
        location /agent/ {
            proxy_pass http://127.0.0.1:{{PORTAL_PORT}};
            proxy_buffering off; proxy_cache off; gzip off;
            proxy_read_timeout {{AGENT_READ_TIMEOUT}}; proxy_connect_timeout 10s;
        }
        # ⚠ **무인증 진단 엔드포인트는 밖으로 열지 않는다.** 게이트웨이의 `/health`·
        # `/tools-map` 은 Bearer 를 안 본다(오케스트레이터가 싸게 프로브하라고 그렇게 뒀다).
        # 그런데 `/mcp-gw/` 를 통째로 프록시하면 그게 **외부 오리진에서 그대로 보인다** —
        # 실측으로 `/mcp-gw/tools-map` 이 200·43KB(도구 473종 → 앱 매핑 전체)를 냈다.
        # 인증을 지나는 `/mcp-gw/mcp` 와 `/mcp-gw/api/` 만 남긴다(6차가 `/health` 본문에서
        # 권한 지도를 뺐지만, 형제 `/tools-map` 은 그대로였다 — 7차 감사).
        # `/internal/…`(결과 손잡이 원문 창구 — 서비스 자격 전용, docs/token-saving/offload-v2.md 3-3)도 겹쳐 막는다 — 게이트웨이도
        # X-Forwarded-* 가 실린 요청을 거절하지만 문 앞에서 한 번 더 닫는다.
        location ~ ^/mcp-gw/(health|tools-map|refresh|conn-invalidate|internal) {
            return 404;
        }
        location /mcp-gw/ {
            proxy_pass http://127.0.0.1:9110/;
            proxy_buffering off; proxy_cache off; gzip off;
            proxy_read_timeout {{MCP_READ_TIMEOUT}}; proxy_connect_timeout 10s;
        }
EOF
)"

# Build the optional TLS server block (same locations + the cert, when ENABLE_TLS=true).
# Cert/key are under the repo, which is bind-mounted at /workspace inside the nginx container.
tls_server=""
if [ "${ENABLE_TLS:-false}" = "true" ]; then
  # ⚠ 절대경로를 주면 `/workspace//etc/…` 가 되고, 그 전에 nginx 컨테이너에는 리포(/workspace)만 바인드돼 호스트 경로가
  #   보이지도 않는다 — nginx 가 인증서를 못 열어 즉사한다. 백엔드(tlscert.py)는 절대경로를 받지만 여기는 못 받는다.
  #   사내 발급본은 infra/tls/ 아래에 두고 리포 루트 상대경로로 적는다(2026-09-27 감사).
  for _tp in "${TLS_CERT_PATH:-}" "${TLS_KEY_PATH:-}"; do
    case "$_tp" in /*|*../*) echo "✗ TLS_CERT_PATH·TLS_KEY_PATH 는 리포 루트 **안의 상대경로**여야 한다($_tp) — nginx 컨테이너에는 /workspace(리포)만 바인드된다. 인증서를 infra/tls/ 에 두라" >&2; exit 1 ;; esac
  done
  CERT_C="/workspace/${TLS_CERT_PATH:-infra/tls/hwax.crt}"
  KEY_C="/workspace/${TLS_KEY_PATH:-infra/tls/hwax.key}"
  tls_server="$(cat <<EOF

    # HTTPS — main entry. Self-signed until the corp cert is dropped in at the same paths.
    server {
        listen {{HTTPS_PORT}} ssl;
        server_name {{TLS_SERVER_NAME}};
        ssl_certificate     ${CERT_C};
        ssl_certificate_key ${KEY_C};
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_session_cache shared:SSL:4m;

        add_header X-Content-Type-Options "nosniff" always;
        add_header Referrer-Policy \$hwax_referrer_policy always;

${locations_tls}${stream_locations}        location / {
            proxy_pass http://127.0.0.1:{{PORTAL_PORT}};
        }
    }
EOF
)"
fi

# Assemble: inject {{LOCATIONS}} (HTTP server) → inject {{TLS_SERVER}} → substitute the tokens.
TMP1="$(mktemp)"; TMP2="$(mktemp)"; trap 'rm -f "$TMP1" "$TMP2"' EXIT
{ sed '/{{LOCATIONS}}/,$d' "$TMPL"; printf '%s' "$locations"; sed '1,/{{LOCATIONS}}/d' "$TMPL"; } > "$TMP1"
{ sed '/{{HTTP_EXTRAS}}/,$d' "$TMP1"; printf '%s' "$http_extras"; sed '1,/{{HTTP_EXTRAS}}/d' "$TMP1"; } > "$TMP2"
{ sed '/{{TLS_SERVER}}/,$d' "$TMP2"; printf '%s' "$tls_server"; sed '1,/{{TLS_SERVER}}/d' "$TMP2"; } \
  | sed -e "s/{{HTTP_PORT}}/${HTTP_PORT}/g" \
        -e "s/{{PORTAL_PORT}}/${PORTAL_PORT}/g" \
        -e "s/{{HTTPS_PORT}}/${HTTPS_PORT:-443}/g" \
        -e "s/{{AGENT_READ_TIMEOUT}}/${AGENT_READ_TIMEOUT}/g" \
        -e "s/{{MCP_READ_TIMEOUT}}/${MCP_READ_TIMEOUT}/g" \
        -e "s/{{STE_READ_TIMEOUT}}/${STE_READ_TIMEOUT}/g" \
        -e "s/{{PROXY_READ_TIMEOUT}}/${PROXY_READ_TIMEOUT}/g" \
        -e "s/{{WORKER_RLIMIT_NOFILE}}/${WORKER_RLIMIT_NOFILE}/g" \
        -e "s/{{TLS_SERVER_NAME}}/${TLS_SERVER_NAME:-_}/g" > "$OUT"

tls_note=""; [ "${ENABLE_TLS:-false}" = "true" ] && tls_note=" + TLS :${HTTPS_PORT:-443}"
echo "✓ generated $OUT  (routes file: backend/${ROUTES_PATH}, ${count} system route(s)${tls_note})"

# 생성 직후 자체 검증 — 깨진 conf 로 nginx 를 띄우면 [emerg] 즉사해 정문이 000 이 된다.
# SIF 가 있는 박스에서만 검사하고, 실패해도 경고만 한다(포털 기동 자체를 막지 않는다 —
# 원인 문구가 여기서 이미 찍히므로 뒤의 000 이 미궁이 되지 않는다).
NGX_SIF="$REPO_ROOT/infra/apptainer/nginx.sif"
if [ -f "$NGX_SIF" ]; then
  APPT="apptainer"
  for c in "$REPO_ROOT"/infra/apptainer/bin-*/usr/bin/apptainer; do [ -x "$c" ] && { APPT="$c"; break; }; done
  if ! _t="$("$APPT" exec --bind "$REPO_ROOT:/workspace" "$NGX_SIF" \
              nginx -c /workspace/infra/nginx/hwax.conf -t 2>&1)"; then
    echo "  ✗ 생성된 conf 가 nginx -t 검증 실패 — 이대로 재기동하면 정문이 000 이 된다:" >&2
    printf '%s\n' "$_t" | tail -4 | sed 's/^/      /' >&2
  fi
fi
