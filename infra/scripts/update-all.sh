#!/usr/bin/env bash
# cae00 원커맨드 최신화 — 코드+아티팩트+데이터+챗스택+게이트웨이 config 정합+헬스게이트를 한 번에.
#
#   ./infra/scripts/update-all.sh                # 전부 (표준 운영 최신화)
#   ./infra/scripts/update-all.sh --forge11      # 별도 경로에 11종 검토판 설치·검증. --verify를 붙이면 설치본만 검사한다.
#   SF_RESTORE_DB=1 ./infra/scripts/update-all.sh   # SignalForge DB를 Drive 최신 덤프로 시드/갱신
#   NO_GIT_RESET=1  ./infra/scripts/update-all.sh   # 로컬 수정 보존(soft pull) 모드
#   AGENT_RESTART_FORCE=1 ./infra/scripts/update-all.sh   # 도는·줄 선 심의가 있어도 포털·nginx·허브·에이전트 서버·게이트웨이·SignalForge 를 재기동(심의가 전부 끊긴다)
#       기본은 그 반대다 — 심의가 있으면 포털·nginx·허브 재기동(§2), 게이트웨이 재프로비저닝(§5)을 건너뛰고 ○ 로 남긴다. SignalForge(§2) ·
#       signalforge-mcp · 게이트웨이 · 에이전트 서버(§4) 재기동은 먼저 도는 심의를 한 번 기다리고(아래 HWAX_DELIB_WAIT_S — 기다림은 그 실행에
#       하나다, 10-31 A25), 못 끝나면 건너뛰고 ○ 로 남긴다. 포털과 허브는 그 동안 새 이미지·frontend/dist·앱 SIF 도 받지 않는다(옛 프로세스가 그대로 돈다).
#       강행하면 1h 의 비우기 깃발은 세우되 도는 카드 대조를 기다리지 않는다.
#   LLM_ROUTER_RESTART_FORCE=1 ./infra/scripts/update-all.sh   # LLM 라우터를 지나는 요청이 있어도 라우터를 재기동한다(풀을 껐으면 내린다) —
#       그 스트림이 끊긴다. 기본은 미루고 ○ 로 남긴다(1i · §4 · §4 뒤). 넘는 것은 **도는 요청 검사 하나뿐이다** — 풀을 끈 뒤 내리기는 강행해도
#       재기동을 미룬 서비스가 있거나 §2·§4 가 깨끗이 끝나지 않았거나 사본이 아직 라우터를 가리키면 미룬다(그 프로세스가 아직 라우터 주소를
#       쥐고 있다 — 내리면 그 LLM 호출이 끊긴다). 라우터는 infra/.env 의 LLM_UPSTREAMS 한 줄로 켠다(docs/llm-pool).
#   1h) 리스크 검토 비우기의 손잡이(전부 선택 — 안 적으면 기본값). 깃발은 에이전트 서버 /drain 이고 사람이 보고·세우는 것은
#   ./infra/scripts/review-drain.sh 다.
#     HWAX_DRAIN_TTL_S=1800     깃발 수명(초). § 머리마다 다시 늘린다 — update-all 이 죽으면 마지막으로 늘린 때부터 이만큼 뒤에 풀린다.
#                               21600(엔진이 요청 하나에 받는 상한)에서 자른다.
#     HWAX_DRAIN_WAIT_S=300     깃발을 세운 뒤 도는 카드 대조가 끝나기를 기다리는 한도(초, 0 = 기다리지 않는다). 넘기면 끊고 간다 —
#                               끊긴 호출은 리스크 앱이 차감 없이 다시 돌린다.
#     HWAX_DRAIN_GRACE_S=1800   재기동을 미룬 실행의 끝 — 도는 심의가 0 이 된 뒤 새 패널을 멈춰 두는 창(초). 그 안에 다시 돌리면 미룸 없이 지나간다.
#     HWAX_DRAIN_MAX_S=46800    그 깃발의 최대 수명(초).
#     HWAX_AGENT_URL=http://127.0.0.1:9009   비우기가 부르는 에이전트 서버(시험이 바꿔 끼운다).
#   §2·§4) 에이전트 서버 · 게이트웨이 · SignalForge 재기동 앞의 새 심의 멈춤(docs/delib-ops O1 — 엔진이 /drain scope delib 을 아는 판부터,
#     10-31 A25 — 게이트웨이 · SignalForge 까지 넓혔다. 도는 좌석은 게이트웨이로 도구를 부른다).
#     HWAX_DELIB_WAIT_S=600     셋 가운데 처음으로 재기동할 것(§2 의 SignalForge → §4 의 signalforge-mcp · 게이트웨이 · 에이전트 서버 차례)에서
#                               도는 심의가 있으면 새 심의를 멈추고(새 시작 · 이어하기는 '점검 중' 으로 거절되고 줄 선 심의는 붙잡힌다) 도는 것이
#                               끝나기를 기다리는 한도(초, 0 = 종전대로 곧바로 미룬다). 기다림은 이 실행에 한 번이다 — 끝나면 멈춤을 세워 둔 채 셋을
#                               재기동하고, 넘기면 셋 다 미루고 멈춤을 내린다(뒤의 재기동은 다시 기다리지 않는다). 재기동했으면 멈춤은 이 실행의
#                               끝에서 내린다(다시 선 줄이 그때 든다 — 몇 건인지 §4 가 찍는다). 바뀌지 않아 재기동하지 않는 실행은 기다리지 않는다.
#                               그 멈춤이 수명(기다림 + 30분)으로 §4 전에 풀렸으면 §4 는 그 사이 시작된 심의를 한 번 더 기다린다. §2 가 SignalForge 를
#                               미뤘으면 §4 의 signalforge-mcp 도 함께 미룬다. Drive 에서 SignalForge SIF 가 새로 왔으면 SignalForge 는 기다리지 않는다
#                               (받기가 떠 있는 인스턴스의 이미지를 이미 덮어썼다).
#   §2) 포털을 내리기 직전의 자동 파이프라인 박자 기다림(docs/auto-pipeline AP-26 — deploy-all 의 _autopipe_quiesce, 재기동할 때만).
#     HWAX_AUTOPIPE_WAIT_S=300  새 박자를 멈추고 도는 박자(제출 기록 · RA 게시)가 접히기를 기다리는 상한(초, 최대 1800). 해석 잡은 기다리지 않는다 —
#                               앱 쪽에서 돌고 다시 뜬 포털이 이어서 묻는다. 넘기면 ⚠ 를 찍고 그대로 내린다. 꺼진 박스는 ○.
#   끝) 박스 훅 — infra/hooks/post-update.d/*.local.sh 를 끝 요약 앞에서 이름 차례로 돌린다(git 이 모르는 박스 파일 — docs/core-link SRC-12).
#     실패는 종료코드에 넣지 않고 끝 요약의 따로 줄 하나로 낸다. 없으면 ○.
#     ./infra/scripts/update-all.sh --hooks-when-idle   # 심의 · 리스크 카드 대조 · DynaForge · StepForge · DocForge 작업이 있거나
#                                                       #   셀 수 없으면 훅을 건너뛴다(○)
#     HWAX_HOOK_TIMEOUT_S=3600   훅 하나의 상한(초). 넘기면 남은 프로세스까지 정리하고 실패로 센다.
#
# 순서:
#   1) 포털 레포 자체 최신화(이 스크립트가 최신이 되도록) → 새 버전으로 1회 재실행
#   2) deploy-all-from-drive.sh  — portal·mxwp·heax·signalforge·aidh·kooremapper·partmanager (코드+Drive 아티팩트+기동+nginx)
#   3) AIDataHub 데이터 동기화   — dev가 원본. 단 Drive 덤프가 지난 복원분과 같으면 복원 생략
#                                  병합이 HE팀 운영자(he-*)를 덮었으면 백업 · 개수 확인 뒤 이 박스 판으로 되돌린다(HP-64)
#   4) update-sites.sh 챗 스택   — mcp-gateway·agent-server·signalforge-mcp 만(2에서 처리된 것 재기동 금지)
#   5) 게이트웨이 config 정합    — /health backends + config의 heax_registry를 기대 목록과 비교,
#                                  빠졌으면 provision-config.sh --force 재생성(토큰은 provision.env) 후
#                                  재기동 + 재검증(agent 토큰 정합 확인 포함)
#   5b) 상시 상태판               — infra/.env 에 STATUS_BOARD 가 있으면 설정을 다시 만들고 띄운다(없으면 ○ — docs/improvement-1015/status-board.md).
#                                  1b2 가 1c~§5 동안 건 경보 멈춤도 여기서 풀린다
#   5c) 호출 추적(Phoenix)        — infra/.env 에 CALL_TRACE 가 있으면 받는 쪽(Phoenix)을 띄운다(없으면 ○ · 떠 있으면 내린다 — docs/improvement-1015/call-trace.md)
#   5d) LLM/GPU 현황 수집기        — infra/.env 에 LLM_STATUS 가 있으면 수집기를 띄운다(없으면 ○ · 떠 있으면 내린다 — docs/ops-dashboard/server-setup.md)
#   6) 헬스게이트                — 핵심 체인(portal→agent→gateway) 실패 시 exit 1로 크게 알림
#   끝) 박스 훅                  — infra/hooks/post-update.d/*.local.sh(없으면 ○ · 실패는 종료코드에 안 든다)
#
# 1회 준비물(재프로비저닝용 토큰, 없으면 해당 백엔드만 빠짐):
#   ~/Projects/HWAXMcpGateway/provision.env  (chmod 600, gitignore)
#     RAT_TOKEN=rat_xxx            # ReportArchive PAT (심의 보고서 저장)
#     HEAX_MCP_TOKEN=heax_xxx      # heax MCP 앱 자동연동(materialtwin·laminate)
#     ODB_HUB_TOKEN=xxxx           # ODB 자동화 허브(<ODB 서버>:8000) — cae00 에서만 도달
#     ODB_HUB_BASE=http://<ODB 서버>:8000  # 그 허브의 주소 — 토큰과 둘 다 있어야 odb-hub 가 등재된다(이미 붙은 박스는 config 의 주소를 잇는다)
#     ARP_BASE=http://<ARP 서버>:3001  # AI Ready Portal — cae00 에서만 도달. infra/.env ARP_HOST 가 있으면 1f 가 채운다
#     ARP_TOKEN=xxxx                   # ARP MCP 서비스 토큰(2026-10-01 부터 인증) — 없으면 arp 백엔드만 빠진다
#     SMARTTWIN_MCP_URL=http://127.0.0.1:5013/mcp   # SmartTwinMCP 를 쓰는 박스만(dev) — 없으면 게이트웨이가 smart-twin-mcp 를 등재하지 않는다
#     PER_USER_SSO_APPS="<per_user 키>:<ENV 접두> …" # 여섯 번째 앱부터의 사람별 위임 — <접두>_SSO_SECRET · <접두>_SSO_URL 과 함께 적는다
#                                                    #   heax-hub 밖 앱(MatNexus 등)은 <접두>_MCP_URL 도 — 같은 키의 MCP 백엔드가 붙는다
#                                                    #   <접두>_SEND_PLAT=1 — 위임 호출에 그 사람의 plat: 권한을 서명과 함께(MX 백서 위키, docs/mxwp-wiki P4)
#     KOORM_SEND_PLAT=1            # DynaForge 위임에 같은 plat: 서명 — 적으면 §5 가 싣는다(빈 값도 '끔'). KooRemapper 가 막기를 올리기 전에는
#                                  #   적지 않는다 — 빈 자리표시도(docs/followups-1017/requests.md §2 · docs/request-1030/server-setup.md 0절)
#     STEPFORGE_SSO_SECRET=…       # StepForge 단언 쓰기 — 챗의 온톨로지 적용 · 박스 작업의 규칙 잇기(docs/core-link SRC-15 · SRC-07). StepForge 데이터
#                                  #   폴더 secrets.env 의 STEPFORGE_SSO_SECRET 줄과 같은 값(포털 신원 검증의 STEPFORGE_GATEWAY_SECRET 과는 다르다).
#                                  #   주소는 STEPFORGE_SSO_URL(선택 — 기본 <HEAX_MCP_BASE>/apps/step_forge/api/auth/sso)
set -uo pipefail   # -e 없음: 서비스 하나의 실패가 전체를 끊지 않게, 마지막 게이트에서 판정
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
# 운영자 셸에 export 된 LLM_ROUTER_PORT 를 물려주지 않는다(LLM 풀 반대 검토 2라운드 LOW 6 · LP-D14) — llm-router.sh stop 은 환경의 포트를
# 먼저 본다. 옛 포트가 남아 있으면 §1i·§4 의 update-sites llm-router 가 그 포트의 라우터(미룬 서비스가 아직 쓸 수 있다)를 내리고 지금 포트의
# 라우터는 못 내린다. 라우터 포트의 정본은 infra/.env 하나다 — 옛 포트를 내릴 때는 그 한 번에만 준다(LLM_ROUTER_PORT=<포트> … llm-router.sh stop).
unset LLM_ROUTER_PORT
# 상태판 포트도 같은 까닭으로 버린다 — status-board.sh stop 도 환경의 STATUS_BOARD_PORT 를 먼저 본다(옛 포트는 그 한 번에만 준다).
unset STATUS_BOARD_PORT
# 호출 추적(Phoenix) 포트도 같은 까닭으로 버린다 — call-trace.sh stop 도 환경의 CALL_TRACE_PORT 를 먼저 본다.
unset CALL_TRACE_PORT
# LLM/GPU 현황 수집기 포트도 같은 까닭으로 버린다 — llm-status.sh stop 도 환경의 LLM_STATUS_PORT 를 먼저 본다.
unset LLM_STATUS_PORT

SELF_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PARENT="$(dirname "$SELF_REPO")"
find_repo() { local n="$1"; for c in "$PARENT/$n" "$HOME/Projects/$n" "$HOME/claude/$n"; do
                [ -d "$c" ] && { printf '%s' "$c"; return; }; done; }
GW_DIR="$(find_repo HWAXMcpGateway)"
AGENT_DIR="$(find_repo HWAXAgentServer)"
AIDH_DIR="$(find_repo AIDataHub)"
HEAX_DIR="$(find_repo HEAXHub)"   # §5 의 앱 단위 재배포에 필요 — 경로 하드코딩 금지
KNOX_DIR="$(find_repo HWAXKnoxBridge)"   # Knox 브리지(사내 사이드카) — 있는 박스에서만 §5 가 knox-bridge 백엔드를 기대한다
SVC="$SELF_REPO/infra/scripts/services.sh"
# 포털 라우팅 표. §6 의 ste 프로브가 $REPO_ROOT/$ROUTES_PATH 를 참조했는데 이 스크립트는
# _common.sh 를 source 하지도, infra/.env 를 읽지도 않아 둘 다 미정의였다 — set -u 라 그
# 명령치환만 죽고 STE_UP 이 빈 값이 돼, routes.env 에 ste 가 멀쩡히 있는데도 매번
# '라우트 미설정 — 건너뜀' 만 찍혔다(실측). ROUTES_PATH 는 infra/.env 의 설정 항목이므로
# 하드코딩하지 말고 거기서 읽는다(_common.sh 와 같은 기본값 config/routes.env).
_routes_path="$(sed -n 's/^ROUTES_PATH=//p' "$SELF_REPO/infra/.env" 2>/dev/null | tail -1 | tr -d '"'"'"' ')"
ROUTES_ENV="${ROUTES_ENV:-$SELF_REPO/backend/${_routes_path:-config/routes.env}}"
# § 머리 — 0b 본문이 kill(TERM·HUP) 또는 삼켜진 Ctrl-C 를 받으면 여기서 멈춘다(진행 중인 §는 끝낸다). 단순 명령 경계에서 죽으면 down→up 같은
# 짝이 반으로 갈린다. 플래그는 **환경변수**다 — §1 의 exec 재실행이 셸 변수를 버려 §1 중 받은 kill 이 사라졔다(4라운드 검토).
# 멈출 때 지금까지의 ✗ 와 ○ 요약을 내고 장부 파일을 지운다 — 안 그러면 '어디까지 했는지' 가 없이 끝난다.
hr() { if [ "${HWAX_UPDATE_ALL_STOP:-0}" = 1 ]; then
         # 정지 요약은 완주 요약과 같은 stdout 으로 — stderr 로 내면 `> log` 로 남긴 로그에 ○ 요약만 있어 완주처럼 보인다(5라운드).
         echo "  · 종료 요청을 받아 여기서 멈춘다 — 앞 §는 끝냈다(직전 머리: '${HWAX_UPDATE_ALL_LAST_HR:-없음}'). '$*' 머리에서 멈췄다(0b)"
         [ -n "${FAIL_ITEMS:-}" ] && printf '  지금까지의 ✗:\n%s' "$FAIL_ITEMS"
         # 비우기 끝맺음은 장부를 지우기 전에 — 미룬 재기동 줄을 장부에서 읽는다(1h).
         command -v _hwax_drain_finish >/dev/null 2>&1 && _hwax_drain_finish
         command -v _hwax_delib_pause_finish >/dev/null 2>&1 && _hwax_delib_pause_finish   # §2·§4 가 세운 새 심의 멈춤(O1 · A25)
         command -v _hwax_board_resume >/dev/null 2>&1 && _hwax_board_resume     # 1b2 의 경보 멈춤(5b 전에 멈췄다)
         command -v hwax_skip_summary >/dev/null 2>&1 && hwax_skip_summary
         rm -f "${HWAX_SKIP_LEDGER:-}" ${HWAX_DELIB_GATE:+"$HWAX_DELIB_GATE"} 2>/dev/null; exit 143; fi
       export HWAX_UPDATE_ALL_LAST_HR="$*"      # §1 exec 재실행을 넘어가야 하니 환경변수
       # 시각을 꼬리에 — 구간 시간을 실행 기록만으로 잰다(docs/request-1125 SE-9). 제목 문구 · 앞부분은 그대로라 '══ 4)' 같은 grep 은 그대로 맞는다.
       printf '\n\033[1;36m══ %s ══════════════════════════════════════\033[0m [%s]\n' "$*" "$(date +%T)"
       # 1h 의 비우기 깃발을 § 머리마다 돌본다(늘리기 · 남이 내렸으면 멈추기 · 남의 깃발이 사라졌으면 세우기) — _hwax_drain_tick.
       command -v _hwax_drain_tick >/dev/null 2>&1 && _hwax_drain_tick; return 0; }
ok() { printf '  \033[1;32m✓\033[0m %s\n' "$*"; }
# ⚠ **치명과 비치명을 눈으로 가른다.** 종전엔 둘 다 빨간 ✗ 라, 이 박스 대상도 아닌 서비스나
# '비치명' 이라고 적힌 항목까지 실패처럼 보였다(2026-09-20 cae00: ✗ 넷 중 종료코드를 세운 것은
# 하나도 없었는데 사람은 전부 고장으로 읽었다). 색이 판정과 어긋나면 사람은 로그를 안 믿게 된다.
# 경고도 끝에서 한 번 더 센다(WARN_ITEMS) — 종료코드는 그대로다. 수백 줄 사이 ⚠ 한 줄은 지나친다: cae00 이 상시 경고 둘에
# 섞여 vLLM 정지를 같은 출력에서 놓쳤다(2026-10-01, 5차 요청 §5).
bad()  { printf '  \033[1;33m⚠\033[0m %s\n' "$*"; WARN_ITEMS="${WARN_ITEMS:-}  · $1"$'\n'; }
# bad 는 경고라 종료코드에 영향이 없다 — 앱이 깨져도 update-all 이 초록으로 끝나던 원인이다.
# 배포 실패로 계상해야 하는 것은 fail 로 낸다(§6 헬스게이트의 FAIL 을 세우고, 끝에서 모아 보여 준다).
fail() { printf '  \033[1;31m✗\033[0m %s\n' "$*"; FAIL=1; FAIL_ITEMS="${FAIL_ITEMS:-}  · $1"$'\n'; }
app_bad() { local c="$1"; shift; if [ "$c" = 1 ]; then fail "$@"; else bad "$@"; fi; }
# ○ "있는데 안 켠 기능" 장부 — 옵션·설정이 없어 건너뛴 단계는 즉시 한 줄 + 마지막 요약에 전부 다시 낸다.
#   실패(✗)·경고(⚠)와 다른 표식이다. 자식 스크립트(deploy-ste·게이트 lib·env-sync)도 같은 파일에 적는다.
. "$SELF_REPO/infra/scripts/lib/skip-ledger.sh"
HWAX_SKIP_LEDGER="$(mktemp)"; export HWAX_SKIP_LEDGER
# 도는·줄 선 심의가 있으면 에이전트 서버를 재기동하지 않는다(§4 는 update-sites 가, §5 는 재프로비저닝 앞에서 묻는다).
. "$SELF_REPO/infra/scripts/lib/delib-busy.sh"
# 한 번 기다리기(docs/delib-ops O1 · 10-31 A25) — §2 의 SignalForge · §4 의 signalforge-mcp · 게이트웨이 · 에이전트 서버 재기동이 같은 기다림 하나를
#   쓴다(lib/delib-busy.sh 의 hwax_delib_gate). 판정(HWAX_DELIB_GATE)과 멈춤 표지(HWAX_DELIB_PAUSE_MARK)는 장부 옆 파일이다 — 자식(deploy-all ·
#   update-sites)이 적고 이 실행의 끝맺음(_hwax_delib_pause_finish)이 읽는다. 세우는 멈춤의 주인은 update-all 이다.
export HWAX_DELIB_GATE="${HWAX_SKIP_LEDGER}.delib-gate" HWAX_DELIB_PAUSE_BY=update-all HWAX_DELIB_PAUSE_MARK="${HWAX_SKIP_LEDGER}.delib-pause"
# 리스크 검토 비우기(1h) — 에이전트 서버 /drain 깃발을 세우고, § 머리마다 늘리고, 끝에서 내리거나 새 패널만 멈춘 채로 둔다.
. "$SELF_REPO/infra/scripts/lib/review-drain.sh"
# LLM 서버 풀(1i · §4 뒤 라우터 내리기 · §6) — LLM_UPSTREAMS 한 줄의 규칙(목록 검사·라우터 주소·사본 바꾸기)은 이 lib 한 곳에 있다.
. "$SELF_REPO/infra/scripts/lib/llm-pool.sh"
# 게이트웨이 전용 venv(MCP SDK 2.x — docs/mcp-modernize M4) — §4 의 update-sites 가 게이트웨이를 내리기 전에 맞추고(못 맞추면 내리지 않는다), §5 재프로비저닝 ·
#   자동 복구도 게이트웨이를 다시 띄우기 전에 같은 판정을 지난다. 자식(update-sites)의 ✗ 사유는 장부 옆 파일로 넘어와 여기서 fail 로 끝 요약에 든다.
. "$SELF_REPO/infra/scripts/lib/gateway-venv.sh"
# 끝의 박스 훅(docs/core-link SRC-12) — infra/hooks/post-update.d/*.local.sh 를 끝맺음 뒤 · ○ 요약 앞에서 돌린다.
. "$SELF_REPO/infra/scripts/lib/post-update-hooks.sh"
# 멈춰 둔 KooRemapper 되돌림 사본(infra/.env 의 KOORM_LOCAL_PARKED) — §5 의 kr_ PAT 점검 · 내려간 백엔드 살리기가 그 스택을 재거나 띄우지 않는다.
#   띄우지 않는 것은 §2 의 deploy-all, 사전 백업은 §1b 의 backup-local 이 같은 lib 로 본다.
. "$SELF_REPO/infra/scripts/lib/koorm-parked.sh"
# 허브 Caddy 에 등록된 그 앱의 업스트림 주소(마지막 dial) — 없으면 빈 줄. 401 갈래와 DynaForge 안내(HP-68)가 함께 쓴다
_caddy_dial_of() {
  curl -s -m 5 http://127.0.0.1:2019/config/ 2>/dev/null | python3 -c '
import json,sys
try: d=json.load(sys.stdin)
except Exception: raise SystemExit(0)
app=sys.argv[1]; found=[]
def walk(o):
    if isinstance(o,dict):
        if o.get("@id")==f"app-{app}":
            found.append(json.dumps(o))
        for v in o.values(): walk(v)
    elif isinstance(o,list):
        for v in o: walk(v)
walk(d)
if not found: raise SystemExit(0)
o=json.loads(found[0])
dials=[]
def w2(x):
    if isinstance(x,dict):
        if "dial" in x and isinstance(x["dial"],str): dials.append(x["dial"])
        for v in x.values(): w2(v)
    elif isinstance(x,list):
        for v in x: w2(v)
w2(o)
# forward_auth 서브리퀘스트(:4040)는 업스트림이 아니다 — 마지막 dial 이 실제 앱이다.
print(dials[-1] if dials else "")' "$1" 2>/dev/null
}
# DynaForge 를 이 박스 밖에서 쓰는가 — 멈춰 둔 되돌림 사본(KOORM_LOCAL_PARKED) 또는 바깥 주소(KOORM_BASE). 그때 로컬 :8700 · :8701 ·
# deploy-all kooremapper 를 권하면 멈춰 둔 사본을 보게 된다 — 실제 업스트림과 '운영 노드 쪽을 본다' 를 적는다(docs/request-1125 HP-68)
_koorm_elsewhere() { hwax_koorm_parked "$SELF_REPO" || [ -n "${KOORM_BASE:-}" ]; }
_koorm_where() {
  local d; d="$(_caddy_dial_of kooremapper_mcp)"
  echo "      DynaForge 는 이 박스 밖에서 돈다(infra/.env 의 KOORM_LOCAL_PARKED 또는 KOORM_BASE) — 이 박스의 로컬 KooRemapper 는 멈춰 둔 사본이다."
  echo "      실제 업스트림: 웹 ${KOORM_BASE:-(모름 — KOORM_BASE=<주소> 로 주면 적는다)} · MCP ${d:-(허브에 등록된 주소 없음)}"
  echo "      조치: 운영 노드 쪽(그 KooRemapper 의 웹 · MCP · 인스턴스)을 본다"
}

# 상태판 경보 멈춤 풀기 — 1b2 가 걸었으면. 5b 의 설정 생성이 늘 풀므로(그때 HWAX_BOARD_PAUSED=0) 여기는 5b 전에 멈춘 경로(§ 머리 정지)와
#   완주 끝의 마지막 확인이다. 실패는 삼킨다 — 시한(60분)이 지나면 상태판의 밀어 넣는 쪽(status-push.py)이 걷어낸다.
_hwax_board_resume() {
  [ "${HWAX_BOARD_PAUSED:-0}" = 1 ] || return 0
  HWAX_BOARD_PAUSED=0
  local _py="$SELF_REPO/backend/.venv/bin/python"; [ -x "$_py" ] || _py="python3"
  "$_py" "$SELF_REPO/infra/scripts/gen-status-config.py" --unpause 2>&1 | sed 's/^/  /' || true
  return 0
}
# 비우기 끝맺음 — 1h 가 세운 깃발을 장부에 따라 정리한다. 완주 끝(요약 직전)과 hr() 정지 경로에서 부른다(장부를 지우기 전이어야 한다).
#   미룬 사실은 종료코드가 아니라 **장부**에서 읽는다 — 이름이 '재기동 건너뜀'·'재프로비저닝 건너뜀' 으로 끝나는 줄(deploy-all·update-sites 는
#   같은 HWAX_SKIP_LEDGER 파일에 적는다). _DA_RC=3 은 git 실패지 미룸이 아니다.
#   미룬 것이 있으면 scope panels until-idle 로 바꾼다 — 카드 대조는 다시 받고 새 패널만 멈춘 채, 도는 심의가 끝나면 GRACE 동안 배포 창을
#   연다(그 안에 다시 돌린 update-all 은 미룸 없이 지나가고 깃발을 내린다). 없으면 내린다. 남의 깃발(409)이면 건드리지 않는다.
_hwax_drain_finish() {
  [ "${HWAX_DRAIN_RAISED:-0}" = 1 ] || return 0
  HWAX_DRAIN_RAISED=0                     # 한 번만 — 뒤따르는 hr() 의 수명 늘리기도 여기서 멈춘다
  local _def="" _rc=0 _out _g _m _w
  if [ -n "${HWAX_SKIP_LEDGER:-}" ] && [ -f "$HWAX_SKIP_LEDGER" ]; then
    _def="$(awk -F'\t' '$1 ~ /(재기동|재프로비저닝) 건너뜀$/ && !s[$1]++ { printf "%s%s", (n++ ? " · " : ""), $1 }' "$HWAX_SKIP_LEDGER")"
  fi
  if [ -n "$_def" ]; then
    _g="$(_hwax_drain_secs "${HWAX_DRAIN_GRACE_S:-}" 1800)"; [ "$_g" -gt 0 ] || _g=1800
    _m="$(_hwax_drain_secs "${HWAX_DRAIN_MAX_S:-}" 46800)"; [ "$_m" -gt 0 ] || _m=46800
    if [ $((_g % 60)) = 0 ]; then _w="$((_g / 60))분"; else _w="${_g}초"; fi
    _out="$(hwax_drain until-idle "$_g" "$_m" update-all "미룬 재기동 — $_def")" || _rc=$?
    case "$_rc" in
      0) hwax_skip "리스크 검토 비우기 유지(새 패널만 멈춤)" "미룬 재기동이 있다($_def). 카드 대조는 다시 받고 새 패널(쟁점·옛 흐름)만 집지 않는다 — 도는 심의가 끝나면 $_w 창이 열린다(깃발은 최대 ${_m}초)" \
           "그 창 안에 update-all 을 다시 돌리면 미룸 없이 지나가고 깃발이 내려간다 · 지금 풀려면 ./infra/scripts/review-drain.sh off --force" ;;
      5|7) echo "  ○ 리스크 검토 비우기 — $_out — 건드리지 않는다(새 패널만 멈추는 창으로 바꾸지 않았다)" ;;
      *) bad "리스크 검토 비우기 — 미룬 재기동 뒤 새 패널만 멈추는 창으로 바꾸지 못했다($_out). 지금 깃발은 수명(${HWAX_DRAIN_TTL_S:-1800}초)이 지나면 스스로 풀린다(비치명)" ;;
    esac
  else
    _out="$(hwax_drain off update-all)" || _rc=$?
    case "$_rc" in
      0) echo "  · 리스크 검토 비우기 — 깃발을 내렸다(카드 대조·새 패널이 이어 돈다)" ;;
      5|7) echo "  ○ 리스크 검토 비우기 — $_out — 건드리지 않는다(내리지 않았다)" ;;
      *) bad "리스크 검토 비우기 — 깃발을 내리지 못했다($_out). 수명(${HWAX_DRAIN_TTL_S:-1800}초)이 지나면 스스로 풀린다(비치명)" ;;
    esac
  fi
  return 0
}
# 새 심의 멈춤 끝맺음(docs/delib-ops O1) — §2 의 deploy-all(SignalForge) 이나 §4 의 update-sites(signalforge-mcp · 게이트웨이 · 에이전트 서버)가
#   재기동 앞에서 기다리며 세운 멈춤(by update-all — 10-31 A25)을 내린다(다시 선 줄이 든다).
#   세운 것은 자식(deploy-all · update-sites)이라 셸 변수로 못 넘긴다 — 자식이 남긴 표지 파일(HWAX_DELIB_PAUSE_MARK)이 있을 때만 엔진에 묻고(켜져
#   있고 by update-all 인 것만) 내린다. 표지가 없으면 묻지도 않는다. 사람이나 다른 주체의 멈춤은 건드리지 않는다. 멈춤을 모르는 엔진(옛 판)에는 보내지 않는다(hwax_delib_pause — 옛 엔진은 /drain 의 scope 를 안 봐 카드 대조 깃발 끄기로
#   읽는다). 완주 끝과 hr() 정지 경로에서 부른다. 실패는 ⚠ 다 — 멈춤은 수명(기다림 + 30분)이 지나면 스스로 풀린다.
_hwax_delib_pause_finish() {
  local _st _rc=0 _o _u=""
  [ -n "${HWAX_DELIB_PAUSE_MARK:-}" ] && [ -f "$HWAX_DELIB_PAUSE_MARK" ] || return 0
  _u="$(head -1 "$HWAX_DELIB_PAUSE_MARK" 2>/dev/null)"; rm -f "$HWAX_DELIB_PAUSE_MARK"
  _st="$(hwax_delib_pause_state "$_u")" || _rc=$?        # 표지의 주소(비면 lib 의 기본 — HWAX_AGENT_URL)
  [ "$_rc" = 0 ] || return 0
  { [ "${_st%% *}" = 1 ] && [ "${_st#* }" = update-all ]; } || return 0
  _rc=0; _o="$(hwax_delib_pause off "$_u" update-all)" || _rc=$?
  if [ "$_rc" = 0 ]; then
    echo "  · 새 심의 멈춤을 내렸다(update-all) — 새 심의를 다시 받고 다시 선 줄이 차례로 든다"
  else
    bad "새 심의 멈춤을 내리지 못했다($_o) — 수명이 지나면 스스로 풀린다(비치명)"
  fi
  return 0
}
# § 머리(hr)마다 비우기 깃발을 돌본다 — 셋 가운데 하나다. 실패는 삼킨다(비우기는 예의지 관문이 아니다).
#   ① 우리가 세웠다(RAISED) — 늘리기 전에 GET 으로 주인을 본다. 우리 수명(마지막으로 세운·늘린 때 + TTL − 30초) 안인데 꺼졌거나 남의 것이면
#      사람이 손댄 것이다 — 그대로 늘리면 사람이 내린 깃발을 다음 § 머리가 되살린다. 꺼졌거나(off --force) 사람의 고정이면(on --hold)
#      늘리기를 멈추고 끝에서도 건드리지 않는다. 고정 아닌 남의 깃발(off --force 뒤 on)이면 ② 로 간다 — 그 깃발이 풀리면 다시 세운다.
#      수명이 이미 지났으면(§ 하나가 TTL 보다 길었다) 사람 탓이 아니다 — 다시 세운다. 늘리기가 409 를 받아도 같은 갈래로 가고 ○ 한 줄을 낸다.
#   ② 다른 주인의 깃발(409, 고정 아님)을 만났다(FOREIGN — 1h 또는 ①) — 다시 세워 본다. 여전히 409 면 조용히, 되면 그때부터 우리 것이다
#      (· 한 줄). 그 깃발은 그 주인의 수명에 풀린다 — 기다리지 않으면 §4 재기동 동안 카드 대조가 돌고 끝의 until-idle 도 없다.
#   ③ 그 밖(사람의 고정 · 옛 판 · ① 에서 멈췄다) — 아무것도 하지 않는다.
# 알려진 한계(D-42 F — 고치지 않고 받아들였다).
#   · 누가 내렸는지를 시각으로 짐작한다(여유 30초). 우리 수명의 마지막 30초 안에 내렸거나, TTL 보다 긴 § 뒤에 내렸으면 수명이 끝난 것과
#     구별하지 못해 다시 세운다.
#   · 엔진이 재기동하며 깃발 파일을 잃으면(DRAIN_STATE_PATH·ARTIFACT_DIR 가 달라졌다) '누군가 내렸다' 로 읽고 그 실행 끝까지 비우기 없이 간다.
_hwax_drain_tick() {
  local _own="" _by="" _rc=0 _out=""
  if [ "${HWAX_DRAIN_RAISED:-0}" = 1 ]; then
    _own="$(hwax_drain_owner)" || _rc=$?
    _by="${_own#* }"
    if [ "$_rc" = 0 ] && [ "$_by" != update-all ] \
       && [ "$(date +%s)" -lt $(( ${HWAX_DRAIN_LAST_S:-0} + ${HWAX_DRAIN_TTL_S:-1800} - 30 )) ]; then
      HWAX_DRAIN_RAISED=0
      if [ -z "$_own" ]; then
        echo "  ○ 리스크 검토 비우기 — update-all 의 깃발이 수명 전에 내려갔다(누군가 내렸다) — 다시 세우지 않고 끝에서도 건드리지 않는다"
      elif [ "${_own%% *}" = 1 ]; then
        echo "  ○ 리스크 검토 비우기 — update-all 의 깃발이 수명 전에 다른 주체(by $_by)의 것이 됐다 — 더 늘리지 않고 끝에서도 건드리지 않는다"
      else
        HWAX_DRAIN_FOREIGN=1
        echo "  ○ 리스크 검토 비우기 — update-all 의 깃발이 수명 전에 다른 주체(by $_by)의 것이 됐다(고정 아님) — 건드리지 않는다(그 깃발이 풀리면 § 머리에서 다시 세운다)"
      fi
      return 0
    fi
    _rc=0; _out="$(hwax_drain on all "${HWAX_DRAIN_TTL_S:-1800}" update-all "${HWAX_DRAIN_REASON:-update-all}" 2>/dev/null)" || _rc=$?
    case "$_rc" in
      0) HWAX_DRAIN_LAST_S="$(date +%s)" ;;
      7) HWAX_DRAIN_RAISED=0; HWAX_DRAIN_FOREIGN=1      # 우리 수명이 끝난 사이 남이 세웠다 — ② 로 간다
         echo "  ○ 리스크 검토 비우기 — 늘리려다 $_out 을 만났다 — 건드리지 않는다(그 깃발이 풀리면 § 머리에서 다시 세운다)" ;;
      5) HWAX_DRAIN_RAISED=0                            # 그 사이 사람이 고정했다 — 손대지 않는다
         echo "  ○ 리스크 검토 비우기 — 늘리려다 $_out 을 만났다 — 더 늘리지 않고 끝에서도 건드리지 않는다" ;;
    esac
    return 0
  fi
  [ "${HWAX_DRAIN_FOREIGN:-0}" = 1 ] || return 0
  _out="$(hwax_drain on all "${HWAX_DRAIN_TTL_S:-1800}" update-all "${HWAX_DRAIN_REASON:-update-all}")" || _rc=$?
  case "$_rc" in
    0) HWAX_DRAIN_RAISED=1; HWAX_DRAIN_FOREIGN=0; HWAX_DRAIN_LAST_S="$(date +%s)"
       hwax_skip_forget "리스크 검토 비우기"          # 1h 의 '남의 깃발' ○ 는 이제 사실이 아니다 — 끝 요약에서 뺀다
       echo "  · 리스크 검토 비우기 — 다른 주체의 깃발이 없어져 update-all 이 깃발을 세웠다 — $_out" ;;
    5) HWAX_DRAIN_FOREIGN=0                             # 그 사이 사람이 고정했다 — 손대지 않는다
       # 1h 의 ○('풀리면 세운다')는 이제 사실이 아니다 — 끝 요약이 이 줄과 어긋나지 않게 고정 문구로 바꿔 적는다.
       hwax_skip_forget "리스크 검토 비우기"
       hwax_skip "리스크 검토 비우기" "세우려다 $_out 을 만났다 — 더 세우지 않고 끝에서도 건드리지 않는다" \
         "그 깃발은 세운 주체가 ./infra/scripts/review-drain.sh off 로 내린다(남이 내리려면 --force)" ;;
  esac
  return 0
}

# HTTP 코드 프로브 — curl은 실패해도 -w로 '000'을 찍으므로 종료코드가 아니라 출력값으로만 판정한다.
http_code() { curl -sk -m "${2:-4}" -o /dev/null -w '%{http_code}' "$1" 2>/dev/null; }
# 상한(timeout --foreground)에 걸려 죽은 단계가 남긴 자식들을 정리한다 — --foreground 는 명령 하나에만 TERM 을 주고 그 자식(rsync·ssh)은
# 두므로, 그대로면 본문은 '중단했다' 고 찍고 잠금을 푼 뒤 재실행이 살아 있는 전송과 겹친다(4라운드). 단계를 띄울 때 HWAX_STEP_ID=<표식> 을
# 환경에 실어 두고, 여기서 그 표식을 가진 살아 있는 프로세스를 /proc/*/environ 으로 찾아 TERM → 3초 → KILL 한다. 같은 사용자만 보인다.
_reap_step() {  # $1=표식
  local _pids
  _pids="$(grep -lsz "HWAX_STEP_ID=$1" /proc/[0-9]*/environ 2>/dev/null | cut -d/ -f3 | grep -vx "$$" | tr '\n' ' ')"
  [ -n "${_pids// /}" ] || return 0
  echo "  · 상한에 걸린 단계가 남긴 프로세스를 정리한다: $_pids" >&2
  kill -TERM $_pids 2>/dev/null; sleep 3; kill -KILL $_pids 2>/dev/null; return 0
}

# ── 0a) 인자 — `--with-<name>` 는 무거운·외부 배포 단계를 **이번 실행에 한해** 강제한다 ───────
# 첫 사용처는 ste(`--with-ste`: 에어갭 클러스터 코드 갱신). 규칙은 infra/scripts/lib/deploy-gate.sh 에
# 있고 각 단계는 이름만 등록한다 — 새 옵션이 생겨도 여기와 그 단계 한 줄이면 끝난다(docs/ste-cae00 D-13).
HWAX_WITH="${HWAX_WITH:-}"
HWAX_HOOKS_WHEN_IDLE="${HWAX_HOOKS_WHEN_IDLE:-0}"   # --hooks-when-idle — 끝의 박스 훅을 일이 없을 때만(docs/core-link SRC-12)
for _a in "$@"; do
  case "$_a" in
    --forge*|--with-forge11*|--verify)
      # 검토판 옵션을 섞거나 잘못 적었을 때 전체 운영 갱신으로 넘어가지 않는다.
      if [[ $1 != --forge11 || $# -gt 2 || ( $# == 2 && $2 != --verify && $2 != --help ) ]]; then
        echo '사용법: update-all.sh --forge11 [--verify | --help]' >&2
        rm -f "$HWAX_SKIP_LEDGER"
        exit 2
      fi ;;
    --with-*) HWAX_WITH="${HWAX_WITH:+$HWAX_WITH }${_a#--with-}" ;;
    --hooks-when-idle) HWAX_HOOKS_WHEN_IDLE=1 ;;
  esac
done
export HWAX_WITH
# ── 0b) 잠금 — update-all 두 개가 겹치면 2c 배포 중 재기동·§5 provision --force·게이트웨이 down/up 이
#   동시에 돈다(2026-09-24 적대 검토). 같은 리포 루트 기준 한 개만 돈다. 기다리지 않고 바로 알린다.
#   설계(2026-09-27 cae00 실측 + 적대 검토 세 라운드 — docs/ste-cae00 D-23·D-24·D-25):
#   · 잠금은 **이 바깥 bash 가 fd 9 로** 쥐고, 본문은 같은 스크립트를 자식으로 돈다. 자식에겐 `9>&-` 로 fd 를 닫아 넘겨 본문이
#     띄운 데몬(에이전트서버 nohup·apptainer instance)이 물려받지 못한다 — 종전 한 프로세스 모양(exec 9>lock)에선 데몬이 fd 9 를
#     쥐어 update-all 이 끝난 뒤에도 모든 실행이 "이미 돌고 있다" 였다. 바깥은 자식이 끝날 때까지 기다린다 → 잠금 수명 = 본문 수명.
#     flock(1) 을 부모로 쓰면 Ctrl-C 에 flock 만 죽어 "실행은 계속·잠금은 해제" 가 된다(검토).
#   · 신호: Ctrl-C(그룹 INT)는 본문·단계에 직접 가므로 바깥은 살아서 잠금만 쥔다(넘기면 두 번 받은 자식 bash 가 죽는다). 자식이 INT 로
#     죽었으면 바깥도 INT 로 죽어 부른 쪽의 `;` 체인이 끊긴다(관례). `kill <pid>`(TERM·HUP)는 자식에게 넘기고, **자식은 진행 중인
#     단계가 끝난 뒤 멈춘다**(bash 는 전경 명령 중 trap 을 미룬다) — 즉시 죽이면 그 단계(deploy-all·provision --force)가 고아로 끝까지
#     돌고 잠금은 먼저 풀려 재실행이 겹친다(2라운드 검토). 즉시 멈추려면 Ctrl-C.
#   · 옛 판이 물려준 fd 를 쥔 **데몬만** 잠금을 쥐고 있으면 잠금 파일을 새로 만들어 비켜 간다(그 데몬은 지워진 inode 를 쥔 채 무해).
#     옛 판의 하위 단계(deploy-all 등, fd 9 를 물려받은 채 도는 스크립트)는 데몬이 아니라 '진짜' 다 — 이름으로 가른다. 획득 단계
#     (열기→시도→스캔→치유→재시도)는 치유 잠금 아래 하나씩(둘이 동시에 치유하면 서로의 새 파일을 지우고 둘 다 진행, 10ms 창).
#     보유자가 안 보이면(다른 사용자) 한 번 더 시도한 뒤 거부한다 — 지우지 않는다.
#   · 전환: 옛 판(exec 9>lock)이 §1 에서 이 판으로 exec 재실행한 첫 회는 같은 PID 가 옛 fd 를 쥔다(닫고 다시 잡는다). 09-27 중간 판
#     (flock -o 부모)에서 온 첫 회는 부모 flock 이 잠금을 쥔 채 이 코드가 본문이 된 것이다(부모 comm=flock 이면 본문으로 간다).
#   · 가드 값은 `<잠금경로>:<바깥 PID>` — 자식은 PPID 로 대조하므로 데몬으로 새어 나간 변수로는 잠금을 건너뛰지 못한다.
#   · 잠금 경로는 TMPDIR 에 매달지 않는다(TMPDIR 이 다른 두 셸이 서로를 못 본다) — HWAX_LOCK_DIR(시험용) 아니면 /tmp.
_LOCK_DIR="${HWAX_LOCK_DIR:-/tmp}"; _LOCK_ID="$(printf '%s' "$SELF_REPO" | md5sum | cut -c1-8)"
_LOCK="$_LOCK_DIR/hwax-update-all.$_LOCK_ID.lock"
_HEAL="$_LOCK_DIR/.hwax-update-all-heal.$_LOCK_ID"     # 획득 직렬화용 — 지우지 않는다(`hwax-update-all.*` 글롭에 안 걸리게 숨김)
_lock_is_body() {  # 이 판의 자식(PPID 대조) · 중간 판(flock -o 부모)의 본문이 §1 로 이 판이 된 첫 회
  [ "${HWAX_UPDATE_ALL_LOCKED:-}" = "$_LOCK:$PPID" ] && return 0
  [ "${HWAX_UPDATE_ALL_LOCKED:-}" = "$_LOCK" ] && [ "$(cat "/proc/$PPID/comm" 2>/dev/null)" = flock ] && return 0
  return 1
}
_body_stop_traps() {  # 본문(자식)의 정지 규율 — 잠금이 있는 갈래와 flock 없는 갈래가 같이 쓴다(5라운드: 후자엔 하나도 없었다)
  # 플래그는 환경변수 — §1 의 exec 재실행을 넘어가야 한다(셸 변수는 버려진다). '내 재실행' 판정은 PID 로(exec 는 PID 를 지킨다) —
  # UPDATE_ALL_REEXEC=1 만 보면 그 값을 물려받은 데몬 후손에서 띄운 다른 update-all 이 STOP=1 을 쥔 채 첫 hr 에서 죽는다(5라운드).
  [ "${HWAX_UPDATE_ALL_REEXEC_PID:-}" = "$$" ] || export HWAX_UPDATE_ALL_STOP=0
  trap 'echo "  · 종료 요청(TERM) 을 받아 두었다 — 진행 중인 §가 끝나면 멈춘다. 즉시 멈추려면 Ctrl-C" >&2; export HWAX_UPDATE_ALL_STOP=1' TERM
  trap 'echo "  · 종료 요청(HUP) 을 받아 두었다 — 진행 중인 §가 끝나면 멈춘다" >&2; export HWAX_UPDATE_ALL_STOP=1' HUP
  # Ctrl-C: 전경 단계가 INT 로 죽었으면($? = 130) 종전처럼 바로 죽는다. 단계가 INT 를 삼키고 정상 종료했으면(rsync rc 20·rclone) 종전엔
  # 아무 표시 없이 다음 §로 이어졌다(4라운드) — 이제 받아 두고 다음 § 머리에서 멈춘다. 두 번 눌러도 빨라지지 않는다 — bash 는 전경 단계가
  # 끝나기 전엔 trap 을 미루고 신호는 쌓이지 않는다(실측). 삼키는 단계를 지금 끊으려면 그 단계 프로세스에 kill 을.
  trap 'if [ $? = 130 ]; then exit 130; fi; echo "  · Ctrl-C — 단계가 신호를 삼켰거나 명령 사이였다. 진행 중인 §가 끝나면 멈춘다" >&2; export HWAX_UPDATE_ALL_STOP=1' INT
}
if _lock_is_body; then
  _body_stop_traps
elif ! command -v flock >/dev/null 2>&1; then
  echo "  ⚠ flock(util-linux) 이 없어 단일 실행 잠금 없이 진행한다 — 겹쳐 돌리지 마라(kill 은 § 머리에서, Ctrl-C 는 즉시 — 잠금만 없다)" >&2
  _body_stop_traps
else
  _lk="$(readlink -f "$_LOCK" 2>/dev/null | sed 's/[][*?\\]/\\&/g')"   # find -lname 은 글롭이다 — 경로의 특수문자를 이스케이프
  for _fd in $(find "/proc/$$/fd" -maxdepth 1 -lname "$_lk" -printf '%f\n' 2>/dev/null); do eval "exec $_fd>&-"; done
  # 진짜 = update-all 자신·flock 부모·update-all 이 전경으로 돌리는 하위 단계(옛 판에선 fd 9 를 물려받은 채 돈다). 그 외는 고아(데몬).
  # 하위 단계는 deploy-all 이 **상대경로**로 부른다(`bash deploy/apptainer/start.sh`·`./scripts/up.sh`·`./boot.sh`) — 앞 슬래시를 요구하면 못 잡는다(3라운드).
  # 패턴은 case 에 **직접** 쓴다 — 변수에 담으면 `|` 가 대안이 아니라 글자가 되어 아무것도 안 맞는다(실측: 진짜 보유자를 전부 고아로 봤다).
  _lock_holders() {  # 잠금 파일을 연 프로세스(자기 제외) → _real / _stale. pid·comm 만 적는다(남의 인자는 토큰일 수 있다)
    _real=""; _stale=""
    # 스캔 파이프는 fd 8·9 를 닫고 돈다 — 안 닫으면 find·cut·sort 자신이 잠금 파일을 연 프로세스로 잡힌다(실측)
    for _p in $(exec 8>&- 9>&-; find /proc/[0-9]*/fd -maxdepth 1 -lname "$_lk" -printf '%h\n' 2>/dev/null | cut -d/ -f3 | sort -u); do
      [ "$_p" = "$$" ] && continue
      _comm="$(cat "/proc/$_p/comm" 2>/dev/null)"; [ -n "$_comm" ] || continue     # 스캔 중 사라진 프로세스
      case "$_comm $(tr '\0' ' ' < "/proc/$_p/cmdline" 2>/dev/null | cut -c1-300)" in
        flock*|*update-all*|*infra/scripts/*|*deploy-all-from-drive*|*provision-config*|*deploy/*.sh*|*-from-drive*|*data-migrate*|*scripts/up.sh*|*scripts/down.sh*|*boot.sh*) _real="$_real $_p" ;;
        *) _stale="$_stale $_p($_comm)" ;;
      esac
    done
  }
  _lock_bye() { echo "$1" >&2; rm -f "$HWAX_SKIP_LEDGER" 2>/dev/null; exit 3; }
  _lock_owner() { stat -c '%U' "$1" 2>/dev/null || echo '?'; }
  # 같은 리포를 sudo 로 한 번 돌리면 root 소유 파일이 남아 그 뒤 모든 실행이 여기서 막힌다(sticky /tmp 라 지우지도 못한다 — 4라운드).
  _lock_open_fail() {  # $1=파일 — 파일이 있으면 소유자(남의 것이면 **돌고 있는지 먼저**), 없으면 디렉터리 문제(5라운드: 없는 파일을 지우라 했다)
    if [ -e "$1" ]; then
      echo "✗ 잠금 파일을 열 수 없다 — $1(소유자 $(_lock_owner "$1"), 나는 $(id -un)). 먼저 'ps -ef | grep update-all' 로 그 사용자의 update-all 이 도는지 본다 — 돌면 기다린다. 끝난 흔적(sudo 로 한 번 돌림)이면: sudo rm -f $_HEAL $_LOCK 뒤 재실행"
    else
      echo "✗ 잠금 파일을 만들 수 없다 — $_LOCK_DIR 에 쓸 수 없다(없음·읽기전용·가득). 디렉터리를 보라(HWAX_LOCK_DIR 로 다른 곳을 줄 수 있다)"
    fi
  }
  exec 8>"$_HEAL" || _lock_bye "$(_lock_open_fail "$_HEAL")"
  flock -w 15 8 || _lock_bye "✗ 다른 update-all 이 잠금 획득 단계에서 15초 넘게 멈춰 있다($_HEAL) — ps -ef | grep update-all 로 확인(그 실행에 Ctrl-Z/STOP 이 걸렸을 수 있다)"
  exec 9>"$_LOCK" || _lock_bye "$(_lock_open_fail "$_LOCK")"
  if ! flock -n 9; then
    _lock_holders
    if [ -z "$_real" ] && [ -n "$_stale" ]; then
      echo "  · 잠금을 쥔 것은 update-all 이 아니라 옛 판이 fd 를 물려준 데몬이다:$_stale — 잠금 파일을 새로 만든다"
      exec 9>&-; rm -f "$_LOCK"
      exec 9>"$_LOCK" && flock -n 9 && echo "    → 잠금을 새로 잡았다 — 진행한다" \
        || _lock_bye "✗ update-all 이 이미 돌고 있다($_LOCK) — 겹쳐 돌리지 않는다. 끝나면 다시 실행하라."
    elif [ -z "$_real" ]; then
      # 보유자가 안 보인다 — 스캔 사이에 앞 실행이 끝났을 수 있다(스캔 60ms 창). 한 번 더 시도한 뒤에만 거부한다.
      flock -n 9 || _lock_bye "✗ 잠금($_LOCK)이 잡혀 있는데 쥔 프로세스가 이 사용자에게 보이지 않는다(다른 사용자의 프로세스?) — 확인: sudo ls -l /proc/*/fd 2>/dev/null | grep hwax-update-all ; update-all 이 아니면 그 .lock 파일만 지우고 재실행"
    else
      _lock_bye "✗ update-all 이 이미 돌고 있다($_LOCK) — 겹쳐 돌리지 않는다. 끝나면 다시 실행하라(즉시 멈추려면 그 실행에 Ctrl-C)."
    fi
  fi
  exec 8>&-
  _child=""; _got_int=0
  _fwd() { [ -n "$_child" ] && { echo "  · $1 받음 — 본문에 넘긴다. 진행 중인 §가 끝나면 멈춘다(즉시 멈추려면 Ctrl-C)" >&2; kill -"$1" "$_child" 2>/dev/null; }; }
  trap '_got_int=1' INT; trap '_fwd TERM' TERM; trap '_fwd HUP' HUP
  # `&` 로 띄운 자식은 job control 없는 셸이 INT·QUIT 를 **무시**로 물려준다(POSIX) — 그대로면 Ctrl-C 가 본문 어디에도 닿지 않는다
  # (실측: sleep 이 INT 를 받고도 살았다). python3 이 기본 처리로 되돌린 뒤 같은 PID 로 bash 를 exec 한다. <&0 은 & 의 /dev/null stdin 을 막는다.
  if command -v python3 >/dev/null 2>&1; then
    HWAX_UPDATE_ALL_LOCKED="$_LOCK:$$" python3 -c 'import os, signal, sys
signal.signal(signal.SIGINT, signal.SIG_DFL); signal.signal(signal.SIGQUIT, signal.SIG_DFL); os.execvp(sys.argv[1], sys.argv[1:])' \
      bash "${BASH_SOURCE[0]}" "$@" 9>&- <&0 & _child=$!
  else
    echo "  ⚠ python3 이 없어 본문이 Ctrl-C 를 못 받을 수 있다 — 멈추려면 kill $$ (진행 중 단계 뒤에 멈춘다)" >&2
    HWAX_UPDATE_ALL_LOCKED="$_LOCK:$$" bash "${BASH_SOURCE[0]}" "$@" 9>&- <&0 & _child=$!
  fi
  wait "$_child"; _rc=$?
  while kill -0 "$_child" 2>/dev/null; do wait "$_child"; _rc=$?; done   # 신호로 깨어났으면 자식이 끝날 때까지 다시 기다린다
  rm -f "$HWAX_SKIP_LEDGER" 2>/dev/null    # 바깥이 만든 장부는 쓰이지 않는다(본문이 자기 것을 만든다)
  # 자식이 Ctrl-C 로 죽었거나(130) Ctrl-C 를 받아 두고 § 머리에서 멈췄으면(143) 우리도 신호로 죽어 부른 쪽의 `;` 체인이 끊긴다 — TERM 으로 멈춘 143 은 _got_int=0.
  if [ "$_got_int" = 1 ] && { [ "$_rc" = 130 ] || [ "$_rc" = 143 ]; }; then trap - INT; kill -INT $$; fi
  exit "$_rc"
fi

# 공용 잠금만 공유한다. 검토판은 Git 설정, 운영 배포, 서비스 중지와 DB 이행 전 여기서 끝난다.
if [[ ${1:-} == --forge11 ]]; then
  rm -f "$HWAX_SKIP_LEDGER"
  command -v flock >/dev/null || { echo '검토판 설치에는 flock이 필요합니다.' >&2; exit 1; }
  shift
  exec python3 -Bu "$SELF_REPO/infra/scripts/forge_review.py" "$@"
fi

# ── 0) git 자격증명 기본값 — private 레포 HTTPS pull 이 'Username for github' 를 반복해서 묻지
#    않게 한다. 미설정일 때만 username=squall321 + credential.helper store 를 심는다(기존 설정
#    보존). 토큰(PAT)은 보안상 스크립트에 넣지 않는다 — store 라 최초 1회만 입력하면
#    ~/.git-credentials 에 저장돼 이후 모든 레포·모든 실행에서 무프롬프트.
if [ -z "$(git config --global credential.helper 2>/dev/null)" ]; then
  git config --global credential.helper store && ok "git credential.helper=store (PAT 1회 입력 후 영속)"
fi
if [ -z "$(git config --global 'credential.https://github.com.username' 2>/dev/null)" ]; then
  git config --global 'credential.https://github.com.username' squall321 \
    && ok "git username 기본값=squall321 (github — 이제 username 은 안 물음)"
fi

# stash@{0} 에 든 파일 — 추적 안 되던 파일(-u 로 쓸어 간 것)도 보인다. `git stash show --name-only` 만으로는 그것이 안 보여
# 알림의 '대상:' 뒤가 비었다(10-17 cae00 리뷰 P4). --include-untracked 는 git 2.32 부터라, 없으면 세 번째 부모(^3)를 직접 읽는다.
_stash_names() {
  git stash show --include-untracked --name-only 'stash@{0}' 2>/dev/null \
    || { git stash show --name-only 'stash@{0}' 2>/dev/null; git ls-tree -r --name-only 'stash@{0}^3' 2>/dev/null; }
}

# cae00 받은 편지함(docs/cae00-inbox) — 이 박스에 마지막으로 알린 뒤 새로 들었거나 바뀐 글을 찍는다(사용자 지시 10-31 — 바깥 답이 필요한 물음은
# 마크다운으로 이 리포에 실어 보내고 cae00 이 읽는다, docs/request-1030 C-20). 알리기만 한다 — 경고 수 · 종료코드에 들지 않는다. 끝 요약이 다시 낼
# 줄은 INBOX_NOTE 에 둔다. 기준은 '받기 전 판' 이 아니라 이 박스에 알린 판(infra/.state/inbox-head — 끝 요약을 낸 뒤 _inbox_mark 가 적는다)이다.
# 받기 전 판으로 가리면 배포 가이드의 받는 길(`git pull && update-all`)에서는 pull 이 이미 새 판으로 옮겨 '받기 전' 이 새 판이 되고(§1 의 reset 은
# ORIG_HEAD 도 새 판으로 덮는다) 새 글이 말없이 빠졌다(반대 검토 10-31). 끝 요약 앞에서 끊긴 실행은 적지 않으니 다음 실행이 다시 알린다.
# 기록이 없으면(처음 도는 박스 · 기록을 지운 박스) 이 박스에 알린 글이 없다는 뜻이라 지금 판의 글을 모두 찍는다(빈 나무와 견준다). 기록의 판을 git 이
# 모르면 '없다' 가 아니라 '가리지 못했다' 로 말한다. 읽는 법(README.md)은 글로 세지 않는다. 목록은 먼저 받아 두고 센다(파이프로 판정하지 않는다).
_inbox_notice() {
  local st="$SELF_REPO/infra/.state/inbox-head" from="" first=0 list files
  INBOX_NOTE=""
  INBOX_HEAD="$(git -C "$SELF_REPO" rev-parse -q --verify HEAD 2>/dev/null)" || INBOX_HEAD=""
  if [ -s "$st" ]; then
    from="$(head -n 1 "$st" 2>/dev/null)"; from="${from//[^0-9a-f]/}"
  else
    first=1; from="$(git -C "$SELF_REPO" hash-object -t tree /dev/null 2>/dev/null)"
  fi
  if [ -z "$INBOX_HEAD" ] || [ -z "$from" ] \
     || ! list="$(git -C "$SELF_REPO" diff --name-only --diff-filter=AMR "$from" "$INBOX_HEAD" -- 'docs/cae00-inbox/*.md' ':(exclude)docs/cae00-inbox/README.md' 2>/dev/null)"; then
    INBOX_NOTE="  · cae00 받은 편지함 — 알린 판(infra/.state/inbox-head)과 지금 판을 견주지 못해 새로 든 글을 가리지 못했다(docs/cae00-inbox/ 를 직접 본다 — ls -t)"$'\n'
  elif [ -n "$list" ]; then
    mapfile -t files <<<"$list"
    if [ "$first" = 1 ]; then
      INBOX_NOTE="  → cae00 받은 편지함 — 이 박스에 알린 기록이 없어 편지함의 글 ${#files[@]}개를 모두 찍는다(지금 ${INBOX_HEAD:0:7}), 읽고 답은 사용자에게(docs/cae00-inbox/README.md — 이미 답한 물음은 건너뛴다)"$'\n'
    else
      INBOX_NOTE="  → cae00 받은 편지함 — 마지막으로 알린 판(${from:0:7}) 뒤 새로 들었거나 바뀐 글 ${#files[@]}개(지금 ${INBOX_HEAD:0:7}), 읽고 답은 사용자에게(docs/cae00-inbox/README.md)"$'\n'
    fi
    INBOX_NOTE+="$(printf '      %s\n' "${files[@]}")"$'\n'
  fi
  printf '%s' "$INBOX_NOTE"
}

# 끝 요약에서 받은 편지함 줄을 다시 낸 뒤 그 판을 '알린 판' 으로 적는다(_inbox_notice 의 기준). 그 앞에서 끊긴 실행은 여기 닿지 않아 다음 실행이 같은
# 글을 다시 알린다. 못 적어도 다음 실행이 같은 글을 다시 알릴 뿐이라 한 줄로 말하고 경고 수에 넣지 않는다.
_inbox_mark() {
  [ -n "${INBOX_HEAD:-}" ] || return 0
  { mkdir -p "$SELF_REPO/infra/.state" && printf '%s\n' "$INBOX_HEAD" > "$SELF_REPO/infra/.state/inbox-head"; } 2>/dev/null \
    || echo "  · cae00 받은 편지함 — 알린 판을 infra/.state/inbox-head 에 적지 못했다(권한 · 자리를 본다 — 다음 실행이 같은 글을 다시 알린다)"
}

# ── 1) 자기 자신 최신화 — 스크립트가 구버전이면 갱신 후 새 버전으로 재실행(1회 한정) ──
hr "1) 포털 레포 최신화"
if [ "${UPDATE_ALL_REEXEC:-0}" != "1" ]; then
  ( cd "$SELF_REPO"
    branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"
    git fetch origin "$branch" --quiet 2>/dev/null || echo "  ⚠ git fetch 실패(오프라인?) — 현재 체크아웃으로 진행"
    before="$(git rev-parse --short HEAD 2>/dev/null)"
    if [ "${NO_GIT_RESET:-0}" = "1" ]; then
      git merge --ff-only "origin/$branch" 2>/dev/null || echo "  ⚠ fast-forward 불가 — 현재 체크아웃 유지"
    else
      nstash_before="$(git stash list 2>/dev/null | wc -l)"
      git stash push -u -q -m "update-all auto-stash" 2>/dev/null || true
      # 로컬 수정이 stash로 치워졌으면 조용히 넘어가지 않고 크게 알린다(복구: git stash pop).
      if [ "$(git stash list 2>/dev/null | wc -l)" -gt "$nstash_before" ]; then
        echo "  ⚠ 로컬 수정이 stash로 보관됨(복구: git stash pop). 대상:"
        _sn="$(_stash_names | sort -u)"
        printf '%s\n' "$_sn" | sed 's/^/      /'
        # 비밀이 든 파일이 쓸려 가면 stash 를 지워도 git 객체로 남는다 — 옛 자동 stash 셋에 infra/.env 백업이 있었다(리뷰 D7).
        if printf '%s\n' "$_sn" | grep -qE '(^|/)\.env|\.env([._-]|$)|secret'; then
          echo "  ⚠ 비밀이 든 듯한 파일이 stash 에 들어갔다 — 백업은 리포 밖(~/portal-backups)에 두고, 확인 뒤 stash 를 지운다(docs/followups-1017)"
        fi
      fi
      git reset --hard "origin/$branch" --quiet 2>/dev/null || true
    fi
    after="$(git rev-parse --short HEAD 2>/dev/null)"
    [ "$before" = "$after" ] && echo "  · git: 최신 ($after)" || echo "  · git: $before → $after" )
  # 스크립트 자신이 바뀌었을 수 있으므로 새 버전으로 1회 재실행
  rm -f "$HWAX_SKIP_LEDGER" 2>/dev/null     # 재실행 전의 장부 — 새 판이 자기 것을 만든다(안 지우면 실행마다 하나 남는다)
  exec env UPDATE_ALL_REEXEC=1 HWAX_UPDATE_ALL_REEXEC_PID=$$ bash "$SELF_REPO/infra/scripts/update-all.sh" "$@"   # PID 결합 — 0b 가 '내 재실행' 을 이것으로 판정한다
fi
ok "포털 레포 최신 (재실행 완료)"
_inbox_notice

# ── 1a) 이름호출 워크플로 동기화 — 정본(infra/pipeline)을 gitignore 런타임 사본(.claude/workflows)에
#        맞춘다. pull 로 정본이 바뀌어도 사본은 안 따라오므로(이름호출이 옛 사본을 쓴다) 여기서 덮는다. ──
if [ -x "$SELF_REPO/infra/scripts/sync-workflows.sh" ]; then
  "$SELF_REPO/infra/scripts/sync-workflows.sh" 2>&1 | sed 's/^/  /' || true
fi

# ── 1b) 배포 전 로컬 안전 백업 — merge/복원이 데이터를 건드리기 전에 /data/backups 스냅샷.
#        비치명적(백업 실패가 배포를 막지 않음). 일일 cron(03:30)도 여기서 멱등 보장 —
#        운영자가 --install-cron 을 따로 기억할 필요 없게 update-all 이 챙긴다. ──
if [ -x "$SELF_REPO/infra/scripts/backup-local.sh" ]; then
  hr "1b) 배포 전 로컬 백업(/data/backups)"
  # tail -6 을 쓰면 안 된다 — 백업 출력은 24줄이고 실패(✗)는 앞쪽에 찍혀 정확히 잘려나간다.
  # 그래서 signalforge·mxwp 백업이 22회 내내 실패하는 동안 화면엔 '✓ 백업 완료'만 보였다.
  # 성공하면 꼬리만, 실패하면 실패 줄을 전부 보여준다.
  BK_LOG="$(mktemp)"
  # AIDataHub 덤프는 뒤에서 따로 뜬다(docs/request-1125 SE-2 ①) — 11 GB · 27 ~ 28분이 §1b 를 통째로 붙잡았다. 끝나기를 deploy-all 의 AIDataHub
  # 재기동(boot.sh --force — alembic 이행이 거기서 돈다) 앞과 이 실행의 끝(_aidh_backup_finish)에서 기다린다. 실패하면 deploy-all 이 AIDataHub 를
  # 다시 띄우지 않는다(이행 전 롤백 지점이 없다). 끄기 HWAX_AIDH_BACKUP_BG=0(종전대로 함께 뜬다). 뒤의 실행은 이 실행의 잠금 fd 를 물려받지 않는다
  # (본문은 fd 를 닫고 돈다) · 출력은 파일로만 — 호출자를 붙들지 않는다.
  _bk_skip=""
  # 그날 03:30 일일 덤프를 배포 전 롤백 지점으로 다시 쓸지(docs/request-1125 SE-2 ③ — 사용자 결정 11-28). 그날 덤프가 온전하고(sha256 짝이 맞고) 받을
  # AIDataHub 판에 alembic 이관이 없으면 새로 뜨지 않고 그것을 적는다 — 이관이 있거나 덤프가 없 · 낡 · 깨졌거나 볼 수 없으면 지금처럼 새로 뜬다(판정은
  # lib/predeploy-dump.sh). 늘 새로 뜨려면 HWAX_PREDEPLOY_DUMP=fresh(환경 또는 infra/.env). 다시 쓴 것은 백업 자리의 aidh/predeploy-rollback.log 에
  # 한 줄씩 남는다(이 실행의 화면 기록은 박스에 남지 않는다). 박스 · 뿌리는 backup-local.sh 와 같은 차례다(환경 > infra/.env > hostname -s).
  _aidh_reused=""
  _aidh_repo="$(find_repo AIDataHub)"
  if [ -n "$_aidh_repo" ]; then
    . "$SELF_REPO/infra/scripts/lib/predeploy-dump.sh"
    # _envfile_value(아래 1e 에 정의 — 여기서는 아직 없다)와 글자 단위로 같은 규칙
    _pd_env() { LC_ALL=C sed -n -E "s/^[[:space:]]*(export[[:space:]]+)?$1=//p" "$SELF_REPO/infra/.env" 2>/dev/null | tail -1 \
      | LC_ALL=C sed -E 's/[[:space:]]+#.*$//; s/^[[:space:]]+//; s/[[:space:]]+$//' | LC_ALL=C tr -d '"'"'"'\r'; }
    _pd_box="${HWAX_BOX:-$(_pd_env HWAX_BOX)}"; _pd_box="${_pd_box:-$(hostname -s)}"
    _pd_daily="${BACKUP_ROOT:-/data/backups}/hwax/$_pd_box/aidh/daily"
    _pd_knob="${HWAX_PREDEPLOY_DUMP:-$(_pd_env HWAX_PREDEPLOY_DUMP)}"
    IFS=$'\t' read -r _pd_v _pd_a _pd_b _pd_c <<<"$(hwax_predeploy_dump_decide "$_aidh_repo" "$_pd_daily" "$_pd_box" "$_pd_knob")"
    case "$_pd_v:$_pd_a" in
      reuse:*)
        _bk_skip="aidh"; _aidh_reused="$(basename "$_pd_a") · $_pd_b"
        ok "AIDataHub 배포 전 롤백 지점 — 일일 덤프 재사용 — $(basename "$_pd_a") · $_pd_b ($_pd_c)"
        printf '%s\t일일 덤프 재사용\t%s\t덤프 시각 %s\t%s\n' "$(date '+%Y-%m-%d %H:%M:%S %z')" "$_pd_a" "$_pd_b" "$_pd_c" \
          >> "$(dirname "$_pd_daily")/predeploy-rollback.log" 2>/dev/null \
          || bad "AIDataHub 일일 덤프 재사용을 $(dirname "$_pd_daily")/predeploy-rollback.log 에 적지 못했다 — 롤백 지점은 위 줄의 파일이다" ;;
      fresh:knob)
        hwax_skip "AIDataHub 일일 덤프 재사용" "$_pd_b" \
          "환경 · infra/.env 의 HWAX_PREDEPLOY_DUMP 를 지운다 — 그날 일일 덤프가 온전하고 받을 판에 이관이 없으면 그것을 배포 전 롤백 지점으로 쓴다" ;;
      fresh:broken) bad "AIDataHub 일일 덤프를 다시 쓰지 않는다 — $_pd_b. 배포 전 덤프는 새로 뜬다(그 일일 덤프는 롤백에 쓰지 않는다)" ;;
      *) echo "  · AIDataHub 배포 전 덤프를 새로 뜬다 — ${_pd_b:-판정 줄이 비었다}" ;;
    esac
  fi
  if [ -z "$_bk_skip" ] && [ "${HWAX_AIDH_BACKUP_BG:-1}" = 1 ] && [ -n "$_aidh_repo" ]; then
    _bkd="$(mktemp -d)"; HWAX_AIDH_BACKUP_RC="$_bkd/rc"; HWAX_AIDH_BACKUP_LOG="$_bkd/log"; export HWAX_AIDH_BACKUP_RC HWAX_AIDH_BACKUP_LOG
    nohup env HWAX_BACKUP_PRE=1 bash -c '"$1" aidh > "$2" 2>&1; echo "$?" > "$3.tmp"; mv -f "$3.tmp" "$3"' _ \
      "$SELF_REPO/infra/scripts/backup-local.sh" "$HWAX_AIDH_BACKUP_LOG" "$HWAX_AIDH_BACKUP_RC" </dev/null >/dev/null 2>&1 &
    disown 2>/dev/null || true
    _bk_skip="aidh"
    echo "  · AIDataHub 덤프는 뒤에서 뜬다(로그 $HWAX_AIDH_BACKUP_LOG) — AIDataHub 재기동 앞과 이 실행의 끝에서 기다린다"
  fi
  # ○ 는 일부러 뜨지 않은 대상이다(멈춰 둔 KooRemapper 사본 — 실패 아님). 꼬리 넷에 들지 않아 따로 보인다 — 끝 요약에는 backup-local 이 장부로 넘긴다.
  if HWAX_BACKUP_PRE=1 HWAX_BACKUP_SKIP="$_bk_skip" "$SELF_REPO/infra/scripts/backup-local.sh" >"$BK_LOG" 2>&1; then
    grep '○' "$BK_LOG" | sed 's/^/  /'
    tail -4 "$BK_LOG" | sed 's/^/  /'
  else
    bad "사전 백업 실패 — 아래 항목이 백업되지 않았다(배포는 계속한다)"
    grep '○' "$BK_LOG" | sed 's/^/  /'
    grep -E '✗' "$BK_LOG" | sed 's/^/    /'
    tail -3 "$BK_LOG" | sed 's/^/  /'
  fi
  rm -f "$BK_LOG"
  # 설치기는 crontab 을 못 읽으면 쓰지 않고 1 로 끝난다(docs/request-1027 HP-18) — 삼키지 않고 경고로 센다
  "$SELF_REPO/infra/scripts/backup-local.sh" --install-cron 2>&1 | sed 's/^/  /' \
    || bad "일일 백업 크론을 설치 · 갱신하지 못했다(위 ✗ 줄 — 크론은 그대로 두었다)"
  # 로그 회전(data-migration D0 ⑦) — infra/.env 에 HWAX_LOGROTATE=1 일 때만. 기본은 안 켠다:
  # D0 항목 중 유일하게 박스 운영 동작(회전)을 바꾸는 것이라 env 게이트 없이 cae00 에 퍼지지 않게 한다.
  if grep -qE '^HWAX_LOGROTATE=1' "$SELF_REPO/infra/.env" 2>/dev/null && [ -x "$SELF_REPO/infra/scripts/install-logrotate.sh" ]; then
    "$SELF_REPO/infra/scripts/install-logrotate.sh" 2>&1 | sed 's/^/  /' \
      || bad "로그 회전 크론을 설치 · 갱신하지 못했다(위 ✗ 줄)"
  fi
  # 서비스 감시(followups-1017 FU-D22) — infra/.env 에 HWAX_WATCHDOG=1 일 때만. 박스의 운영 동작(죽은 서비스를 다시 띄움)을 바꾸므로
  # 로그 회전과 같이 env 게이트로 둔다. 끈 채 두면 그 사실을 남긴다(안 켠 기능도 로그에).
  if grep -qE '^HWAX_WATCHDOG=1' "$SELF_REPO/infra/.env" 2>/dev/null && [ -x "$SELF_REPO/infra/scripts/install-watchdog.sh" ]; then
    "$SELF_REPO/infra/scripts/install-watchdog.sh" 2>&1 | sed 's/^/  /' \
      || bad "서비스 감시 크론을 설치 · 갱신하지 못했다(위 ✗ 줄 — 크론은 그대로 두었다)"
  else
    hwax_skip "서비스 감시" "HWAX_WATCHDOG=1 이 아니다 — 죽은 포털 · 게이트웨이 · 에이전트 서버 · mxwp-mcp · searxng 를 아무도 다시 띄우지 않는다" \
      "infra/.env 에 HWAX_WATCHDOG=1 을 적고 update-all(매분 services.sh heal — 포트 연결 거부 세 번일 때만 down · up)"
  fi
fi

# ── 1b2) 상시 상태판 경보 멈춤 — 1c~§5 가 서비스를 다시 띄우는 동안 상태판 메일을 멈춘다(docs/improvement-1015/status-board.md · IM-D28) ──
# 상태판이 켜진 박스(services.py 판정 — if_env STATUS_BOARD)에서만 생성 설정의 maintenance 칸을 넣는다 — 실패는 그대로 기록하고 메일만
#   멈춘다. 5b 의 설정 생성이 풀고(그 뒤 5c·§6·§7 의 재기동은 짧아 연속 5번 문턱이 막는다), 5b 전에 멈추면 _hwax_board_resume 이 푼다.
#   60분 상한 — 그보다 오래 돌거나 도중에 죽으면 시한에 밀어 넣는 쪽이 걷어낸다(Gatus 의 창은 요일마다 되풀이되어 남겨 두면 다음 주 같은
#   시각에 또 멈춘다). 비치명 — 못 걸어도 배포는 그대로 간다(연속 5번 문턱이 남는다). 자리 — 1b(사전 백업)는 서비스를 멈추지 않고 오래 걸릴
#   수 있어 그 뒤에 건다(60분 창을 백업이 갉아먹지 않게). 1c 뒤로 두지 않는 까닭 — 1d~§2 는 다른 시험이 원문을 떼어 돌리는 구획(1d~1h ·
#   1e~2 · 1f~1h · 1h~1i · 1i~2)이라 끼면 그 하네스에 없는 $SVC 로 죽는다(IM-D8 과 같은 규율 — 실제로 비우기 시험 35개가 깨졌다).
HWAX_BOARD_PAUSED=0
_sbp_en=0; "$SVC" enabled status-board >/dev/null 2>&1 || _sbp_en=$?
if [ "$_sbp_en" = 0 ]; then
  hr "1b2) 상시 상태판 경보 멈춤 (1c~§5 재기동 동안 — 5b 가 푼다)"
  _sbp_py="$SELF_REPO/backend/.venv/bin/python"; [ -x "$_sbp_py" ] || _sbp_py="python3"
  _sbp_rc=0; _sbp_out="$("$_sbp_py" "$SELF_REPO/infra/scripts/gen-status-config.py" --pause 60 2>&1)" || _sbp_rc=$?
  printf '%s\n' "$_sbp_out" | sed 's/^/  /'
  if [ "$_sbp_rc" = 0 ]; then
    HWAX_BOARD_PAUSED=1
  else
    bad "상시 상태판 경보 멈춤을 걸지 못했다(gen-status-config --pause rc $_sbp_rc — 위 줄). 재기동이 5분을 넘기면 경보 메일이 갈 수 있다(비치명)"
  fi
fi

# ── 1c) .env 옵션 동기화 — 새로 생긴 설정이 **이미 있는 .env** 에 없으면 채운다 ──────────
# 왜 여기인가 — 배포·기동 **전**이어야 서비스가 새 설정을 들고 뜬다. 뒤에 두면 다음 회차까지 미반영이다.
# 있는 값은 건드리지 않고 없는 것만 끝에 덧붙이며, 비밀·자리표시자·박스별 값은 **주석으로** 넣고 크게 알린다
# (예시값을 그대로 켜면 "그럴듯하게 틀린 설정" 이 된다 — 09-19 StepForge 자리표시자 URL 이 그 모양이었다).
# 밀린 양이 상한(HWAX_ENV_SYNC_MAX, 기본 10)을 넘으면 **자동으로 켜지 않고** 사람에게 넘긴다.
hr "1c) .env 옵션 동기화"
if [ -x "$SELF_REPO/infra/scripts/env-sync.sh" ]; then
  # 못 채운 리포가 있으면(백업을 못 만들었다 — 포털 infra/.state 에 쓸 수 없다 · 덧붙이지 못했다) env-sync 가 ✗ 와 0 아닌 값으로 끝난다(LP-D14).
  # 종전엔 그때도 '✓ … 자동 추가 N' 이었고 여기서 rc 를 버렸다 — 새 설정이 안 들어간 것이 초록으로 지나갔다.
  _es_rc=0; "$SELF_REPO/infra/scripts/env-sync.sh" 2>&1 | sed 's/^/  /' || _es_rc=$?
  [ "$_es_rc" = 0 ] || fail ".env 옵션 동기화 — 새 설정을 채우지 못한 .env 가 있다(env-sync rc $_es_rc — 위 ✗ 줄이 리포와 까닭을 말한다). 포털 infra/.state 의 권한·소유자를 보고 재실행(sudo 로 돌린 적이 있으면 sudo chown -R \"$(id -un)\" \"$SELF_REPO/infra/.state\")"
else
  hwax_skip ".env 옵션 동기화" "env-sync.sh 가 없다(구버전 체크아웃)" "git pull 뒤 재실행"
fi

# ── 1d) ste 라우트 자동 기록 — teleport 박스는 값이 관례로 고정이다 ──────────────────────
# `routes.local.env` 는 gitignore 라 새 클론에 없다. 없으면 STE_ROUTED=0 → §5 가 ste 를 기대하지 않고
# /ste/ 라우트가 안 생기며 §6 은 "라우트 미설정 — 건너뜀" 초록이다(2026-09-03 /ste/ 두절 실사고).
# 주소 자체는 박스마다 다르지만 **teleport 박스의 값은 관례가 고정**(SSH 터널 루프백 127.0.0.1:15810)이라
# 안전하게 적을 수 있다. 사용자 결정(2026-09-25): 기본 켬, HWAX_STE_AUTOROUTE=0 으로만 끈다.
# §2(deploy-all)가 nginx 를 다시 만들기 **전**에 적어야 라우트가 생긴다 — 그래서 여기다.
# `ste=`(빈 값)은 "이 박스에서 서빙 안 함" 이라는 명시라 건드리지 않는다(활성·빈 값 모두 '있다').
# STE 리포 위치 — deploy-ste.sh 와 **같은 규칙**(형제 `../SmartTwinExplorer` → `~/SmartTwinExplorer`). cae00 실측(2026-09-27):
# 리포가 ~/SmartTwinExplorer 에 있어 형제만 보던 1d 가 transport.env 를 못 찾았다(doctor·deploy-ste 는 찾았다).
_ste_repo_dir() {
  if [ -d "$SELF_REPO/../SmartTwinExplorer/deploy" ]; then (cd "$SELF_REPO/../SmartTwinExplorer" && pwd)
  elif [ -d "$HOME/SmartTwinExplorer/deploy" ]; then printf '%s' "$HOME/SmartTwinExplorer"
  else printf '%s' "$SELF_REPO/../SmartTwinExplorer"; fi
}
_STE_TENV="$(_ste_repo_dir)/deploy/transport.env"
_ROUTES_LOCAL_W="$SELF_REPO/backend/config/routes.local.env"
if [ -f "$_STE_TENV" ] \
   && grep -qE '^[[:space:]]*TRANSPORT_MODE=[[:space:]]*teleport' "$_STE_TENV" \
   && ! grep -qE '^[[:space:]]*ste=' "$_ROUTES_LOCAL_W" 2>/dev/null; then
  hr "1d) ste 라우트 자동 기록"
  if [ "${HWAX_STE_AUTOROUTE:-1}" = 1 ]; then
    [ -f "$_ROUTES_LOCAL_W" ] || printf '# 이 박스 전용 라우트 오버레이 — gitignore. 주소는 추적 파일에 적지 않는다.\n' > "$_ROUTES_LOCAL_W"
    printf '# ste — teleport 박스는 SSH 터널(루프백) 경유. update-all 1d 가 적었다(HWAX_STE_AUTOROUTE=0 으로 끈다).\nste=http://127.0.0.1:15810/\n' >> "$_ROUTES_LOCAL_W"
    ok "routes.local.env 에 ste=http://127.0.0.1:15810/ 를 적었다 — §2 가 nginx 를 다시 만든다"
  else
    hwax_skip "ste 라우트 자동 기록" "HWAX_STE_AUTOROUTE=0 으로 꺼 두어 routes.local.env 에 ste= 를 적지 않았다" "HWAX_STE_AUTOROUTE=1(기본) 로 재실행, 또는 routes.local.env 에 ste=http://127.0.0.1:15810/ 직접"
  fi
fi

# ── 1e) Report Archive 재연결 — RA 가 다른 서버쌍으로 이사한 박스(cae00) ─────────────────────────
# 운영자 값은 infra/.env 의 RA_HOST 하나다(RA 요청서 §1·§3 — ReportArchive/docs/[참고] HWAX포탈_연동_요청서.md).
# 그 값으로 ① routes.local.env 의 report-archive=(끝 / = 접두어 STRIP) ② backend/.env 의 RA_BASE_URL
# ③ 게이트웨이 provision.env 의 RA_MCP_URL 을 **유도해 적는다**(멱등 — 있으면 같은 값으로 바꾼다). 세 파일에
# 주소를 손으로 각각 적게 하면 하나가 빠지고 그 하나가 조용히 옛 주소를 본다(ste 의 STE_SSO_URL 이 그렇게
# 죽어 있었다 — docs/one-token D-12). services.yaml 의 로컬 RA 두 항목은 unless_env: RA_HOST 라 이 박스 대상이
# 아니게 된다(구 RA 를 되살리지 않는다). ④ LLM 설정 정본을 RA .env 에서 포털 infra/.env 로 한 번 옮긴다 —
# RA 가 떠난 뒤 그 .env 를 지우면 env-kit 의 @FROM_RA 마커가 조용히 건너뛰어져 챗·심의·PaperIngest 의 LLM 이
# 빈다(요청서 §3-5). 비어 있으면(같은 박스에서 RA 가 도는 dev) 종전대로 — ○ 장부에 적고 넘어간다.
# 주소는 추적 파일에 적지 않는다 — 셋 다 gitignore 파일이다. 2) 앞인 이유: §2 가 nginx 를 다시 만들고 3.5 가 apply-envs 를 돈다.
# infra/.env 의 값 — **bash 가 읽는 것과 같게**: 인라인 주석(공백 뒤 `#`)·양끝 공백·따옴표·CR 을 벗기고 마지막 줄이 이긴다.
# 종전엔 공백을 전부 지워 `RA_HOST=x   # 설명` 이 `x#설명` 이 됐고, 그 값이 세 파일에 ✓ 로 적혔다(2라운드 검토 실측 —
# env-sync 가 넣는 `# RA_HOST=   # ⚠ …` 줄의 `# ` 만 지우는 자연스러운 편집이 정확히 그 모양이다).
# ⚠ LC_ALL=C — UTF-8 로케일의 GNU sed 는 한글 주석이 든 줄에서 `.*$` 를 못 맞추는 경우가 있다(실측 2026-09-27: 같은 명령이
#   Bash 툴에선 벗겨지고 파이썬 자식 셸에선 안 벗겨졌다). 바이트 단위면 결정적이다.
# `=` 뒤 공백은 **주석을 벗긴 뒤에** 지운다 — 먼저 지우면 `KEY=   # 설명`(값 없이 주석만, env-sync 가 넣는 줄의 `# ` 만 지운
# 모양)에서 `#` 앞 공백이 사라져 주석 문구가 값이 된다(4라운드: 네 독자가 모두 그렇게 읽어 일치 시험은 통과했다).
_envfile_value() {  # $1=파일 $2=키 → 마지막 활성 줄의 값, 없거나 빈 값이면 빈 문자열. `export KEY=` 도 같은 줄이다(_common.sh 가 set -a 로 소싱).
                    #   services.py _infra_value·ste-doctor envv·apply-envs ra_env_value 와 같은 규칙 — RA .env·provision.env 도 이것으로 읽는다.
                    #   첫 sed(줄 고르기)도 LC_ALL=C — UTF-8 로케일이면 U+3000 으로 시작하는 줄도 활성 줄이 되어 ASCII 공백만 보는
                    #   services.py·라우터와 갈린다(LLM 풀 검토 2라운드 LOW 2).
  LC_ALL=C sed -n -E "s/^[[:space:]]*(export[[:space:]]+)?$2=//p" "$1" 2>/dev/null | tail -1 \
    | LC_ALL=C sed -E 's/[[:space:]]+#.*$//; s/^[[:space:]]+//; s/[[:space:]]+$//' | LC_ALL=C tr -d '"'"'"'\r'
}
_ra_envv() { _envfile_value "$SELF_REPO/infra/.env" "$1"; }
_upsert_kv() {  # $1=파일 $2=키 $3=값 [$4=새 파일 권한, 기본 644] — 실패하면 0 이 아닌 값을 돌린다(호출자가 ✓ 를 찍지 않게).
                #   활성 줄이 있으면 **마지막 활성 줄**을 바꾸고(_ra_envv 가 읽는 줄과 같다), 없으면 주석 선언(`# KEY=`, env-sync 가
                #   넣은 것)을 활성값으로 바꾸고, 그것도 없으면 덧붙인다(끝에 개행이 없는 파일이면 먼저 개행 — 안 그러면
                #   `RAT_TOKEN=…RA_MCP_URL=…` 한 줄이 되어 §5 가 그 토큰을 그대로 소싱한다). 다른 줄은 그대로.
  local f="$1" k="$2" v="$3" mode="${4:-644}"
  if [ ! -f "$f" ]; then
    ( umask 077; : > "$f" ) && chmod "$mode" "$f" || return 1     # 비밀 파일(backend/.env·provision.env)은 600 으로 태어난다
  fi
  if grep -qE "^[[:space:]]*#?[[:space:]]*(export[[:space:]]+)?$k=" "$f"; then
    K="$k" V="$v" python3 - "$f" <<'PY' || return 1
import os, re, sys, pathlib
p, k, v = pathlib.Path(sys.argv[1]), os.environ["K"], os.environ["V"]
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
active = [i for i, ln in enumerate(lines) if re.match(r"^\s*(export\s+)?" + re.escape(k) + r"=", ln)]
commented = [i for i, ln in enumerate(lines) if re.match(r"^\s*#\s*(export\s+)?" + re.escape(k) + r"=", ln)]
idx = active[-1] if active else commented[0]          # 읽는 쪽(tail -1, export 허용)과 같은 줄을 고친다 — 아니면 export 줄의 옛 값이 이긴다(4라운드)
exp = "export " if re.match(r"^\s*#?\s*export\s", lines[idx]) else ""
lines[idx] = f"{exp}{k}={v}\n"
p.write_text("".join(lines), encoding="utf-8")
PY
  else
    { [ -s "$f" ] && [ -n "$(tail -c1 "$f")" ] && printf '\n' >> "$f"; printf '%s=%s\n' "$k" "$v" >> "$f"; } || return 1
  fi
}
RA_HOST="$(_ra_envv RA_HOST)"; RA_PORT="$(_ra_envv RA_PORT)"; RA_MCP_PORT="$(_ra_envv RA_MCP_PORT)"
RA_PORT="${RA_PORT:-3000}"; RA_MCP_PORT="${RA_MCP_PORT:-3002}"
if [ -z "$RA_HOST" ]; then
  hwax_skip "Report Archive 원격 재연결" "RA_HOST 미설정 — 이 박스는 RA 를 같은 박스의 :$RA_PORT 로 본다(dev 는 이것이 정상)" "RA 가 다른 서버로 이사한 박스는 infra/.env 에 RA_HOST=<RA 주 서버 주소>(RA 요청서 §1) 를 적고 재실행"
else
  hr "1e) Report Archive 재연결 (RA_HOST → 라우트·RA_BASE_URL·RA_MCP_URL 유도)"
  # 모양 검사 — 문자 집합만 보면 `-x`·`.`·`ra.` 가 통과해 nginx 가 [emerg] host not found 로 죽고, `localhost`/127.x 는 로컬 RA 를
  # 끄면서 자기 자신을 가리켜 RA 가 죽는다(3라운드). IPv4 또는 라벨(영숫자, 안쪽 하이픈)을 점으로 이은 호스트명만. IPv6 미지원.
  _ra_shape='^([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)*[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$'
  # 거부한 값은 **비운다** — 남겨 두면 §5(드리프트·재프로비저닝·재검증)·§6(원격 판정)이 `[ -n "$RA_HOST" ]` 로 그 값을 믿어
  # 원인 하나에 ✗ 가 셋으로 분다(4라운드). 비교는 소문자로(LOCALHOST·Localhost 도 같은 것).
  case "${RA_HOST,,}" in
    localhost|localhost.*|127.*|0.0.0.0|ip6-localhost|ip6-loopback) fail "RA_HOST 는 **원격** 주소여야 한다 — localhost/127.x 를 적으면 로컬 RA 항목은 꺼지고 주소는 자기 자신을 가리켜 RA 가 죽는다. 같은 박스에서 RA 가 돌면 RA_HOST 를 비운다: '$RA_HOST'"; RA_HOST="" ;;
    *)
      if [[ ! "$RA_HOST" =~ $_ra_shape ]]; then
        fail "RA_HOST 는 IPv4 주소 또는 호스트명이어야 한다(스킴·포트·경로·주석 없이, 라벨은 영숫자로 시작·끝나고 하이픈은 안쪽만, 점으로 시작·끝나지 않고, IPv6 미지원. 포트는 RA_PORT·RA_MCP_PORT): '$RA_HOST'"; RA_HOST=""
      else
      RA_BASE_URL="http://$RA_HOST:$RA_PORT"
      RA_MCP_URL="http://$RA_HOST:$RA_MCP_PORT/mcp"
      _RL="$SELF_REPO/backend/config/routes.local.env"
      [ -f "$_RL" ] || printf '# 이 박스 전용 라우트 오버레이 — gitignore. 주소는 추적 파일에 적지 않는다.\n' > "$_RL"
      if _upsert_kv "$_RL" report-archive "$RA_BASE_URL/"; then
        ok "routes.local.env: report-archive=$RA_BASE_URL/  (끝 / = 접두어 STRIP — RA 화면이 그것을 기대한다. §2 가 nginx 를 다시 만든다)"
      else fail "routes.local.env 에 report-archive= 를 못 적었다($_RL) — 권한·소유자를 보라"; fi
      if _upsert_kv "$SELF_REPO/backend/.env" RA_BASE_URL "$RA_BASE_URL" 600; then
        ok "backend/.env: RA_BASE_URL=$RA_BASE_URL  (PAT 연결 검증·챗 PPT 가져오기 — §2 가 포털을 stop→start 하며 읽는다)"
      else fail "backend/.env 에 RA_BASE_URL 을 못 적었다 — 권한·소유자를 보라"; fi
      if [ -n "$GW_DIR" ]; then
        if _upsert_kv "$GW_DIR/provision.env" RA_MCP_URL "$RA_MCP_URL" 600; then
          ok "게이트웨이 provision.env: RA_MCP_URL=$RA_MCP_URL  (§5 가 config 와 다르면 재프로비저닝한다)"
        else fail "게이트웨이 provision.env 에 RA_MCP_URL 을 못 적었다 — 권한·소유자를 보라"; fi
      else
        bad "HWAXMcpGateway 리포를 못 찾아 RA_MCP_URL 을 못 적었다 — 챗의 RA 도구가 옛 주소(같은 박스 :$RA_MCP_PORT)를 본다"
      fi
      # ④ LLM 정본 이관 — infra/.env 에 없고 RA .env 가 아직 있으면 한 번 가져온다. 이미 있으면 건드리지 않는다.
      if [ -z "$(_ra_envv LLM_BASE_URL)" ]; then
        _RA_ENV=""
        for _c in "$SELF_REPO/../ReportArchive/backend/.env" "$SELF_REPO/../ReportArchive/.env"; do
          [ -f "$_c" ] && { _RA_ENV="$_c"; break; }
        done
        if [ -n "$_RA_ENV" ] && [ -n "$(_envfile_value "$_RA_ENV" LLM_BASE_URL)" ]; then   # 사전검사도 루프와 같은 독자로(4라운드: grep 첫 줄 규칙이 달랐다)
          # "RA .env 에 없다"(키 없는 LLM 이면 정상)와 "infra/.env 에 못 썼다"(고장)는 다른 일이다 — 한 칸에 두지 않는다(3라운드).
          _moved=""; _absent=""; _failed=""
          for _k in LLM_BASE_URL LLM_MODEL LLM_API_KEY; do
            _v="$(_envfile_value "$_RA_ENV" "$_k")"
            if [ -z "$_v" ]; then _absent="$_absent $_k"
            elif _upsert_kv "$SELF_REPO/infra/.env" "$_k" "$_v"; then _moved="$_moved $_k"
            else _failed="$_failed $_k"; fi
          done
          [ -n "$_failed" ] && fail "LLM 설정을 infra/.env 에 못 적었다($_failed ) — 권한·소유자를 보라(RA 설치본을 지우면 그 키들의 LLM 이 빈다)"
          for _k in $_moved; do hwax_skip_forget "설정값 $_k"; done     # 1c 가 "값 미정" 으로 적은 것을 여기서 채웠다 — 장부에서 지운다
          if [ -z "$_absent" ] && [ -z "$_failed" ]; then
            ok "LLM 설정을 RA .env 에서 infra/.env 로 옮겼다($_moved ) — 이제 RA 설치본을 지워도 챗·심의·PaperIngest 의 LLM 이 비지 않는다"
          elif [ -n "$_absent" ] && [ -z "$_failed" ]; then     # 못 적은 것은 위 fail 하나로 — '직접 적어라' 는 못 적는 파일에 할 말이 아니다(4라운드)
            bad "LLM 설정 중 RA .env 에 없는 키가 있다:$_absent (키 없는 LLM 이면 정상. 아니면 infra/.env 에 직접 적는다)${_moved:+ — 옮긴 것:$_moved}"
          fi
        else
          hwax_skip "LLM 설정 정본" "infra/.env 에 LLM_BASE_URL 이 없고 형제 ReportArchive/.env 에서도 못 읽었다 — env-kit 의 @FROM_RA 가 건너뛰어져 각 앱 기본값을 쓴다" "infra/.env 에 LLM_BASE_URL·LLM_MODEL·LLM_API_KEY 를 적고 재실행"
        fi
      fi
      # RA MCP 도구(챗의 보고서 검색·저장)는 게이트웨이가 RAT_TOKEN 이 있을 때만 RA 백엔드를 기대한다(§5 calc_missing).
      # RA_HOST 를 적은 박스에서 그 토큰이 없으면 RA 는 살아 있는데 챗에서 안 보인다 — 조용히 지나가지 않게 장부에.
      _rat_now="${RAT_TOKEN:-}"
      [ -z "$_rat_now" ] && [ -n "$GW_DIR" ] && _rat_now="$(_envfile_value "$GW_DIR/provision.env" RAT_TOKEN)"
      [ -n "$_rat_now" ] || hwax_skip "RA MCP 도구(챗의 보고서 검색·저장)" "RAT_TOKEN 이 없어 게이트웨이가 RA 백엔드를 기대하지 않는다(RA 는 원격에 살아 있어도 챗에 안 붙는다)" "RA 에서 PAT(rat_…)를 발급해 HWAXMcpGateway/provision.env 에 RAT_TOKEN=<값> 을 적고 재실행(§5 가 재프로비저닝한다)"
      # RA 서버가 받아 갈 포털 JWKS 주소(요청서 §4-2) — RA 서버에서 닿는 주소라 포털이 확정할 수 없다. 후보와 로컬 프로브를 찍는다.
      _jw="$(http_code http://127.0.0.1:8088/.well-known/jwks.json 3)"
      _lan="$(hostname -I 2>/dev/null | awk '{print $1}')"
      _pub="$(_ra_envv TLS_SERVER_NAME)"
      echo "  · RA 담당에게 줄 JWKS 주소(요청서 §4-2, RA A·B 의 PORTAL_JWKS_URL) — 로컬 프로브 $_jw:"
      echo "      사내망 http : http://${_lan:-<이 박스 주소>}:8088/.well-known/jwks.json   (RA 쪽 CA 불필요 — 요청서가 '더 간단' 이라 한 쪽)"
      [ -n "$_pub" ] && echo "      공개 https  : https://$_pub/.well-known/jwks.json   (인증서가 사내 CA·자체서명이면 RA 서버에 http://127.0.0.1:8088/tls/ca.crt 의 체인을 둔다)"
      fi ;;
  esac
fi

# ── 1f) AI Ready Portal(ARP) 연결 — ARP_HOST 로 게이트웨이 ARP_BASE 를 맞춘다 ─────────────
# 1e(RA_HOST)와 같은 방식 — 값은 infra/.env(gitignore)에만, 추적 파일에는 적지 않는다(docs/arp-binding).
# 타일은 2026-10-07 부터 포털 경유(/aireadyportal/)다. D-1(「ARP 가 절대경로로 이동해 보류」)은 ARP 가 그 이동을
# 고쳐(arp_base.js 신규 · stripMiddleware · go() 접두어 부착, 2026-09-28~10-06) 해소됐다. 목적지는 routes.local.env 의
# `aireadyportal=` 이고 systems.local.yaml 에는 쓰지 않는다 — 타일 id 가 aireadyportal 이라 `arp:` 는 고아 항목이 된다.
ARP_HOST="$(_ra_envv ARP_HOST)"; ARP_PORT="$(_ra_envv ARP_PORT)"; ARP_PORT="${ARP_PORT:-3001}"
if [ -z "$ARP_HOST" ]; then
  hwax_skip "AI Ready Portal 주소 묶기" "infra/.env 에 ARP_HOST 가 없다 — 게이트웨이 ARP_BASE(HWAXMcpGateway/provision.env)를 손으로 둔 그대로 쓴다(타일 목적지는 routes.local.env 의 aireadyportal=)" "infra/.env 에 ARP_HOST=<ARP 서버 주소>(포트가 3001 이 아니면 ARP_PORT) 를 적으면 update-all 이 게이트웨이 ARP_BASE 를 맞춘다"
else
  hr "1f) AI Ready Portal 연결 (ARP_HOST → 게이트웨이 ARP_BASE)"
  # 모양 검사는 1e(RA_HOST)와 같은 규칙 — IPv4 또는 라벨(영숫자, 안쪽 하이픈)을 점으로 이은 호스트명만. 거부한 값은 비운다.
  _arp_shape='^([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)*[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$'
  case "${ARP_HOST,,}" in
    localhost|localhost.*|127.*|0.0.0.0|ip6-localhost|ip6-loopback)
      fail "ARP_HOST 는 ARP 서버 주소여야 한다(localhost/127.x 아님): '$ARP_HOST'"; ARP_HOST="" ;;
    *) if [[ ! "$ARP_HOST" =~ $_arp_shape ]] || [[ ! "$ARP_PORT" =~ ^[0-9]{1,5}$ ]]; then
         fail "ARP_HOST 는 IPv4 주소 또는 호스트명, ARP_PORT 는 숫자여야 한다(스킴·경로·주석 없이): '$ARP_HOST' / '$ARP_PORT'"; ARP_HOST=""
       fi ;;
  esac
  if [ -n "$ARP_HOST" ]; then
    ARP_BASE="http://$ARP_HOST:$ARP_PORT"
    ok "타일 주소는 routes.local.env 의 aireadyportal= 이 정본이다 — systems.local.yaml 에 쓰지 않는다"
    # 그 라우트는 손으로 적는다 — ARP 서버 주소가 infra/.env(ARP_HOST)와 라우트 파일 두 곳에 있다. 한쪽만 고치거나 라우트를 빼먹어도
    # 오류가 나지 않는다 — 없으면 타일이 숨어 ARP 를 붙인 박스인데 타일만 안 보이고, 다르면 타일과 챗의 ARP 도구가 서로 다른 서버를 본다.
    # 여기서 적어 주지는 않는다(적을지는 정하지 않았다) — 어긋나거나 없으면 말한다. local 이 base 를 이긴다(gen-nginx-conf 와 같다).
    # 키도 gen-nginx-conf 가 읽는 대로 읽는다 — 키 둘레의 공백을 떼고(`aireadyportal = …` 도 라우트다), 박스 파일이 그 키를 **정의했으면**
    # 값이 비어도 추적 파일로 넘어가지 않는다(빈 값은 '이 박스에서 끔' 이고 생성기는 그 키의 추적 줄을 버린다). 종전엔 붙여 적은
    # 줄만 읽어, 라우트가 멀쩡한 박스에서 매 실행 '라우트가 없다' 가 떴다. 파일을 직접 읽는다(파이프가 아니다 — pipefail 과 무관).
    _arp_route=""
    for _f in "$SELF_REPO/backend/config/routes.local.env" "${ROUTES_ENV:-}"; do
      [ -n "$_f" ] && [ -f "$_f" ] || continue
      grep -qE '^[[:space:]]*aireadyportal[[:space:]]*=' "$_f" || continue
      _arp_route="$(sed -n 's|^[[:space:]]*aireadyportal[[:space:]]*=[[:space:]]*\(.*\)|\1|p' "$_f" | tail -1 | tr -d '[:space:]')"
      break
    done
    _arp_route_host="$(printf '%s' "$_arp_route" | sed -n 's|^[A-Za-z][A-Za-z0-9+.-]*://\([^/:]*\).*|\1|p' | tr 'A-Z' 'a-z')"
    if [ -z "$_arp_route" ]; then
      bad "ARP 타일 라우트가 없다 — backend/config/routes.local.env 에 aireadyportal=$ARP_BASE/ 를 적는다(없으면 포털이 타일을 숨긴다 — 챗의 ARP 도구만 붙고 타일은 안 보인다)"
    elif [ "$_arp_route_host" != "${ARP_HOST,,}" ]; then
      bad "ARP 주소가 두 곳에서 다르다 — infra/.env 의 ARP_HOST 와 라우트 파일의 aireadyportal= 이 다른 서버를 가리킨다(타일과 챗의 ARP 도구가 갈린다). ARP 서버가 이사했으면 둘 다 고친다"
    fi
    if [ -n "$GW_DIR" ]; then
      if _upsert_kv "$GW_DIR/provision.env" ARP_BASE "$ARP_BASE" 600; then
        ok "게이트웨이 provision.env: ARP_BASE=$ARP_BASE  (§5 가 config 와 다르면 재프로비저닝한다)"
      else fail "게이트웨이 provision.env 에 ARP_BASE 를 못 적었다 — 권한·소유자를 보라"; fi
    else
      bad "HWAXMcpGateway 리포를 못 찾아 ARP_BASE 를 못 적었다 — 챗의 ARP 도구가 옛 주소를 본다"
    fi
  fi
fi

# ── 1g) 내부 목적지를 NO_PROXY 에 더한다 — 이 뒤에 뜨는 서비스(§2 포털 · §4·§5 게이트웨이·에이전트서버)가 물려받는다 ──────
# RA·ARP 는 사내망의 다른 서버다. 이 셸에 http_proxy 가 있으면(git·rclone 용) 서비스의 httpx 가 그 호출까지 프록시로 보내고 상대의
# IP 허용목록에 걸린다 — RA 사람별 위임이 그렇게 403 이었다(2026-10-03 cae00 실측, 9차 요청 §4-(2)). 운영자 ~/.bashrc 의 임시 블록에
# 기대면 새 박스·cron 에서 다시 뚫린다. 값은 1e·1f 가 방금 읽어 모양을 본 것이다(거부한 값은 비워 두었다) — 있는 것만 더한다.
# 있던 항목·순서는 그대로 두고 없는 것만 뒤에 붙인다(no_proxy 는 맨 위에서 NO_PROXY 와 같게 맞춰 두었다). 주소는 찍지 않는다.
# ⚠ 목록에는 **위에서 값을 읽어 둔 변수만** 적는다 — ODB_HOST·TESTSCOPE_HOST 는 리포 어디에서도 읽지 않는다. 값은 `${!k:-}` 로
#   읽는다(미정의는 빈 값) — `$ODB_HOST` 처럼 그대로 쓰면 set -u 라 그 줄에서 실행이 통째로 죽는다.
#   update-all 밖에서 뜨는 포털(restart.sh·부팅 유닛)은 이 export 를 못 받는다 — start.sh 가 infra/.env 의 같은 두 값을 직접 더한다
#   (그쪽은 파일을 다시 소싱하므로 1e·1f 와 같은 식으로 모양을 다시 본다 — 여기서 거부한 값이 그리로 돌아오면 포털이 안 뜬다).
_np_added=""
for _np_k in RA_HOST ARP_HOST; do
  _np_h="${!_np_k:-}"
  [ -n "$_np_h" ] || continue
  case ",${NO_PROXY:-}," in *",$_np_h,"*) ;; *) NO_PROXY="${NO_PROXY:+$NO_PROXY,}$_np_h"; _np_added="$_np_added $_np_k" ;; esac
done
export NO_PROXY="${NO_PROXY:-}"; export no_proxy="$NO_PROXY"
if [ -n "$_np_added" ]; then echo "  · NO_PROXY 에 내부 목적지를 더했다:$_np_added (이 뒤에 뜨는 서비스가 물려받는다)"; fi

# ── 1g2) 허브 앱 챗 LLM — infra/.env 의 CHAT_LLM_* 를 HEAXHub/.env 의 APPTAINERENV_CHAT_LLM_* 로 맞춘다(docs/chat-llm-stcx CL-D10) ──────────
# 허브 앱(DocForge 의 그림 판독 등)도 그림을 읽는 챗 서버(stcx Qwen)를 쓰게 한다. 허브 런처는 HEAX_APP_LLM_*(RA 의 GLM)만 LLM_* 로 바꿔 넘기고,
# 허브 .env 의 `APPTAINERENV_<이름>=` 줄은 앞머리를 뗀 이름 그대로 모든 앱 컨테이너로 간다(apptainer 는 --cleanenv 에도 넘긴다).
# 3.5c 와 같은 규칙이다 — 키가 없으면 ○(허브 .env 에 사람이 적은 값은 그대로) · 빈 값이면 끈다 · 줄을 지우면 1g2 가 적었던 값일 때만 끈다
# (infra/.state/heax-chat-llm.url) · 모양이 틀리거나 모델이 없으면 ✗ 이고 바꾸지 않는다 · 키는 화면에 싣지 않는다. 그 서버가 모델을 내는지는
# 3.5c 가 본다(같은 값이라 여기서 다시 묻지 않는다). 허브 .env 가 없으면 만들지 않는다(허브를 세우기 전 박스).
# 왜 §2 앞인가 — §2(deploy-all)가 허브 .env 를 재기동 지문에 넣는다. 여기서 바꾸면 같은 실행에서 허브가 다시 뜨며 앱이 새 값을 받는다.
# 왜 1h 앞인가 — 1h(리스크 검토 비우기)와 §2 사이는 비우기 창이라 1i 만 둔다(test_update_all_review_drain) — 파일 하나 고치는 일은 창 밖에서.
# 앱이 읽는 차례는 앱 몫이다(DocForge — DOCFORGE_VLM_* 가 없으면 CHAT_LLM_*, R-D29).
HEAX_ENV="${HEAX_DIR:+$HEAX_DIR/.env}"
_hchat_rec_f="$SELF_REPO/infra/.state/heax-chat-llm.url"
_hchat_rec="$(cat "$_hchat_rec_f" 2>/dev/null || true)"
if [ -z "${HEAX_DIR:-}" ] || [ ! -f "$HEAX_ENV" ]; then
  hwax_skip "허브 앱 챗 LLM" "HEAXHub(.env)가 없다 — 허브 앱에 넘길 곳이 없다" "허브를 세운 뒤(HEAXHub/.env 가 생긴 뒤) 다시 돈다"
elif ! LC_ALL=C grep -qE '^[[:space:]]*(export[[:space:]]+)?CHAT_LLM_BASE_URL=' "$SELF_REPO/infra/.env" 2>/dev/null; then
  if [ -n "$_hchat_rec" ] && [ "$(_envfile_value "$HEAX_ENV" APPTAINERENV_CHAT_LLM_BASE_URL)" = "$_hchat_rec" ]; then
    hr "1g2) 허브 앱 챗 LLM (CHAT_LLM_* → HEAXHub/.env)"
    if _upsert_kv "$HEAX_ENV" APPTAINERENV_CHAT_LLM_BASE_URL "" 600; then
      rm -f "$_hchat_rec_f"
      ok "infra/.env 에서 CHAT_LLM_BASE_URL 줄이 빠졌다 — 1g2 가 적었던 허브 앱 챗 LLM 을 껐다(§2 허브 재기동 뒤 앱에서 빠진다)"
    else fail "HEAXHub/.env 의 APPTAINERENV_CHAT_LLM_BASE_URL 을 비우지 못했다 — 권한·소유자를 보라(앱은 아직 옛 서버를 본다)"; fi
  else
    hwax_skip "허브 앱 챗 LLM" "infra/.env 에 CHAT_LLM_BASE_URL 이 없다 — 허브 앱은 그림을 읽는 LLM 없이 돈다(DocForge 는 판독을 건너뛰고 알린다)" \
      "infra/.env 에 CHAT_LLM_BASE_URL · CHAT_LLM_MODEL(docs/chat-llm-stcx/server-setup.md) — 3.5c(에이전트 서버)와 1g2(허브 앱)가 같이 맞춘다"
  fi
else
  hr "1g2) 허브 앱 챗 LLM (CHAT_LLM_* → HEAXHub/.env)"
  _hc_url="$(_ra_envv CHAT_LLM_BASE_URL)"; _hc_model="$(_ra_envv CHAT_LLM_MODEL)"; _hc_key="$(_ra_envv CHAT_LLM_API_KEY)"
  if [ -z "$_hc_url" ]; then
    if [ -n "$(_envfile_value "$HEAX_ENV" APPTAINERENV_CHAT_LLM_BASE_URL)" ]; then
      if _upsert_kv "$HEAX_ENV" APPTAINERENV_CHAT_LLM_BASE_URL "" 600; then
        rm -f "$_hchat_rec_f"
        ok "허브 앱 챗 LLM 을 껐다 — HEAXHub/.env 의 APPTAINERENV_CHAT_LLM_BASE_URL 을 비웠다(§2 허브 재기동 뒤 앱에서 빠진다)"
      else fail "HEAXHub/.env 의 APPTAINERENV_CHAT_LLM_BASE_URL 을 비우지 못했다 — 권한·소유자를 보라(앱은 아직 옛 서버를 본다)"; fi
    else
      ok "허브 앱 챗 LLM 꺼짐(infra/.env 의 CHAT_LLM_BASE_URL 이 빈 값)"
    fi
  elif ! [[ "$_hc_url" =~ ^https?://[A-Za-z0-9._-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]]; then
    fail "CHAT_LLM_BASE_URL 모양이 틀렸다('$_hc_url') — http(s)://호스트[:포트]/v1 꼴(계정 · 질의 · 공백 없이). HEAXHub/.env 를 바꾸지 않았다"
  elif [ -z "$_hc_model" ]; then
    fail "CHAT_LLM_BASE_URL 은 있는데 CHAT_LLM_MODEL 이 없다 — 둘 다 있어야 켜진다. HEAXHub/.env 를 바꾸지 않았다"
  else
    _hc_w=1
    _upsert_kv "$HEAX_ENV" APPTAINERENV_CHAT_LLM_BASE_URL "$_hc_url" 600 || _hc_w=0
    _upsert_kv "$HEAX_ENV" APPTAINERENV_CHAT_LLM_MODEL "$_hc_model" 600 || _hc_w=0
    if [ -n "$_hc_key" ]; then _upsert_kv "$HEAX_ENV" APPTAINERENV_CHAT_LLM_API_KEY "$_hc_key" 600 || _hc_w=0; fi
    if [ "$_hc_w" = 1 ]; then
      ok "허브 앱 챗 LLM: $_hc_url · $_hc_model → HEAXHub/.env APPTAINERENV_CHAT_LLM_*(§2 허브 재기동 뒤 앱이 CHAT_LLM_* 로 받는다)"
      ( umask 077; mkdir -p "$SELF_REPO/infra/.state" && printf '%s\n' "$_hc_url" > "$_hchat_rec_f" ) \
        || bad "적은 값을 infra/.state/heax-chat-llm.url 에 남기지 못했다 — infra/.env 에서 줄을 지워 끌 때는 빈 값(CHAT_LLM_BASE_URL=)으로 둔다"
    else fail "HEAXHub/.env 에 허브 앱 챗 LLM 을 못 적었다 — 권한·소유자를 보라"; fi
  fi
fi
# ── 1g2 끝

# ── 1h) 리스크 검토 비우기 — §2~§5 가 포털·허브·에이전트 서버를 재기동하는 동안 새 카드 대조·새 패널을 멈춘다 ──────────────────────
# 카드 대조는 delib_active 에 들지 않아 재기동을 막지 않고, 끊긴 호출은 리스크 앱이 차감 없이 다시 낸다 — 그래도 그 LLM 시간은 버려진다.
# 깃발(scope all)을 세우고, 도는 것을 HWAX_DRAIN_WAIT_S 까지 기다린 뒤 간다. 수명은 § 머리(hr)마다 늘리고, 끝맺음(_hwax_drain_finish)이
# 내리거나 — 재기동을 미뤘으면 — 새 패널만 멈추는 창으로 바꾼다. 남의 깃발(사람의 고정·다른 주인, 409)은 건드리지 않는다 — 다른 주인의
# 고정 아닌 깃발은 풀리면 § 머리에서 우리 것을 세우고, 우리 깃발을 사람이 수명 전에 내렸으면 다시 세우지 않는다(_hwax_drain_tick).
# 옛 에이전트 서버(/drain 404)는 ○ 다 — 이번 실행이 엔진을 새 판으로 올린 뒤의 update-all 부터 걸린다. 422·503 은 진짜 실패라 ⚠ 다.
# 비우기는 예의지 관문이 아니다 — 무엇이 와도 배포는 그대로 간다. deploy-all 을 혼자 돌리면 비우기가 없다(미룸 보호는 있다).
hr "1h) 리스크 검토 비우기"
HWAX_DRAIN_RAISED=0; HWAX_DRAIN_FOREIGN=0; HWAX_DRAIN_LAST_S=0   # 세웠나 · 남의 깃발이 사라지면 세울까 · 마지막으로 세운·늘린 때(epoch)
HWAX_DRAIN_TTL_S="$(_hwax_drain_secs "${HWAX_DRAIN_TTL_S:-}" 1800 "$HWAX_DRAIN_TTL_CAP")"; [ "$HWAX_DRAIN_TTL_S" -gt 0 ] || HWAX_DRAIN_TTL_S=1800
HWAX_DRAIN_REASON="update-all — §2~§5 재기동 동안 새 카드 대조·새 패널을 멈춘다"
_dr_rc=0; _dr="$(hwax_drain on all "$HWAX_DRAIN_TTL_S" update-all "$HWAX_DRAIN_REASON")" || _dr_rc=$?
case "$_dr_rc" in
  0)
    HWAX_DRAIN_RAISED=1; HWAX_DRAIN_LAST_S="$(date +%s)"
    echo "  · 세웠다 — $_dr. 새 카드 대조·새 패널을 받지 않는다. 수명은 § 머리마다 ${HWAX_DRAIN_TTL_S}초로 늘리고 끝에서 정리한다"
    _dw="$(_hwax_drain_secs "${HWAX_DRAIN_WAIT_S:-}" 300)"; _st_rc=0; _st=""
    [ "${AGENT_RESTART_FORCE:-0}" = 1 ] || { _st="$(hwax_review_state)" || _st_rc=$?; }
    _dn="${_st%% *}"
    if [ "${AGENT_RESTART_FORCE:-0}" = 1 ]; then
      echo "  · AGENT_RESTART_FORCE=1 — 도는 카드 대조를 기다리지 않는다(끊긴 호출은 리스크 앱이 차감 없이 다시 돌린다)"
    elif [ "$_st_rc" = 0 ] && [ "$_dn" != 0 ] && [ "$_dw" = 0 ]; then
      echo "  · HWAX_DRAIN_WAIT_S=0 — 도는 카드 대조 ${_dn}건을 기다리지 않는다(끊긴 호출은 리스크 앱이 차감 없이 다시 돌린다)"
    elif [ "$_st_rc" = 0 ] && [ "$_dn" != 0 ]; then
      echo "  · 도는 카드 대조 ${_dn}건 — 끝나기를 최대 ${_dw}초 기다린다(HWAX_DRAIN_WAIT_S)"
      _t0=$SECONDS; _dw_rc=0; _dn="$(hwax_review_wait "$_dw")" || _dw_rc=$?
      if [ "$_dw_rc" = 0 ]; then
        echo "  · 카드 대조가 비었다($((SECONDS - _t0))초) — 재기동으로 넘어간다"
      else
        echo "  · ${_dw}초 안에 끝나지 않은 카드 대조 ${_dn}건은 재기동에 끊길 수 있다 — 리스크 앱이 차감 없이 다시 돌린다"
      fi
    fi ;;
  3) hwax_skip "리스크 검토 비우기" "에이전트 서버가 /drain 을 모른다(옛 판) — 이번 재기동에 끊긴 카드 대조는 리스크 앱이 차감 없이 다시 돌린다" \
       "따로 할 일 없음 — 이번 실행이 에이전트 서버를 새 판으로 올리면 다음 update-all 부터 걸린다" ;;
  5) hwax_skip "리스크 검토 비우기" "$_dr — 건드리지 않는다(세운 것으로 치지 않고 끝에서도 내리지 않는다)" \
       "그 깃발은 세운 주체가 ./infra/scripts/review-drain.sh off 로 내린다(남이 내리려면 --force)" ;;
  7) HWAX_DRAIN_FOREIGN=1
     hwax_skip "리스크 검토 비우기" "$_dr — 건드리지 않는다(그 깃발이 풀리면 § 머리에서 update-all 이 제 깃발을 세운다)" \
       "그 깃발은 세운 주체가 ./infra/scripts/review-drain.sh off 로 내린다(남이 내리려면 --force)" ;;
  2) hwax_skip "리스크 검토 비우기" "에이전트 서버가 받지 않는다(내려가 있다 — 끊길 카드 대조가 없다)" \
       "따로 할 일 없음 — 에이전트 서버가 떠 있는 update-all 부터 걸린다" ;;
  4) bad "리스크 검토 비우기 — $_dr. 깃발 없이 간다(비치명)" ;;
  *) bad "리스크 검토 비우기 실패 — 에이전트 서버가 요청을 거절했다($_dr). 깃발 없이 간다 — 옛 판이 아니다, 엔진 로그의 [drain] 줄을 본다(비치명)" ;;
esac

# ── 1i) LLM 라우터 — infra/.env 의 LLM_UPSTREAMS 한 줄 → 라우터 기동 · LLM 주소 사본(docs/llm-pool PLAN §4) ─────────────────────────
# 사람이 적는 것은 `LLM_UPSTREAMS=<서버1 /v1 주소>,<서버2 /v1 주소>` 한 줄이다(RA_HOST·ARP_HOST 와 같은 '한 줄 → 유도' 모양). 규칙은 lib/llm-pool.sh.
#   있으면 ① 모양을 본다(하나라도 틀리면 아무것도 바꾸지 않는다) ② update-sites 로 라우터를 띄운다(지문이 같고 살아 있으면 생략 · 라우터를
#   지나는 요청이 있으면 재기동을 미루고 ○ — update-sites 가 정한다) ③ 라우터 /health 가 서버 하나 이상 올라왔고 **모델이 같다**고 답할 때만
#   (다르면 ✗, 기다려도 대조 전이면 ✗ — 반대 검토 M5) ④ 사본을 라우터 주소로 바꾼다 — 지금 값이 '관리하는 값'(직접 주소 LLM_BASE_URL ·
#   목록의 서버 · 라우터 · 1i 가 기록한 옛 라우터)인 사본만, 바꾸기 전에 그 파일을 포털의 infra/.state/llm-pool-backups 에 백업하고.
#   사람이 일부러 적은 다른 주소는 그대로 두고 ⚠. 키가 없는 사본은 건드리지 않는다(세기만 한다).
#   바꾼 라우터 주소는 infra/.state/llm-pool.router 에 적는다 — 포트를 바꾸거나 포트 줄을 풀과 함께 지워도 옛 라우터를 가리키는 사본을
#   찾는다(반대 검토 M4: 지우면 8730 으로 돌아가 옛 포트의 사본을 못 찾고, 재부팅 뒤 그 사본들이 죽은 포트를 보는데 검사는 전부 초록이었다).
#   없으면 라우터(지금 포트 · 기록한 옛 포트)를 가리키는 사본만 직접 주소로 되돌리고, 라우터는 §4 **뒤에** 내린다 — 사본을 쓰는 서비스가
#   §2·§4 에서 직접 주소로 다시 뜬 뒤여야 한다(먼저 내리면 아직 옛 주소를 쥔 서비스와, 심의 때문에 재기동을 미룬 서비스가 그 사이 LLM 을 잃는다).
#   줄도 없고 라우터를 가리키는 사본도 떠 있는 라우터도 없으면 ○ 만 남긴다.
#   사본 수를 셀 수 없으면(사본 lib 실패 — hwax_llm_pool_at 의 2) 어느 자리든 '가리킬 수 있다' 로 읽는다 — 기록을 덮지 않고 · ○ 로 넘기지
#   않고 · 라우터를 내리지 않고 · §6 에서 '직접 주소다' 라고 말하지 않는다. 자리마다 ✗ 와 사유(LP-D14). 라우터 기록이 없거나 못 읽는데
#   풀이 꺼져 있으면 아무것도 듣지 않는 루프백 사본을 ⚠ 로 알린다 — 옛 라우터인지 로컬 vLLM 인지 몰라 고치지 않는다.
# 왜 1h 뒤인가 — 라우터 재기동도 비우기 창 안에서 한다(카드 대조가 빠진 뒤라 미룰 일이 적다). 왜 §2 앞인가 — §2(deploy-all)·§4(update-sites)
#   는 서비스의 .env 를 재기동 지문에 넣는다. 여기서 바꾼 사본은 그 자리에서 재기동으로 이어진다 — 이어지지 않는 사본은 따로 말한다.
LLM_ENV="$SELF_REPO/infra/.env"
_LLM_RETIRE=""                                   # 풀을 껐는데 떠 있는 라우터 주소들(지금 포트 · 기록한 옛 포트) — §4 뒤에 내린다
_llm_router_rc=0; _llm_router="$(hwax_llm_router_url "$LLM_ENV")" || _llm_router_rc=$?
_llm_direct="$(hwax_llm_envv "$LLM_ENV" LLM_BASE_URL)"
# 1i 가 마지막으로 사본에 적은 라우터 주소 — 지금 포트의 주소와 다를 때만 따로 본다(포트를 바꿨거나 포트 줄을 풀과 함께 지웠다).
# 기록이 없거나 못 읽으면(_llm_rec_rc ≠ 0) 옛 라우터 주소를 모른다 — 풀을 끌 때 루프백 사본을 따로 본다(아래 1 갈래, LOW 7).
_llm_rec_rc=0; _llm_old="$(hwax_llm_router_recorded "$SELF_REPO")" || { _llm_rec_rc=$?; _llm_old=""; }
[ "$_llm_old" = "$_llm_router" ] && _llm_old=""
_llm_svcs=""
# 바뀐 사본의 서비스가 이번 실행에서 그 .env 를 다시 읽는 자리 — 재기동 지문에 .env 가 든 자리다(deploy-all 의 hwax_fp · services.py fp).
# 이번 실행이 띄우지 않으면 1 과 손으로 반영하는 법을 낸다.
_llm_restart_by() {  # $1=서비스(apply-envs 의 이름)
  case "$1" in
    agent-server)   echo "§4 update-sites 가 에이전트 서버를 다시 띄우며 읽는다(도는·줄 선 심의가 있으면 미루고 ○ 로 말한다)" ;;
    ai-data-hub)    echo "§2 deploy-all 이 aidh 를 다시 띄우며 읽는다" ;;
    heax-hub)       echo "§2 deploy-all 이 허브를 다시 띄우며 읽고 앱도 새로 뜬다(도는 심의가 있으면 미루고 ○ 로 말한다)" ;;
    signalforge)    echo "§2 deploy-all(signalforge) · §4 update-sites(signalforge-mcp) 가 다시 띄우며 읽는다" ;;
    mx-white-paper) echo "§2 deploy-all 이 mxwp 를 다시 띄우며 읽는다" ;;
    kooremapper)    echo "§2 deploy-all 이 DynaForge 를 다시 띄우며 읽는다(도는 로컬 작업이 있으면 미루고 ○ 로 말한다 · 멈춰 둔 사본(KOORM_LOCAL_PARKED)은 띄우지 않는다 — 운영 노드의 .env 는 손으로)" ;;
    paper-ingest)   echo "허브 앱 paper_ingest 는 이 파일을 읽지 않는다(앱은 HEAXHub/.env 의 HEAX_APP_LLM_BASE_URL 을 받는다 — §2 허브 재기동). 이 파일로 PaperIngest 를 손으로 띄운 것이 있으면 그 프로세스를 다시 띄운다"; return 1 ;;
    *)              echo "그 서비스를 다시 띄운다: ./infra/scripts/services.sh down $1 && ./infra/scripts/services.sh up $1"; return 1 ;;
  esac
}
# 사본을 바꾸고 줄마다 말한다 — $1=관리 밖 사본에 ⚠ 를 낼까(1 = 풀을 켤 때 — 라우터로 안 가는 사본은 알린다) $2=새 값 $3…=관리하는 값.
# 바꾼 서비스는 _llm_svcs 에 모은다. 출력은 탭으로 갈린 줄이다(lib 머리 주석) — 빈 칸은 뒤쪽에만 오므로 탭 IFS 가 칸을 당기지 않는다.
# 백업은 파일마다 한 번 **전체 경로**와 되돌리는 명령을 낸다(같은 파일의 키 둘은 백업 하나 — 포털 infra/.state 아래라 이름만으로는 못 찾는다).
# lib 의 종료코드를 본다 — 0 이 아니면 줄을 내지 못한 사본은 바뀌었는지 모른다(반대 검토 L4: 뒤 파일에서 죽으면 앞 파일의 ✓ 까지 사라졌다).
_llm_apply() {
  local warn="$1" new="$2" out rc=0 st svc rp rel key cur bak how seen="|" n_ch=0 n_same=0 n_for=0 n_abs=0
  shift 2
  _llm_svcs=""
  out="$(hwax_llm_pool_rewrite "$SELF_REPO" write "$new" "$@")" || rc=$?
  # 여덟째 칸(how) — 이름 바꾸기 대신 제자리에 썼으면 그 사실과 까닭(ACL · 하드 링크 · 쓸 수 없는 디렉터리, LP-D14).
  while IFS=$'\t' read -r st svc rp rel key cur bak how; do
    case "$st" in
      changed) n_ch=$((n_ch + 1))
               ok "${rp##*/}/$rel  $key: $cur → $new${how:+  ($how)}"
               case "$seen" in
                 *"|$bak|"*) ;;
                 *) seen="$seen$bak|"; echo "    · 백업 $bak — 파일째 되돌리려면 cp '$bak' '$rp/$rel'" ;;
               esac
               case " $_llm_svcs " in *" $svc "*) ;; *) _llm_svcs="${_llm_svcs:+$_llm_svcs }$svc" ;; esac ;;
      same)    n_same=$((n_same + 1)) ;;
      foreign) n_for=$((n_for + 1))
               if [ "$warn" = 1 ]; then
                 bad "${rp##*/}/$rel  $key 는 관리하는 주소가 아니다(${cur:-빈 값}) — 그대로 둔다. 라우터로 보내려면 그 값을 직접 주소(infra/.env 의 LLM_BASE_URL)와 같게 두고 재실행하거나 손으로 $new 로 바꾼다"
               fi ;;
      absent)  n_abs=$((n_abs + 1)) ;;
      error)   fail "${rp##*/}/$rel  $key 를 바꾸지 못했다 — $cur" ;;
    esac
  done <<<"$out"
  [ "$rc" = 0 ] || fail "LLM 주소 사본 바꾸기가 끝까지 가지 못했다(lib rc $rc) — 위에 줄이 없는 사본은 바뀌었는지 모른다. 그 .env 들을 직접 본다"
  echo "  · 사본 — 바꿈 $n_ch · 이미 그 주소 $n_same · 관리 밖 $n_for · 키 없음 $n_abs"
}
_llm_say_restarts() {  # $1=다시 뜨기 전까지의 일 — _llm_svcs 마다 이번 실행에서 새 주소를 읽는 자리, 없으면 그 사실과 손으로 반영하는 법
  local svc by
  for svc in $_llm_svcs; do
    if by="$(_llm_restart_by "$svc")"; then
      echo "  · $svc — $by"
    else
      bad "$svc — 이번 update-all 은 이 .env 를 읽는 프로세스를 다시 띄우지 않는다. 다음 재기동까지 $1 — $by"
    fi
  done
}
_llm_ups_rc=0; _llm_ups="$(hwax_llm_pool_upstreams "$LLM_ENV")" || _llm_ups_rc=$?
case "$_llm_ups_rc" in
  0)
    hr "1i) LLM 라우터 (LLM_UPSTREAMS → 라우터 · 사본을 라우터 주소로)"
    mapfile -t _llm_ups_a <<<"$_llm_ups"
    if [ "$_llm_router_rc" != 0 ]; then
      fail "$_llm_router — 라우터 주소를 정하지 못해 아무것도 바꾸지 않았다(라우터·사본 그대로)"
    else
      echo "  · 서버 ${#_llm_ups_a[@]}곳 · 라우터 $_llm_router${_llm_old:+ (1i 가 기록한 옛 라우터 $_llm_old — 포트가 바뀌었다. 그 주소의 사본도 옮긴다)}"
      "$SELF_REPO/infra/scripts/update-sites.sh" llm-router; _llm_us_rc=$?
      case "$_llm_us_rc" in
        0|3) ;;    # 3 = 라우터를 지나는 요청이 있어 재기동을 미뤘다(update-sites 가 ○ 로 적었다) — 옛 라우터가 그대로 돌고 아래에서 판정한다
        *) fail "LLM 라우터를 띄우지(새 코드로 갈아 끼우지) 못했다 — update-sites llm-router rc $_llm_us_rc(위 ✗ 줄)" ;;
      esac
      # ③ 막 뜬 라우터는 첫 지표·모델 대조 전 잠깐 down(503)이거나 모델을 아직 모른다 — 서버 하나 이상이 올라오고 모델 대조가 끝날 때까지
      #   HWAX_LLM_ROUTER_WAIT_S(기본 20초) 기다린다. 사본은 모델이 **같다**고 답할 때만 바꾼다(반대 검토 M5) — 다르면(다른 모델로 재기동한
      #   서버는 요청마다 빨리 실패해 한가해 보이고 요청을 다 받는다) ✗, 기다려도 대조 전이면 ✗. 어느 쪽도 사본을 건드리지 않는다.
      _llm_wait="${HWAX_LLM_ROUTER_WAIT_S:-20}"; case "$_llm_wait" in ''|*[!0-9]*) _llm_wait=20 ;; esac
      _llm_hurl="$(hwax_llm_router_health_url "$LLM_ENV")"; _llm_t0=$SECONDS
      _llm_st=""; _llm_up=""; _llm_tot=""; _llm_inf=""; _llm_m=""; _llm_live=0
      while :; do
        _llm_h_rc=0; _llm_h="$(hwax_llm_router_health "$_llm_hurl")" || _llm_h_rc=$?
        read -r _llm_st _llm_up _llm_tot _llm_inf _llm_m <<<"$_llm_h"
        _llm_live=0
        if [ "$_llm_h_rc" = 0 ] && [[ "${_llm_up:-}" =~ ^[0-9]+$ ]] && [ "$_llm_up" -ge 1 ]; then _llm_live=1; fi
        if [ "$_llm_live" = 1 ] && [ "${_llm_m:-?}" != "?" ]; then break; fi
        [ $((SECONDS - _llm_t0)) -lt "$_llm_wait" ] || break
        sleep 1
      done
      if [ "$_llm_live" = 1 ] && [ "$_llm_m" = true ]; then
        ok "라우터가 답한다 — 서버 $_llm_up/$_llm_tot 올라옴 · 모델 같음 · 도는 요청 $_llm_inf"
        _llm_apply 1 "$_llm_router" "$_llm_direct" "${_llm_ups_a[@]}" "$_llm_router" ${_llm_old:+"$_llm_old"}
        # 바꾼 라우터 주소를 적는다 — 다음 실행이 포트를 바꾸거나 포트 줄을 풀과 함께 지워도 이 주소의 사본을 찾게(M4). 옛 주소의 사본이 남았거나
        # **셀 수 없으면**(사본 lib 실패 — 가리킬 수 있다, LP-D14) 옛 기록을 그대로 둔다 — 새 주소는 infra/.env 에서 늘 나오지만 옛 주소는 이
        # 기록에만 있다(지우면 그 사본을 영영 못 찾는다).
        _llm_oc=0; _llm_oc_rc=0
        if [ -n "$_llm_old" ]; then _llm_oc="$(hwax_llm_pool_at "$SELF_REPO" "$_llm_old")" || _llm_oc_rc=$?; fi
        if [ "$_llm_oc_rc" != 0 ]; then
          fail "옛 라우터 주소($_llm_old)를 가리키는 사본을 세지 못했다 — $_llm_oc. 가리키는 사본이 있을 수 있어 기록은 옛 주소 그대로 둔다(다음 update-all 이 다시 센다)"
        elif [ "$_llm_oc" != 0 ]; then
          bad "옛 라우터 주소($_llm_old)를 가리키는 사본이 남았다(위 ✗) — 기록은 옛 주소 그대로 둔다(다음 update-all 이 다시 옮긴다)"
        else
          hwax_llm_router_record "$SELF_REPO" "$_llm_router" \
            || bad "라우터 주소를 기록하지 못했다($SELF_REPO/infra/.state/llm-pool.router) — 포트를 바꾸거나 포트 줄을 풀과 함께 지우면 이 주소를 가리키는 사본을 못 찾는다. infra/.state 의 권한·소유자를 본다"
          # 포트를 바꿨는데 옛 라우터가 아직 떠 있다 — 이 실행은 내리지 않는다. 옛 주소를 쥔 프로세스(§2·§4 가 다시 띄우는 것 · 미룬 재기동 ·
          # 손으로 띄운 것)가 아직 쓰고, 기록이 새 주소로 바뀌어 다음 실행은 그 라우터를 모른다 — 손으로 내리는 명령을 남긴다.
          if [ -n "$_llm_old" ] && hwax_llm_router_health "${_llm_old%/v1}/health" >/dev/null; then
            _llm_op="${_llm_old##*:}"; _llm_op="${_llm_op%/v1}"
            bad "옛 포트($_llm_op)의 LLM 라우터가 아직 떠 있다 — 사본은 새 라우터로 옮겼다. 옛 주소를 쥔 프로세스가 다시 뜬 뒤(§2·§4 · 미룬 재기동) 손으로 내린다: LLM_ROUTER_PORT=$_llm_op ./infra/scripts/llm-router.sh stop"
          fi
        fi
        if [ -n "$_llm_svcs" ]; then
          echo "  · 되돌리기 — infra/.env 의 LLM_UPSTREAMS 줄을 지우고 update-all 을 다시 돌린다(라우터를 가리키는 사본만 직접 주소로 돌아간다). 파일째 되돌리려면 위 '백업' 줄의 cp"
          _llm_say_restarts "바꾸기 전 주소를 쓴다 — LLM 은 돈다(새 라우터 주소만 안 쓴다)"
        fi
      else
        if [ "$_llm_live" = 1 ] && [ "$_llm_m" = false ]; then
          _llm_why="두 서버의 모델·창이 다르다(서버 $_llm_up/${_llm_tot:-?} 올라옴 — 같아야 한다, LP-D6). 한쪽만 다른 인자로 재기동했는지 본다(라우터 /health 의 models)"
        elif [ "$_llm_live" = 1 ]; then
          _llm_why="모델 대조 전 — 서버 $_llm_up/${_llm_tot:-?} 이 올라왔는데 ${_llm_wait}초 안에 모델을 대조하지 못했다(라우터가 서버들의 /v1/models 를 못 읽는다)"
        elif [ "$_llm_h_rc" = 0 ]; then
          _llm_why="쓸 수 있는 서버를 답하지 않는다(올라온 서버 ${_llm_up:-?}/${_llm_tot:-?} · status ${_llm_st:-?} · ${_llm_wait}초 기다렸다)"
        else
          _llm_why="/health 가 답하지 않는다(${_llm_wait}초 기다렸다)"
        fi
        # 이미 라우터를 가리키는 사본 — 셀 수 없으면(사본 lib 실패) 그 사실을 ✗ 줄에 적는다(가리킬 수 있다 — LP-D14, 0 으로 읽지 않는다).
        _llm_left=""; _llm_unk=""; _llm_n_rc=0; _llm_n="$(hwax_llm_pool_at "$SELF_REPO" "$_llm_router")" || _llm_n_rc=$?
        if [ "$_llm_n_rc" != 0 ]; then
          _llm_unk=1
          _llm_left=" 라우터를 가리키는 사본을 세지 못했다($_llm_n) — 가리키는 사본이 있으면 그대로다$([ "$_llm_live" = 1 ] || printf '%s' ' — 그 서비스들의 LLM 호출이 지금 실패한다')."
        elif [ "$_llm_n" != 0 ] && [ "$_llm_live" = 1 ]; then
          _llm_left=" 이미 라우터를 가리키는 사본 ${_llm_n}곳은 그대로다(그 라우터로 계속 간다)."
        elif [ "$_llm_n" != 0 ]; then
          _llm_left=" 이미 라우터를 가리키는 사본 ${_llm_n}곳은 그대로다 — 그 서비스들의 LLM 호출이 지금 실패한다(직접 주소로 돌리려면 LLM_UPSTREAMS 줄을 지우고 update-all)."
        fi
        if [ -n "$_llm_old" ]; then
          _llm_n_rc=0; _llm_n="$(hwax_llm_pool_at "$SELF_REPO" "$_llm_old")" || _llm_n_rc=$?
          if [ "$_llm_n_rc" != 0 ]; then
            _llm_unk=1; _llm_left="$_llm_left 옛 라우터 주소($_llm_old)를 가리키는 사본도 세지 못했다($_llm_n)."
          elif [ "$_llm_n" != 0 ]; then
            _llm_left="$_llm_left 옛 라우터 주소($_llm_old)의 사본 ${_llm_n}곳도 그대로다(옛 라우터가 떠 있는 동안만 돈다)."
          fi
        fi
        case "$_llm_us_rc" in
          0|3) fail "LLM 라우터 — $_llm_why. 사본을 라우터로 바꾸지 않았다.$_llm_left 라우터 로그와 LLM_UPSTREAMS 의 서버를 본다" ;;
          *)   if [ -n "$_llm_unk" ]; then
                 fail "사본은 라우터로 바꾸지 않았다(라우터가 뜨지 않았다 — 위 ✗).$_llm_left"
               else
                 echo "  · 사본은 라우터로 바꾸지 않았다(라우터가 뜨지 않았다 — 위 ✗).$_llm_left"
               fi ;;
        esac
      fi
    fi ;;
  1)
    # 볼 라우터 — 지금 포트의 주소와 1i 가 기록한 옛 주소(포트를 바꿨거나 포트 줄을 풀과 함께 지웠다 — 지우면 8730 으로 돌아가 옛 포트의
    # 사본·라우터를 못 찾았다, 반대 검토 M4). 둘 다 관리하는 값이고, 떠 있는 것은 둘 다 §4 뒤에 내린다.
    # 셀 수 없으면(사본 lib 실패 — 2라운드 M-D) '가리킬 수 있다' 로 읽는다 — ○ 로 넘기지 않고 ✗, 되돌릴 수 있는 사본은 되돌린다(LP-D14).
    _llm_at=0; _llm_unk=""; _llm_running=""; _llm_dead=""; _llm_soft=""
    # 풀을 켠 적이 있는 박스인가 — 1i 는 사본을 바꾸기 전에 반드시 infra/.state/llm-pool-backups 에 백업하고 바꾼 라우터 주소를
    # infra/.state/llm-pool.router 에 적는다. 둘 다 없고 라우터도 답하지 않으면 1i 가 사본을 라우터로 돌린 적이 없다(cae00 의 기본). 그런 박스에서
    # 사본 하나를 못 읽었다고 실행을 ✗ 로 만들거나(3라운드 LOW 1) 이 박스의 로컬 데몬이 꺼졌다고 매번 루프백 ⚠ 를 내지 않는다(LOW 2) —
    # 지금 라우터 주소를 가리키는 사본만 세고(손으로 돌렸거나 infra/.state 를 지운 경우), 못 읽은 것은 ⚠ 한 줄이다.
    _llm_ever=0
    { [ -e "$SELF_REPO/infra/.state/llm-pool.router" ] || [ -d "$SELF_REPO/infra/.state/llm-pool-backups" ]; } && _llm_ever=1
    if [ "$_llm_router_rc" = 0 ]; then
      for _llm_u in "$_llm_router" ${_llm_old:+"$_llm_old"}; do
        hwax_llm_router_health "${_llm_u%/v1}/health" >/dev/null && { _llm_running="${_llm_running:+$_llm_running }$_llm_u"; _llm_ever=1; }
      done
      for _llm_u in "$_llm_router" ${_llm_old:+"$_llm_old"}; do
        _llm_n_rc=0; _llm_n="$(hwax_llm_pool_at "$SELF_REPO" "$_llm_u")" || _llm_n_rc=$?
        if [ "$_llm_n_rc" = 0 ]; then _llm_at=$((_llm_at + _llm_n))
        elif [ "$_llm_ever" = 1 ]; then _llm_unk="${_llm_unk:+$_llm_unk · }$_llm_u — $_llm_n"
        else _llm_soft="${_llm_soft:+$_llm_soft · }$_llm_n"; fi
      done
      # 라우터 기록이 없거나 못 읽으면 옛 라우터 주소를 모른다(지웠다 · 손으로 고쳤다 — 2라운드 LOW 7: 죽은 라우터를 가리키는 사본을 두고
      # '사본들이 LLM_BASE_URL 을 직접 본다' ○ 였다). 루프백 /v1 인데 아무것도 듣지 않는 사본을 ⚠ 로 알린다 — 고치지 않는다(이 박스의 로컬
      # vLLM 일 수 있다). 지금 라우터 주소 · 직접 주소와 같은 값은 위에서 다룬다.
      if [ "$_llm_ever" = 1 ] && [ "$_llm_rec_rc" != 0 ] && [ -z "$_llm_unk" ]; then
        _llm_dead_rc=0; _llm_dead="$(hwax_llm_pool_loopback_dead "$SELF_REPO" "$_llm_router" "$_llm_direct")" || _llm_dead_rc=$?
        if [ "$_llm_dead_rc" != 0 ]; then _llm_unk="루프백 사본 — $_llm_dead"; _llm_dead=""; fi
      fi
    fi
    _llm_say_dead() {
      local rp rel key val how
      while IFS=$'\t' read -r rp rel key val; do
        [ -n "$rp" ] || continue
        if [[ "${val%/}" =~ ^http://127\.0\.0\.1:[0-9]{1,5}/v1$ ]]; then
          how="옛 라우터면 그 주소를 기록에 적고(printf '%s\\n' '${val%/}' > '$SELF_REPO/infra/.state/llm-pool.router') update-all 을 다시 돌린다 — 직접 주소로 되돌린다"
        else
          how="옛 라우터면 손으로 직접 주소(infra/.env 의 LLM_BASE_URL)로 고친다"
        fi
        bad "${rp##*/}/$rel  $key=$val 는 루프백 주소인데 그 포트에 아무것도 듣지 않는다 — 라우터 기록($SELF_REPO/infra/.state/llm-pool.router)이 없거나 못 읽어 옛 LLM 라우터 주소인지 모른다. 고치지 않는다 · $how · 이 박스의 로컬 vLLM 이면 그 vLLM 을 띄운다"
      done <<<"$_llm_dead"
    }
    if [ "$_llm_router_rc" != 0 ]; then
      bad "LLM 서버 풀은 꺼져 있다(LLM_UPSTREAMS 없음) — $_llm_router. 라우터를 가리키는 사본을 찾지 못해 아무것도 바꾸지 않았다"
    elif [ "$_llm_at" = 0 ] && [ -z "$_llm_running" ] && [ -z "$_llm_unk" ]; then
      if [ -n "$_llm_dead" ]; then
        hr "1i) LLM 라우터 — 풀 꺼짐(라우터 기록 없음 · 아무것도 듣지 않는 루프백 사본)"
        _llm_say_dead
        hwax_skip "LLM 서버 풀(라우터)" "infra/.env 에 LLM_UPSTREAMS 가 없다 — 단, 아무것도 듣지 않는 루프백 주소를 보는 사본이 있다(위 ⚠ — 옛 라우터인지 모른다)" \
          "같은 모델을 올린 vLLM 서버 둘 이상을 자원 보고 나눠 쓰려면 infra/.env 에 LLM_UPSTREAMS=<서버1 /v1 주소>,<서버2 /v1 주소> 를 적고 재실행(1i 가 라우터를 띄우고 사본을 바꾼다 — docs/llm-pool)"
      else
        [ -z "$_llm_soft" ] || bad "LLM 주소 사본 가운데 읽지 못한 것이 있다($_llm_soft) — 이 박스는 LLM 서버 풀을 켠 적이 없어(라우터 기록·백업 없음) 라우터를 가리킬 수 없으므로 넘어간다. 그 서비스의 .env 권한을 본다"
        hwax_skip "LLM 서버 풀(라우터)" "infra/.env 에 LLM_UPSTREAMS 가 없다 — LLM 주소 사본들이 LLM_BASE_URL(서버 하나)을 직접 본다" \
          "같은 모델을 올린 vLLM 서버 둘 이상을 자원 보고 나눠 쓰려면 infra/.env 에 LLM_UPSTREAMS=<서버1 /v1 주소>,<서버2 /v1 주소> 를 적고 재실행(1i 가 라우터를 띄우고 사본을 바꾼다 — docs/llm-pool)"
      fi
    else
      hr "1i) LLM 라우터 — 풀 꺼짐(LLM_UPSTREAMS 없음 → 사본을 직접 주소로)"
      [ -z "$_llm_unk" ] || fail "라우터를 가리키는 LLM 주소 사본을 세지 못했다 — $_llm_unk. 가리키는 사본이 있을 수 있다 — 되돌릴 수 있는 사본은 되돌리고, 라우터는 §4 뒤에 다시 세어 0 일 때만 내린다"
      _llm_self=0
      for _llm_u in "$_llm_router" ${_llm_old:+"$_llm_old"}; do [ "${_llm_direct%/}" = "${_llm_u%/}" ] && _llm_self=1; done
      _llm_may=0; { [ "$_llm_at" != 0 ] || [ -n "$_llm_unk" ]; } && _llm_may=1      # 가리키는 사본이 있다 · 있을 수 있다(셀 수 없다)
      if [ "$_llm_may" = 1 ] && [ -z "$_llm_direct" ]; then
        fail "라우터를 가리키는 사본이 ${_llm_at}곳${_llm_unk:+ 이상(셀 수 없는 것이 있다)}인데 되돌릴 직접 주소(infra/.env 의 LLM_BASE_URL)가 없다 — 사본도 라우터도 그대로 둔다. LLM_BASE_URL 을 적고 재실행"
      elif [ "$_llm_may" = 1 ] && [ "$_llm_self" = 1 ]; then
        fail "infra/.env 의 LLM_BASE_URL 이 라우터 주소다 — 서버(vLLM)의 /v1 주소를 적고 재실행. 사본도 라우터도 그대로 둔다"
      else
        if [ "$_llm_may" = 1 ]; then
          _llm_apply 0 "$_llm_direct" "$_llm_router" ${_llm_old:+"$_llm_old"}
          echo "  · 되돌리기(다시 켜기) — infra/.env 에 LLM_UPSTREAMS 를 다시 적고 update-all. 파일째 되돌리려면 위 '백업' 줄의 cp"
          # 이번 실행이 띄우지 않는 프로세스는 라우터 주소를 쥔 채 남는다 — 라우터를 §4 뒤에 내리면 그 호출이 끊긴다(라우터를 계속 쓴다고
          # 말하면 거짓이다 — 반대 검토 L6).
          if [ -n "$_llm_running" ]; then
            _llm_say_restarts "라우터 주소를 쓴다 — 라우터는 §4 뒤에 내리므로 그 뒤로 그 프로세스의 LLM 호출은 실패한다(그 전에 다시 띄운다)"
          else
            _llm_say_restarts "라우터 주소를 쓴다 — 라우터가 떠 있지 않아 그 LLM 호출은 지금도 실패한다(다시 띄운다)"
          fi
        fi
        if [ -n "$_llm_running" ]; then
          _LLM_RETIRE="$_llm_running"
          echo "  · 라우터가 아직 떠 있다($_llm_running) — §4 뒤에 내린다(사본을 쓰는 서비스가 직접 주소로 다시 뜬 뒤 · 라우터를 지나는 요청이 없을 때)"
        fi
      fi
      _llm_say_dead
    fi ;;
  2)
    hr "1i) LLM 라우터 (LLM_UPSTREAMS 확인)"
    fail "$_llm_ups — 아무것도 바꾸지 않았다(라우터·사본 그대로)" ;;
  *)
    bad "LLM 서버 풀 설정을 판정하지 못했다(rc $_llm_ups_rc) — 1i 를 건너뛴다(라우터·사본 그대로)" ;;
esac

# ── 2) 전 서비스 배포(코드+Drive 아티팩트+기동+nginx). SF DB는 기본 보존, SF_RESTORE_DB=1이면 복원 ──
hr "2) deploy-all-from-drive (portal·mxwp·heax·signalforge·aidh·kooremapper·partmanager)"
# 종료코드 3 = 소스 갱신 실패(git fetch/reset). 서비스는 떠 있어도 옛 코드라 가장 위험한
# 상태다 — "✓ up" 만 보고 끝내면 오늘 올린 변경이 하나도 반영되지 않은 채 정상으로 읽힌다.
# (예전 주석은 'skip 건수를 종료코드로 낸다'였으나 실제로는 그런 코드가 없었다.)
# ⚠ set -e 를 켜면 안 된다. 이 스크립트는 5행에서 의도적으로 -e 를 껐다 — 서비스 하나의
# 실패가 전체를 끊지 않고 마지막 게이트에서 판정하는 설계다. 여기서 켜면 그 아래 400여
# 줄이 첫 비영점에서 그냥 죽는다(게이트웨이가 내려가 있기만 해도 진단 없이 중단된다).
# -e 가 꺼져 있으므로 rc 는 그냥 받으면 된다.
SF_RESTORE_DB="${SF_RESTORE_DB:-0}" "$SELF_REPO/infra/scripts/deploy-all-from-drive.sh"
_DA_RC=$?
if [ "$_DA_RC" = "3" ]; then
  # bad 가 아니라 fail 이다 — 코드가 안 올라간 상태를 '경고' 로 두면 마지막 요약이
  # '✓ 전체 최신화 완료' 로 끝나 그대로 운영에 들어간다.
  fail "소스 갱신 실패 — 코드는 옛것이다. 위 '✗ git' 줄의 원인을 먼저 해결하고 다시 돌려라"
elif [ "$_DA_RC" = "4" ]; then
  # 배포 항목 skip 도 실패다 — 그 서비스는 옛것으로 돌고 있다.
  fail "deploy-all 에서 배포 항목이 skip/실패했다 — 위 '⚠ skip:' 줄의 원인을 해결하라"
elif [ "$_DA_RC" != "0" ]; then
  fail "deploy-all 이 rc=$_DA_RC 로 끝났다 — 위 ⚠ 줄과 아래 헬스게이트를 함께 보라"
fi

# ── 3) AIDataHub 데이터 동기화 — dev가 원본. Drive 덤프가 지난 복원분과 같으면 restore 생략
#      (prod 챗도 create_agent 등 쓰기 도구를 노출하므로, 새 덤프 없는데 매번 DROP+restore 하지 않는다) ──
# ── 2b) /data 이관(docs/data-migration) — infra/.env 에 HWAX_DATA_ROOT 가 있을 때만. 아직 현행 경로에 있는
#        데이터만 옮기고(멱등) 이미 옮긴 건 건너뛴다. 실패는 자동 롤백. 없으면 이 절은 아무것도 안 한다. ──
if grep -qE '^HWAX_DATA_ROOT=/' "$SELF_REPO/infra/.env" 2>/dev/null && [ -x "$SELF_REPO/infra/scripts/data-migrate.sh" ]; then   # 절대경로만(상대값 'data' 실사고)
  hr "2b) /data 이관 (HWAX_DATA_ROOT 설정됨 — 미이동 클래스만)"
  "$SELF_REPO/infra/scripts/data-migrate.sh" run --yes 2>&1 | sed 's/^/  /' || bad "/data 이관 일부 실패 — 위 ✗·↩ 줄 확인(자동 롤백됨)"
fi

hr "3) AIDataHub 데이터(에이전트·레코드) 동기화"
if [ -n "$AIDH_DIR" ] && [ -x "$AIDH_DIR/deploy/apptainer/sync-from-drive.sh" ]; then
  # AIDH_DRIVE_REMOTE 자동 프로비저닝 — 미설정이면 박스의 rclone remote 로 채운다(기존 값은 존중).
  # setup-drive-sync.sh 는 rclone remote 가 없는 새 박스용 대화형 설치라, remote 가 이미 있는
  # 박스(cae00)에서는 env 한 줄이면 충분하다. (dev 원본 덤프 경로: <remote>:AIDataHub/db-dumps)
  AIDH_ENV="$AIDH_DIR/deploy/apptainer/.env"
  [ -f "$AIDH_ENV" ] || { [ -f "$AIDH_ENV.example" ] && cp "$AIDH_ENV.example" "$AIDH_ENV"; } || true
  if ! grep -qE '^AIDH_DRIVE_REMOTE=.+' "$AIDH_ENV" 2>/dev/null; then
    RCLONE_BIN="$(command -v rclone || echo "$SELF_REPO/infra/bin/rclone")"
    AIDH_ALIAS=""
    if [ -x "$RCLONE_BIN" ]; then
      if "$RCLONE_BIN" listremotes 2>/dev/null | grep -qx 'ApptainerImages:'; then
        AIDH_ALIAS="ApptainerImages"
      else
        AIDH_ALIAS="$("$RCLONE_BIN" listremotes 2>/dev/null | head -1 | sed 's/:$//')"
      fi
    fi
    if [ -n "$AIDH_ALIAS" ]; then
      printf 'AIDH_DRIVE_REMOTE=%s:AIDataHub/db-dumps\n' "$AIDH_ALIAS" >> "$AIDH_ENV"
      ok "AIDH_DRIVE_REMOTE 자동 설정: $AIDH_ALIAS:AIDataHub/db-dumps"
    else
      bad "rclone remote 미탐지 — AIDH_DRIVE_REMOTE 수동 설정 필요($AIDH_ENV)"
    fi
  fi
  # 스택 보장 + 임베딩 모델 확보(sync-from-drive 의 [2]/[2b] 만, restore 는 안 함 = 비파괴)
  ( cd "$AIDH_DIR" && AIDH_SKIP_MODEL=0 ./deploy/apptainer/sync-from-drive.sh --dry-run --skip-git >/dev/null 2>&1 ) || true
  # 조각 길 먼저(docs/aidh-parts-sync) — dev 가 하루 한 번 낸 조각 목록을 지난번 병합한 목록과 견줘 바뀐 조각만 받아 병합한다. 바뀐 것이
  # 없으면 여기서 끝이다(전체 덤프는 이름이 매일 바뀌어 바뀐 줄이 없어도 통째로 받아 병합했다 — 한 시간 남짓). 목록이 없거나(4) 받기 ·
  # 병합이 실패하면 아래 전체 덤프 길로 간다. 3(dev 에만 있는 열)은 전체 길로 가도 같은 3이라 넘기지 않는다 — '병합함' 을 안 적어 다음
  # 실행이 같은 조각으로 다시 병합한다. 잠깐 끄려면 AIDH_SYNC_MODE=full 로 부른다.
  _aidh_done=""; _aidh_mrc=""
  if [ "${AIDH_SYNC_MODE:-}" = full ]; then
    hwax_skip "AIDH 조각 동기화" "AIDH_SYNC_MODE=full — 전체 덤프 길로만" "AIDH_SYNC_MODE 없이 다시 부른다"
  elif [ ! -x "$AIDH_DIR/deploy/apptainer/fetch-parts.sh" ]; then
    hwax_skip "AIDH 조각 동기화" "AIDataHub 에 fetch-parts.sh 가 없다(옛 판) — 전체 덤프 길로" "AIDataHub 를 최신으로(§2 deploy-all 이 받는다)"
  else
    _fp_rc=0
    ( cd "$AIDH_DIR" && ./deploy/apptainer/fetch-parts.sh ) || _fp_rc=$?
    case "$_fp_rc" in
      10) _aidh_done=1; ok "AIDH 조각 변화 없음 — merge 생략" ;;
      0)  _aidh_mrc=0
          ( cd "$AIDH_DIR" && AIDH_MERGE_PARTS=1 ./deploy/apptainer/merge-from-drive.sh ) || _aidh_mrc=$?
          case "$_aidh_mrc" in
            0) _aidh_done=1
               if ( cd "$AIDH_DIR" && ./deploy/apptainer/fetch-parts.sh --commit ); then
                 ok "AIDH 조각 merge(바뀐 조각만 — dev 신규 반영 + cae00 데이터 보존)"
               else
                 bad "AIDH 조각 merge 는 됐지만 '병합함' 을 못 적었다 — 다음 update-all 이 같은 조각을 다시 병합한다(결과는 같다)"
               fi ;;
            3) _aidh_done=1
               bad "AIDH 조각 merge 는 됐지만 dev 에만 있는 열이 빠졌다(운영 DB 이행이 늦었다) — '병합함' 을 안 적어 다음 update-all 이 같은 조각으로 다시 병합한다(이행 뒤 손으로: cd $AIDH_DIR && AIDH_MERGE_PARTS=1 ./deploy/apptainer/merge-from-drive.sh && ./deploy/apptainer/fetch-parts.sh --commit)" ;;
            *) bad "AIDH 조각 merge 실패(rc $_aidh_mrc) — 아래 전체 덤프 길로 다시 한다(cae00 데이터는 무손상 · 덮인 줄은 위 rollback-parts.sh 줄로 되돌린다)" ;;
          esac ;;
      4)  hwax_skip "AIDH 조각 동기화" "Drive 에 조각 목록이 없다 — 전체 덤프 길로" "dev 에서 AIDataHub deploy/apptainer/parts-to-drive.sh 를 하루 한 번(cron — 전체 덤프 뒤)" ;;
      # 5 — 목록이 가장 새 전체 덤프보다 하루 넘게 낡았다. 그대로 두면 '바뀐 것 없음' 으로 끝나며 덤프에 든 새 데이터를 받지 않는다(docs/aidh-parts-sync AP-14).
      5)  bad "AIDH 조각 목록이 전체 덤프보다 하루 넘게 낡았다(dev 의 하루 한 번 내기가 멈췄다 — 위 줄) — 아래 전체 덤프 길로. 받은 편지함으로 알린다" ;;
      *)  bad "AIDH 조각 받기 실패(rc $_fp_rc) — 아래 전체 덤프 길로" ;;
    esac
  fi
  LATEST_LINK="$(find "$AIDH_DIR/deploy" -maxdepth 3 -name latest.sql.gz 2>/dev/null | head -1)"
  LATEST_DUMP="$(readlink "$LATEST_LINK" 2>/dev/null || true)"
  MARKER="${LATEST_LINK:+$(dirname "$LATEST_LINK")/.last-merged}"
  if [ -n "$_aidh_done" ]; then
    :   # 조각 길이 끝냈다(위 줄)
  elif [ -n "$LATEST_DUMP" ] && [ -n "$MARKER" ] && [ "$(cat "$MARKER" 2>/dev/null)" = "$LATEST_DUMP" ]; then
    ok "AIDH 덤프 변화 없음($(basename "$LATEST_DUMP")) — merge 생략"
  elif [ ! -x "$AIDH_DIR/deploy/apptainer/merge-from-drive.sh" ]; then
    bad "AIDH merge-from-drive.sh 없음 — 데이터 merge 못 함(cae00 데이터는 무손상)"
  else
    # MERGE(비파괴): dev 신규는 추가, cae00 자체 등록분은 유지(updated_at 최신 우선). DROP 안 함.
    # 3 은 '옮겼지만 dev 에만 있는 열이 빠졌다'(운영 DB 이행이 늦었다 — 10-17 cae00 리뷰 H1) — 표식을 안 적어 다음 실행이 같은 덤프로 다시 병합한다.
    _aidh_mrc=0
    ( cd "$AIDH_DIR" && AIDH_MERGE_DUMP="$(readlink -f "$LATEST_LINK" 2>/dev/null)" ./deploy/apptainer/merge-from-drive.sh ) || _aidh_mrc=$?
    case "$_aidh_mrc" in
      0) [ -n "$MARKER" ] && printf '%s' "$(readlink "$LATEST_LINK" 2>/dev/null)" > "$MARKER" 2>/dev/null
         ok "AIDH 데이터 merge(dev 신규 반영 + cae00 데이터 보존)" ;;
      3) bad "AIDH 데이터 merge 는 됐지만 dev 에만 있는 열이 빠졌다(운영 DB 이행이 늦었다) — 표식을 안 적어 다음 update-all 이 다시 병합한다(이행 뒤 손으로: cd $AIDH_DIR && ./deploy/apptainer/merge-from-drive.sh)" ;;
      *) bad "AIDH 데이터 merge 실패(rc $_aidh_mrc) — cae00 데이터는 무손상" ;;
    esac
  fi
  # merge 는 updated_at 이 더 새 쪽을 고른다 — dev 에서 나중에 동기화한 HE팀 운영자(he-*)가 이 박스 판(이 박스 게이트웨이의 앱 · 도구로
  # 만든 것)을 덮을 수 있다(docs/request-1027 HP-35 · AIDataHub 검토 AD-12). 먼저 쓰지 않는 미리보기로 어긋남을 본다. '정본에 없는 he-*'(?) 는
  # 알리기만 하는 줄이라 세지 않는다. 조각 길 · 전체 길 어느 쪽이든 병합이 돈 실행에만(바뀐 것이 없어 건너뛴 실행은 말이 없다 — 실행마다의
  # 점검은 끝의 'HE팀 운영자 점검').
  # 어긋나면 사람이 하던 일을 그대로 저절로 한다(docs/request-1111 HP-64 (나) — 실제로 병합마다 덮였다, 11-03 · 11-05 · 11-08 · 11-11 에 2 ~ 5명).
  # ① he-* 행을 agent_type 으로 박스 백업 자리 BACKUP_ROOT/hwax/<박스>/he-personas(backup-local.sh 와 같은 뿌리 · 박스 이름 — daily/ 밖이라
  # 세대 정리가 지우지 않는다, 한 벌에 100KB 안팎)에 적고 ② 그 백업에 합친 정의(he-team.json +
  # he-team.local.json)의 운영자가 다 들었는지 센다 — 0건 · 빠진 운영자 · AIDataHub 를 못 읽음(모름) · 덧씌우기가 깨짐이면 멈추고 ⚠(11-09 의
  # 0건 백업이 여기서 막힌다) ③ --apply(바뀐 칸만 PATCH — 이 박스 판이 다시 앞선다) ④ 다시 미리보기가 0 인지 본다. 병합 규칙(AIDataHub)은
  # 그대로다. 게이트웨이는 아직 §4 앞의 것이지만 이 박스 것이라 이 박스 판을 만들기에 충분하다(HP-35 와 같은 판단).
  if [ "$_aidh_mrc" = 0 ] || [ "$_aidh_mrc" = 3 ]; then
    _hp_rc=0; _hp_out="$(python3 "$SELF_REPO/infra/scripts/sync-he-personas.py" 2>&1)" || _hp_rc=$?
    _hp_diff="$(printf '%s\n' "$_hp_out" | grep -E '^  [+~] ' || true)"
    # 3 = 정의에 이 박스에 없는 도구 이름이 있는 운영자만 뺐다 — 알리고 나머지는 그대로 되돌린다(docs/request-1226)
    if [ "$_hp_rc" = 3 ]; then
      _hp_wrong="$(printf '%s\n' "$_hp_out" | grep -E '^✗ he-' || true)"
      bad "HE팀 운영자 $(printf '%s\n' "$_hp_wrong" | cut -d: -f1 | sort -u | grep -c .)명의 정의에 이 박스에 없는 도구 이름이 있다 — 그 운영자만 빼고 나머지는 이어서 한다. he-team.json · he-team.local.json 의 이름을 /tools-map 으로 고친다"
      printf '%s\n' "$_hp_wrong" | head -5 | sed 's/^/    /'
      _hp_rc=0
    fi
    if [ "$_hp_rc" != 0 ]; then
      bad "HE팀 운영자 페르소나 미리보기를 못 했다(rc $_hp_rc) — merge 가 이 박스 판을 덮었는지 모른다. 끝난 뒤: python3 infra/scripts/sync-he-personas.py"
      printf '%s\n' "$_hp_out" | grep -E '^✗' | head -5 | sed 's/^/    /'
    elif [ -n "$_hp_diff" ]; then
      _hp_n="$(printf '%s\n' "$_hp_diff" | grep -c .)"
      echo "  · HE팀 운영자 페르소나 ${_hp_n}명이 이 박스 판과 다르다(merge 가 dev 판으로 덮었거나 새 운영자) — 백업하고 이 박스 판으로 되돌린다(HP-64)"
      printf '%s\n' "$_hp_diff" | head -10 | sed 's/^/  /'
      _hp_box="${HWAX_BOX:-$(_ra_envv HWAX_BOX)}"         # backup-local.sh 와 같은 차례 — 환경 > infra/.env > hostname -s
      _hp_bdir="${BACKUP_ROOT:-/data/backups}/hwax/${_hp_box:-$(hostname -s)}/he-personas"
      _hp_brc=0; _hp_bout="$(python3 "$SELF_REPO/infra/scripts/sync-he-personas.py" --backup "$_hp_bdir" 2>&1)" || _hp_brc=$?
      _hp_bline="$(printf '%s\n' "$_hp_bout" | grep -E '^  (·|✗) 백업' || true)"
      printf '%s\n' "${_hp_bline:-$(printf '%s\n' "$_hp_bout" | tail -3)}" | sed 's/^/  /'   # 백업 자리 · 개수(줄이 없으면 끝 줄 — 뜻밖의 실패)
      if [ "$_hp_brc" != 0 ]; then
        bad "HE팀 운영자 페르소나 ${_hp_n}명이 이 박스 판과 다르다 — 백업 확인에서 멈춰(rc $_hp_brc · 위 줄) 저절로 되돌리지 않았다. 확인하고: python3 infra/scripts/sync-he-personas.py --apply"
      else
        _hp_arc=0; _hp_aout="$(python3 "$SELF_REPO/infra/scripts/sync-he-personas.py" --apply 2>&1)" || _hp_arc=$?
        if [ "$_hp_arc" = 3 ]; then _hp_arc=0; fi          # 정의가 틀린 운영자만 뺀 것(위에서 알렸다)
        if [ "$_hp_arc" != 0 ]; then
          bad "HE팀 운영자 페르소나 --apply 가 실패했다(rc $_hp_arc) — 일부만 썼을 수 있다(되돌릴 판은 위 백업 줄). 끝난 뒤 확인하고: python3 infra/scripts/sync-he-personas.py --apply"
          printf '%s\n' "$_hp_aout" | grep -E '^✗' | head -5 | sed 's/^/    /'
        else
          _hp_vrc=0; _hp_vout="$(python3 "$SELF_REPO/infra/scripts/sync-he-personas.py" 2>&1)" || _hp_vrc=$?
          if [ "$_hp_vrc" = 3 ]; then _hp_vrc=0; fi
          _hp_vdiff="$(printf '%s\n' "$_hp_vout" | grep -E '^  [+~] ' || true)"
          if [ "$_hp_vrc" != 0 ]; then
            bad "HE팀 운영자 페르소나 --apply 뒤 미리보기를 못 했다(rc $_hp_vrc) — 되돌렸는지 모른다. 끝난 뒤: python3 infra/scripts/sync-he-personas.py"
            printf '%s\n' "$_hp_vout" | grep -E '^✗' | head -5 | sed 's/^/    /'
          elif [ -n "$_hp_vdiff" ]; then
            bad "HE팀 운영자 페르소나 $(printf '%s\n' "$_hp_vdiff" | grep -c .)명이 이 박스 판과 다르다(--apply 뒤에도) — 끝난 뒤 확인하고: python3 infra/scripts/sync-he-personas.py --apply"
            printf '%s\n' "$_hp_vdiff" | head -10 | sed 's/^/  /'
          else
            ok "HE팀 운영자 페르소나 ${_hp_n}명을 이 박스 판으로 되돌렸다 — 백업(위 줄) · 개수 확인 · --apply · 다시 미리보기 0"
          fi
        fi
      fi
    else
      ok "HE팀 운영자 페르소나 — merge 뒤에도 이 박스 판 그대로(미리보기)"
    fi
  fi
else
  hwax_skip "AIDataHub 동기화" "AIDataHub 리포 또는 sync-from-drive.sh 가 없다" "../AIDataHub 를 클론(update-all 이 다음 실행부터 동기화한다)"
fi

# ── 2c) ste(SmartTwinExplorer) 코드 최신화 ───────────────────────────────────
# ste 웹은 이 리포가 배포하는 사이트가 아니다 — 형제 리포(SmartTwinExplorer)가 자기 헤드노드에
# 배포한다. 그래서 종전에는 update-all 이 **힌트 한 줄만** 찍었다. 그 결과 소스에는 기능이 있는데
# 박스에는 없는 상태가 조용히 생겼다 — 포털→ste 자격 중계(/api/auth/sso)가 배포된 빌드에 아예
# 없어서, 시크릿을 맞게 줘도 401 이었다(2026-09-23 실측, docs/one-token/context-notes.md D-12).
# 게이트웨이의 ste per_user 위임도 같은 엔드포인트를 쓰므로 함께 죽어 있었다.
#
# 그래서 **최신화를 여기서 한다.** 단 위험이 다른 두 대상을 가른다(판정은 deploy-ste.sh 가 한다) —
#   · direct(같은 박스 ssh, dev 의 ste VM) : 매번 대조해서 **다를 때만** 배포한다. Drive 왕복이
#     없어 싸고, 재기동도 다를 때만 하므로 돌던 잡을 끊지 않는다.
#   · teleport(에어갭 운영 클러스터)        : **공용 게이트 세 신호**를 통과할 때만 돈다(lib/deploy-gate.sh) —
#     사람 호출(대화형 터미널 ∨ `--with-ste` ∨ `STE_DEPLOY=1`) ∧ 신선도(Drive 커밋 ≠ 헤드 마커) ∧
#     Teleport 세션. 크론·파이프에서는 첫 신호가 거짓이라 안 돌고 "안 켠 기능" 장부(○)에 적힌다.
#     (옛 주석은 "STE_DEPLOY=1 없이는 안 돈다" 였다 — 게이트 도입 뒤로는 그 하나만이 조건이 아니다.)
# 리포나 접속 설정이 없는 박스에서는 한 줄 말하고 건너뛴다(부트스트랩을 발화시키지 않는다).
#
# ⚠ 여기서 실패해도 update-all 전체를 죽이지 않는다 — 다른 서비스 갱신까지 막을 이유가 없고,
#   "됐다/안 됐다" 의 최종 판정은 §6 의 ste 헬스게이트(자격 중계 양쪽 확인)가 한다.
hr "2c) ste 코드 최신화 (다를 때만)"
if [ -x "$SELF_REPO/infra/scripts/deploy-ste.sh" ]; then
  # ⚠ 상한을 둔다. ssh 쪽에도 ConnectTimeout 이 있지만 전송 자체가 늘어질 수 있고,
  #   ste 하나 때문에 갱신 전체가 멈추면 안 된다. 900초면 코드 전송(수십 MB)에 충분하다.
  # --foreground — GNU timeout 은 기본으로 명령을 **새 프로세스 그룹**에 넣어 터미널 Ctrl-C 가 닿지 않는다(3라운드 실측: 900초 동안 Ctrl-C 무효,
  #   그 뒤 본문은 '정상 종료' 로 읽어 끝까지 진행). --foreground 면 같은 그룹이라 Ctrl-C 가 닿고, 타임아웃 시 deploy-ste.sh 자체엔 TERM 이 간다.
  _ste_step="ste-$$-$(date +%s%N)"
  HWAX_STEP_ID="$_ste_step" timeout --foreground 900 "$SELF_REPO/infra/scripts/deploy-ste.sh" --if-stale
  case $? in
    0)   : ;;
    3)   : ;;   # 게이트가 막았다(옵션 없음·전제 미충족) — 사유는 위에 찍혔고 장부(○)에 적혔다. 실패가 아니다
    124) bad "ste 최신화 900초 초과 — 중단했다. 헤드노드 도달성을 확인하라(§6 ste 게이트 참조)"; _reap_step "$_ste_step" ;;
    *)   bad "ste 최신화 실패 — §6 ste 게이트가 다시 판정한다(위 사유 참조)" ;;
  esac
else
  hwax_skip "ste 코드 최신화" "deploy-ste.sh 가 없다(구버전 체크아웃)" "git pull 뒤 재실행"
fi

# ── 2d) ste 터널 정합 — cae00(teleport)은 15810·15812 를 SSH 터널로 받는다. 그 터널을 **배포가 세운다**.
# 종전엔 §6 이 "15812 에 아무것도 없다" 고 **보고만** 했다. 배포를 다시 돌려도 터널은 아무도 손대지 않으니
# 같은 빨강이 매번 반복됐다(사용자 실측: "여전히 배포하면 …"). 자동 복구가 이 자리다 —
# 읽기 검사(--check)가 통과하면 아무것도 건드리지 않고, 실패했을 때만 리포 유닛으로 다시 세운다.
# 옛 손 터널이 15810 을 쥐고 있으면 유닛의 -L 바인드가 실패해 영원히 재시도하는데(ExitOnForwardFailure),
# 사람 눈에는 "15810 은 되는데 15812 만 안 된다" 로 보인다 — install-ste-tunnel.sh 가 그것을 내리고 다시 세운다.
hr "2d) ste 터널 정합 (teleport 박스만)"
_tenv=""
for _c in "$SELF_REPO/../SmartTwinExplorer/deploy/transport.env" "$HOME/SmartTwinExplorer/deploy/transport.env"; do
  [ -f "$_c" ] && { _tenv="$_c"; break; }
done
_tmode=""; [ -n "$_tenv" ] && _tmode="$(_envfile_value "$_tenv" TRANSPORT_MODE)"
if [ ! -x "$SELF_REPO/infra/scripts/install-ste-tunnel.sh" ]; then
  hwax_skip "ste 터널 정합" "install-ste-tunnel.sh 가 없다(구버전 체크아웃)" "git pull 뒤 재실행"
elif [ "$_tmode" != teleport ]; then
  hwax_skip "ste 터널 정합" "이 박스는 teleport 가 아니다(transport=${_tmode:-설정 없음}) — 포털이 헤드에 직결이라 터널이 필요 없다" \
    "teleport 박스라면 SmartTwinExplorer/deploy/transport.env 에 TRANSPORT_MODE=teleport (런북 §4)"
elif STE_TUNNEL_NONINTERACTIVE=1 "$SELF_REPO/infra/scripts/install-ste-tunnel.sh" --check >/dev/null 2>&1; then
  ok "ste 터널 15810·15812 둘 다 응답"
else
  echo "  · 터널 점검 실패 — 리포 유닛으로 다시 세운다(옛 손 터널이 포트를 쥐고 있으면 내린다)"
  if STE_TUNNEL_NONINTERACTIVE=1 timeout --foreground 240 "$SELF_REPO/infra/scripts/install-ste-tunnel.sh"; then
    ok "ste 터널 복구 — 15810·15812 둘 다 응답"
  else
    # 여기서 끊지 않는다. 남은 원인은 헤드 쪽(ste-mcp 미기동·Teleport 세션 만료)이라 위 출력이 그것을 가른다.
    fail "ste 터널 복구 실패 — 위의 '로컬 리스너'·journal 을 보라. 진단 한 화면: ./infra/scripts/ste-doctor.sh"
  fi
fi

# ── 3.5) agent-server .env 자동 보정 — 챗 스택 재기동 전에 vLLM 주소를 확정한다.
#   ① .env 없으면 apply-envs 로 신규 생성(@FROM_RA 마커를 RA .env 의 LLM_* 값으로 치환)
#   ② @FROM_RA 마커가 남아있으면(킷 raw 복사/수동편집 흔적 — apply-envs 는 기존키 보존이라 못 고침)
#      그 줄을 지우고 재치환 → '@FROM_RA:LLM_BASE_URL@' 로 붙으려다 APIConnectionError 로 죽던 사고 차단.
hr "3.5) agent-server .env 보정 (@FROM_RA 치환 확인)"
if [ -n "${AGENT_DIR:-}" ]; then
  AGENT_ENV="$AGENT_DIR/.env"
  if [ -f "$AGENT_ENV" ] && grep -q '@FROM_RA:' "$AGENT_ENV"; then
    bad "미치환 @FROM_RA 마커 발견 — 제거 후 재치환"
    sed -i '/@FROM_RA:/d' "$AGENT_ENV"
  fi
  [ -f "$AGENT_ENV" ] || echo "  · .env 없음 — apply-envs 로 신규 생성"
  bash "$SELF_REPO/infra/env-kits/apply-envs.sh" agent-server || echo "  ⚠ apply-envs agent-server 실패"
  VB="$(grep -E '^VLLM_BASE_URL=' "$AGENT_ENV" 2>/dev/null | head -1 | cut -d= -f2- || true)"
  case "${VB:-}" in
    '')          bad "VLLM_BASE_URL 미설정 — RA .env 에 LLM_BASE_URL 없음? (상암 GLM 주소 필요, start.sh 는 로컬 기본으로 폴백)" ;;
    *@FROM_RA:*) bad "VLLM_BASE_URL 아직 마커 — apply-envs 치환 실패(RA .env 의 LLM_BASE_URL 확인)" ;;
    *)           ok "VLLM_BASE_URL=$VB" ;;
  esac
  # ── 3.5c) 챗 전용 LLM — infra/.env 의 CHAT_LLM_* 를 에이전트 서버 .env 로 맞춘다(docs/chat-llm-stcx) ────────────────────
  # 챗(ReAct · 챗 안 도구 계획)만 다른 LLM 서버로 보낸다 — 띵킹 · 심의 준비 · 심의 · 카드 대조는 VLLM_BASE_URL 그대로다(CL-D2). cae00 은 stcx
  # GPU LLM(127.0.0.1:18700/v1)이다. 킷(apply-envs)은 없는 키만 더하므로 그대로면 바꾸거나 끈 값이 사본에 닿지 않는다(LLM 풀 LP-D4 와 같은
  # 꼴) — 매 실행 맞춘다. infra/.env 에 키가 **없으면** 손대지 않는다(○ — 에이전트 서버 .env 에 사람이 직접 적은 값은 그대로). 빈 값이면
  # 끈다(사본도 빈 값 — 에이전트 서버는 빈 값을 '없음' 으로 읽는다). 에이전트 서버 .env 는 그 서비스의 지문이라(services.yaml identity) 바뀌면
  # 아래 update-sites 가 재기동한다. 그 서버가 모델을 내는지는 보기만 한다 — 못 닿아도 진행한다(에이전트 서버가 GLM 으로 넘겨 답한다).
  # 3.5c 가 적은 값은 infra/.state/chat-llm.url 에 남긴다 — infra/.env 에서 줄을 **지워도** 그 값이면 끈다(사람이 직접 적은 다른 값은 그대로).
  _chat_rec_f="$SELF_REPO/infra/.state/chat-llm.url"
  _chat_rec="$(cat "$_chat_rec_f" 2>/dev/null || true)"
  if ! LC_ALL=C grep -qE '^[[:space:]]*(export[[:space:]]+)?CHAT_LLM_BASE_URL=' "$SELF_REPO/infra/.env" 2>/dev/null; then
    if [ -n "$_chat_rec" ] && [ "$(_envfile_value "$AGENT_ENV" CHAT_LLM_BASE_URL)" = "$_chat_rec" ]; then
      if _upsert_kv "$AGENT_ENV" CHAT_LLM_BASE_URL "" 600; then
        rm -f "$_chat_rec_f"
        ok "infra/.env 에서 CHAT_LLM_BASE_URL 줄이 빠졌다 — 3.5c 가 적었던 챗 전용 LLM 을 껐다(챗도 VLLM_BASE_URL)"
      else fail "에이전트 서버 .env 의 CHAT_LLM_BASE_URL 을 비우지 못했다 — 권한·소유자를 보라(챗은 아직 옛 서버로 간다)"; fi
    else
      hwax_skip "챗 전용 LLM" "infra/.env 에 CHAT_LLM_BASE_URL 이 없다 — 챗도 심의와 같은 LLM(VLLM_BASE_URL)을 쓴다" \
        "infra/.env 에 CHAT_LLM_BASE_URL=<챗 서버 /v1 주소> · CHAT_LLM_MODEL=<그 서버의 모델 이름>(cae00 의 stcx GPU LLM 은 docs/chat-llm-stcx/server-setup.md)"
    fi
  else
    _chat_url="$(_ra_envv CHAT_LLM_BASE_URL)"; _chat_model="$(_ra_envv CHAT_LLM_MODEL)"; _chat_key="$(_ra_envv CHAT_LLM_API_KEY)"
    if [ -z "$_chat_url" ]; then
      if [ -n "$(_envfile_value "$AGENT_ENV" CHAT_LLM_BASE_URL)" ]; then
        if _upsert_kv "$AGENT_ENV" CHAT_LLM_BASE_URL "" 600; then
          rm -f "$_chat_rec_f"
          ok "챗 전용 LLM 을 껐다 — 에이전트 서버 .env 의 CHAT_LLM_BASE_URL 을 비웠다(챗도 VLLM_BASE_URL)"
        else fail "에이전트 서버 .env 의 CHAT_LLM_BASE_URL 을 비우지 못했다 — 권한·소유자를 보라(챗은 아직 옛 서버로 간다)"; fi
      else
        ok "챗 전용 LLM 꺼짐(infra/.env 의 CHAT_LLM_BASE_URL 이 빈 값) — 챗도 VLLM_BASE_URL"
      fi
    elif ! [[ "$_chat_url" =~ ^https?://[A-Za-z0-9._-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]]; then
      fail "CHAT_LLM_BASE_URL 모양이 틀렸다('$_chat_url') — http(s)://호스트[:포트]/v1 꼴(계정 · 질의 · 공백 없이). 에이전트 서버 .env 를 바꾸지 않았다"
    elif [ -z "$_chat_model" ]; then
      fail "CHAT_LLM_BASE_URL 은 있는데 CHAT_LLM_MODEL 이 없다 — 둘 다 있어야 켜진다. 에이전트 서버 .env 를 바꾸지 않았다"
    else
      _chat_w=1
      _upsert_kv "$AGENT_ENV" CHAT_LLM_BASE_URL "$_chat_url" 600 || _chat_w=0
      _upsert_kv "$AGENT_ENV" CHAT_LLM_MODEL "$_chat_model" 600 || _chat_w=0
      if [ -n "$_chat_key" ]; then _upsert_kv "$AGENT_ENV" CHAT_LLM_API_KEY "$_chat_key" 600 || _chat_w=0; fi
      if [ "$_chat_w" = 1 ]; then
        ok "챗 전용 LLM: $_chat_url · $_chat_model → 에이전트 서버 .env (띵킹 · 심의는 VLLM_BASE_URL)"
        ( umask 077; mkdir -p "$SELF_REPO/infra/.state" && printf '%s\n' "$_chat_url" > "$_chat_rec_f" ) \
          || bad "적은 값을 infra/.state/chat-llm.url 에 남기지 못했다 — infra/.env 에서 줄을 지워 끌 때는 빈 값(CHAT_LLM_BASE_URL=)으로 둔다"
      else fail "에이전트 서버 .env 에 챗 전용 LLM 을 못 적었다 — 권한·소유자를 보라"; fi
      # 그 서버가 이 모델을 내는지 — /v1/models 하나(5초). 키는 argv 에 싣지 않는다(환경으로 넘긴다). 루프백이라 프록시를 타지 않는다.
      _chat_probe="$(CHAT_URL="$_chat_url" CHAT_KEY="${_chat_key:-EMPTY}" CHAT_MODEL="$_chat_model" timeout --foreground 10 python3 - <<'PY' 2>/dev/null
import json, os, urllib.error, urllib.request
req = urllib.request.Request(os.environ["CHAT_URL"].rstrip("/") + "/models",
                             headers={"Authorization": "Bearer " + os.environ["CHAT_KEY"]})
try:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5) as r:
        data = [m for m in (json.loads(r.read() or b"{}").get("data") or []) if isinstance(m, dict)]
except urllib.error.HTTPError as e:  # 닿기는 했다 — 401·403 은 키 문제다('닿지 않는다' 로 찍으면 원인을 엉뚱한 데서 찾는다, 10-17 리뷰 P3)
    print("auth" if e.code in (401, 403) else "http", e.code)
    raise SystemExit(0)
except Exception as e:  # noqa: BLE001
    print("unreach", type(e).__name__)
    raise SystemExit(0)
m = next((x for x in data if x.get("id") == os.environ["CHAT_MODEL"]), None)
print("served" if m else "missing", (m or {}).get("max_model_len") or "?", ",".join(str(x.get("id")) for x in data)[:200])
PY
)"
      case "$_chat_probe" in
        served*)  ok "챗 서버가 $_chat_model 을 낸다(창 $(printf '%s' "$_chat_probe" | cut -d' ' -f2) 토큰)" ;;
        missing*) bad "챗 서버에 $_chat_model 이 없다(있는 것: $(printf '%s' "$_chat_probe" | cut -d' ' -f3-)) — CHAT_LLM_MODEL 을 그 서버의 모델 이름으로(그대로면 챗이 404 로 실패한다)" ;;
        auth*)    bad "챗 서버가 키를 거절했다(HTTP $(printf '%s' "$_chat_probe" | cut -d' ' -f2)) — infra/.env 의 CHAT_LLM_API_KEY 를 본다(stcx 는 ~/stcx-llm/api_key 가 원본 · 값은 추적 파일에 적지 않는다). 에이전트 서버 .env 만 고치면 다음 update-all 이 이 값으로 되돌린다. 그동안 챗은 GLM 으로 넘겨 답한다(느리다)" ;;
        http*)    bad "챗 서버가 /v1/models 에 HTTP $(printf '%s' "$_chat_probe" | cut -d' ' -f2) 로 답한다($_chat_url) — stcx 면 ~/stcx-llm/llmctl.sh status. 그동안 챗은 GLM 으로 넘겨 답할 수 있다" ;;
        *)        bad "챗 서버에 닿지 않는다($_chat_url, ${_chat_probe:-응답 없음}) — 지금 챗은 GLM 으로 넘겨 답한다. stcx 면 ~/stcx-llm/llmctl.sh status · llm-tunnel" ;;
      esac
    fi
  fi
  # ── 3.5c 끝
  # TOOL_MAX 정리(prod) — dev 전용 소형 캡(40 등)을 제거해 agent-server 기본값(200)을 쓰게 한다.
  # 200 은 '무조건 절단'이 아니라 질의 관련도(어휘+시맨틱 RRF) 상위 200개 선택이라, 도구가 수백 개로
  # 늘어도 필요한 도구가 남고 컨텍스트도 보호된다. 캡 없이 고르려면 .env 에 TOOL_MAX=0 명시(전량 바인딩은 아니다 — 아래 HP-07).
  # 원격 LLM 이면 캡을 푼다(TOOL_MAX=0 — 값이 없을 때만 적는다, 아래 HP-07). 기본 80 을 두면
  # 게이트웨이 도구가 100 개를 넘는 순간 heax-hub 계열이 챗에 안 실려, 아래 헬스게이트가
  # "TOOL_MAX=80 < 게이트웨이 N개" 경고를 내면서도 스크립트는 계속 80 을 강제하는 자기모순이
  # 된다. 로컬 vLLM(작은 컨텍스트)에서는 종전대로 기본값에 맡긴다.
  # 챗 전용 LLM(3.5c — 창이 작을 수 있다, stcx 262,144)이 켜져 있어도 0 이 안전하다 — 에이전트 서버가 무캡 경로에서도 스키마 총량이
  # 예산(챗 창의 45%)을 넘으면 관련도 순으로 세워 뒤에서 빼고 안내대(search_tools · invoke_tool · list_tool_apps)는 늘 남긴다
  # (HWAXAgentServer 2806672 — 종전엔 게이트웨이 순서 뒤에서부터 잘라 MaterialTwin 34종 · 안내대가 통째로 빠졌다, 수정 제안서 F1 · F3).
  # 얼마나 잘렸는지는 아래 7)의 '챗 도구 절단' 줄이 에이전트 서버 /health 의 tool_cut 으로 말한다.
  # 값은 에이전트 서버 start.sh 가 싣는 줄로 읽는다 — 맨 앞이 `TOOL_MAX=` 인 줄의 마지막 것이고 따옴표 · CR 은 벗긴다(아래 DELIB_TIMEOUT_S 와 같다).
  # 종전엔 첫 줄을 날것으로 읽어 `TOOL_MAX="0"` · CRLF 의 0 을 '미설정 → 기본 200' 으로 적었고, 줄이 둘이면 서버가 쓰지 않는 앞 줄로 갈랐다(docs/request-1030 HP-55).
  TM="$(sed -n 's/^TOOL_MAX=//p' "$AGENT_ENV" 2>/dev/null | tail -1 | tr -d '"'"'"' \r')"
  case "${VB:-}" in
    ''|*127.0.0.1*|*localhost*) REMOTE_LLM=0 ;;
    *)                          REMOTE_LLM=1 ;;
  esac
  # LLM 라우터 주소(127.0.0.1:<라우터 포트>/v1)는 '로컬 LLM' 이 아니다 — 풀은 원격 GLM 서버들 앞의 문이다(docs/llm-pool LP-D1). 루프백이라고
  # 로컬로 읽으면 1i 가 사본을 라우터로 바꾸는 순간 원격 GLM 의 TOOL_MAX=0 규칙이 빠지고 dev 용 캡만 지워져 기본 80 이 된다(반대 검토 M3).
  # 지금 포트의 라우터 주소와 1i 가 기록한 라우터 주소 둘 다 라우터다. 값은 lib 가 고치는 줄(마지막 활성 줄 · 따옴표 · 끝 `/`)로 읽는다.
  _vb_v="$(hwax_llm_envv "$AGENT_ENV" VLLM_BASE_URL)"; _vb_v="${_vb_v%/}"
  _vb_r="$(hwax_llm_router_url "$SELF_REPO/infra/.env")" || _vb_r=""
  _vb_o="$(hwax_llm_router_recorded "$SELF_REPO")" || _vb_o=""
  if [ -n "$_vb_v" ] && { [ "$_vb_v" = "$_vb_r" ] || [ "$_vb_v" = "$_vb_o" ]; }; then REMOTE_LLM=1; fi
  # 박스가 적은 값은 덮지 않는다(docs/request-1027 HP-07) — 종전엔 원격 LLM 이면 늘 0 으로 다시 써서, 무캡 경로의 캐시 결함(에이전트 HA-01)이
  # 고쳐지기 전에 캡 경로(TOOL_MAX>0 + TOOL_SCHEMA_BUDGET)를 고를 길이 없었다. 값이 없을 때만 0 을 적는다. '전량 바인딩' 도 아니다 —
  # 무캡이어도 챗 창 예산 안에서 질의 관련도 순으로 고른다(cae00 10-27 실측 1,613 → 225). 실제로 묶인 수는 7) 의 '챗 도구 절단' 줄이다.
  # 박스 값 0 은 원격이든 로컬이든 그대로다 — 종전엔 로컬로 읽힌 박스(루프백 주소)에서 맨 끝 가지로 떨어져, 0 이 적혀 있는데도
  # '미설정 → 기본 200' 이라 적었다(cae00 10-29 로그, docs/request-1030 HP-55). 비교는 아래 가지의 -gt 와 같은 수 비교다.
  if [ -n "${TM:-}" ] && [ "$TM" -eq 0 ] 2>/dev/null; then
    ok "TOOL_MAX=$TM 그대로(무캡 — 도구 설명 예산 안에서 질의 관련도 순으로 고른다, 예산 · 출처 · 묶인 수는 7) 의 '챗 도구' 줄)"
  elif [ "$REMOTE_LLM" = "1" ]; then
    if [ -z "${TM:-}" ]; then
      printf 'TOOL_MAX=0\n' >> "$AGENT_ENV"
      ok "원격 LLM 감지 → TOOL_MAX=0(무캡 — 도구 설명 예산 안에서 질의 관련도 순으로 고른다, 예산 · 출처 · 묶인 수는 7) 의 '챗 도구' 줄)"
    else
      ok "TOOL_MAX=$TM 그대로(박스 값 — update-all 은 덮지 않는다${TM:+, 0 이면 무캡 · 그 밖은 질의 관련도 상위 $TM개})"
    fi
  elif [ -n "${TM:-}" ] && [ "${TM:-0}" -gt 0 ] 2>/dev/null; then
    sed -i '/^TOOL_MAX=/d' "$AGENT_ENV"
    ok "TOOL_MAX=$TM 제거 → 기본 200(질의 관련도 상위 선택)"
  else
    ok "TOOL_MAX 미설정 → 기본 200(질의 관련도 상위 선택)"
  fi
  # 옛 킷이 심은 심의 호출 타임아웃 — 킷은 없는 키만 더하므로, DELIB_TIMEOUT_S=600 이 박힌 박스는 킷 값을 올려도(1800) 그대로다.
  # 좌석 20석 넘는 패널은 공유 LLM 의 큐 대기가 호출 시계에 들어가 그 600초에 좌석이 빠진다 — 한도를 넉넉히 올린 것이 그 박스에서만
  # 조용히 안 먹는다. 고쳐 쓰지는 않는다(박스가 일부러 정한 값일 수 있다) — 킷의 값(코드 기본값과 같다)보다 짧으면 알린다.
  # 킷은 10-28 부터 그 값을 주석(`# DELIB_TIMEOUT_S=`)으로만 적는다(심지 않는다 — docs/request-1027 HP-39). 두 꼴을 다 읽는다.
  # 줄 끝 설명이 붙은 값은 숫자가 아니라 여기서 보지 않는다(서버가 경고와 함께 기본값으로 돈다).
  _dto="$(sed -n 's/^DELIB_TIMEOUT_S=//p' "$AGENT_ENV" 2>/dev/null | tail -1 | tr -d '"'"'"' \r')"; _dto="${_dto%%.*}"
  _dto_kit="$(sed -n 's/^\(# \)\{0,1\}DELIB_TIMEOUT_S=//p' "$SELF_REPO/infra/env-kits/agent-server.env" 2>/dev/null | tail -1)"
  if [[ "$_dto" =~ ^[0-9]+$ ]] && [[ "$_dto_kit" =~ ^[0-9]+$ ]] && [ "$((10#$_dto))" -lt "$((10#$_dto_kit))" ]; then
    bad "agent-server .env 의 DELIB_TIMEOUT_S=$_dto 는 권장값(${_dto_kit}초)보다 짧다 — 좌석이 많은 심의에서 LLM 호출이 이 값에 걸려 좌석이 빠진다. 옛 킷이 심은 값이면 $AGENT_ENV 에서 그 줄을 지우고(코드 기본값이 걸린다) agent-server 를 재기동한다"
  fi
else
  hwax_skip "agent-server .env 보정" "HWAXAgentServer 리포가 없다(챗·심의 스택)" "../HWAXAgentServer 를 클론하고 재실행"
fi
# ── 3.5g) 공용 GLM 관문(docs/token-saving TS-18) — 에이전트 서버 LLM_GATE 가 off 면 ○ ───────────────────────────────────────────────
# 3.5i · 3.5e 앞에 둔다 — 두 구획의 시험이 다음 머리까지 떼어 돌린다. 기본 off 이고 켜는 것은 사람이다(에이전트 서버 .env 의 LLM_GATE=shadow · on).
# shadow · on 이면 말하지 않는다 — 켜진 뒤의 수(역할별 도는 수 · 기다림 · 넘침 · would_wait)는 에이전트 서버 /health 의 llm_gate 몫이다.
if [ -n "${AGENT_ENV:-}" ]; then
  case "$(printf '%s' "$(_envfile_value "$AGENT_ENV" LLM_GATE)" | tr 'A-Z' 'a-z')" in
    shadow|on) ;;
    *) hwax_skip "공용 GLM 관문(LLM_GATE — 역할별 한도 · 우선순위)" \
         "에이전트 서버 .env 에 LLM_GATE=shadow · on 이 없다 — 챗 넘김 · 띵킹 · 심의 · 루틴 · 서버에 맡긴 일 · 카드 대조가 GLM 을 역할 구분 없이 함께 쓰고, 역할별 도는 수도 세지 않는다" \
         "먼저 에이전트 서버 .env 에 LLM_GATE=shadow(세기만 — /health 의 llm_gate 로 역할별 최고 · would_wait 를 본다)를 적고 도는 심의가 없을 때 재기동(cd ../HWAXAgentServer && ./start.sh -d), 한도는 LLM_GATE_LIMITS · LLM_GATE_TOTAL 을 정한 뒤 LLM_GATE=on — docs/token-saving/context-notes.md TS-18" ;;
  esac
fi
# ── 3.5i) 상호작용 기록(docs/interaction-data contract §1) — 포털 · 게이트웨이 스위치 가운데 안 켠 것만 ○ ───────────────────────────────
# 3.5e 앞에 둔다 — 3.5e 의 시험이 그 구획을 §4 머리까지 떼어 돌린다. 스위치는 둘 다 기본 꺼짐이고 켜는 것은 사람이다(회사 개인정보 · 보안 규정 확인 뒤) —
# 포털 infra/.env 의 INTERACTIONS_ENABLED, 게이트웨이 provision.env 의 GATEWAY_INTERACTION_CAPTURE(3.5e 의 GATEWAY_RESULT_REFS 와 같은 읽기).
# 고쳐 쓰지 않고 안 켠 것을 ○ 로 남긴다(즉시 + 끝 요약 '있는데 안 켠 것'). 켬은 1 · true · yes · on(대소문자 무시)만이다.
_ix_on() { case "$(printf '%s' "$1" | tr 'A-Z' 'a-z')" in 1|true|yes|on) return 0 ;; esac; return 1; }
_ix_doc="docs/interaction-data/contract.md — 켜기 전에 회사 개인정보 · 보안 규정 확인과 알림 문구 확정은 사람 몫"
if _ix_on "$(_envfile_value "$SELF_REPO/infra/.env" INTERACTIONS_ENABLED)"; then
  # 켠 박스만 — 가공층 밤 배치(M5)는 따로 켠다(주기가 1 이상의 수일 때만 켬). 원장 · 수집기를 안 켠 박스에서는 말하지 않는다(위 줄이 덮는다).
  case "$(_envfile_value "$SELF_REPO/infra/.env" INTERACTIONS_PROCESS_S)" in
    ''|*[!0-9]*|0) hwax_skip "상호작용 기록 — 가공층 밤 배치(INTERACTIONS_PROCESS_S)" \
      "포털 infra/.env 에 INTERACTIONS_PROCESS_S 가 없다 — 원장은 쌓이지만 가린 사본(가명 · 결과 신호 · 요지 · 임베딩)이 없어 집계 · 실패 지도가 비어 있다" \
      "infra/.env 에 INTERACTIONS_PROCESS_S=3600 을, backend/.env(0600)에 가명 키 INTERACTIONS_PSEUDO_KEY 와 요지 LLM(INTERACTIONS_LLM_URL · _MODEL · _KEY)을 적고 다시 돌린다 — docs/interaction-data/context-notes.md 끝 절" ;;
  esac
else
  hwax_skip "상호작용 기록 — 포털 원장 · 수집기(INTERACTIONS_ENABLED)" \
  "포털 infra/.env 에 INTERACTIONS_ENABLED=1 이 없다 — 웹 챗 · 심의 · 띵킹 · 루틴 · 절차 · 도구 검색 질의 · 게이트웨이 수집 창고를 원장으로 옮기지 않고, 공유 창구 · 내 기록 · 분석가 화면이 404 다" \
  "infra/.env 에 INTERACTIONS_ENABLED=1 을 적고 다시 돌린다(infra/.env 는 포털 지문이라 포털이 다시 뜬다) — $_ix_doc"
fi
if [ -n "${GW_DIR:-}" ]; then
  _ix_on "$(_envfile_value "$GW_DIR/provision.env" GATEWAY_INTERACTION_CAPTURE)" || hwax_skip "상호작용 기록 — 게이트웨이 원문 수집(GATEWAY_INTERACTION_CAPTURE)" \
    "게이트웨이 provision.env 에 GATEWAY_INTERACTION_CAPTURE=1 이 없다 — 개인 Claude · 앱의 MCP 호출 인자 · 결과를 수집 창고에 남기지 않고 share_conversation 도구를 등록하지 않는다" \
    "HWAXMcpGateway/provision.env 에 GATEWAY_INTERACTION_CAPTURE=1 을 적고 다시 돌린다(provision.env 는 게이트웨이 지문이라 §4 가 재기동한다) — $_ix_doc"
fi
# ── 3.5e) 서버 LLM 에 일 맡기기 A ~ D(토큰 절감 2판 — docs/token-saving/offload-v2.md · TS-6) — 안 켠 것만 ○ ──────────────────────
# 3.5 의 갈래 밖에 둔다 — 그 갈래(옛 심의 타임아웃 알림까지)를 떼어 가짜 함수로 돌리는 시험들이 있다. AGENT_ENV 는 3.5 가 정한다(리포가 없으면 빈 값 — 건너뛴다).
if [ -n "${AGENT_ENV:-}" ]; then
  # 스위치는 모두 기본 꺼짐이고 켜는 것은 사람이다 — 에이전트 서버 .env 의 DELEGATE_ENABLED · DRAFT_ENABLED · TRANSFORM_ENABLED · RESULT_ASK_ENABLED,
  # 게이트웨이 provision.env 의 GATEWAY_RESULT_REFS. update-all 은 고쳐 쓰지 않고 안 켠 것을 ○ 로 남긴다(안 켠 기능도 로그에 — 사용자 지시 09-25).
  # 켠 것은 말하지 않는다 — 켜진 뒤의 수는 그쪽 /health 몫이다. 값은 _envfile_value 로 읽고(마지막 활성 줄 · 줄 끝 설명 · 따옴표를 벗긴다)
  # 1 · true · yes · on(대소문자 무시)만 켬이다 — 빈 값 · 줄 없음 · 그 밖은 꺼짐. 개인 PC 쪽(E)은 토큰 화면 설정 배치의 '서버 LLM 에 일 맡기기' 칸이다.
  _off_on() { case "$(printf '%s' "$1" | tr 'A-Z' 'a-z')" in 1|true|yes|on) return 0 ;; esac; return 1; }
  _off_re="도는 심의가 없을 때 에이전트 서버 재기동(cd ../HWAXAgentServer && ./start.sh -d) — docs/token-saving/offload-v2.md"
  _off_on "$(_envfile_value "$AGENT_ENV" DELEGATE_ENABLED)" || hwax_skip "서버 LLM 위임(A — delegate_start)" \
    "에이전트 서버 .env 에 DELEGATE_ENABLED=1 이 없다 — 개인 Claude 가 여러 도구를 도는 조사를 서버 Qwen 에 맡기는 위임 도구(delegate_start · delegate_status · delegate_result · delegate_cancel)를 등록하지 않는다" \
    "에이전트 서버 .env 에 DELEGATE_ENABLED=1 을 적고 $_off_re"
  if [ -n "${GW_DIR:-}" ]; then
    if ! _off_on "$(_envfile_value "$GW_DIR/provision.env" GATEWAY_RESULT_REFS)"; then
      hwax_skip "결과 손잡이 · 결과에 묻기(B — result_get · result_ask)" \
        "게이트웨이 provision.env 에 GATEWAY_RESULT_REFS=1 이 없다 — 연결 머리 X-HWAX-Result: ref 를 단 연결에도 큰 도구 결과를 머리 + 손잡이(ref)로 줄이지 않고 원문 그대로 준다" \
        "HWAXMcpGateway/provision.env 에 GATEWAY_RESULT_REFS=1 을 적고 다시 돌린다(provision.env 는 게이트웨이 지문이라 §4 가 재기동한다) + 에이전트 서버 .env 에 RESULT_ASK_ENABLED=1(묻기 창구 — $_off_re)"
    elif ! _off_on "$(_envfile_value "$AGENT_ENV" RESULT_ASK_ENABLED)"; then
      hwax_skip "결과 손잡이 · 결과에 묻기(B — result_get · result_ask)" \
        "게이트웨이 결과 손잡이(GATEWAY_RESULT_REFS)는 켜졌는데 에이전트 서버 .env 에 RESULT_ASK_ENABLED=1 이 없다 — result_get 은 되고 result_ask(서버가 원문에 묻기)는 거절된다" \
        "에이전트 서버 .env 에 RESULT_ASK_ENABLED=1 을 적고 $_off_re"
    fi
  fi
  _off_on "$(_envfile_value "$AGENT_ENV" DRAFT_ENABLED)" || hwax_skip "서버 긴 글 작성(C — draft_section)" \
    "에이전트 서버 .env 에 DRAFT_ENABLED=1 이 없다 — 개요와 근거 손잡이로 GLM 이 절 초안을 쓰는(숫자는 코드가 대조) draft_section 을 등록하지 않는다" \
    "에이전트 서버 .env 에 DRAFT_ENABLED=1 을 적고 $_off_re"
  _off_on "$(_envfile_value "$AGENT_ENV" TRANSFORM_ENABLED)" || hwax_skip "서버 단순 변환(D — llm_transform)" \
    "에이전트 서버 .env 에 TRANSFORM_ENABLED=1 이 없다 — 번역 · 요약 · 표 바꾸기 · 용어 통일을 서버 Qwen 이 하는 llm_transform 을 등록하지 않는다" \
    "에이전트 서버 .env 에 TRANSFORM_ENABLED=1 을 적고 $_off_re"
fi

# ── 4) 챗 스택만 pull+재기동 — 2)에서 이미 재기동한 사이트들을 다시 내리지 않는다
#      (mxwp-mcp는 deploy-all이 재기동, reportarchive-mcp는 RA 레포 공유라 update 금지 — 기동은 5에서) ──
# §4 는 서비스 지문(git HEAD + .env 내용)을 마지막 기동 시점과 비교한다 — §1c·§3.5·운영자가 .env 를 언제 고쳤든 재기동으로 이어진다(docs/update-all-skip-unchanged D-8)
hr "4) update-sites (챗 스택: mcp-gateway·agent-server·signalforge-mcp)"
# 순서가 중요하다: 백엔드(signalforge-mcp) → 게이트웨이 → 소비자(agent-server).
# 종전엔 게이트웨이를 먼저 올려서, 그 시점에 아직 내려가 있던 signalforge-mcp 에 붙지 못하고
# 6단계 헬스게이트가 'signalforge=DOWN' 을 찍었다(cae00 실측 — 게이트웨이 06:54:46 기동,
# signalforge-mcp 는 06:54:51~54 재기동). _revive_loop 가 60초 안에 스스로 재편입하므로
# 실제 장애는 아니었지만, 매 배포마다 가짜 DOWN 이 뜨면 진짜 장애와 구분이 안 된다.
# ⚠ 갱신 실패를 **실패로 센다.** 헬스게이트는 "떠 있나" 만 보므로, git pull 이 막혀 옛 코드로 떠도
# 초록이었다(2026-09-17 cae00 점검 — 절차가 옛 게이트웨이에 걸려 있었다).
# 3 은 실패가 아니다 — 도는·줄 선 심의가 있어 에이전트 서버(10-31 부터 게이트웨이 · signalforge-mcp 도) 재기동을 미뤘다(update-sites 가 사유를 찍고 장부 ○ 에 적었다).
# 몇 시간 돈 패널을 배포 한 번이 말없이 지우지 않게 한다. 강행은 AGENT_RESTART_FORCE=1 을 주고 재실행.
# 같은 보호가 §2 에도 있다 — deploy-all 이 포털·nginx·허브를 내리기 전에 같은 물음을 묻는다(포털·nginx 를 내리면 구독이 끊기고
# 허브를 내리면 리스크 앱이 같이 내려가, 여기서 에이전트 서버를 살려 둬도 리스크 패널은 이미 멈춘 뒤다).
# LLM 라우터부터 한 번 더 본다(풀이 켜진 박스만 — 반대 검토 M2). 라우터는 portal.sif 로 돈다(llm-router.sh run) — §2 가 그 SIF 를 새
# 이미지로 바꿨으면 라우터 지문(services.yaml 의 fp 에 portal.sif 가 든다)이 달라져 이 실행 안에서 새 이미지로 다시 뜬다. 1i 의 update-sites 는
# §2 보다 앞이라 그 바뀜을 못 본다. 바뀐 것이 없으면 update-sites 가 생략하고, 미룸 규율은 1i 와 같다(라우터를 지나는 요청이 있으면 ○ · 3).
# 챗 스택보다 먼저다 — 다시 뜨는 에이전트 서버가 새 라우터에 붙게.
if [ "$_llm_ups_rc" = 0 ] && [ "$_llm_router_rc" = 0 ]; then
  "$SELF_REPO/infra/scripts/update-sites.sh" llm-router; _llm_us4_rc=$?
  case "$_llm_us4_rc" in
    0|3) ;;
    *) fail "LLM 라우터를 §2 뒤에 다시 띄우지 못했다 — update-sites llm-router rc $_llm_us4_rc(위 ✗ 줄). 새 portal.sif 로 못 떴으면 옛 프로세스가 옛 이미지로 돈다" ;;
  esac
fi
# signalforge-mcp · 게이트웨이 · 에이전트 서버를 재기동할 때 도는 심의가 있으면 update-sites 가 새 심의를 멈추고 한 번 기다린다(O1 · A25 — §2 의
# SignalForge 와 같은 기다림 하나다. 멈춤의 주인 update-all · 표지 · 판정 파일은 머리에서 물려준다 — 재기동했으면 이 실행의 끝에서 내린다,
# _hwax_delib_pause_finish). 이번에 다시 떴는지는 리스너(pid · 시작 시각)로 본다(O2 — lib/delib-busy.sh 의 hwax_agent_ident).
# command -v 로 감싼다 — §4 를 떼어 도는 시험 사본은 그 lib 를 읽지 않는다.
_ag0=""; command -v hwax_agent_ident >/dev/null 2>&1 && _ag0="$(hwax_agent_ident)"
"$SELF_REPO/infra/scripts/update-sites.sh" signalforge-mcp mcp-gateway agent-server; _us_rc=$?
case "$_us_rc" in
  0|3) ;;
  *) fail "update-sites 실패 — 갱신 안 된 서비스가 있다(옛 코드로 떠 있을 수 있다). 위 FAIL 줄과 리포의 git status 를 본다" ;;
esac
# 게이트웨이 전용 venv 가 서지 않아 update-sites 가 게이트웨이를 내리지 않았으면 그 까닭 · 사람 몫을 끝 요약의 ✗ 목록에 싣는다(위 한 줄은 '어느 서비스' 까지만
# 말한다). 자식이 장부 옆 파일(lib/gateway-venv.sh 의 _hwax_gw_venv_note)에 남긴다 — 자식의 셸 변수는 부모가 못 본다.
if command -v hwax_gw_venv_note_take >/dev/null 2>&1 && _gwv_note="$(hwax_gw_venv_note_take)"; then
  fail "게이트웨이를 다시 띄우지 않았다(옛 프로세스가 돈다) — 전용 venv: $_gwv_note"
fi
# O2(docs/delib-ops) — 에이전트 서버가 이번에 다시 떴으면 재기동을 넘겨 다시 선 줄의 수를 찍는다(엔진 R2 — /health.delib_requeued). 다시 뜨지
# 않았으면 그 수는 앞 기동의 것이라 찍지 않는다. 옛 엔진(칸 없음)이면 아무것도 찍지 않는다.
if command -v hwax_agent_ident >/dev/null 2>&1; then
  _ag1="$(hwax_agent_ident)"
  if [ "$_ag0" != "$_ag1" ] && [ "$_ag1" != "?" ]; then
    _rq_rc=0; _rq="$(hwax_delib_requeued)" || _rq_rc=$?
    if [ "$_rq_rc" = 0 ]; then
      if [ "${_rq%% *}" = 0 ]; then
        echo "  · 에이전트 서버가 다시 떴다 — 재기동을 넘겨 다시 선 줄 0건"
      elif [ "${_rq#* }" = 1 ]; then
        echo "  · 에이전트 서버가 다시 떴다 — 재기동을 넘겨 다시 선 줄 ${_rq%% *}건(처음 줄 선 차례 그대로 · 새 심의 멈춤이 풀리면 차례로 든다)"
      else
        echo "  · 에이전트 서버가 다시 떴다 — 재기동을 넘겨 다시 선 줄 ${_rq%% *}건(처음 줄 선 차례 그대로 · 자리가 나는 대로 든다)"
      fi
    fi
  fi
fi
# 1i 의 뒤처리 — 풀을 껐는데(LLM_UPSTREAMS 없음) 라우터가 떠 있으면 여기서 내린다(지금 포트 · 1i 가 기록한 옛 포트 — 포트마다 따로 본다).
# 사본을 쓰는 서비스는 §2·§4 에서 직접 주소로 다시 떴다. 그래도 아직 라우터 주소를 쥔 프로세스가 있을 수 있으면 미루고 ○ — 그 라우터를
# 가리키는 사본이 남았다(1i 가 못 되돌렸다) · 재기동을 미룬 서비스(장부의 '재기동 건너뜀') · §2·§4 가 깨끗이 끝나지 않았다 · 라우터를 지나는
# 요청이 **확실히** 있다(모르면 내린다 — update-sites 의 재기동 미룸과 같은 규율). LLM_ROUTER_RESTART_FORCE=1 은 **마지막 것(도는 요청) 하나만**
# 넘는다 — 앞의 셋은 옛 주소를 쥔 프로세스가 아직 있다는 뜻이라 강행해도 미룬다(반대 검토 L2: 강행이 미룬 재기동까지 넘어, 아직 라우터를 쓰는
# 옛 에이전트 서버 밑에서 라우터를 내렸다). 미룬 라우터는 다음 update-all 이 다시 본다(1i 의 기록은 풀을 꺼도 남는다).
# 장부 이름은 '재기동 건너뜀' 으로 끝나지 않는다 — 1h 끝맺음이 그 이름을 '미룬 재기동' 으로 읽어 새 패널을 멈춘 채 둔다(이 미룸과 무관하다).
if [ -n "$_LLM_RETIRE" ]; then
  _lr_def="$(awk -F'\t' '$1 ~ /재기동 건너뜀$/ && !s[$1]++ { printf "%s%s", (n++ ? " · " : ""), $1 }' "${HWAX_SKIP_LEDGER:-/dev/null}" 2>/dev/null)"
  for _lr_u in $_LLM_RETIRE; do
    _lr_why=""; _lr_how=""; _lr_rc=0; _lr_p="${_lr_u##*:}"; _lr_p="${_lr_p%/v1}"
    # 셀 수 없으면(사본 lib 실패) 내리지 않는다 — 가리키는 사본이 있으면 내리는 순간 그 서비스들의 LLM 이 끊긴다(2라운드 M-D: 0 으로 읽고
    # '✓ … 사본은 직접 주소다' 를 찍은 뒤 사본 둘이 아직 가리키는 라우터를 내렸다). ✗ 로 센다 — 미룸(○)이 아니다.
    _lr_n_rc=0; _lr_left="$(hwax_llm_pool_at "$SELF_REPO" "$_lr_u")" || _lr_n_rc=$?
    if [ "$_lr_n_rc" != 0 ]; then
      fail "LLM 라우터(:$_lr_p)를 내리지 않았다 — 이 라우터를 가리키는 사본을 세지 못했다($_lr_left). 가리키는 사본이 있으면 내리는 순간 그 서비스들의 LLM 호출이 끊긴다 — 사본 .env 들을 보고 다음 update-all 이 다시 센다(손으로 내리려면 LLM_ROUTER_PORT=$_lr_p ./infra/scripts/llm-router.sh stop)"
      continue
    elif [ "$_lr_left" != 0 ]; then
      _lr_why="사본 ${_lr_left}곳이 아직 이 라우터를 가리킨다(위 1i 의 ✗)"
    elif [ -n "$_lr_def" ]; then
      _lr_why="재기동을 미룬 서비스가 있다($_lr_def) — 그 옛 프로세스가 아직 라우터 주소를 쥐고 있다"
    elif [ "${_DA_RC:-1}" != 0 ] || [ "$_us_rc" != 0 ]; then
      _lr_why="§2·§4 가 깨끗이 끝나지 않았다(deploy-all rc ${_DA_RC:-?} · update-sites rc $_us_rc) — 다시 뜨지 못한 서비스가 아직 라우터 주소를 쓸 수 있다"
    elif _lr_n="$(hwax_llm_router_busy "${_lr_u%/v1}/health")"; then    # LLM_ROUTER_RESTART_FORCE=1 이면 묻지 않고 '바쁘지 않다'(lib)
      _lr_why="LLM 요청 ${_lr_n}건이 라우터를 지나고 있다 — 내리면 그 스트림이 끊긴다"
      _lr_how="요청이 빈 뒤 다음 update-all 이 내린다 · 지금 끊고 내리려면 LLM_ROUTER_RESTART_FORCE=1 로 재실행(도는 요청 검사만 넘는다)"
    fi
    if [ -n "$_lr_why" ]; then
      hwax_skip "LLM 라우터 내리기 미룸" "풀을 껐다(LLM_UPSTREAMS 없음) — :$_lr_p 의 $_lr_why. 라우터는 그대로 돈다" \
        "${_lr_how:-다음 update-all 이 다시 본다 · 그 프로세스가 다시 뜬 뒤 손으로 내리려면 LLM_ROUTER_PORT=$_lr_p ./infra/scripts/llm-router.sh stop}"
    else
      LLM_ROUTER_PORT="$_lr_p" "$SELF_REPO/infra/scripts/llm-router.sh" stop || _lr_rc=$?
      if [ "$_lr_rc" = 0 ]; then
        ok "LLM 라우터(:$_lr_p)를 내렸다 — 풀 꺼짐, 사본은 직접 주소다"
      else
        bad "LLM 라우터(:$_lr_p)를 내리지 못했다(llm-router.sh stop rc $_lr_rc) — 손으로 LLM_ROUTER_PORT=$_lr_p ./infra/scripts/llm-router.sh stop"
      fi
    fi
  done
fi

# ste 를 이 박스가 쓰는가 — **`ste=` 라우트가 설정돼 있으면 쓴다**(ARP_BASE 와 같은 신호 방식).
# 주석(`#ste=`)은 세지 않는다. 아래 기대 백엔드 판정과 프로비저닝 인자 둘 다 이 값을 본다.
_ste_routed() {
  local f
  for f in "$SELF_REPO/backend/config/routes.local.env" "$ROUTES_ENV"; do
    [ -f "$f" ] || continue
    grep -qE '^[[:space:]]*ste=[[:space:]]*[^[:space:]]' "$f" && { echo 1; return; }
  done
  echo 0
}
STE_ROUTED="$(_ste_routed)"
# ste 가 **어디 있는지**의 정본은 이 박스의 `ste=` 라우트다(local 오버레이 우선 — §6 프로브와 같은
# 우선순위). 자격 중계 sso_url 과 MCP url 을 여기서 유도한다. 종전에는 STE_SSO_URL 을 **환경변수로만**
# 받아서, 손으로 export 하지 않고 update-all 을 돌리면 provision 이 `127.0.0.1:15810` 기본값으로
# **멀쩡하던 주소를 덮어썼다**(dev 의 ste 는 VM 192.168.130.x 라 그 순간 위임·REST 다리가 함께 죽는다).
# provision.env 에 명시한 값이 있으면 그것이 이긴다(아래 `${VAR:-}` 가 빈 값일 때만 채운다).
_ste_route_url() {
  local f u
  for f in "$SELF_REPO/backend/config/routes.local.env" "$ROUTES_ENV"; do
    [ -f "$f" ] || continue
    u="$(sed -n 's|^[[:space:]]*ste=[[:space:]]*\(.*\)|\1|p' "$f" | head -1 | xargs)"
    [ -n "$u" ] && { printf '%s' "$u"; return; }
  done
}
_STE_ROUTE="$(_ste_route_url)"
if [ -n "$_STE_ROUTE" ]; then
  # 라우트는 웹 백엔드 자체다(예: http://<헤드 주소>:15810/). origin 만 떼어 경로를 붙인다.
  _STE_ORIGIN="$(printf '%s' "$_STE_ROUTE" | sed -n 's|^\(https\?://[^/]*\).*|\1|p')"
  if [ -n "$_STE_ORIGIN" ]; then
    [ -z "${STE_SSO_URL:-}" ] && STE_SSO_URL="$_STE_ORIGIN/api/auth/sso"
    # MCP 는 같은 호스트의 STE_MCP_PORT(기본 15812)다. 포트를 바꾼 박스는 provision.env 의
    # STE_MCP_URL 이 이긴다 — 여기서는 기본 관례만 채운다.
    [ -z "${STE_MCP_URL:-}" ] && STE_MCP_URL="$(printf '%s' "$_STE_ORIGIN" | sed 's|:[0-9]*$||'):15812/mcp"
    echo "  · ste 주소 유도: $_STE_ORIGIN → sso=$STE_SSO_URL · mcp=$STE_MCP_URL"
  fi
fi
# 시크릿은 infra/.env 에만 있다(update-all 은 그 파일을 통째로 소싱하지 않는다 — 필요한 키만 읽는다).
# ⚠ 비밀에는 **기본값 확장**(`:-` 폴백)을 쓰지 않는다 — 명시적 if 로 본다. 그 관용구를 허용하면
#   다음 사람이 거기 리터럴 값을 적어도 통과하고, 비어 있는 박스가 공개값으로 뜬다.
#   `test_no_tracked_secrets` 가 그래서 그 꼴을 통째로 막는다(이 주석도 그 검사를 지나간다).
# 2c) 가 배포하는 대상(ste 리포 transport.env)과 포털이 프록시하는 대상(`ste=` 라우트)은 **따로 설정**된다.
# 앞은 있고 뒤가 없으면 VM 은 최신인데 포털 /ste 와 게이트웨이 ste 백엔드는 비어 있다 — 조용히
# "ste 를 안 쓰는 박스" 로 판정되므로 여기서 말한다(하드 실패는 아니다 — 정말 안 쓰는 박스일 수 있다).
_STE_TENV="$(_ste_repo_dir)/deploy/transport.env"
if [ "$STE_ROUTED" != 1 ] && [ -f "$_STE_TENV" ]; then
  echo "  ⚠ ste 접속 설정은 있는데($_STE_TENV) 이 박스의 \`ste=\` 라우트가 없다 —"
  echo "    2c) 는 헤드에 배포하지만 포털 /ste 와 게이트웨이 ste 백엔드는 생기지 않는다."
  echo "    쓰려면 backend/config/routes.local.env 에 \`ste=http://<헤드>:15810/\` 을 적는다."
fi
if [ -z "${STE_SSO_SECRET:-}" ] && [ -f "$SELF_REPO/infra/.env" ]; then
  STE_SSO_SECRET="$(sed -n 's/^STE_SSO_SECRET=//p' "$SELF_REPO/infra/.env" | tail -1 | tr -d '"'"'"' ')"
fi
# RA 사람별 위임(ste 방식, docs/sso-delegation) — 같은 자리에서 읽되 **만들지 않는다**(start.sh 2d). 독자는 1e 의
# _ra_envv(bash 가 소싱하는 것과 같은 규칙 — 인라인 주석·따옴표를 벗긴다). env-sync 가 넣은 `# RA_SSO_SECRET=` 주석은 빈 값이다.
if [ -z "${RA_SSO_SECRET:-}" ]; then RA_SSO_SECRET="$(_ra_envv RA_SSO_SECRET)"; fi
# RA 위임 주소 — 포털·게이트웨이가 RA 에 닿는 주소(1e 가 RA_HOST 로 정한 RA_BASE_URL, 없으면 backend/.env 의 값)에 /api/auth/sso.
# 비워 두면 게이트웨이가 직전 config 값, 그것도 없으면 같은 박스 :3000 을 쓴다 — RA 가 원격인 박스(cae00)에서는 틀린 곳이다.
if [ -n "${RA_SSO_SECRET:-}" ] && [ -z "${RA_SSO_URL:-}" ]; then
  _ra_base="${RA_BASE_URL:-$(_envfile_value "$SELF_REPO/backend/.env" RA_BASE_URL)}"
  [ -n "$_ra_base" ] && RA_SSO_URL="${_ra_base%/}/api/auth/sso" && echo "  · RA 위임 주소 유도: $RA_SSO_URL"
fi
# TestScope(다른 조직 포털) — 기본은 사람이 '외부 연결' 에 등록한 그쪽 토큰으로 부른다(RA 와 같은 토큰 등록, 위임 갈래는 아래, docs/sso-delegation).
# 이 박스가 TestScope 를 쓰는 신호는 게이트웨이 provision.env 의 TESTSCOPE_MCP_URL 이다(주소가 있다 = 쓴다).
# §5 가 그 파일을 나중에 소싱하지만 기대 여부(calc_missing)는 여기서 정한다 — 안 보면 백엔드가 빠져도 초록이다.
if [ -z "${TESTSCOPE_MCP_URL:-}" ] && [ -n "$GW_DIR" ]; then TESTSCOPE_MCP_URL="$(_envfile_value "$GW_DIR/provision.env" TESTSCOPE_MCP_URL)"; fi
TESTSCOPE_EXPECTED=0
if [ -n "${TESTSCOPE_MCP_URL:-}" ]; then
  TESTSCOPE_EXPECTED=1
else
  hwax_skip "TestScope MCP 도구" "게이트웨이 provision.env 에 TESTSCOPE_MCP_URL 이 없어 게이트웨이가 TestScope 를 기대하지 않는다(다른 조직 포털 — 안 쓰는 박스가 보통이다)" "TestScope 를 쓰는 박스는 HWAXMcpGateway/provision.env 에 TESTSCOPE_MCP_URL=<TestScope MCP 주소> 를 적고 재실행(§5 가 재프로비저닝한다)"
fi
# StepForge 단언 쓰기(docs/core-link SRC-15 · SRC-07) — 게이트웨이 provision.env 에 STEPFORGE_SSO_SECRET 이 없으면 챗의 StepForge 온톨로지 적용
#   (REST POST)과 박스 작업의 규칙 잇기가 '꺼져 있다' 로 거절된다(미리 보기는 된다). 허브가 있는 박스에서만 장부에 남긴다(§5 소싱 전이라 파일에서).
if [ -n "${HEAX_DIR:-}" ] && [ -n "$GW_DIR" ] && [ -z "${STEPFORGE_SSO_SECRET:-}" ] \
   && [ -z "$(_envfile_value "$GW_DIR/provision.env" STEPFORGE_SSO_SECRET)" ]; then
  hwax_skip "StepForge 단언 쓰기(챗의 온톨로지 적용 · 박스 작업의 규칙 잇기)" "게이트웨이 provision.env 에 STEPFORGE_SSO_SECRET 이 없어 게이트웨이가 StepForge 쓰기 경로를 열지 않는다(미리 보기만 된다)" "비밀 하나를 StepForge 데이터 폴더 secrets.env 의 STEPFORGE_SSO_SECRET 줄과 HWAXMcpGateway/provision.env 의 STEPFORGE_SSO_SECRET= 에 같은 값으로 적고 재실행(§5 가 재프로비저닝한다 — docs/core-link/server-setup.md 2절)"
fi
# ARP(AI Ready Portal) MCP — 주소(ARP_BASE)는 있는데 토큰(ARP_TOKEN)이 없으면 게이트웨이가 arp 를 등재하지 않는다(2026-10-01 부터 인증,
# docs/change-request-8-10 D-5). 조용히 빠지지 않게 장부에 남긴다 — RA 의 RAT_TOKEN(1e)과 같은 자리다. §5 가 provision.env 를
# 소싱하기 전이라 파일에서 읽는다. 기대 여부 자체는 calc_missing 이 소싱된 값으로 정한다.
_arp_b="${ARP_BASE:-}"; _arp_t="${ARP_TOKEN:-}"
if [ -z "$_arp_b" ] && [ -n "$GW_DIR" ]; then _arp_b="$(_envfile_value "$GW_DIR/provision.env" ARP_BASE)"; fi
if [ -z "$_arp_t" ] && [ -n "$GW_DIR" ]; then _arp_t="$(_envfile_value "$GW_DIR/provision.env" ARP_TOKEN)"; fi
if [ -n "$_arp_b" ] && [ -z "$_arp_t" ]; then
  hwax_skip "ARP MCP 도구(챗의 AI Ready Portal)" "ARP 주소는 있는데 ARP_TOKEN 이 없어 게이트웨이가 arp 백엔드를 등재하지 않는다(ARP 는 2026-10-01 부터 인증이 켜져 있다 — 토큰 없이 등재된 옛 항목이 config 에 남아 있으면 §5 가 걷어낸다)" "ARP 담당에게 MCP 서비스 토큰을 받아 HWAXMcpGateway/provision.env 에 ARP_TOKEN=<값> 을 적고 재실행(§5 가 재프로비저닝한다)"
elif [ -z "$_arp_b" ] && [ -n "$_arp_t" ]; then
  # 거꾸로 — 토큰은 적었는데 update-all 이 아는 ARP 주소가 없다(1f 의 ARP_HOST 도, provision.env 의 ARP_BASE 도 없다). 게이트웨이는 주소를
  # 직전 config 에서 이을 수 있어 arp 가 붙어 있기도 하지만, update-all 은 주소를 모르면 arp 를 **기대하지 않는다**(calc_missing) —
  # 그 항목이 빠져도, 토큰을 바꿔 적어도 재프로비저닝이 돌지 않는다. '토큰까지 적었으니 됐다' 로 읽히는 자리라 장부에 남긴다.
  hwax_skip "ARP MCP 도구(챗의 AI Ready Portal)" "ARP_TOKEN 은 있는데 update-all 이 아는 ARP 주소가 없다(infra/.env 의 ARP_HOST 도, 게이트웨이 provision.env 의 ARP_BASE 도 없다) — arp 백엔드를 기대하지 않아, 빠져 있어도 토큰을 바꿔도 재프로비저닝하지 않는다" "infra/.env 에 ARP_HOST=<ARP 서버 주소> 를 적거나(1f 가 게이트웨이 ARP_BASE 를 적는다) HWAXMcpGateway/provision.env 에 ARP_BASE=http://<ARP 서버>:3001 을 적고 재실행(§5 가 재프로비저닝한다)"
fi
unset _arp_t
# ODB 자동화 허브 MCP — 게이트웨이는 토큰과 **주소**가 둘 다 있을 때만 odb-hub 를 등재한다. 주소는 provision.env 의 ODB_HUB_BASE,
# 없으면 지금 config 에 든 odb-hub 의 주소다(HWAXMcpGateway c5a9787 — 프로비저너에 기본값으로 박혀 있던 사내 주소를 걷었다).
# 종전에는 토큰만 보고 기대했다. 주소를 모르는 박스에서는 게이트웨이가 만들지 않는데 여기는 기대해, 매 실행 재프로비저닝이 헛돌고
# '재프로비저닝 후에도 누락' ✗ 가 붙는다 — 게이트웨이·에이전트서버가 그때마다 내려갔다 올라온다(ARP D-5 와 같은 모양).
# 이미 붙어 있는 박스(cae00)는 config 가 주소를 알고 있어 달라지는 것이 없다. §5 가 provision.env 를 소싱하기 전이라 파일에서 읽는다.
# ⚠ 이 조건은 게이트웨이 provision-config.sh 의 등재 조건과 같아야 한다(시험이 그 블록을 원문에서 꺼내 맞춰 본다).
_odb_t="${ODB_HUB_TOKEN:-}"; _odb_b="${ODB_HUB_BASE:-}"
if [ -z "$_odb_t" ] && [ -n "$GW_DIR" ]; then _odb_t="$(_envfile_value "$GW_DIR/provision.env" ODB_HUB_TOKEN)"; fi
if [ -z "$_odb_b" ] && [ -n "$GW_DIR" ]; then _odb_b="$(_envfile_value "$GW_DIR/provision.env" ODB_HUB_BASE)"; fi
if [ -z "$_odb_b" ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
  _odb_b="$(python3 -c 'import json,sys;print((json.load(open(sys.argv[1])).get("odb-hub") or {}).get("url") or "")' "$GW_DIR/gateway_config.json" 2>/dev/null || true)"
fi
ODB_HUB_EXPECTED=0
if [ -n "$_odb_t" ] && [ -n "$_odb_b" ]; then
  ODB_HUB_EXPECTED=1
elif [ -n "$_odb_t" ]; then
  # 주소는 찍지 않는다(사내 주소다 — 이 출력은 로그에 남는다). 토큰도 찍지 않는다.
  hwax_skip "ODB 자동화 허브 MCP 도구" "ODB_HUB_TOKEN 은 있는데 허브 주소를 모른다(게이트웨이 provision.env 의 ODB_HUB_BASE 도, 지금 config 의 odb-hub 항목도 없다) — 게이트웨이가 odb-hub 백엔드를 등재하지 않는다" "HWAXMcpGateway/provision.env 에 ODB_HUB_BASE=http://<ODB 자동화 허브 서버>:<포트> 를 적고 재실행(§5 가 재프로비저닝한다)"
fi
unset _odb_t _odb_b
# SmartTwinMCP(해석 잡 제출·후처리·수집 도구) — 게이트웨이는 주소가 **설정된** 박스에서만 smart-twin-mcp 를 등재한다
# (docs/change-request-8-10 D-4): provision.env 의 SMARTTWIN_MCP_URL, 또는 지금 config 에 든 **기본값이 아닌** 주소.
# 기본값(같은 박스 :5013)은 설정이 아니라 옛 프로비저너가 무조건 박던 값이다 — cae00 은 그 포트를 듣는 것이 없어 가짜 DOWN 이
# 계속 떠 있었고(2026-10-01·10-08 실측), 게이트웨이는 다음 재프로비저닝에서 그 항목을 뺀다(그 재프로비저닝은 §5 의 _gw_stale 이 당긴다).
# ⚠ 이 조건은 게이트웨이 provision-config.sh 의 등재 조건과 **글자까지 같아야 한다**. 여기만 기대하면 매 실행 재프로비저닝이
#   헛돌고, 여기만 기대하지 않으면 주소를 적은 박스(dev)에서 config 에서 빠져도 초록이다.
_ST_DEFAULT="http://127.0.0.1:5013/mcp"
if [ -z "${SMARTTWIN_MCP_URL:-}" ] && [ -n "$GW_DIR" ]; then SMARTTWIN_MCP_URL="$(_envfile_value "$GW_DIR/provision.env" SMARTTWIN_MCP_URL)"; fi
_st_cfg=""
if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
  _st_cfg="$(python3 -c 'import json,sys;print((json.load(open(sys.argv[1])).get("smart-twin-mcp") or {}).get("url") or "")' "$GW_DIR/gateway_config.json" 2>/dev/null || true)"
fi
SMARTTWIN_EXPECTED=0
if [ -n "${SMARTTWIN_MCP_URL:-}" ] || { [ -n "$_st_cfg" ] && [ "$_st_cfg" != "$_ST_DEFAULT" ]; }; then
  SMARTTWIN_EXPECTED=1
elif [ -n "$_st_cfg" ]; then
  hwax_skip "SmartTwinMCP 도구(해석 잡 제출·후처리)" "게이트웨이 config 에 옛 기본 주소로만 등재돼 있다($_ST_DEFAULT) — 설정한 주소가 아니다. 그 주소에 듣는 것이 없으면 §5 가 이번 실행에서 걷어내고(가짜 DOWN), 듣고 있으면 그대로 두되 다음 재프로비저닝에서 이 백엔드가 빠진다" "이 박스에서 SmartTwinMCP 를 쓰면 HWAXMcpGateway/provision.env 에 SMARTTWIN_MCP_URL=<SmartTwinMCP 주소>(같은 박스면 $_ST_DEFAULT) 를 적는다"
else
  hwax_skip "SmartTwinMCP 도구(해석 잡 제출·후처리)" "게이트웨이 provision.env 에 SMARTTWIN_MCP_URL 이 없어 게이트웨이가 smart-twin-mcp 를 등재하지 않는다(띄운 적 없는 박스가 보통이다)" "SmartTwinMCP 를 쓰는 박스는 HWAXMcpGateway/provision.env 에 SMARTTWIN_MCP_URL=<SmartTwinMCP 주소> 를 적고 재실행(§5 가 재프로비저닝한다)"
fi
# Knox 브리지(사내 사이드카 — 챗의 메일·메신저 도구) — 형제 리포와 그 설정(config/secrets.yaml, gitignore)이 있는 박스에서만 기대한다.
# 게이트웨이 config 의 knox-bridge 는 사람이 붙인 키다 — provision 은 만들지 않고 보존만 한다. 그래서 빠지면 재프로비저닝으로
# 되살아나지 않는다 — §5 가 재프로비저닝 없이 ✗ 로 알린다. 조용히 넘어가지 않는 것이 목적이다(UPSTREAM-ASKS §2).
KNOX_BRIDGE_UP=0
if [ -n "${KNOX_DIR:-}" ] && [ -f "$KNOX_DIR/config/secrets.yaml" ]; then
  KNOX_BRIDGE_UP=1
else
  hwax_skip "Knox 브리지 MCP 도구(챗의 메일·메신저)" "형제 리포 HWAXKnoxBridge 와 그 config/secrets.yaml 이 없어 게이트웨이의 knox-bridge 백엔드를 기대하지 않는다(사내 박스 전용 사이드카)" "HWAXKnoxBridge 를 형제 리포로 두고 config/secrets.yaml 을 채운 뒤 재실행(게이트웨이 config 의 knox-bridge 항목은 그 리포의 안내대로 붙인다)"
fi
# TestScope 사람별 위임(ste 방식) — RA 와 같은 두 갈래다(docs/sso-delegation). 비밀이 없으면 위 토큰 등록 그대로, 있으면 게이트웨이가
# per_user_sso.testscope 로 그 사람 토큰을 TestScope 의 /api/auth/sso 에서 받는다. RA 와 같은 독자로 읽되 **만들지 않는다**(start.sh 2d).
if [ -z "${TESTSCOPE_SSO_SECRET:-}" ]; then TESTSCOPE_SSO_SECRET="$(_ra_envv TESTSCOPE_SSO_SECRET)"; fi
# 위임 주소 — 포털이 토큰 주인을 확인할 때 부르는 TestScope 주소(backend/.env 의 TESTSCOPE_BASE_URL)에 /api/auth/sso.
# RA 와 달리 게이트웨이에 기본 호스트가 없다 — 유도하지 못하면 provision 이 직전 config 값을 잇고, 그것도 없으면 위임을 못 만든다.
if [ -n "${TESTSCOPE_SSO_SECRET:-}" ] && [ -z "${TESTSCOPE_SSO_URL:-}" ]; then
  _ts_base="${TESTSCOPE_BASE_URL:-$(_envfile_value "$SELF_REPO/backend/.env" TESTSCOPE_BASE_URL)}"
  if [ -n "$_ts_base" ]; then
    TESTSCOPE_SSO_URL="${_ts_base%/}/api/auth/sso"; echo "  · TestScope 위임 주소 유도: $TESTSCOPE_SSO_URL"
  else
    echo "  ⚠ TESTSCOPE_SSO_SECRET 은 있는데 TestScope 위임 주소를 모른다 — backend/.env 에 TESTSCOPE_BASE_URL 을 적는다(server-setup.md)."
  fi
fi

# ── 5) 게이트웨이 config 정합 — 기대 백엔드가 config에 아예 없으면 재프로비저닝 ──
hr "5) 게이트웨이 config 정합(reconcile)"
# §2 첫 배포도 이 실행에서 감지한다. 설치가 등록한 정적 항목은 게이트웨이 재프로비저닝 때 보존된다.
PACKAGEFORGE_EXPECTED=0
if "$SVC" enabled packageforge; then
  PACKAGEFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "PackageForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
INTERCONNECTFORGE_EXPECTED=0
if "$SVC" enabled interconnectforge; then
  INTERCONNECTFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "InterconnectForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
MAGNETICSFORGE_EXPECTED=0
if "$SVC" enabled magneticsforge; then
  MAGNETICSFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "MagneticsForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
DROPFORGE_EXPECTED=0
if "$SVC" enabled dropforge; then
  DROPFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "DropForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
PCBFORGE_EXPECTED=0
if "$SVC" enabled pcbforge; then
  PCBFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "PCBForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
BATTERYFORGE_EXPECTED=0
if "$SVC" enabled batteryforge; then
  BATTERYFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "BatteryForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
THERMALFORGE_EXPECTED=0
if "$SVC" enabled thermalforge; then
  THERMALFORGE_EXPECTED=1
elif [ "$?" != 1 ]; then
  fail "ThermalForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
gw_health() { curl -s -m 4 http://127.0.0.1:9110/health 2>/dev/null; }
json_ok() { printf '%s' "$1" | python3 -c 'import json,sys; json.load(sys.stdin)' >/dev/null 2>&1; }
H="$(gw_health)"
if [ -n "$H" ] && ! json_ok "$H"; then
  bad "게이트웨이 /health 응답이 JSON이 아님 — 정합 판정 불가(기동 중이거나 프록시 오류)"
  H=""
fi

calc_missing() {  # $1=health JSON → 기대 목록에서 빠진 백엔드(공백 구분). heax는 config 파일로 별도 판정.
  H="$1" RAT="${RAT_TOKEN:-}" ARP="${ARP_TOKEN:+${ARP_BASE:-}}" MXWP_UP="$MXWP_UP" \
  PACKAGEFORGE_EXPECTED="${PACKAGEFORGE_EXPECTED:-0}" INTERCONNECTFORGE_EXPECTED="${INTERCONNECTFORGE_EXPECTED:-0}" \
  THERMALFORGE_EXPECTED="${THERMALFORGE_EXPECTED:-0}" MAGNETICSFORGE_EXPECTED="${MAGNETICSFORGE_EXPECTED:-0}" DROPFORGE_EXPECTED="${DROPFORGE_EXPECTED:-0}" PCBFORGE_EXPECTED="${PCBFORGE_EXPECTED:-0}" BATTERYFORGE_EXPECTED="${BATTERYFORGE_EXPECTED:-0}" \
  SMARTTWIN_EXPECTED="${SMARTTWIN_EXPECTED:-0}" ODB_HUB_EXPECTED="${ODB_HUB_EXPECTED:-0}" GENERIC_MCP="$(_mcp_generic_expected)" \
  KNOX_BRIDGE_UP="${KNOX_BRIDGE_UP:-0}" STE_ROUTED="$STE_ROUTED" TESTSCOPE_EXPECTED="${TESTSCOPE_EXPECTED:-0}" python3 - <<'PY'
import json, os
h = json.loads(os.environ["H"]); have = set((h.get("backends") or {}).keys())
# hwax-deliberation 은 agent-server(:9009/mcp) 내장이라 이 스택이면 항상 있어야 한다.
# ⚠ 기대 목록에 없으면 재프로비저닝이 안 돈다. gateway_config.json 은 gitignore 라 git pull 로도
#   안 오므로, 코드만 최신이고 게이트웨이는 이 백엔드를 모르는 상태로 남는다 — 그러면 MCP
#   클라이언트에서 심의 진입점(deliberate_*)이 통째로 사라진다(도구 목록에 0개).
want = {"ai-data-hub", "signalforge", "hwax-deliberation"}
if os.environ.get("PACKAGEFORGE_EXPECTED") == "1": want.add("packageforge")
if os.environ.get("INTERCONNECTFORGE_EXPECTED") == "1": want.add("interconnectforge")
if os.environ.get("THERMALFORGE_EXPECTED") == "1": want.add("thermalforge")
if os.environ.get("MAGNETICSFORGE_EXPECTED") == "1": want.add("magneticsforge")
if os.environ.get("DROPFORGE_EXPECTED") == "1": want.add("dropforge")
if os.environ.get("PCBFORGE_EXPECTED") == "1": want.add("pcbforge")
if os.environ.get("BATTERYFORGE_EXPECTED") == "1": want.add("batteryforge")
if os.environ.get("MXWP_UP") == "1": want.add("mx-white-paper")
if os.environ.get("RAT"):           want.add("reportarchive")
# ODB 자동화 허브는 cae00 에서만 도달한다(dev 는 포트 차단 — 실측). 토큰이 있는 박스에서만
# 기대 목록에 넣는다 — RAT_TOKEN 과 같은 방식이라 dev 에서 가짜 DOWN 이 뜨지 않는다.
# 토큰만으로는 모자라다 — 게이트웨이는 허브 주소도 알아야 등재한다(위 판정, 게이트웨이의 등재 조건과 같다).
if os.environ.get("ODB_HUB_EXPECTED") == "1": want.add("odb-hub")
# ARP 도 cae00 전용이다. 인증이 켜져 있어(2026-10-01) 주소와 토큰이 둘 다 있어야 이 박스에서 쓴다는 신호다.
# ⚠ 게이트웨이 provision-config.sh 의 등재 조건(ARP_BASE 와 ARP_TOKEN 둘 다)과 **같아야 한다** — 여기만 주소로 기대하면
#   토큰 없는 박스가 매 실행 arp 를 '빠짐' 으로 보고 재프로비저닝을 헛돌린다(docs/change-request-8-10 D-5).
if os.environ.get("ARP"):           want.add("arp")
# ste(SmartTwinExplorer) MCP — **`ste=` 라우트가 설정된 박스에서만** 기대한다(ARP 와 같은 방식).
# ⚠ 이게 없으면 ste 백엔드가 config 에서 빠져 있어도 "빠진 백엔드 없음" 초록을 받고
#   재프로비저닝이 안 돈다. 그러면 도구 목록에 ste 가 통째로 안 보이는데 게이트는 전부 초록이다 —
#   hwax-deliberation 을 기대 목록에 넣은 것과 정확히 같은 이유다.
if os.environ.get("STE_ROUTED") == "1": want.add("ste")
# TestScope MCP — 게이트웨이 provision.env 에 TESTSCOPE_MCP_URL 이 있는 박스에서만 기대한다(ARP 와 같은 방식, docs/sso-delegation).
if os.environ.get("TESTSCOPE_EXPECTED") == "1": want.add("testscope")
# heax-hub 밖 일반 앱(MatNexus 등) — 게이트웨이 provision.env 에 <접두>_MCP_URL 이 있는 쌍만(_mcp_generic_expected).
want.update((os.environ.get("GENERIC_MCP") or "").split())
# SmartTwinMCP — 주소가 설정된 박스에서만(위 판정, 게이트웨이의 등재 조건과 같다). 무조건 기대하면 띄운 적 없는 박스가 매 실행 재프로비저닝한다.
if os.environ.get("SMARTTWIN_EXPECTED") == "1": want.add("smart-twin-mcp")
# Knox 브리지 — gateway_config.json 은 gitignore 라 pull 로 오지 않는다. 사라지면 챗의 메일·메신저 도구 6개가 통째로 없어진다.
if os.environ.get("KNOX_BRIDGE_UP") == "1": want.add("knox-bridge")
print(" ".join(sorted(want - have)))
PY
}

# RA·TestScope 사람별 위임이 게이트웨이 config 에 **이 비밀 그대로** 있나(docs/sso-delegation). heax_registry 안의 항목이라 /health 에
# 안 나오고 calc_missing 이 못 본다 — infra/.env 에 비밀을 넣고 돌려도 빠진 백엔드가 없으면 재프로비저닝이 안 돌아 위임이 영영 안
# 켜진다(비밀을 바꿨을 때도 같다). 비밀은 argv 가 아니라 환경변수로 넘기고, 출력은 키 이름뿐이다. TestScope 는 백엔드를 기대할 때만
# 본다(TESTSCOPE_EXPECTED) — 백엔드가 없는 박스에서는 위임이 할 일이 없고, provision 이 만들지 않으면 매 실행 헛된 재프로비저닝을 돈다.
# 거꾸로 비밀을 비웠는데 위임이 남아 있으면 `<키>_sso_off` — 되돌리기(토큰 등록으로)도 재프로비저닝이 있어야 반영된다.
#
# 일반 앱(게이트웨이 PER_USER_SSO_APPS="<per_user 키>:<ENV 접두> …", 8차 요청 §4-(2)) — 게이트웨이는 여섯 번째 앱부터 이 목록으로 위임을
# 만든다(<접두>_SSO_SECRET·<접두>_SSO_URL). 그 값들은 게이트웨이 provision.env 에 있고 여기서는 그 파일을 소싱만 한다. 접두가 박스마다
# 달라 아래 대입어 사슬에 이름을 적을 수 없다 — 넘기지 않으면 '적었는데 손으로 돌릴 때만 켜지는' 설정이 된다. 방아쇠·끄기 규칙은
# RA·TestScope 와 같다. 쌍을 읽는 규칙은 게이트웨이와 같다(콜론이 있고 접두는 환경변수 이름 꼴, 게이트웨이가 직접 만드는 다섯은
# 건너뛴다). 키는 이름 꼴(영숫자·_·.·-)만 다룬다 — 아래에서 따옴표 없이 도는 목록에 실린다. 못 읽은 쌍은 게이트웨이 provision 이 말한다.
# 한 키는 **먼저 적힌 쌍 하나만** 쓴다 — per_user 키 하나에 위임은 하나다. `dup:FOO dup:BAR` 처럼 두 번 적힌 것을 쌍마다 따로 판정하면
# 서로 맞을 수가 없다: 비밀이 한쪽에만 있으면 방아쇠(dup_sso)와 끄기(PER_USER_SSO_OFF=dup)가 한 실행에 같이 나가 게이트웨이가 위임을
# 만들고 곧바로 지우고, 다음 실행도 같다 — 매 실행 재프로비저닝·게이트웨이·에이전트서버 재기동에 '재프로비저닝 후에도 누락' ✗ 까지
# 붙었다(사본에서 세 실행 연속 재현). 못 읽은 쌍은 '먼저' 로 치지 않는다(게이트웨이도 읽은 쌍만 그 키의 것으로 삼는다).
# 인자 dups 를 주면 쌍 대신 **두 번 이상 적힌 키**를 한 번씩 낸다 — §5 가 알리는 데 쓴다.
_sso_generic_pairs() {  # → 줄마다 "<per_user 키> <ENV 접두>"  ($1=dups 면 줄마다 겹친 키)
  local pairs pair k p seen=" " dup=" "
  read -ra pairs <<<"$(printf '%s' "${PER_USER_SSO_APPS:-}" | tr '\t\n' '  ')"
  for pair in ${pairs[@]+"${pairs[@]}"}; do
    k="${pair%%:*}"; p="${pair#*:}"
    [ "$p" != "$pair" ] && [[ "$k" =~ ^[A-Za-z0-9_.-]+$ ]] && [[ "$p" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    case "$k" in kooremapper_mcp|hwax_risk|ste|reportarchive|testscope) continue ;; esac
    case "$seen" in *" $k "*)
      case "$dup" in *" $k "*) ;; *) dup="$dup$k "; if [ "${1:-}" = dups ]; then printf '%s\n' "$k"; fi ;; esac
      continue ;;
    esac
    seen="$seen$k "
    if [ "${1:-}" != dups ]; then printf '%s %s\n' "$k" "$p"; fi
  done
}
_sso_generic_names() {  # → 자식에게 넘길 변수 **이름**(값은 다루지 않는다) — 접두마다 <접두>_SSO_SECRET <접두>_SSO_URL <접두>_MCP_URL <접두>_SEND_PLAT <접두>_SSO_CLIENT
  local _k p
  while read -r _k p; do
    if [ -n "$p" ]; then printf '%s_SSO_SECRET %s_SSO_URL %s_MCP_URL %s_SEND_PLAT %s_SSO_CLIENT ' "$p" "$p" "$p" "$p" "$p"; fi
  done <<<"$(_sso_generic_pairs)"
}
# 게이트웨이가 직접 만드는 백엔드 이름(provision-config.sh 의 MANAGED) — $1=그 파일 → 공백 구분 이름, 못 읽으면 빈 값. 목록은 그 파일에서
# 읽는다(두 벌 두지 않는다).
_gw_managed_names() {
  python3 - "$1" <<'PY' 2>/dev/null || true
import re, sys
m = re.search(r"^MANAGED = \{(.*?)\}", open(sys.argv[1], encoding="utf-8").read(), re.S | re.M)
print(" ".join(re.findall(r'"([^"]+)"', m.group(1))) if m else "")
PY
}
# heax-hub 밖 일반 앱의 MCP 백엔드 — <접두>_MCP_URL 이 있는 쌍의 키(공백 구분). 게이트웨이 provision 이 그 키로 정적 백엔드를 만드니
# calc_missing 이 기대한다 — 안 보면 config 에서 빠져도 초록이다(TestScope 의 TESTSCOPE_MCP_URL 과 같은 자리). 쌍 규칙은 위와 같다.
# 키가 게이트웨이가 직접 만드는 이름이면 provision 이 덮지 않고 건너뛴다 — 그 이름을 기대하면 그 백엔드가 없는 박스(arp · odb-hub 처럼
# 조건부인 것)에서 매 실행 재프로비저닝이 헛돈다. 그래서 뺀다.
_mcp_generic_expected() {
  local _k p v managed
  managed=" $(_gw_managed_names "${GW_DIR:-/nonexistent}/provision-config.sh") "
  while read -r _k p; do
    v="${p:+${p}_MCP_URL}"
    case "$managed" in *" $_k "*) continue ;; esac
    if [ -n "$v" ] && [ -n "${!v:-}" ]; then printf '%s ' "$_k"; fi
  done <<<"$(_sso_generic_pairs)"
}
# 목록에서 **뺀** 일반 앱 — 앱을 걷을 때 사람은 PER_USER_SSO_APPS 의 쌍과 <접두>_SSO_* 줄을 지운다. 그러면 위 쌍 목록에 그 앱이 없어
# 방아쇠도 끄기도 그 위임을 보지 못했고, 게이트웨이는 옛 비밀로 그 앱에 계속 사람별 토큰을 청했다 — 끌 길이 없었다.
# 게이트웨이는 순회가 쓴 항목에 `"managed_by": "PER_USER_SSO_APPS"` 표지를 남기고(HWAXMcpGateway cff32c3), 표지가 있고 이번 목록의
# 어느 쌍도 그 이름이 아닌 항목은 PER_USER_SSO_OFF 에 **이름이 오면** 지운다. 스스로는 지우지 않는다 — 그 스크립트는 provision.env 를
# 읽지 않아, 손으로 돌린 --force 에는 목록이 없다. '목록에 없다 = 껐다' 는 provision.env 를 읽은 이쪽이 판정해 이름을 넘긴다.
# 규칙은 게이트웨이 provision-config.sh 와 같아야 한다(더 넓으면 매 실행 재프로비저닝이 헛돌고, 더 좁으면 꺼지지 않는다). 세 가지다.
#   · 이름은 쌍의 콜론 앞이다 — **못 읽은 쌍도** 센다(접두를 잘못 적은 것을 '뺐다' 로 읽어 위임을 끄지 않게).
#   · 표지 없는 항목은 내지 않는다(ste·hwax_risk·손으로 붙인 위임 — 그 비밀의 출처를 이 실행이 모른다).
#   · 키는 이름 꼴(영숫자·_·.·-)만 — 아래에서 따옴표 없이 도는 목록과, 공백으로 가르는 PER_USER_SSO_OFF 에 실린다.
_sso_generic_unlisted() {  # $1=gateway_config.json → 목록에서 빠졌는데 위임이 남은 일반 앱의 키(공백 구분). 읽지 못하면 빈 값.
  APPS="${PER_USER_SSO_APPS:-}" python3 - "$1" <<'PY' 2>/dev/null || true
import json, os, re, sys
try: d = json.load(open(sys.argv[1]))
except Exception: raise SystemExit(0)
pu = (d.get("heax_registry") or {}).get("per_user_sso") or {}
listed = {t.partition(":")[0] for t in (os.environ.get("APPS") or "").split()}
print(" ".join(k for k in sorted(pu) if isinstance(pu[k], dict) and pu[k].get("managed_by") == "PER_USER_SSO_APPS"
               and k not in listed and re.fullmatch(r"[A-Za-z0-9_.-]+", k)))
PY
}
# 일반 앱의 비밀은 이름이 정해져 있지 않아 대입어로 못 넘긴다 — 서브셸 안에서만 export 한다(이 뒤에 뜨는 서비스가 물려받지 않게).
# 주소가 없어 게이트웨이가 만들지 못하는 일반 앱은 `<키>_sso_nourl` 로 따로 표지한다 — 방아쇠로 삼으면 매 실행 재프로비저닝이 헛돈다.
# StepForge 단언 쓰기(docs/core-link SRC-15) — provision.env 의 STEPFORGE_SSO_SECRET(· STEPFORGE_SSO_URL)과 게이트웨이 설정의 위임 칸
#   (heax_registry.rest_sso.step_forge) · REST 칸의 쓰기 경로(rest.step-forge 의 delegate · write_paths)가 맞나. 0 = 맞다 · 1 = 어긋났다.
#   비밀이 없으면 부르지 않는다 — 게이트웨이는 비밀 없는 실행에서 직전 칸을 잇는다(끄기는 손으로 — docs/core-link server-setup).
_sf_rest_sso_ok() {  # $1=gateway_config.json
  SF_S="${STEPFORGE_SSO_SECRET:-}" SF_U="${STEPFORGE_SSO_URL:-}" python3 - "$1" <<'PY' 2>/dev/null
import json, os, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    raise SystemExit(1)
c = ((d.get("heax_registry") or {}).get("rest_sso") or {}).get("step_forge") or {}
site = (d.get("rest") or {}).get("step-forge") or {}
ok = (c.get("secret") == os.environ["SF_S"] and c.get("sso_url")
      and (not os.environ["SF_U"] or c.get("sso_url") == os.environ["SF_U"])
      and site.get("delegate") == "step_forge" and site.get("write_paths"))
raise SystemExit(0 if ok else 1)
PY
}
_sso_deleg_drift() {  # $1=gateway_config.json → 어긋난 위임(공백 구분, 예: reportarchive_sso). 읽지 못하면 빈 값.
  ( export PER_USER_SSO_APPS KOORM_SEND_PLAT $(_sso_generic_names)
  RA_S="${RA_SSO_SECRET:-}" TS_S="${TESTSCOPE_SSO_SECRET:-}" TS_X="${TESTSCOPE_EXPECTED:-0}" GEN="$(_sso_generic_pairs)" UNL="$(_sso_generic_unlisted "$1")" python3 - "$1" <<'PY' 2>/dev/null || true
import json, os, re, sys
try: d = json.load(open(sys.argv[1]))
except Exception: raise SystemExit(0)
pu = (d.get("heax_registry") or {}).get("per_user_sso") or {}
out = []
for k, s in sorted({"reportarchive": os.environ.get("RA_S") or "", "testscope": os.environ.get("TS_S") or ""}.items()):
    cur = pu.get(k) if isinstance(pu.get(k), dict) else None
    if not s:
        if cur is not None: out.append(f"{k}_sso_off")   # 비밀을 비웠는데 위임이 남았다 — provision 이 PER_USER_SSO_OFF 로 지운다
    elif (k != "testscope" or os.environ.get("TS_X") == "1") and (cur or {}).get("secret") != s:
        out.append(f"{k}_sso")
for k, p in sorted(ln.split() for ln in (os.environ.get("GEN") or "").splitlines() if ln.strip()):
    s, u = os.environ.get(f"{p}_SSO_SECRET") or "", os.environ.get(f"{p}_SSO_URL") or ""
    cur = pu.get(k) if isinstance(pu.get(k), dict) else None
    if not s:
        if cur is not None: out.append(f"{k}_sso_off")
    elif not (u or (cur or {}).get("sso_url")):
        out.append(f"{k}_sso_nourl")   # 주소는 env 가 먼저고 없으면 게이트웨이가 지금 config 의 것을 잇는다. 둘 다 없으면 만들지 못한다
    elif (cur or {}).get("secret") != s or (u and (cur or {}).get("sso_url") != u):
        out.append(f"{k}_sso")         # 위임이 없거나 비밀이 다르다, 또는 주소를 바꿨다(게이트웨이가 env 의 주소로 고쳐 쓴다)
    else:
        # plat 권한 전달 — 게이트웨이 provision 과 같은 규칙: <접두>_SEND_PLAT 이 **적혀 있을 때만** 그 값이 정한다(1·true·yes·on 이면
        # 켬). 안 적은 박스는 config 를 잇는다. 이 줄이 없으면 provision.env 에서 켜도 재프로비저닝이 돌지 않아 위키의 plat: 범위가
        # 조용히 닫힌 채다(docs/mxwp-wiki P4 · MW-D9).
        sp = os.environ.get(f"{p}_SEND_PLAT")
        if sp is not None and (sp.strip().lower() in ("1", "true", "yes", "on")) != ((cur or {}).get("send_plat") is True):
            out.append(f"{k}_sso_plat")
        # 발급 요청의 클라이언트 이름 — 게이트웨이 provision 과 같은 규칙: <접두>_SSO_CLIENT(영숫자 · . · _ · - 64자까지), 비거나 못 읽으면 gateway.
        # 이 줄이 없으면 provision.env 에서 이름을 갈라도 재프로비저닝이 돌지 않아, 한 발급처의 두 위임이 서로의 토큰을 계속 회수한다.
        cl = (os.environ.get(f"{p}_SSO_CLIENT") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", cl):
            cl = "gateway"
        if (cur or {}).get("client") != cl:
            out.append(f"{k}_sso_client")
# DynaForge(kooremapper_mcp) 위임의 plat 전달 — 게이트웨이 provision 과 같은 규칙: KOORM_SEND_PLAT 이 **적혀 있을 때만** 그 값이 정한다
# (1 · true · yes · on 이면 켬, 빈 값을 포함해 그 밖은 끔). 이 위임은 위 순회 밖이라 <접두>_SEND_PLAT 을 받지 않는다. 비밀은 보지 않는다 —
# KooRemapper .env 에 있어 이 실행이 못 읽을 수 있고, 게이트웨이는 비밀 없이 이어받은 항목에도 이 값을 먹인다. 위임이 없으면 짚지 않는다 —
# provision 은 위임 없이 이 칸을 쓰지 않아, 짚으면 매 실행 재프로비저닝(게이트웨이 · 에이전트서버 재기동)이 헛돈다(_sso_nourl 과 같은 까닭).
krm, ksp = pu.get("kooremapper_mcp"), os.environ.get("KOORM_SEND_PLAT")
if isinstance(krm, dict) and ksp is not None and (ksp.strip().lower() in ("1", "true", "yes", "on")) != (krm.get("send_plat") is True):
    out.append("kooremapper_mcp_sso_plat")
# 목록에서 뺀 일반 앱(_sso_generic_unlisted) — 비밀도 접두도 이 실행에는 없다. 표지가 붙은 채 남은 위임이 곧 방아쇠다.
out += [t for t in (f"{k}_sso_off" for k in (os.environ.get("UNL") or "").split()) if t not in out]
print(" ".join(out))
PY
  )
}

# ARP 토큰이 게이트웨이 config 의 arp 항목에 **이 토큰 그대로** 실려 있나 — 아니면 0(어긋남), 맞거나 판정할 수 없으면 1.
# 키(arp)가 config 에 없는 것은 calc_missing 이 본다. 토큰은 argv 가 아니라 환경변수로 넘기고 아무것도 찍지 않는다.
_arp_token_drift() {  # $1=gateway_config.json  (ARP_TOKEN 을 읽는다)
  ARP_T="${ARP_TOKEN:-}" python3 - "$1" <<'PY' 2>/dev/null
import json, os, sys
try: arp = json.load(open(sys.argv[1])).get("arp")
except Exception: raise SystemExit(1)
if not isinstance(arp, dict) or not os.environ.get("ARP_T"): raise SystemExit(1)
raise SystemExit(0 if ((arp.get("headers") or {}).get("Authorization") or "") != "Bearer " + os.environ["ARP_T"] else 1)
PY
}

# MX 백서 서비스 토큰이 **살아 있나** — 게이트웨이 config 의 mx-white-paper(MCP) · rest 주입 토큰으로 MXWP /api/v1/me 를 불러 하나라도
# 401 · 403 이면 0(어긋남), 다 200 이거나 판정할 수 없으면(항목 · 토큰 없음, MXWP 가 안 닿음) 1. 키는 있고 토큰만 죽은 것은 calc_missing 이
# 못 본다 — MXWP 시험이 api_tokens 를 비우자(2026-10-24 dev) 도구는 뜨고 신원 없는 호출만 401 인 채 남았다(docs/mxwp-wiki MW-D14).
# 안 닿는 것을 방아쇠로 삼지 않는다 — 그러면 MXWP 가 내려간 동안 매 실행 재프로비저닝이 헛돈다. 토큰은 argv 에 싣지 않고 찍지 않는다.
_mxwp_token_drift() {  # $1=gateway_config.json
  python3 - "$1" <<'PY' 2>/dev/null
import json, sys, urllib.error, urllib.request
try: d = json.load(open(sys.argv[1]))
except Exception: raise SystemExit(1)
site = (d.get("rest") or {}).get("mx-white-paper") or {}
toks = [((d.get("mx-white-paper") or {}).get("headers") or {}).get("Authorization") or "", (site.get("inject") or {}).get("value") or ""]
toks = [t for t in toks if t.startswith("Bearer ") and len(t) > 7]
if not toks: raise SystemExit(1)
base = str(site.get("base") or "http://127.0.0.1:8800").rstrip("/")
dead = False
for t in toks:
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/api/v1/me", headers={"Authorization": t}), timeout=8)
    except urllib.error.HTTPError as e:
        dead = dead or e.code in (401, 403)
    except Exception:
        raise SystemExit(1)
raise SystemExit(0 if dead else 1)
PY
}

# 걷어낼 옛 항목 — 게이트웨이가 재프로비저닝 때 **빼는** 관리 키 둘이 config 에 남아 있나. 기대 목록(calc_missing)과 드리프트 판정들은
# '있어야 할 것이 없다·다르다' 만 본다. **없어야 할 것이 남은** 박스에는 방아쇠가 없었다 — #10·#11 이 겨냥한 그 박스(cae00)에서 반영 뒤에도
# 재프로비저닝이 한 번도 안 돌아 가짜 DOWN 둘(arp 401 · smart-twin-mcp 연결 실패)이 그대로였고, 매 실행 "다운 백엔드 … *_MCP_URL 을
# 명시하고 --force" 라는 거꾸로 된 안내가 붙었다(그 주소를 적으면 가짜 DOWN 이 기대값으로 굳는다).
#   smart-twin-mcp — SMARTTWIN_MCP_URL 이 없고 config 의 주소가 옛 기본값이며 **그 주소에 듣는 것이 없을 때**. 듣고 있으면(주소를 안 적은
#     dev 가 그렇게 돈다) 가짜 DOWN 이 아니다 — 여기서 걷어내면 update-all 이 멀쩡한 도구 18종을 제 손으로 뺀다. /health 가 아니라 그
#     주소를 직접 찔러 본다(§4 가 게이트웨이를 막 다시 띄웠으면 /health 는 잠깐 false 다).
#   arp — ARP_TOKEN 이 없고 config 의 arp 가 Authorization 없이 등재돼 있을 때(옛 프로비저너의 모양 — ARP 는 2026-10-01 부터 인증이다).
#     ARP 주소(ARP_BASE)가 provision.env·1f 어디에도 없으면 걷어내지 않고 `arp-keep` 으로 알리기만 한다 — 게이트웨이는 주소를 직전
#     config 의 그 항목에서 잇는다. 유일한 사본을 빼면 나중에 토큰을 적어도 arp 가 등재되지 않는다.
#   odb-hub — 토큰이 주소 쿼리(?token=)에 든 옛 꼴(게이트웨이 HG-02 전). 빼는 것이 아니라 다시 짓는다 — 프로비저너가 그 토큰을 이어받아
#     Authorization 헤더로 옮긴다(docs/request-1027 HP-28). 다시 짓지 않으면 토큰이 접속 · 프록시 로그에 계속 남는다.
# ⚠ 옆의 provision-config.sh 가 **그 항목을 빼는(또는 새 꼴로 짓는) 판일 때만** 낸다(조건식의 글자를 본다). update-sites 가 게이트웨이를 못 당긴 박스의
#   옛 프로비저너는 둘 다 되살린다 — 방아쇠를 당기면 매 실행 재프로비저닝이 헛돌고 게이트웨이·에이전트서버가 그때마다 내려갔다 올라온다.
# ⚠ config 는 **부를 때마다 다시 읽는다** — §5 앞에서 읽어 둔 _st_cfg 는 재프로비저닝 뒤에도 옛 주소다(재검증에 쓰면 방금 걷어낸
#   항목을 '남았다' 고 한다). 토큰·주소는 넘기지 않는다(있고 없음만).
_gw_stale() {  # $1=gateway_config.json $2=provision-config.sh → 걷어낼 키(공백 구분 — arp-keep 은 알리기만). 판정할 수 없으면 빈 값.
  local k cand out=""
  cand="$(ST_ENV="${SMARTTWIN_MCP_URL:+1}" ST_DEFAULT="$_ST_DEFAULT" ARP_T="${ARP_TOKEN:+1}" ARP_B="${ARP_BASE:+1}" python3 - "$1" <<'PY' 2>/dev/null || true
import json, os, sys
try: d = json.load(open(sys.argv[1]))
except Exception: raise SystemExit(0)
out = []
st = d.get("smart-twin-mcp")
if not os.environ.get("ST_ENV") and isinstance(st, dict) and st.get("url") == os.environ["ST_DEFAULT"]:
    out.append("smart-twin-mcp")
arp = d.get("arp")
if not os.environ.get("ARP_T") and isinstance(arp, dict) and arp.get("url") and not (arp.get("headers") or {}).get("Authorization"):
    out.append("arp" if os.environ.get("ARP_B") else "arp-keep")
odb = d.get("odb-hub")
if isinstance(odb, dict) and any(m in str(odb.get("url") or "") for m in ("?token=", "&token=")):
    out.append("odb-hub")
print(" ".join(out))
PY
)"
  for k in $cand; do
    case "$k" in
      smart-twin-mcp) grep -qF '_ST_PREV != _ST_DEFAULT' "$2" 2>/dev/null && [ "$(http_code "$_ST_DEFAULT" 3)" = "000" ] || continue ;;
      arp|arp-keep)   grep -qF 'if _ARP_BASE and _ARP:' "$2" 2>/dev/null || continue ;;
      odb-hub)        grep -qF 'f"Bearer {_ODB}"' "$2" 2>/dev/null || continue ;;
    esac
    out="${out:+$out }$k"
  done
  printf '%s' "$out"
}

if [ -z "$H" ]; then
  bad "게이트웨이 :9110 무응답/판정불가 — $SVC up mcp-gateway 후 재시도"
else
  PROV_ENV="${GW_DIR:+$GW_DIR/provision.env}"
  # shellcheck disable=SC1090 — 토큰 파일은 운영 박스에만 존재(gitignore)
  [ -n "$PROV_ENV" ] && [ -f "$PROV_ENV" ] && . "$PROV_ENV"

  # mxwp 기대 여부 — 프로비저너의 전제(mxwp_api 인스턴스)와 동일 조건 + MCP(:8765) 응답까지 확인.
  # (인스턴스 없이 :8765만 보면 매 실행 재프로비저닝 루프가 된다 — 민팅이 인스턴스 안에서 돌기 때문)
  MXWP_UP=0
  # pipefail + 조기종료(grep -q)는 SIGPIPE(141) 오판을 만든다 — 목록을 먼저 받는다(실측 14.7%).
  _il="$(apptainer instance list 2>/dev/null || true)"
  case $'\n'"$(printf '%s\n' "$_il" | awk 'NR>1{print $1}')"$'\n' in
    *$'\n'mxwp_api$'\n'*) _mx_up=1 ;;
    *) _mx_up=0 ;;
  esac
  if [ "$_mx_up" = "1" ]; then
    case "$(http_code http://127.0.0.1:8765/mcp 2)" in ''|000) ;; *) MXWP_UP=1 ;; esac
  fi

  # 프로비저닝보다 먼저 — DynaForge 의 kr_ PAT 발급이 이 시크릿에 걸려 있다. 불일치 상태로
  # provision 을 돌리면 "발급 실패"만 찍히고 도구 22개가 목록에만 뜨는 상태가 유지된다.
  if [ -f "$SELF_REPO/infra/scripts/sync-gateway-secret.sh" ]; then
    bash "$SELF_REPO/infra/scripts/sync-gateway-secret.sh" --write
    case $? in 0|1) ;; *) fail "게이트웨이 공유 시크릿을 맞추지 못했다 — DynaForge SSO·kr_ PAT 가 막힌다." ;; esac
  fi

  MISSING="$(calc_missing "$H")"
  # knox-bridge 는 사람이 config 에 붙인 키다 — provision 은 만들지 못하고 보존만 한다. 빠졌다고 재프로비저닝 방아쇠로 삼으면 되살아나지는
  # 않으면서 **매 실행** 게이트웨이·에이전트서버만 내려갔다 올라온다(도는 챗·심의가 그때마다 끊긴다). 그래서 방아쇠에서 빼고 여기서
  # ✗ 로 알린다 — 기대 목록에 넣은 목적은 '빠져도 초록' 을 막는 것이다(UPSTREAM-ASKS §2: 되살아나지 않고 보고만 된다).
  KNOX_MISSING=0
  case " $MISSING " in *" knox-bridge "*)
    KNOX_MISSING=1
    MISSING="$(for _k in $MISSING; do [ "$_k" = knox-bridge ] || printf '%s ' "$_k"; done)"; MISSING="${MISSING% }"
    fail "knox-bridge 백엔드가 게이트웨이 config 에 없다 — 챗의 메일·메신저 도구가 빠져 있다. 재프로비저닝으로는 되살아나지 않는다(provision 은 이 키를 만들지 않는다) — HWAXKnoxBridge 리포의 안내대로 HWAXMcpGateway/gateway_config.json 에 knox-bridge 항목을 다시 붙이고 게이트웨이를 재기동한다" ;;
  esac
  # kr_ PAT 는 백엔드가 아니라 heax_registry 안의 예외표라 calc_missing 이 못 본다.
  # 이게 없으면 DynaForge MCP 는 '연결됨·도구 22개'인 채로 호출만 전량 실패한다.
  #
  # ⚠ 예전엔 `grep -q '"kooremapper_mcp"'` 로 **키 존재만** 봤다. 그런데 취소·만료된 kr_ PAT 도
  #   키는 그대로 있으므로 이 검사가 통과해 버린다 — 실패 출력이 성공 출력과 같아지는 그 부류다.
  #   (실측: 저장 토큰으로 /api/v1/operations 가 401, 같은 순간 새 토큰은 200.)
  #   그래서 키가 아니라 **토큰이 실제로 인증되는지**로 본다. 죽어 있으면 재프로비저닝 대상이고,
  #   provision-config.sh 가 살아 있는지 확인한 뒤 재발급한다.
  # 이 박스의 스택을 멈춰 둔 되돌림 사본으로 표시했으면(KOORM_LOCAL_PARKED — lib/koorm-parked.sh) 재지 않는다 — 로컬 :8700 이 일부러 내려가 있어
  #   늘 '만료' 로 읽고 실행마다 게이트웨이 · 에이전트 서버를 재프로비저닝으로 다시 띄운다(그래도 발급은 못 한다). 다른 서버의 DynaForge 로 재려면
  #   KOORM_BASE=<주소> 를 주고 돌린다 — 그때는 종전대로 잰다.
  if hwax_koorm_parked "$SELF_REPO" && [ -z "${KOORM_BASE:-}" ]; then
    echo "  ○ DynaForge kr_ PAT 점검 건너뜀 — 이 박스의 KooRemapper 스택을 멈춰 뒀다(infra/.env 의 KOORM_LOCAL_PARKED · 로컬 :8700 으로는 잴 수 없다). 다른 서버로 재려면 KOORM_BASE=<주소>"
  elif [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && grep -q '"heax_registry"' "$GW_DIR/gateway_config.json" 2>/dev/null \
     && [ -n "$(find_repo KooRemapper)" ]; then
    _KR_TOK="$(python3 - "$GW_DIR/gateway_config.json" <<'PY' 2>/dev/null || true
import json,sys
try: d=json.load(open(sys.argv[1]))
except Exception: raise SystemExit(0)
print(((d.get("heax_registry") or {}).get("app_tokens") or {}).get("kooremapper_mcp",""))
PY
)"
    if [ -z "$_KR_TOK" ]; then
      MISSING="kr_pat(DynaForge:없음)${MISSING:+ $MISSING}"
    elif [ "$(curl -s -o /dev/null -m 8 -w '%{http_code}' \
                -H "Authorization: Bearer $_KR_TOK" \
                "${KOORM_BASE:-http://127.0.0.1:8700}/api/v1/operations" 2>/dev/null)" != "200" ]; then
      # 업스트림(:8700)이 죽어 있어도 여기로 온다 — 재프로비저닝은 그 경우에도 무해하다
      # (provision 이 발급을 못 하면 기존 값을 그대로 두고 경고만 남긴다).
      MISSING="kr_pat(DynaForge:만료·취소)${MISSING:+ $MISSING}"
    elif [ -z "${KOORM_BASE:-}" ] && grep -q '^koorm_token_days_left()' "$GW_DIR/provision-config.sh" 2>/dev/null; then
      # 살아 있어도 만료가 가까우면 재프로비저닝으로 미리 갈아 둔다 — 서비스 PAT 는 기본 90일이라 살아 있는지만 보면 만료 날을 넘겨 조용히 401 이
      # 된다(dev 12-03: 08-17 에 받은 것이 11-15 에 끝나 11-29 부터 서비스 호출 전량 401). 남은 날 셈은 게이트웨이 provision 의
      # koorm_token_days_left 와 글자까지 같고 날수도 같다(KOORM_RENEW_DAYS — 시험이 두 원문을 맞댄다). 옆 provision 이 그 함수를 가진 판일 때만 낸다
      # — 옛 판은 살아 있는 토큰을 갈지 않아 실행마다 재프로비저닝 · 재기동만 헛돈다. 못 읽으면(목록 창구가 없는 판) 종전대로 둔다.
      # KOORM_BASE 를 주고 돌린 실행(다른 서버의 DynaForge 로 잰다)은 내지 않는다 — 아래 재프로비저닝은 그 값을 provision 에 넘기지 않아 provision 은
      # 로컬 :8700 에서 재고 받으므로, 다른 서버의 토큰을 '곧 만료' 로 걸면 갈지도 못하고 재기동만 헛돈다.
      _KR_RENEW_DAYS=30
      _KR_LEFT="$(curl -s -m 8 -H "Authorization: Bearer $_KR_TOK" "${KOORM_BASE:-http://127.0.0.1:8700}/api/v1/me/tokens" 2>/dev/null | python3 -c '
import datetime as dt, json, sys
try:
    rows = json.load(sys.stdin).get("data")
except Exception:
    raise SystemExit(0)
for r in rows if isinstance(rows, list) else []:
    if isinstance(r, dict) and r.get("token_prefix") == sys.argv[1] and not r.get("revoked_at"):
        e = r.get("expires_at")
        if not e:
            print("none")
            raise SystemExit(0)
        try:
            t = dt.datetime.fromisoformat(str(e).replace("Z", "+00:00"))
        except ValueError:
            raise SystemExit(0)
        t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
        print(int((t - dt.datetime.now(dt.timezone.utc)).total_seconds() // 86400))
        raise SystemExit(0)
' "${_KR_TOK:0:12}" 2>/dev/null || true)"
      case "$_KR_LEFT" in
        ''|none) ;;
        *) if [ "$_KR_LEFT" -lt "$_KR_RENEW_DAYS" ]; then
             MISSING="kr_pat(DynaForge:${_KR_LEFT}일 뒤 만료)${MISSING:+ $MISSING}"
           fi ;;
      esac
      unset _KR_LEFT _KR_RENEW_DAYS
    fi
    unset _KR_TOK
  fi
  # heax_registry는 /health에 안 나오는 config 전용 항목 — 토큰·앱 목록 주소가 없으면 재프로비저닝 대상.
  # provision-config.sh 가 heax MCP 토큰을 자동 발급하므로, 명시 토큰이 없어도 heax-hub 백엔드(venv)만
  # 있으면 재프로비저닝 → 자동 발급 → heax_registry 활성. (토큰 명시돼 있으면 그것으로.)
  # 키가 있는지만 보면 안 된다 — 사람별 위임(per_user_sso)이 토큰 없이도 그 키를 남겨, PAT 발급이 실패해 heax 앱 9개가 빠져도
  # ✓ 였다(docs/request-1027 HP-09). token · servers_url 이 둘 다 있어야 앱 자동 탐지가 돈다.
  if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && { [ -n "${HEAX_MCP_TOKEN:-}" ] || [ -x "$(find_repo HEAXHub)/backend/.venv/bin/python" ]; } \
     && ! python3 - "$GW_DIR/gateway_config.json" <<'PY' 2>/dev/null
import json, sys
try: r = json.load(open(sys.argv[1])).get("heax_registry") or {}
except Exception: raise SystemExit(1)
raise SystemExit(0 if r.get("token") and r.get("servers_url") else 1)
PY
  then
    MISSING="heax_registry${MISSING:+ $MISSING}"
  fi
  # 리스크 심사 앱 사용자 위임도 heax_registry 안의 항목이라 /health 에 안 나온다. 없으면 MCP 가
  # 서비스 계정 시야로만 돌아 '과제 0건'을 답한다 — 도구는 다 뜨는데 내용이 비는 부류라 눈에 안 띈다.
  # 항목이 있어도 PAT 자동 등록 칸 둘(portal_pat_url·portal_pat_spec)이 없으면 같은 재프로비저닝으로 채운다.
  if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && [ -s "$(find_repo HEAXHub)/var/app_data/hwax_risk/secrets.env" ] \
     && ! python3 - "$GW_DIR/gateway_config.json" <<'PY' 2>/dev/null
import json, sys
try: d = json.load(open(sys.argv[1]))
except Exception: raise SystemExit(1)
sso = ((d.get("heax_registry") or {}).get("per_user_sso") or {}).get("hwax_risk") or {}
spec = sso.get("portal_pat_spec")
# portal_pat_url·portal_pat_spec 도 본다(docs/risk-credentials C-18) — 항목이 이미 있는 박스는 이 두 칸 없이 남아 Claude 길 PAT
# 자동 등록이 통째로 꺼진다(게이트웨이는 경고만 남긴다). 빠졌으면 재프로비저닝이 항목을 다시 쓴다.
spec_ok = (isinstance(spec, dict) and isinstance(spec.get("name"), str) and spec["name"].strip()
           and isinstance(spec.get("audiences"), list) and isinstance(spec.get("scopes"), list)
           and isinstance(spec.get("max_ttl_days"), int) and not isinstance(spec.get("max_ttl_days"), bool)
           and spec["max_ttl_days"] > 0)
raise SystemExit(0 if sso.get("secret") and sso.get("sso_url") and sso.get("portal_pat_url") and spec_ok else 1)
PY
  then
    MISSING="hwax_risk_sso${MISSING:+ $MISSING}"
  fi
  # StepForge 단언 쓰기도 heax_registry 안의 칸이라 /health 에 안 나온다 — 비밀을 적었는데 칸이 없으면 챗의 온톨로지 적용이 '꺼져 있다' 로
  #   거절된다(docs/core-link SRC-15).
  if [ -n "${STEPFORGE_SSO_SECRET:-}" ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && ! _sf_rest_sso_ok "$GW_DIR/gateway_config.json"; then
    echo "  · StepForge 단언 쓰기 드리프트 — provision.env 에 STEPFORGE_SSO_SECRET 이 있는데 게이트웨이 설정에 위임 칸이 없거나 비밀 · 주소 · 쓰기 경로가 다르다"
    MISSING="step_forge_rest_sso${MISSING:+ $MISSING}"
  fi

  # 키는 있는데 **주소가 틀려서** 계속 죽는 백엔드 — calc_missing 은 '키 없음' 만 본다.
  # ⚠ 2026-09-19 cae00: SignalForge MCP 는 8008 인데 게이트웨이는 8013 을 들고 있어
  #   `signalforge: false` 가 09-18 부터 떠 있었다. 키가 있으니 여기(재프로비저닝)에 안 걸렸고,
  #   아래 '다운 백엔드' 가 멀쩡한 서비스를 재기동만 반복했다 — 영원히 안 고쳐지는 모양.
  #   형제 서비스가 자기 .env 에 선언한 포트와 config 의 로컬 주소를 비교한다(게이트웨이 리포의
  #   provision_urls.py — 프로비저너와 **같은 판정**을 쓴다. 따로 쓰면 둘이 어긋난다).
  DRIFT=""
  if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/provision_urls.py" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
    DRIFT="$(python3 "$GW_DIR/provision_urls.py" drift "$GW_DIR/gateway_config.json" "$(dirname "$GW_DIR")" 2>/dev/null || true)"
    if [ -n "$DRIFT" ]; then
      while IFS=$'\t' read -r _k _cur _want; do
        [ -n "$_k" ] || continue
        echo "  · 주소 드리프트: $_k — config 는 $_cur 인데 서비스는 $_want 로 선언했다"
        MISSING="${MISSING:+$MISSING }$_k"
      done <<< "$DRIFT"
    fi
  fi

  # RA 가 원격인 박스(RA_HOST)에서 config 의 reportarchive 주소가 다른 호스트를 가리키면 — 키가 있어 calc_missing 이
  # 못 잡고, provision_urls 의 드리프트도 형제 .env 선언 기반이라 못 잡는다(RA 는 이제 형제가 아니다). 여기서 본다.
  if [ -n "${RA_HOST:-}" ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
    _ra_cfg_host="$(python3 -c 'import json,sys;from urllib.parse import urlparse;d=json.load(open(sys.argv[1]));print(urlparse(((d.get("reportarchive") or {}).get("url") or "")).hostname or "")' "$GW_DIR/gateway_config.json" 2>/dev/null)"
    if [ -n "$_ra_cfg_host" ] && [ "$_ra_cfg_host" != "$(printf '%s' "$RA_HOST" | tr 'A-Z' 'a-z')" ]; then   # hostname 은 소문자로 온다
      echo "  · 주소 드리프트: reportarchive — config 는 $_ra_cfg_host 인데 RA_HOST 는 $RA_HOST 다(1e)"
      MISSING="${MISSING:+$MISSING }reportarchive"
    fi
  fi
  # ARP — 키(arp)는 있으니 calc_missing 이 못 잡는다. ARP_HOST(1f)와 config 의 주소가 다르면 재프로비저닝(docs/arp-binding).
  if [ -n "${ARP_HOST:-}" ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
    _arp_cfg="$(python3 -c 'import json,sys;from urllib.parse import urlparse;u=urlparse(((json.load(open(sys.argv[1])).get("arp") or {}).get("url") or ""));print(f"{u.hostname}:{u.port}" if u.hostname else "")' "$GW_DIR/gateway_config.json" 2>/dev/null)"
    if [ -n "$_arp_cfg" ] && [ "$_arp_cfg" != "$(printf '%s' "$ARP_HOST" | tr 'A-Z' 'a-z'):$ARP_PORT" ]; then
      echo "  · 주소 드리프트: arp — config 는 $_arp_cfg 인데 ARP_HOST:ARP_PORT 는 $ARP_HOST:$ARP_PORT 다(1f)"
      MISSING="${MISSING:+$MISSING }arp"
    fi
  fi
  # ARP 토큰 — 키(arp)가 있으면 calc_missing 은 '빠짐 없음' 으로 본다. 옛 프로비저너는 arp 를 토큰 없이 등재했고 그 항목이 config 에
  # 남아 있다(cae00). 거기서 ARP_TOKEN 을 처음 적어도, 토큰을 바꿔 적어도 방아쇠가 없어 arp 가 401(가짜 DOWN)인 채 남았다 —
  # "토큰을 적고 update-all" 이 통하지 않았다. 기대하는 박스(주소·토큰 둘 다)에서 config 의 arp 가 이 토큰을 싣고 있지 않으면
  # 재프로비저닝한다(게이트웨이는 env 의 토큰으로 고쳐 쓴다 — 그 뒤에는 조용하다).
  if [ -n "${ARP_TOKEN:-}" ] && [ -n "${ARP_BASE:-}" ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && _arp_token_drift "$GW_DIR/gateway_config.json"; then
    echo "  · 토큰 드리프트: arp — 게이트웨이 config 의 arp 가 provision.env 의 ARP_TOKEN 을 싣고 있지 않다(토큰 없이 등재됐거나 토큰을 바꿨다)"
    case " $MISSING " in *" arp "*) ;; *) MISSING="${MISSING:+$MISSING }arp" ;; esac
  fi
  # MX 백서 서비스 토큰 — 키는 있고 토큰만 죽은 경우(_mxwp_token_drift). 재프로비저닝은 죽은 토큰만 다시 발급하고 산 토큰은 잇는다
  # (게이트웨이 provision 의 mxwp_token_alive — DynaForge kr_ PAT 와 같은 규칙).
  if [ "${MXWP_UP:-0}" = 1 ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && _mxwp_token_drift "$GW_DIR/gateway_config.json"; then
    echo "  · 토큰 드리프트: mx-white-paper — 게이트웨이가 쥔 MX 백서 서비스 토큰이 401 이다(지워짐 · 회수) — 재프로비저닝이 다시 발급한다"
    case " $MISSING " in *" mx-white-paper "*) ;; *) MISSING="${MISSING:+$MISSING }mx-white-paper" ;; esac
  fi
  # 걷어낼 옛 항목(위 _gw_stale) — 키가 있으니 calc_missing 은 '빠짐 없음' 이고, 기대하지 않는 박스라 위의 어느 드리프트 판정도 보지
  # 않는다. 한 번 재프로비저닝하면 그 항목이 사라져 다음 실행부터 조용하다. 기대 목록(calc_missing 의 want)에는 넣지 않는다 — 게이트웨이가
  # 등재하지 않을 것을 기대하면 매 실행 헛돈다(docs/change-request-8-10 D-4·D-5).
  if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] && [ -f "$GW_DIR/provision-config.sh" ]; then
    for _k in $(_gw_stale "$GW_DIR/gateway_config.json" "$GW_DIR/provision-config.sh"); do
      if [ "$_k" = arp-keep ]; then
        echo "  · 옛 항목 arp(토큰 없이 등재)는 걷어내지 않는다 — ARP 주소가 게이트웨이 config 에만 있어 빼면 주소까지 잃는다. infra/.env 에 ARP_HOST 를 적으면(1f 가 ARP_BASE 를 적는다) 다음 실행이 걷어낸다"
        continue
      fi
      case "$_k" in
        odb-hub) echo "  · 옛 꼴 바꾸기: odb-hub — 토큰이 주소 쿼리(?token=)에 있다(접속 · 프록시 로그에 남는다) — 재프로비저닝이 Authorization 헤더로 옮긴다(HWAXMcpGateway HG-02)" ;;
        *)       echo "  · 옛 항목 걷어내기: $_k — 게이트웨이가 더는 등재하지 않는 항목이 config 에 남아 가짜 DOWN 을 낸다" ;;
      esac
      MISSING="${MISSING:+$MISSING }${_k}_stale"
    done
  fi
  # ste 사용자 위임 — 게이트웨이 config 에 없거나 시크릿이 infra/.env 와 다르면 재프로비저닝(docs/ste-cae00 D-30).
  # 키(ste)는 있으니 calc_missing 이 못 잡는다. 위임이 한 번 빠지면(예: heax 토큰 자동 발급 실패로 옛 provision 이 통째로 생략)
  # 게이트웨이가 ste 를 토큰 없이 불러 REST 가 401 인 채 남았다 — 도구는 "Error executing tool …", 점검은 전부 초록.
  if [ "${STE_ROUTED:-0}" = 1 ] && [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ] && [ -n "${STE_SSO_SECRET:-}" ]; then
    _ste_deleg="$(STE_SSO_SECRET="$STE_SSO_SECRET" GATEWAY_CONFIG="$GW_DIR/gateway_config.json" \
                  python3 "$SELF_REPO/infra/scripts/ste-gateway-check.py" deleg --no-verify --json 2>/dev/null \
                  | python3 -c 'import json,sys;print(json.load(sys.stdin).get("state",""))' 2>/dev/null)"
    case "$_ste_deleg" in
      missing) echo "  · 사용자 위임 드리프트: ste — 게이트웨이 설정에 위임이 없다(토큰 없이 부르고 있다)"; MISSING="${MISSING:+$MISSING }ste" ;;
      stale)   echo "  · 사용자 위임 드리프트: ste — 게이트웨이가 쥔 시크릿이 infra/.env 와 다르다"; MISSING="${MISSING:+$MISSING }ste" ;;
    esac
  fi
  # 한 키를 두 번 적은 PER_USER_SSO_APPS — 먼저 적힌 쌍만 쓴다(_sso_generic_pairs). 방아쇠로 삼지 않고 알리기만 한다: 앞 쌍에 비밀이
  # 없으면 위임이 안 만들어지고 재프로비저닝도 안 돌아, 조용하면 '적었는데 왜 안 켜지나' 를 로그에서 찾을 수 없다. 키만 찍는다 —
  # 쌍점 뒤는 비밀을 잘못 적은 것일 수 있다(docs/change-request-8-10 D-10 #8).
  for _k in $(_sso_generic_pairs dups); do
    bad "사람별 위임 $_k: PER_USER_SSO_APPS 에 두 번 적혔다 — 먼저 적힌 쌍만 쓴다(뒤 쌍의 비밀·주소는 보지 않는다). HWAXMcpGateway/provision.env 에서 한 쌍만 남긴다"
  done
  if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
    for _k in $(_sso_deleg_drift "$GW_DIR/gateway_config.json"); do
      case "$_k" in
        *_sso_nourl) bad "사람별 위임 ${_k%_sso_nourl}: 비밀은 있는데 위임 주소가 없어 게이트웨이가 만들지 못한다 — HWAXMcpGateway/provision.env 에 그 앱의 <접두>_SSO_URL 을 적는다(PER_USER_SSO_APPS 의 접두)"
                     continue ;;
        # 끄기의 사유와 되돌아가는 곳은 앱마다 다르다. RA·TestScope 의 비밀은 infra/.env 에 있고 끄면 '토큰 등록' 으로 돌아간다. 일반 앱의
        # 비밀은 게이트웨이 provision.env 에 있고, 포털 등록 토큰 길이 없어 끄면 서비스 계정으로 나간다 — 한 문구로 묶으면 일반 앱을 끈
        # 사람이 없는 값을 infra/.env 에서 찾고, 사람별 호출이 서비스 계정으로 바뀐 것을 모른다.
        *_sso_off)
          case "${_k%_sso_off}" in
            reportarchive|testscope) echo "  · 사람별 위임 끄기: ${_k%_sso_off} — infra/.env 의 비밀이 비었는데 게이트웨이는 아직 위임으로 부른다(토큰 등록으로 되돌린다)" ;;
            *) echo "  · 사람별 위임 끄기: ${_k%_sso_off} — HWAXMcpGateway/provision.env 에서 그 앱의 비밀을 비웠거나 PER_USER_SSO_APPS 에서 뺐는데 게이트웨이는 아직 위임으로 부른다(일반 앱은 사람별 호출이 서비스 계정으로 되돌아간다)" ;;
          esac ;;
        # DynaForge 위임은 일반 순회 밖이라 손잡이 이름이 따로다 — 아래 일반 문구로 알리면 사람이 PER_USER_SSO_APPS 에서 접두를 찾는다.
        kooremapper_mcp_sso_plat) echo "  · 사람별 위임 plat 전달 드리프트: kooremapper_mcp — HWAXMcpGateway/provision.env 의 KOORM_SEND_PLAT 과 게이트웨이 설정(send_plat)이 다르다(재프로비저닝으로 맞춘다)" ;;
        *_sso_plat) echo "  · 사람별 위임 plat 전달 드리프트: ${_k%_sso_plat} — HWAXMcpGateway/provision.env 의 그 앱 <접두>_SEND_PLAT 과 게이트웨이 설정(send_plat)이 다르다(재프로비저닝으로 맞춘다)" ;;
        *_sso_client) echo "  · 사람별 위임 클라이언트 이름 드리프트: ${_k%_sso_client} — HWAXMcpGateway/provision.env 의 그 앱 <접두>_SSO_CLIENT(비면 gateway)와 게이트웨이 설정(client)이 다르다(재프로비저닝으로 맞춘다)" ;;
        *) echo "  · 사람별 위임 드리프트: ${_k%_sso} — 게이트웨이 설정에 위임이 없거나 비밀이 infra/.env 와 다르다(일반 앱은 provision.env 의 비밀·주소)" ;;
      esac
      MISSING="${MISSING:+$MISSING }$_k"
    done
  fi
  # 도는·줄 선 심의가 있으면 이번 실행에서는 재프로비저닝하지 않는다 — 재프로비저닝은 게이트웨이·에이전트서버 재기동까지가 한 벌이고
  # (토큰이 두 설정 파일에 같이 적힌다), 그 재기동이 몇 시간 돈 패널과 줄 선 심의를 말없이 지운다. config 만 고치고 재기동을 빼면
  # 떠 있는 프로세스와 파일이 갈린다 — 통째로 미루고 ○ 로 남긴다. 다음 실행이 같은 어긋남을 다시 본다.
  _reprov_deferred=""
  if [ -n "$MISSING" ] && _dbusy="$(hwax_delib_busy http://127.0.0.1:9009/health)"; then
    hwax_skip "게이트웨이 재프로비저닝 건너뜀" "심의 ${_dbusy% *}건 진행 중, ${_dbusy#* }건 대기 — 고칠 것($MISSING)은 게이트웨이·에이전트서버를 재기동해야 반영되는데 재기동하면 심의가 전부 끊긴다" "심의가 끝난 뒤 update-all 을 다시 돌린다 · 지금 강행하려면 AGENT_RESTART_FORCE=1 을 주고 재실행"
    _reprov_deferred="$MISSING"; MISSING=""
  fi
  # 재프로비저닝은 게이트웨이 재기동까지가 한 벌이다 — 받은 게이트웨이 판이 SDK 2.x 를 고정하는데 전용 venv 가 서지 않으면 내린 게이트웨이를 다시 못
  # 띄운다(§4 가 심의 때문에 재기동을 미뤘다가 그 사이 심의가 끝난 실행 등). provision 앞에서 맞추고(지어야 하면 짓는다), 못 하면 통째로 미룬다 —
  # config 만 고치고 재기동을 빼면 떠 있는 프로세스와 파일이 갈린다(위 심의 미룸과 같은 까닭). 실패라 ✗ 다(○ 가 아니다).
  if [ -n "$MISSING" ] && command -v hwax_gw_venv_ensure >/dev/null 2>&1 && ! hwax_gw_venv_ensure "${GW_DIR:-}"; then
    _gwv_note="$(hwax_gw_venv_note_take)" || _gwv_note="위 ✗ 줄"
    fail "게이트웨이 재프로비저닝을 이번 실행에서 하지 않았다($MISSING) — 게이트웨이 재기동이 한 벌인데 전용 venv 가 서지 않았다: $_gwv_note"
    _reprov_deferred="$MISSING"; MISSING=""
  fi
  if [ -n "$MISSING" ]; then
    echo "  · config에 없거나 주소가 어긋난 백엔드: $MISSING → 재프로비저닝"
    if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/provision-config.sh" ]; then
      # provision.env 는 `. ` 로 소싱만 하므로(export 아님) 자식 프로세스가 못 본다.
      # 그래서 여기서 하나하나 명시해 넘긴다 — ODB_HUB_* 를 빠뜨려서 cae00 에서
      # ODB_HUB_TOKEN 이 설정돼 있는데도 provision 이 '미설정'으로 건너뛰었다(실측).
      # ⚠ 대입어 사슬 **안에** 주석을 두지 않는다 — 백틱 주석(`# …`)은 bash 파서가 명령어 자리로 잡아, 그 뒤의 대입어가
      #   명령 이름이 되어 `RA_MCP_URL=…: No such file or directory`(rc 127) 로 끝난다. 그 모양으로 2026-09-22 부터 이
      #   호출이 **한 번도 실행되지 않았고** 아래 STILL 재검증은 키 존재만 봐 '✓ 재프로비저닝 완료' 를 찍었다(3라운드 검토).
      #   주석은 여기 위에, 대입어는 붙여서, 명령은 마지막에. rc 도 본다.
      #   · RA_MCP_URL — RA 가 원격이면(1e) 이 값이 없을 때 provision 이 127.0.0.1:3002 기본값으로 덮는다.
      #   · ARP_TOKEN — ARP MCP 서비스 토큰(provision.env). 빠뜨리면 토큰을 적어도 arp 가 등재되지 않는데 위 calc_missing 은 기대해, 매 실행 재프로비저닝이 헛돈다.
      #   · STE_SSO_SECRET/STE_*_URL — 없으면 per_user_sso["ste"] 가 안 생겨 ste 도구 호출이 서비스 계정으로 나간다(잡 소유자가 한 명으로 뭉침).
      #   · RA_SSO_* — RA 사람별 위임(docs/sso-delegation). 비면 provision 이 직전 config 를 이어받는다.
      #   · STEPFORGE_SSO_* — StepForge 단언 쓰기(docs/core-link SRC-15). 비면 provision 이 직전 config 를 이어받는다.
      #   · TESTSCOPE_MCP_URL — TestScope 백엔드 주소(provision.env 에서 읽은 값).
      #   · SMARTTWIN_MCP_URL — SmartTwinMCP 주소(provision.env 에서 읽은 값). 빠뜨리면 게이트웨이가 직전 config 의 기본 주소를 이어받지 않아 백엔드를 뺀다.
      #   · TESTSCOPE_SSO_* — TestScope 사람별 위임(RA 와 같은 두 갈래). 비면 토큰 등록 그대로, provision 이 직전 config 를 이어받는다.
      #   · PER_USER_SSO_OFF — 비밀이 빈 RA·TestScope. provision 의 이어받기는 비밀을 못 읽은 실행용이라, 이것 없이는 infra/.env 에서
      #     비밀을 비워도 위임이 남아 포털 화면('토큰 등록')과 게이트웨이가 어긋났다. 여기서는 infra/.env 를 읽었으니 빈 값이 곧 '끔' 이다.
      #   · PER_USER_SSO_APPS 와 그 접두들의 <접두>_SSO_SECRET·_SSO_URL — 일반 앱의 사람별 위임(위 _sso_generic_names). 이름이 박스마다
      #     달라 대입어로 못 적는다 — 서브셸 안에서 export 표지만 붙인다(값을 argv 에 싣지 않는다 — ps 에 보인다). `export` 뒤에는 언제나
      #     PER_USER_SSO_APPS 가 온다 — 인자 없는 export 는 환경 전체(비밀 포함)를 이 로그에 찍는다. 목록에 남기고 비밀만 비운 앱은
      #     RA·TestScope 처럼 PER_USER_SSO_OFF 에 더한다. 목록에서 **뺀** 앱(_sso_generic_unlisted — 순회가 쓴 표지가 붙은 채 남은
      #     위임)의 이름도 더한다 — 게이트웨이는 이름이 와야 끈다(목록이 비었다고 스스로 지우지 않는다).
      #   · KOORM_SEND_PLAT — DynaForge(kooremapper_mcp) 위임의 plat 전달(게이트웨이 c9c3419). 그 위임은 위 순회 밖이라 <접두>_SEND_PLAT 을
      #     받지 않는다. 게이트웨이는 **적혀 있을 때만** 그 값으로 정한다(빈 값도 끔 · 안 적으면 직전 config) — 대입어 사슬에 `${…:-}` 로
      #     넣으면 안 적은 박스가 빈 값(끔)으로 넘어간다. 그래서 export 표지만 붙인다(안 적었으면 아무것도 넘어가지 않는다). 이것이 없던
      #     동안은 자동 복구(repair_mcp — set -a 로 소싱)만 그 값을 실어, 마지막에 돈 길에 따라 결과가 달랐다.
      _sso_off="$([ -n "${RA_SSO_SECRET:-}" ] || printf 'reportarchive ')$([ -n "${TESTSCOPE_SSO_SECRET:-}" ] || printf 'testscope')"
      _sso_off="$_sso_off$(while read -r _gk _gp; do _gv="${_gp:+${_gp}_SSO_SECRET}"; if [ -n "$_gv" ] && [ -z "${!_gv:-}" ]; then printf ' %s' "$_gk"; fi; done <<<"$(_sso_generic_pairs)")"
      _sso_off="$_sso_off$(for _gk in $(_sso_generic_unlisted "$GW_DIR/gateway_config.json"); do printf ' %s' "$_gk"; done)"
      if ( cd "$GW_DIR" && export PER_USER_SSO_APPS KOORM_SEND_PLAT $(_sso_generic_names) && RAT_TOKEN="${RAT_TOKEN:-}" HEAX_MCP_TOKEN="${HEAX_MCP_TOKEN:-}" \
          HEAX_MCP_SERVERS_URL="${HEAX_MCP_SERVERS_URL:-}" HEAX_MCP_BASE="${HEAX_MCP_BASE:-}" \
          ODB_HUB_TOKEN="${ODB_HUB_TOKEN:-}" ODB_HUB_BASE="${ODB_HUB_BASE:-}" \
          ARP_BASE="${ARP_BASE:-}" ARP_TOKEN="${ARP_TOKEN:-}" \
          RA_MCP_URL="${RA_MCP_URL:-}" RA_WORKSPACE_SLUG="${RA_WORKSPACE_SLUG:-}" \
          STE_SSO_SECRET="${STE_SSO_SECRET:-}" STE_MCP_URL="${STE_MCP_URL:-}" \
          STE_SSO_URL="${STE_SSO_URL:-}" STEPFORGE_SSO_SECRET="${STEPFORGE_SSO_SECRET:-}" STEPFORGE_SSO_URL="${STEPFORGE_SSO_URL:-}" \
          RA_SSO_SECRET="${RA_SSO_SECRET:-}" RA_SSO_URL="${RA_SSO_URL:-}" \
          TESTSCOPE_SSO_SECRET="${TESTSCOPE_SSO_SECRET:-}" TESTSCOPE_SSO_URL="${TESTSCOPE_SSO_URL:-}" \
          TESTSCOPE_MCP_URL="${TESTSCOPE_MCP_URL:-}" SMARTTWIN_MCP_URL="${SMARTTWIN_MCP_URL:-}" PER_USER_SSO_OFF="${_sso_off:-}" \
          bash provision-config.sh --force ); then
        _prov_ok=1
      else
        _rc=$?; _prov_ok=0     # 대입 뒤의 $? 는 0 이다 — rc 는 else 첫 명령으로 받아 둔다(4라운드: 매번 '(rc 0)' 으로 찍혔다)
        fail "재프로비저닝(provision-config.sh --force) 자체가 실패했다(rc $_rc) — config 는 옛 값 그대로다. 위 provision 출력을 보라"
      fi
      if [ "$_prov_ok" = 1 ]; then
        "$SVC" down mcp-gateway agent-server 2>/dev/null
        "$SVC" up mcp-gateway agent-server
      else
        echo "  · provision 이 실패해 게이트웨이·에이전트서버는 다시 띄우지 않는다 — 옛 config 로 튕겨 봐야 챗 도구 공백만 생긴다"
      fi

      # 재검증 ① 게이트웨이-에이전트 토큰 정합(레포 배치가 어긋나면 agent가 옛 토큰으로 남는다)
      gwtok="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["_gateway"]["token"])' \
               "$GW_DIR/gateway_config.json" 2>/dev/null)"
      agtok="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["gateway"]["headers"]["Authorization"].split()[-1])' \
               "${AGENT_DIR:-/nonexistent}/mcp_servers.json" 2>/dev/null)"
      if [ -n "$gwtok" ] && [ "$gwtok" = "$agtok" ]; then ok "게이트웨이·에이전트 토큰 정합"
      else bad "게이트웨이·에이전트 토큰 불일치 — $AGENT_DIR/mcp_servers.json 확인(챗이 도구를 못 받는다)"; fi

      # 재검증 ② 재프로비저닝으로 실제 해소됐는지 — 남아 있으면 민팅 실패 등(provision 출력 확인)
      sleep 2; H="$(gw_health)"
      if [ -n "$H" ] && json_ok "$H"; then
        STILL="$(calc_missing "$H")"
        # knox-bridge 는 위에서 이미 ✗ 로 알렸다 — 재프로비저닝이 만들 수 없는 키를 '재프로비저닝 후에도 누락' 으로 다시 세지 않는다.
        STILL="$(for _k in $STILL; do [ "$_k" = knox-bridge ] || printf '%s ' "$_k"; done)"
        STILL="${STILL% }"
        # RA 드리프트는 calc_missing 이 못 본다(키는 있다) — 재프로비저닝 뒤에도 config 의 RA 호스트가 옛 것이면 여기서 잡는다.
        if [ -n "${RA_HOST:-}" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
          _ra_after="$(python3 -c 'import json,sys;from urllib.parse import urlparse;d=json.load(open(sys.argv[1]));print(urlparse(((d.get("reportarchive") or {}).get("url") or "")).hostname or "")' "$GW_DIR/gateway_config.json" 2>/dev/null)"
          [ -n "$_ra_after" ] && [ "$_ra_after" != "$(printf '%s' "$RA_HOST" | tr 'A-Z' 'a-z')" ] && STILL="${STILL:+$STILL }reportarchive(주소 $_ra_after ≠ RA_HOST)"
        fi
        # ARP 토큰도 calc_missing 이 못 본다(키는 있다) — 재프로비저닝 뒤에도 안 실렸으면 게이트웨이가 ARP_TOKEN 을 모르는 옛 판이다.
        if [ -n "${ARP_TOKEN:-}" ] && [ -n "${ARP_BASE:-}" ] && _arp_token_drift "$GW_DIR/gateway_config.json"; then
          STILL="${STILL:+$STILL }arp(토큰 미반영 — 게이트웨이 리포가 ARP_TOKEN 을 싣는 판인지 보라)"
        fi
        if [ "${MXWP_UP:-0}" = 1 ] && _mxwp_token_drift "$GW_DIR/gateway_config.json"; then
          STILL="${STILL:+$STILL }mx-white-paper(서비스 토큰이 여전히 401 — provision 출력의 mxwp 발급 줄을 보라)"
        fi
        # 걷어낼 옛 항목도 calc_missing 이 못 본다(키가 **남은** 것이라) — 재프로비저닝 뒤에도 남았으면 말한다. 조용하면 매 실행 헛돈다.
        for _k in $(_gw_stale "$GW_DIR/gateway_config.json" "$GW_DIR/provision-config.sh"); do
          case "$_k" in
            arp-keep) ;;
            odb-hub)  STILL="${STILL:+$STILL }odb-hub(토큰이 아직 주소 쿼리에 있다)" ;;
            *)        STILL="${STILL:+$STILL }$_k(옛 항목이 남았다)" ;;
          esac
        done
        # 사람별 위임도 calc_missing 이 못 본다 — 재프로비저닝 뒤에도 어긋나 있으면 여기서 잡는다.
        _sso_left="$(_sso_deleg_drift "$GW_DIR/gateway_config.json")"
        # 주소가 없어 만들지 못하는 일반 앱(…_sso_nourl)은 위에서 이미 알렸다 — 재프로비저닝이 고칠 수 없는 것을 '누락' 으로 다시 세지 않는다.
        _sso_left="$(for _k in $_sso_left; do case "$_k" in *_sso_nourl) ;; *) printf '%s ' "$_k" ;; esac; done)"; _sso_left="${_sso_left% }"
        [ -n "$_sso_left" ] && STILL="${STILL:+$STILL }$_sso_left"
        if [ -n "${STEPFORGE_SSO_SECRET:-}" ] && ! _sf_rest_sso_ok "$GW_DIR/gateway_config.json"; then
          STILL="${STILL:+$STILL }step_forge_rest_sso(게이트웨이 리포가 rest_sso 를 쓰는 판인지 보라)"
        fi
        if [ "${_prov_ok:-1}" != 1 ]; then echo "  · provision 실패는 위 ✗ 하나로 계상한다 — 재검증은 참고만: ${STILL:-없음}"
        elif [ -z "$STILL" ]; then ok "재프로비저닝으로 백엔드 정합 완료"
        else fail "재프로비저닝 후에도 누락/어긋남: $STILL (mxwp 토큰 민팅 실패 등 — 위 provision 출력 확인)"; fi
        if [ -n "$DRIFT" ]; then
          _left="$(python3 "$GW_DIR/provision_urls.py" drift "$GW_DIR/gateway_config.json" "$(dirname "$GW_DIR")" 2>/dev/null || true)"
          [ -z "$_left" ] && ok "주소 드리프트 해소" \
            || bad "재프로비저닝 후에도 주소 드리프트: $(printf '%s' "$_left" | cut -f1 | xargs) — provision.env 의 *_MCP_URL 이 옛 주소를 박고 있지 않은지 확인"
        fi
      fi
    else
      bad "HWAXMcpGateway 레포/provision-config.sh 없음 — 재프로비저닝 불가"
    fi
  else
    if [ "${KNOX_MISSING:-0}" != 1 ] && [ -z "${_reprov_deferred:-}" ]; then ok "config 정합 (빠진 백엔드 없음)"; fi
  fi

  # 등록됐지만 죽어 있는(false) 백엔드 → 해당 서비스만 지정 기동(전 스택 무인자 up 금지 —
  # hands-off RA·vllm 등 의도적으로 내려둔 것을 되살리지 않기 위함). 게이트웨이는 60s 내 자동 재편입.
  DOWN="$(H="$H" python3 -c 'import json,os;h=json.loads(os.environ["H"]);print(" ".join(sorted(k for k,v in (h.get("backends") or {}).items() if not v)))' 2>/dev/null)"
  # 외부 연결 플랫폼(게이트웨이 /health 의 conn_platforms 가운데 붙어 있는 것 — 포털 박스 권한표의 connect:)은 다른 조직의 서버다. 여기서 띄울
  # 것이 없으니 복구 대상에 넣지 않고 그쪽 서버 상태로 알린다(HWAXPortal docs/ext-connect PX2). collision 같은 사유의 키는 선언이 아닌 진짜
  # 백엔드라 아래 갈래를 그대로 탄다.
  CONN_UP=" $(H="$H" python3 -c 'import json,os;c=json.loads(os.environ["H"]).get("conn_platforms");print(" ".join(sorted(k for k,v in (c if isinstance(c,dict) else {}).items() if v in ("ok","down"))))' 2>/dev/null) "
  if [ -n "$DOWN" ]; then
    UP_SVCS=""
    for b in $DOWN; do
      case "$CONN_UP" in
        *" $b "*) bad "외부 연결 플랫폼 $b — 그쪽 서버 상태(게이트웨이가 못 붙는다 · 여기서 살리지 않는다 — 그쪽 담당과 확인, 상태는 게이트웨이 /health 의 conn_platforms)"
                  continue ;;
      esac
      case "$b" in
        # signalforge-mcp 는 웹(:18000)이 아니라 **SignalForge postgres(:5432)에 직결**한다
        # (mcp-server/db.py: postgresql+asyncpg://…/signalforge). 그 postgres 를 띄우는 건
        # signalforge 서비스의 scripts/up.sh 다. MCP 만 띄우면 FastMCP 는 응답하고 health 도
        # 통과하는데 도구 호출은 전량 DB 오류가 된다 — mxwp 와 같은 '초록인데 안 되는' 모양.
        signalforge)    UP_SVCS="$UP_SVCS signalforge signalforge-mcp" ;;
        # ⚠ mxwp-mcp 만 띄우면 안 된다. 브리지는 instance://mxwp_api 안에서 :8800 으로
        #   포워딩할 뿐이라, API 가 죽어 있어도 브리지는 뜨고 health(406)도 통과한다 —
        #   '초록인데 도구는 안 나오는' 상태가 된다. API(:8800)를 함께 띄운다.
        #   tier 가 다르므로(10 vs 15) services.py 가 API → 브리지 순서로 세운다.
        mx-white-paper)
          # 그리고 API 를 되살리려면 **껍데기 인스턴스를 먼저 내려야 한다.** MXWhitePaper
          # start.sh 는 인스턴스 존재만 보고 'mxwp_api already running' 으로 건너뛰는데,
          # 안의 uvicorn 이 죽은 경우가 실제로 있다(2026-09-02: appinit 만 남아 있었고
          # 그대로 up 하면 120초 기다리다 FAIL 했다). 살아 있는데 불건강하면 재활용이 맞다.
          # ⚠ 이 스크립트는 _common.sh 를 source 하지 않는다(36행) — $APPTAINER 를 쓰면
          #   set -u 에서 unbound variable 로 죽는다. 280행처럼 여기서 직접 잡는다.
          _appt="$(ls "$SELF_REPO"/infra/apptainer/bin-*/usr/bin/apptainer 2>/dev/null | tail -1)"
          [ -x "$_appt" ] || _appt="$(command -v apptainer || true)"
          if [ -n "$_appt" ] \
             && [ "$(http_code http://127.0.0.1:8800/api/v1/healthz 3)" != "200" ] \
             && { _il2="$("$_appt" instance list 2>/dev/null || true)"; \
                  case $'\n'"$(printf '%s\n' "$_il2" | awk 'NR>1{print $1}')"$'\n' in \
                    *$'\n'mxwp_api$'\n'*) true ;; *) false ;; esac; }; then
            echo "  · mxwp_api 인스턴스는 있는데 API 가 응답 없음 — 껍데기 인스턴스를 먼저 내린다"
            "$_appt" instance stop mxwp_api >/dev/null 2>&1 || true
            sleep 2
          fi
          UP_SVCS="$UP_SVCS mx-white-paper mxwp-mcp" ;;
        # reportarchive-mcp(:3002)는 RA 백엔드(:3000)로 요청을 넘긴다(mcp_server/server.py
        # REPORTARCHIVE_API_BASE). 그런데 **RA 는 hands-off** 라 자동 기동하지 않는다 —
        # 이 블록이 무인자 up 을 금지하는 이유가 바로 RA·vllm 을 되살리지 않기 위함이다.
        # 대신 MCP 만 띄우고 끝내지 않고, 백엔드가 죽어 있으면 크게 말한다. 안 그러면
        # ':3002 초록 + 호출 전량 실패' 로 끝나고 원인이 안 보인다.
        reportarchive)
          if [ -n "${RA_HOST:-}" ]; then
            # RA 는 다른 서버쌍에서 돈다(1e) — 여기서 띄울 것이 없다(RA 요청서 §3-6). 도달성만 판정해 크게 말한다.
            # 운영자가 RA_HOST 로 "RA 는 저기 있다" 고 선언한 박스다 — 게이트웨이가 못 붙으면 챗의 RA 도구가 전량 죽는다.
            # ste MCP(15812)와 같은 등급으로 **fail** 이다(⚠ 로 두면 '✓ 전체 최신화 완료' 로 끝난다 — 2라운드 검토).
            if [ "$(http_code "http://$RA_HOST:${RA_PORT:-3000}/api/health" 4)" != "200" ]; then
              fail "ReportArchive(원격 $RA_HOST:${RA_PORT:-3000}) /api/health 불통 — 방화벽(:${RA_PORT:-3000}·:${RA_MCP_PORT:-3002})·RA 서버 상태를 RA 담당과 확인"
            else
              fail "RA 백엔드(원격)는 살았는데 게이트웨이가 MCP(:${RA_MCP_PORT:-3002})에 못 붙는다 — RA 서버의 MCP 프로세스·방화벽 :${RA_MCP_PORT:-3002}·provision.env 의 RA_MCP_URL"
            fi
          else
            if [ "$(http_code http://127.0.0.1:3000/api/health 3)" != "200" ]; then
              bad "ReportArchive 백엔드(:3000)가 죽어 있다 — reportarchive-mcp 를 띄워도 호출은 전량 실패한다."
              echo "      RA 는 hands-off 라 자동 기동하지 않는다. 살리려면: $SVC up report-archive"
            fi
            UP_SVCS="$UP_SVCS reportarchive-mcp"
          fi ;;
        # STC MCP(:5012)는 services.yaml 밖이다 — systemd 데몬으로 상시 기동하며
        # dashboard-backend(:5010)를 Wants 한다. 여기서 sudo systemctl 을 부르지 않는다.
        # 할 일을 사람이 바로 알 수 있게 남긴다(전엔 '매핑된 서비스 없음' 만 찍혔다).
        smart-twin-cluster)
          bad "STC MCP(:5012) 다운 — services.yaml 밖(systemd 데몬)이라 여기서 못 살린다."
          echo "      확인: systemctl status mcp-slurm  (없으면 KooSlurmInstallAutomationRefactory/"
          echo "            dashboard/mcp_slurm 의 install_offline.sh · mcp-slurm.service.example 참조)"
          echo "      수동: cd <repo>/dashboard/mcp_slurm && SLURM_MCP_BACKEND=http://127.0.0.1:5010 ./venv/bin/python server.py" ;;
        ai-data-hub)    UP_SVCS="$UP_SVCS ai-data-hub" ;;
        packageforge)
          if [ "${PACKAGEFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS packageforge"; fi ;;
        interconnectforge)
          if [ "${INTERCONNECTFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS interconnectforge"; fi ;;
        thermalforge)
          if [ "${THERMALFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS thermalforge"; fi ;;
        magneticsforge)
          if [ "${MAGNETICSFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS magneticsforge"; fi ;;
        dropforge)
          if [ "${DROPFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS dropforge"; fi ;;
        pcbforge)
          if [ "${PCBFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS pcbforge"; fi ;;
        batteryforge)
          if [ "${BATTERYFORGE_EXPECTED:-0}" = 1 ]; then UP_SVCS="$UP_SVCS batteryforge"; fi ;;
        # 심의 MCP(:9009/mcp)는 agent-server 에 내장이다 — 이 백엔드가 죽었다는 건 에이전트 서버가 죽은 것.
        # 살리지 않으면 MCP 클라이언트에서 심의를 시작할 진입점이 도구 목록에서 통째로 사라진다.
        hwax-deliberation) UP_SVCS="$UP_SVCS agent-server" ;;
        # heax-<slug> 는 '앱 하나'가 죽은 것이다. 여기서 heax-hub 통기동으로 접으면 안 된다 —
        # 허브가 살아 있으면 services.py 가 'already-up' 으로 돌려보내 아무것도 안 하고,
        # 화면엔 '✓ heax-hub already-up' 이 찍혀 복구된 것처럼 보인다(무동작을 복구로 표시).
        # 앱 단위 조치를 직접 부른다. 스크립트가 없으면 할 일을 사람이 알 수 있게 남긴다.
        # DynaForge MCP 는 **프록시**다 — heax 앱이 :8701(KooRemapper mcp_server)로 넘긴다.
        # 앱만 재배포하면 프록시는 살아나고 업스트림은 그대로라 '도구는 뜨는데 호출은 실패'가
        # 된다(update-all 자신이 §6에서 그 모양을 설명하고 있다). 업스트림을 함께 띄운다 —
        # kooremapper start.sh 가 :8700 과 :8701 을 같이 세운다. 아래 heax-* 보다 먼저 온다.
        heax-kooremapper_mcp)
          # 멈춰 둔 되돌림 사본(KOORM_LOCAL_PARKED)이면 이 박스의 업스트림을 띄우지 않는다 — services.yaml 의 unless_env 가 up 도 막지만, 띄운다고
          #   말하고 건너뛰면 말이 어긋난다. 앱 재배포(프록시)는 그대로 한다 — 그 앱이 다른 서버를 가리키면 그것으로 살아난다.
          if hwax_koorm_parked "$SELF_REPO"; then
            echo "  · DynaForge 업스트림은 이 박스에서 멈춰 둔 되돌림 사본이다(infra/.env 의 KOORM_LOCAL_PARKED) — 이 박스의 kooremapper 를 띄우지 않는다"
          elif [ "$(http_code http://127.0.0.1:8701/mcp 3)" = "000" ]; then
            echo "  · DynaForge 업스트림(:8701)이 죽었다 — kooremapper 를 함께 띄운다"
            UP_SVCS="$UP_SVCS kooremapper"
          fi
          _rd="${HEAX_DIR:-}/deploy/apptainer/redeploy-app.sh"
          if [ -x "$_rd" ]; then
            echo "  · heax 앱 kooremapper_mcp 다운 → redeploy-app.sh kooremapper-mcp"
            bash "$_rd" kooremapper-mcp 2>&1 | tail -3 | sed 's/^/      /' \
              || bad "heax 앱 kooremapper_mcp 재배포 실패 — 수동 확인 필요"
          else
            bad "heax 앱 kooremapper_mcp 다운 — redeploy-app.sh 없음($_rd)."
          fi ;;
        heax-*)
          _slug="${b#heax-}"
          _rd="${HEAX_DIR:-}/deploy/apptainer/redeploy-app.sh"
          # redeploy-app.sh 는 integrations/ 아래 폴더 이름을 그대로 받는다 — 대개 하이픈(doc-forge · hwax-risk)이지만 step_forge 는 밑줄이라
          # 일괄 치환(_ → -)이면 StepForge 만 'integrations/step-forge 없음' 으로 못 살렸다(10-25 cae00 업데이트 점검). 있는 쪽을 고른다.
          _rdir="$_slug"; [ -d "${HEAX_DIR:-}/integrations/$_rdir" ] || _rdir="$(echo "$_slug" | tr '_' '-')"
          if [ -x "$_rd" ]; then
            echo "  · heax 앱 $_slug 다운 → redeploy-app.sh $_rdir"
            bash "$_rd" "$_rdir" 2>&1 | tail -3 | sed 's/^/      /' \
              || bad "heax 앱 $_slug 재배포 실패 — 수동 확인 필요"
          else
            bad "heax 앱 $_slug 다운 — redeploy-app.sh 없음($_rd). 허브 통기동으로는 안 살아난다."
          fi ;;
        # 복구 수단이 없는 다운도 경고로 센다 — echo 한 줄이면 끝 요약에 안 남아 지나친다(5차 요청 §5, 종료코드는 그대로).
        *) bad "다운 백엔드 $b — 매핑된 서비스 없음(수동 확인)" ;;
      esac
    done
    UP_SVCS="$(echo "$UP_SVCS" | xargs -n1 2>/dev/null | sort -u | xargs || true)"
    if [ -n "$UP_SVCS" ]; then
      echo "  · 등록됐지만 다운: $DOWN → 기동: $UP_SVCS (게이트웨이는 60s 내 자동 재편입)"
      "$SVC" up $UP_SVCS
    fi
    # 서비스를 띄운 뒤에도 **게이트웨이가 아는 주소**에 아무것도 없으면, 서비스가 아니라 주소가
    # 틀린 것이다. 재기동을 반복해도 안 고쳐진다 — 그 사실을 사람이 볼 자리에 남긴다.
    # (형제 .env 가 포트를 선언하는 백엔드는 위 드리프트 판정이 이미 자동으로 고쳤다.)
    if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
      for b in $DOWN; do
        _u="$(python3 -c 'import json,sys;print((json.load(open(sys.argv[1])).get(sys.argv[2]) or {}).get("url") or "")' \
               "$GW_DIR/gateway_config.json" "$b" 2>/dev/null)"
        [ -n "$_u" ] || continue
        if [ "$(http_code "$_u" 3)" = "000" ]; then
          bad "$b: 게이트웨이 설정 주소 $_u 에 아무것도 없다(연결 실패) — 서비스가 다른 포트에 떠 있으면 재기동으로는 안 고쳐진다. 게이트웨이 provision.env 에 이 백엔드의 *_MCP_URL 을 명시하고 provision-config.sh --force"
        fi
      done
    fi
  fi
fi

# ── 5b) 상시 상태판(Gatus) — infra/.env 의 STATUS_BOARD 한 줄로 켠다(docs/improvement-1015/status-board.md) ──
# 켜져 있으면(services.py 판정 — 매니페스트 항목이 if_env: STATUS_BOARD) ① 설정을 매번 다시 만든다(gen-status-config.py — 이 박스가 다루는
#   서비스의 리스너 전부 · 게이트웨이 백엔드 이름 · 경보) ② update-sites 로 띄운다. 지문(services.yaml fp)에 생성 설정이 들어 있어 ①이 바꾼
#   것이 있을 때만 다시 뜬다 — 그래서 ①이 ② 앞이다. §5 뒤인 까닭 — 재프로비저닝을 마친 게이트웨이의 백엔드 이름을 싣고, 지켜보는 서비스가
#   §2·§4·§5 에서 다시 뜬 뒤에 상태판이 다시 뜬다.
# 꺼져 있으면 ○ 를 남기고, 그 포트에 상태판(gatus)이 떠 있으면 내린다 — 켰다 끈 박스에서 경보 메일이 계속 나가지 않게.
# 판정 — 설정을 못 만들었거나(손잡이 값이 틀렸다) 띄우지 못했으면 ✗(켠 기능이 안 돈다 — 경보 없이 초록이면 안 된다). STATUS_ALERT_TO 는
#   있는데 메일을 못 꾸렸으면 ⚠(화면은 돈다).
_sb_en=0; "$SVC" enabled status-board >/dev/null 2>&1 || _sb_en=$?
_sb_port="$(_envfile_value "$SELF_REPO/infra/.env" STATUS_BOARD_PORT)"; _sb_port="${_sb_port:-8740}"
if [ "$_sb_en" = 0 ]; then
  hr "5b) 상시 상태판 (STATUS_BOARD → 설정 생성 · 기동)"
  case "$(_envfile_value "$SELF_REPO/infra/.env" STATUS_BOARD | tr 'A-Z' 'a-z')" in
    0|false|off|no) bad "infra/.env 의 STATUS_BOARD 값이 '끔' 처럼 보이지만 켜짐으로 읽힌다(값이 있으면 켠다 — if_env). 끄려면 그 줄을 지운다" ;;
  esac
  _sb_py="$SELF_REPO/backend/.venv/bin/python"; [ -x "$_sb_py" ] || _sb_py="python3"
  _sb_rc=0; _sb_out="$("$_sb_py" "$SELF_REPO/infra/scripts/gen-status-config.py" 2>&1)" || _sb_rc=$?
  HWAX_BOARD_PAUSED=0      # 일반 생성은 1b2 의 경보 멈춤을 늘 푼다(못 만들었어도 옛 설정의 창을 걷는다 — gen-status-config generate)
  printf '%s\n' "$_sb_out" | sed 's/^/  /'
  case "$_sb_rc" in
    0) ;;
    3) bad "상시 상태판 — 경보를 켜지 못했다(위 ⚠ 줄). 화면은 돈다 — 메일을 받으려면 포털 backend/.env 의 SMTP 설정을 채운다(docs/improvement-1015/status-board.md)" ;;
    *) fail "상시 상태판 설정을 만들지 못했다(gen-status-config rc $_sb_rc — 위 ✗ 줄). 옛 설정이 있으면 그 설정으로 돈다" ;;
  esac
  if [ ! -f "$SELF_REPO/infra/apptainer/gatus.sif" ]; then
    fail "상시 상태판 이미지가 없다(infra/apptainer/gatus.sif) — §2 의 images-from-drive 가 Drive latest/ 에서 받는다. Drive 에도 없으면 dev 에서 ./infra/scripts/build-gatus.sh 뒤 ./infra/scripts/images-to-drive.sh"
  elif [ ! -f "$SELF_REPO/infra/.state/status/config.yaml" ]; then
    fail "상시 상태판 설정이 없어 띄우지 않았다 — 위 생성기 줄을 본다"
  else
    "$SELF_REPO/infra/scripts/update-sites.sh" status-board; _sb_us=$?
    if [ "$_sb_us" = 0 ]; then
      ok "상시 상태판 — http://127.0.0.1:$_sb_port (루프백 — 사람은 SSH 터널로 본다, docs/improvement-1015/status-board.md)"
    else
      fail "상시 상태판을 띄우지 못했다 — update-sites status-board rc $_sb_us(위 ✗ 줄 · 로그 /tmp/hwax-services/status-board.log)"
    fi
  fi
else
  # 200 일 때만 — 켠 적 없는 박스에서 그 포트에 무엇이든(404 포함) 답하면 매번 stop 을 부르고 ⚠ 를 남겼다(반대 검토 LOW-6).
  if [ "$_sb_en" = 1 ] && [ "$(http_code "http://127.0.0.1:$_sb_port/health" 3)" = 200 ]; then
    hr "5b) 상시 상태판 — 꺼짐(STATUS_BOARD 없음 → 떠 있는 상태판을 내린다)"
    if "$SELF_REPO/infra/scripts/status-board.sh" stop; then
      ok "상시 상태판(:$_sb_port)을 내렸다 — STATUS_BOARD 가 없다(경보 메일도 멈췄다)"
    else
      bad "상시 상태판(:$_sb_port)을 내리지 못했다(위 ✗ 줄) — 그 포트에 다른 것이 떠 있거나 모른다. 손으로: ./infra/scripts/status-board.sh stop"
    fi
  fi
  hwax_skip "상시 상태판(Gatus)" "infra/.env 에 STATUS_BOARD 가 없다 — 서비스 리스너·게이트웨이 백엔드를 1분마다 보고 메일로 알리는 상태판을 띄우지 않았다" \
    "infra/.env 에 STATUS_BOARD=1(경보 메일은 STATUS_ALERT_TO=<팀 공용 주소> 도) 을 적고 재실행 — docs/improvement-1015/status-board.md"
fi

# ── 5c) 호출 추적(Phoenix) — infra/.env 의 CALL_TRACE 한 줄로 받는 쪽을 띄운다(docs/improvement-1015/call-trace.md) ──
# 켜져 있으면(매니페스트 if_env: CALL_TRACE) update-sites 로 띄운다 — 지문이 이미지 · 띄우는 스크립트 · 셈이라 바뀌었을 때만 다시 뜬다.
# 꺼져 있으면 ○ 를 남기고, 그 포트에 Phoenix 가 떠 있으면 내린다(켰다 끈 박스 — 상태판 5b 와 같다).
# 보내는 쪽(에이전트 서버 .env 의 CALL_TRACE_URL)은 고쳐 쓰지 않고 두 줄이 어긋나면 알리기만 한다 — 그 .env 는 사람이 적고 바꾸면 재기동이
#   든다(IM-D18 · 3.5 가 옛 DELIB_TIMEOUT_S 를 알리기만 하는 것과 같다). 에이전트 서버 .env 를 모르는 박스(AGENT_DIR 없음)는 대조하지 않는다.
_ct_en=0; "$SVC" enabled call-trace >/dev/null 2>&1 || _ct_en=$?
_ct_port="$(_envfile_value "$SELF_REPO/infra/.env" CALL_TRACE_PORT)"; _ct_port="${_ct_port:-8750}"
_ct_known=0; _ct_url=""; _ct_raw=""
if [ -n "${AGENT_ENV:-}" ] && [ -f "$AGENT_ENV" ]; then
  _ct_known=1; _ct_url="$(_envfile_value "$AGENT_ENV" CALL_TRACE_URL)"
  # 에이전트 서버 start.sh 는 줄 끝 설명을 떼지 않는다 — 그 서버가 읽는 값은 이것이다(_envfile_value 는 설명을 떼어 '맞다' 로 읽는다).
  _ct_raw="$(LC_ALL=C sed -n -E "s/^[[:space:]]*(export[[:space:]]+)?CALL_TRACE_URL=//p" "$AGENT_ENV" 2>/dev/null | tail -1 | LC_ALL=C tr -d '"'"'"'\r')"
fi
if [ "$_ct_en" = 0 ]; then
  hr "5c) 호출 추적 (CALL_TRACE → Phoenix 기동)"
  case "$(_envfile_value "$SELF_REPO/infra/.env" CALL_TRACE | tr 'A-Z' 'a-z')" in
    0|false|off|no) bad "infra/.env 의 CALL_TRACE 값이 '끔' 처럼 보이지만 켜짐으로 읽힌다(값이 있으면 켠다 — if_env). 끄려면 그 줄을 지운다" ;;
  esac
  if [ ! -f "$SELF_REPO/infra/apptainer/phoenix.sif" ]; then
    fail "호출 추적 이미지가 없다(infra/apptainer/phoenix.sif) — §2 의 images-from-drive 가 Drive latest/ 에서 받는다. Drive 에도 없으면 dev 에서 ./infra/scripts/build-phoenix.sh 뒤 ./infra/scripts/images-to-drive.sh"
  else
    "$SELF_REPO/infra/scripts/update-sites.sh" call-trace; _ct_us=$?
    if [ "$_ct_us" = 0 ]; then
      ok "호출 추적 — http://127.0.0.1:$_ct_port (루프백 — 사람은 SSH 터널로 본다, docs/improvement-1015/call-trace.md)"
    else
      fail "호출 추적을 띄우지 못했다 — update-sites call-trace rc $_ct_us(위 ✗ 줄 · 로그 /tmp/hwax-services/call-trace.log)"
    fi
  fi
  if [ "$_ct_known" = 1 ] && [ -z "$_ct_url" ]; then
    bad "호출 추적 — 받는 쪽(Phoenix)만 켜졌다. 보내는 쪽은 에이전트 서버 .env 의 CALL_TRACE_URL=http://127.0.0.1:$_ct_port 한 줄이다 — 적고 도는 심의가 없을 때 재기동(cd ../HWAXAgentServer && ./start.sh -d)"
  elif [ "$_ct_known" = 1 ] && ! [[ "$_ct_raw" =~ ^http://(127\.0\.0\.1|localhost):${_ct_port}(/v1/traces)?/?$ ]]; then
    # 있기만 하고 받는 쪽과 다르면 조용히 버려진다 — 다른 포트 · 줄 끝 설명(그 서버가 주소로 못 읽어 꺼진 채 돈다) · 스킴 없음(반대 검토 LOW-5)
    bad "호출 추적 — 에이전트 서버 .env 의 CALL_TRACE_URL(${_ct_raw:0:120}) 이 받는 쪽과 맞지 않는다 — http://127.0.0.1:$_ct_port 한 줄이어야 한다(줄 끝 설명은 그 서버가 주소로 못 읽어 꺼진 채 돈다). 고치고 도는 심의가 없을 때 재기동"
  fi
else
  if [ "$_ct_en" = 1 ] && [ "$(http_code "http://127.0.0.1:$_ct_port/healthz" 3)" = 200 ]; then      # 200 일 때만(5b 와 같다)
    hr "5c) 호출 추적 — 꺼짐(CALL_TRACE 없음 → 떠 있는 Phoenix 를 내린다)"
    if "$SELF_REPO/infra/scripts/call-trace.sh" stop; then
      ok "호출 추적(:$_ct_port)을 내렸다 — CALL_TRACE 가 없다(모은 기록은 infra/.state/call-trace 에 그대로 남는다)"
    else
      bad "호출 추적(:$_ct_port)을 내리지 못했다(위 ✗ 줄) — 그 포트에 다른 것이 떠 있거나 모른다. 손으로: ./infra/scripts/call-trace.sh stop"
    fi
  fi
  if [ -n "$_ct_url" ]; then
    bad "호출 추적 — infra/.env 에 CALL_TRACE 가 없는데 에이전트 서버 .env 에 CALL_TRACE_URL 이 남아 있다(받는 곳 없이 보내 기록은 버려지고 그 로그에 ⚠ 한 줄). 그 줄을 지우고 도는 심의가 없을 때 재기동"
  fi
  hwax_skip "호출 추적(Phoenix)" "infra/.env 에 CALL_TRACE 가 없다 — LLM·도구 호출의 서버·시간·토큰을 본문 없이 모아 보는 Phoenix 를 띄우지 않았다" \
    "infra/.env 에 CALL_TRACE=1 을 적고 재실행 + 에이전트 서버 .env 에 CALL_TRACE_URL=http://127.0.0.1:$_ct_port(재기동) — docs/improvement-1015/call-trace.md"
fi

# ── 5d) LLM/GPU 현황 수집기 — infra/.env 의 LLM_STATUS 한 줄로 켠다(docs/ops-dashboard/server-setup.md) ──
# 켜져 있으면(매니페스트 if_env: LLM_STATUS) update-sites 로 띄운다 — 지문이 수집기 파일 · 띄우는 스크립트라 바뀌었을 때만 다시 뜬다. 대상 · 키(infra/.env)는
#   수집기가 주기마다 다시 읽으므로 다시 띄우지 않는다. 관리자 화면은 포털이 수집기 주소(LLM_STATUS_URL)를 start.sh 에서 받는다 — infra/.env 가 바뀌면
#   §2 가 포털을 다시 띄우므로 같은 실행에서 든다.
# 꺼져 있으면 ○ 를 남기고, 그 포트에 수집기가 떠 있으면 내린다(켰다 끈 박스 — 5b · 5c 와 같다). 쌓은 기록(infra/.state/llm-status)은 지우지 않는다.
#   수집기인지는 /health 의 몸으로 본다(llm-status.sh probe — 상태 코드만 보면 그 포트에서 200 을 내는 남의 앱에 stop 을 불러 실행마다 ✗ · ⚠ 가 남는다, OD-28).
_ls_en=0; "$SVC" enabled llm-status >/dev/null 2>&1 || _ls_en=$?
_ls_port="$(_envfile_value "$SELF_REPO/infra/.env" LLM_STATUS_PORT)"; _ls_port="${_ls_port:-8760}"
if [ "$_ls_en" = 0 ]; then
  hr "5d) LLM/GPU 현황 수집기 (LLM_STATUS → 기동)"
  case "$(_envfile_value "$SELF_REPO/infra/.env" LLM_STATUS | tr 'A-Z' 'a-z')" in
    0|false|off|no) bad "infra/.env 의 LLM_STATUS 값이 '끔' 처럼 보이지만 켜짐으로 읽힌다(값이 있으면 켠다 — if_env). 끄려면 그 줄을 지운다" ;;
  esac
  "$SELF_REPO/infra/scripts/update-sites.sh" llm-status; _ls_us=$?
  if [ "$_ls_us" = 0 ]; then
    ok "LLM/GPU 현황 수집기 — http://127.0.0.1:$_ls_port (루프백 — 사람은 포털 관리 › LLM · GPU 현황으로 본다, docs/ops-dashboard/server-setup.md)"
  else
    fail "LLM/GPU 현황 수집기를 띄우지 못했다 — update-sites llm-status rc $_ls_us(위 ✗ 줄 · 로그 /tmp/hwax-services/llm-status.log)"
  fi
else
  if [ "$_ls_en" = 1 ] && "$SELF_REPO/infra/scripts/llm-status.sh" probe >/dev/null 2>&1; then      # 그 포트의 답이 수집기일 때만
    hr "5d) LLM/GPU 현황 수집기 — 꺼짐(LLM_STATUS 없음 → 떠 있는 수집기를 내린다)"
    if "$SELF_REPO/infra/scripts/llm-status.sh" stop; then
      ok "LLM/GPU 현황 수집기(:$_ls_port)를 내렸다 — LLM_STATUS 가 없다(쌓은 기록은 infra/.state/llm-status 에 그대로 남는다)"
    else
      bad "LLM/GPU 현황 수집기(:$_ls_port)를 내리지 못했다(위 ✗ 줄) — 그 포트에 다른 것이 떠 있거나 모른다. 손으로: ./infra/scripts/llm-status.sh stop"
    fi
  fi
  hwax_skip "LLM/GPU 현황 수집기" "infra/.env 에 LLM_STATUS 가 없다 — LLM 서버 · 에이전트 서버의 살아 있음 · 부하 · 속도를 15초마다 모아 관리자 화면(관리 › LLM · GPU 현황)에 내는 수집기를 띄우지 않았다" \
    "infra/.env 에 LLM_STATUS=1 을 적고 재실행(포털도 다시 떠 화면이 수집기를 찾는다) — docs/ops-dashboard/server-setup.md"
fi

# ── 6) 헬스게이트 — 핵심 체인 실패 시 exit 1로 크게 알림 ──
hr "6) 헬스게이트"
# ⚠ 여기서 FAIL 을 리셋하면 안 된다. 헬스게이트 이전에 세워진 실패(소스 갱신 실패,
# 게이트웨이 시크릿 불일치 등)가 통째로 지워져, 프로브만 통과하면 "✓ 전체 최신화 완료"
# 로 끝나고 exit 0 이 된다 — bad→fail 로 올린 것이 화면 색만 바꾸고 끝났던 이유다.
# 이전 실패를 보존한다.
FAIL="${FAIL:-0}"
probe() { # $1=라벨 $2=URL $3=critical(1/0) $4=허용코드(공백구분)
  local code; code="$(http_code "$2")"
  case " $4 " in
    *" ${code:-000} "*) ok "$1 → $code" ;;
    *) if [ "$3" = 1 ]; then fail "$1 → ${code:-000}  ($2)"; else bad "$1 → ${code:-000}  ($2)"; fi ;;
  esac
}
# 핵심 4종은 전부 무인증 /health — 정상이면 200 외의 코드가 나올 수 없다(401/302는 오설정 신호).
probe "portal-backend :8723" http://127.0.0.1:8723/health 1 "200"
probe "nginx          :8088" http://127.0.0.1:8088/health 1 "200"
probe "agent-server   :9009" http://127.0.0.1:9009/health 1 "200"
probe "gateway        :9110" http://127.0.0.1:9110/health 1 "200"
probe "aidh           :8001" http://127.0.0.1:8001/api/system/health 0 "200"
# LLM 라우터 — 풀이 켜진 박스만(infra/.env 의 LLM_UPSTREAMS, docs/llm-pool). 올라온 서버 · 두 서버의 모델이 같은가 · 라우터를 지나는 요청.
#   쓸 수 있는 서버가 없는데 사본이 라우터를 가리키면 그 서비스들의 LLM 호출이 지금 실패한다 — ✗(위 프로브는 전부 초록일 수 있다).
#   사본이 아직 직접 주소면(1i 가 안 바꿨다) LLM 은 돈다 — ⚠.
#   1i 가 기록한 옛 라우터 주소(포트를 바꿨는데 새 라우터가 쓸 만하지 않아 1i 가 사본을 못 옮겼다)를 가리키는 사본도 센다(반대 검토 M4 —
#   지금 포트만 세면 그 사본을 '직접 주소 그대로' 로 읽었다). 옛 라우터가 쓸 서버를 답하지 않으면 그 서비스들의 LLM 호출이 실패한다 — ✗.
#   셀 수 없으면(사본 lib 실패) '직접 주소다' 라고 말하지 않는다 — 가리킬 수 있다, ✗ 와 사유(2라운드 M-D · LP-D14).
if [ -n "$(hwax_llm_envv "$SELF_REPO/infra/.env" LLM_UPSTREAMS)" ]; then
  _lh_url_rc=0; _lh_url="$(hwax_llm_router_url "$SELF_REPO/infra/.env")" || _lh_url_rc=$?
  if [ "$_lh_url_rc" != 0 ]; then
    bad "LLM 라우터      $_lh_url"
  else
    _lh_old="$(hwax_llm_router_recorded "$SELF_REPO")" || _lh_old=""
    _lh_old_at=0; _lh_old_unk=""
    if [ -n "$_lh_old" ] && [ "$_lh_old" != "$_lh_url" ]; then
      _lh_oa_rc=0; _lh_old_at="$(hwax_llm_pool_at "$SELF_REPO" "$_lh_old")" || _lh_oa_rc=$?
      if [ "$_lh_oa_rc" != 0 ]; then _lh_old_unk="$_lh_old_at"; _lh_old_at=0; fi
    fi
    if [ -n "$_lh_old_unk" ]; then
      fail "LLM 라우터      옛 라우터($_lh_old)를 가리키는 사본을 세지 못했다($_lh_old_unk) — 가리키는 사본이 있으면 그 라우터가 내려가는 순간 그 서비스들의 LLM 호출이 실패한다. 사본 .env 들을 본다"
    elif [ "$_lh_old_at" != 0 ]; then
      _lh_o_rc=0; _lh_o="$(hwax_llm_router_health "${_lh_old%/v1}/health")" || _lh_o_rc=$?
      read -r _lh_o_st _lh_o_up _lh_o_rest <<<"$_lh_o"
      if [ "$_lh_o_rc" = 0 ] && [[ "${_lh_o_up:-}" =~ ^[0-9]+$ ]] && [ "$_lh_o_up" -ge 1 ]; then
        bad "LLM 라우터      사본 ${_lh_old_at}곳이 옛 라우터($_lh_old)를 가리킨다 — 옛 라우터가 서버를 답해 LLM 은 돈다. 새 라우터($_lh_url)가 쓸 만해지면 update-all 1i 가 옮긴다"
      else
        fail "LLM 라우터      사본 ${_lh_old_at}곳이 옛 라우터($_lh_old)를 가리키는데 그 라우터가 쓸 서버를 답하지 않는다 — 그 서비스들의 LLM 호출이 실패한다. 새 라우터가 쓸 만해지면 update-all 1i 가 옮긴다 · 직접 주소로 돌리려면 LLM_UPSTREAMS 줄을 지우고 update-all"
      fi
    fi
    _lh_rc=0; _lh="$(hwax_llm_router_health "$(hwax_llm_router_health_url "$SELF_REPO/infra/.env")")" || _lh_rc=$?
    read -r _lh_st _lh_up _lh_tot _lh_inf _lh_m <<<"$_lh"
    case "$_lh_m" in true) _lh_mt="모델 같음" ;; false) _lh_mt="모델 다름" ;; *) _lh_mt="모델 대조 전" ;; esac
    if [ "$_lh_rc" = 0 ] && [[ "${_lh_up:-}" =~ ^[0-9]+$ ]] && [ "$_lh_up" -ge 1 ]; then
      _lh_line="서버 $_lh_up/$_lh_tot 올라옴 · $_lh_mt · 도는 요청 $_lh_inf"
      if [ "$_lh_st" = ok ] && [ "$_lh_m" = true ]; then
        ok "LLM 라우터      $_lh_line"
      elif [ "$_lh_m" = false ]; then
        bad "LLM 라우터      $_lh_line — 두 서버의 모델·창이 다르다(같아야 한다 — LP-D6). 한쪽만 다른 인자로 재기동했는지 본다(라우터 /health 의 models)"
      elif [ "$_lh_st" != ok ]; then
        bad "LLM 라우터      $_lh_line — 내려간 서버가 있다. 라우터는 남은 서버로만 보낸다 — 그 서버의 vLLM 을 본다(라우터 /stats)"
      else
        bad "LLM 라우터      $_lh_line — 라우터가 두 서버의 모델을 아직 대조하지 못했다(막 떴으면 정상 — 60초마다 본다)"
      fi
    else
      _lh_at_rc=0; _lh_at="$(hwax_llm_pool_at "$SELF_REPO" "$_lh_url")" || _lh_at_rc=$?
      if [ "$_lh_rc" = 0 ]; then _lh_why="올라온 서버 ${_lh_up:-?}/${_lh_tot:-?}(status ${_lh_st:-?})"; else _lh_why="/health 가 답하지 않는다"; fi
      if [ "$_lh_at_rc" != 0 ]; then
        fail "LLM 라우터      $_lh_why — 라우터를 가리키는 사본을 세지 못했다($_lh_at). 가리키는 사본이 있으면 그 서비스들의 LLM 호출이 실패한다 — 사본 .env 들을 보고, 라우터 로그와 서버를 보고 ./infra/scripts/update-sites.sh llm-router · 직접 주소로 돌리려면 LLM_UPSTREAMS 줄을 지우고 update-all"
      elif [ "$_lh_at" != 0 ]; then
        fail "LLM 라우터      $_lh_why — 사본 ${_lh_at}곳이 라우터를 가리킨다(그 서비스들의 LLM 호출이 실패한다). 라우터 로그와 서버를 보고 ./infra/scripts/update-sites.sh llm-router · 직접 주소로 돌리려면 LLM_UPSTREAMS 줄을 지우고 update-all"
      elif [ "$_lh_old_at" != 0 ] || [ -n "$_lh_old_unk" ]; then
        bad "LLM 라우터      $_lh_why — 이 라우터를 가리키는 사본은 없다(옛 라우터를 가리키는 사본은 위 줄 — 위 1i)"
      else
        bad "LLM 라우터      $_lh_why — 사본은 직접 주소 그대로라 LLM 은 돈다(풀만 안 쓴다 — 위 1i)"
      fi
    fi
  fi
fi
# 리스크 검토 — 비우기 깃발(1h 가 세운 것이면 아직 서 있다 — 끝에서 정리한다)·도는 카드 대조·챗 첫 조각 지연. 챗이 카드 대조 중에 평소의
# 2배를 넘게 느리면(load.chat.slow) ⚠ 다 — 배포 판정(FAIL)은 건드리지 않는다. 못 읽으면 위 agent-server 줄이 이미 말했다.
_rb_rc=0; _rb="$(hwax_review_brief)" || _rb_rc=$?
case "$_rb_rc" in
  0) ok "리스크 검토      $_rb" ;;
  1) bad "리스크 검토      $_rb — 카드 대조가 챗을 밀어낸다. 에이전트 서버 .env 의 CARD_REVIEW_CONCURRENCY 를 낮추고 심의가 없을 때 ./start.sh -d(비치명)" ;;
  3) echo "  · 리스크 검토      에이전트 서버가 비우기·카드 대조 칸을 싣지 않는다(옛 판)" ;;
  *) echo "  · 리스크 검토      에이전트 서버 /health 를 읽지 못했다 — 위 agent-server 줄을 본다" ;;
esac
# ── 관리자 화면을 열 사람이 있는가 — 포털 /health/ready 의 temporary 에 no_active_admin 이 실리면 0명이다 ─────────────────────
# 관리자는 원장의 표지와 PORTAL_ADMIN_EMAILS 만 본다(docs/change-request-8-10 D-3). 관리자를 IdP 그룹으로 받던 박스(mock·oidc)는 이
# 배포로 올라온 순간 관리자 화면을 열 사람이 없어지는데, 위 프로브는 전부 초록이고 배선 설정은 관리자에게만 보인다 — 아무도 모른다.
# **경고**다(bad) — 로그인·챗은 되는 박스라 배포 판정(FAIL)은 건드리지 않는다. 포털이 안 떴거나 응답을 못 읽으면 조용하다
# (위 프로브가 이미 말했다 — 여기서 '0명' 을 지어내지 않는다). 본문은 환경변수로 넘긴다(파이프는 pipefail 아래서 판정을 흔든다).
_rdy="$(curl -s -m 4 http://127.0.0.1:8723/health/ready 2>/dev/null || true)"
if RDY="$_rdy" python3 -c 'import json,os,sys; sys.exit(0 if "no_active_admin" in (json.loads(os.environ["RDY"]).get("temporary") or []) else 1)' 2>/dev/null; then
  bad "포털 관리자      활성 관리자 0명 — 관리자 화면을 열 사람이 없다(원장에 사람은 있다). infra/.env 의 PORTAL_ADMIN_EMAILS 에 관리자로 둘 사람의 로그인 이메일을 적고 포털을 다시 띄운다(비치명)"
fi
# ── 내부 목적지가 프록시를 타지 않는가(9차 요청 §4-(4)) — 이 셸의 NO_PROXY 가 이번 실행이 띄운 서비스가 물려받은 값이다 ──────
# RA·ARP 는 1g 가 더했다. 그 밖에 이 박스가 부르는 다른 서버(TestScope · 게이트웨이의 일반 앱 · 외부 연결)가 빠져 있으면 그 호출만 사내
# 프록시로 새 상대의 IP 허용목록에 걸린다 — 기능 하나가 403·Connection error 인데 위 프로브는 전부 초록이다. 목적지는 check-egress.sh 가
# 리포가 아는 설정에서 유도하고 이름으로만 말한다(주소를 여기 적지도, 찍지도 않는다). 부르는 쪽별로 가른다(docs/request-1027 HP-22) —
# 라우트는 nginx 가 불러 세지 않고, 게이트웨이 목적지는 게이트웨이 /health 의 보정 결과(no_proxy, HG-18)로 판정한다. 그 본문은
# 여기서 새로 물어 넘긴다(§5 가 게이트웨이를 다시 띄웠을 수 있다). --internal 은 네트워크를 건드리지 않는다 — 상한은 그 약속이 깨졌을
# 때를 위한 것이다. **경고**다(bad) — 점검이 깨져도 배포 판정(FAIL)은 건드리지 않는다.
if [ -x "$SELF_REPO/infra/scripts/check-egress.sh" ]; then
  _eg_rc=0; _eg="$(GW_HEALTH_JSON="$(gw_health)" timeout --foreground 20 "$SELF_REPO/infra/scripts/check-egress.sh" --internal 2>/dev/null)" || _eg_rc=$?
  case "$_eg_rc" in
    0) ok "프록시 우회      ${_eg:-내부 목적지가 NO_PROXY 에 있다}" ;;
    1) bad "프록시 우회      NO_PROXY 에 없는 내부 목적지: ${_eg:-?} — 그 호출이 사내 프록시로 샌다(상대의 IP 허용목록에 걸리면 403). 운영자 셸의 NO_PROXY 에 그 호스트를 더하고 부르는 서비스를 재기동한다(비치명)" ;;
    *) bad "프록시 우회      check-egress.sh --internal 이 rc $_eg_rc 로 끝나 판정하지 못했다(비치명)" ;;
  esac
else
  hwax_skip "프록시 우회 점검" "check-egress.sh 가 없다(구버전 체크아웃)" "git pull 뒤 재실행"
fi
# 절차 모듈 — 상태코드로는 못 본다. 저장소가 안 열리면 포털은 뜨고 /health 는 200 인데 절차 API 만
# 503 이고, 라우터 등록이 실패하면 SPA catch-all 이 200 HTML 을 돌려준다. 본문으로 판정한다
# (2026-09-17 cae00: 절차가 안 보이는데 모든 게이트가 초록이었다).
PROC_H="$(curl -s -m 4 http://127.0.0.1:8723/procedures-api/health 2>/dev/null || true)"
if printf '%s' "$PROC_H" | grep -q '"ok"[[:space:]]*:[[:space:]]*true'; then
  ok "절차 모듈 → $(printf '%s' "$PROC_H" | tr -d '{}"' | cut -c1-60)"
else
  fail "절차 모듈 미기동 — /procedures-api/health 가 ok:true 가 아니다: $(printf '%s' "$PROC_H" | cut -c1-120)"
fi
# ── RA 포털 로그인(jwt-handoff) 콜백이 **끝까지** 열려 있나 — RA 가 원격인 박스(RA_HOST)만 ────────────────
# 타일 SSO 는 포털 → nginx /report-archive/ → RA :3000 → RA 의 콜백 → 포털 JWKS 검증, 네 조각이 다 서야 한다. 어느 조각이 빠졌는지는
# 콜백에 아무 토큰이나 던져 **상태코드와 본문 모양**으로 갈린다(RA 담당이 준 표, 2026-09-27 — 사람이 curl 로 재던 것을 여기서 찍는다):
#   200 + HTML     → 라우트가 없어 요청이 포털 SPA 로 떨어졌다            (포털 몫: routes.local.env report-archive= · §2 nginx)
#   404 + HTML     → nginx 가 냈다 — 라우트 경로가 어긋났다                 (포털 몫)
#   405            → RA 가 옛 판(콜백 경로 없음)                            (RA 몫: -portal 번들로 RA 서버 update)
#   404 + JSON     → RA 는 새 판인데 포털 SSO 가 꺼져 있다(JWKS 미설정)     (RA 몫: RA .env PORTAL_JWKS_URL=<포털 JWKS> 후 재시작)
#   502/503/504/000→ 포털이 RA_HOST:3000 에 못 닿는다                      (방화벽 :3000 · RA 프로세스)
#   3xx/400/401    → 콜백이 살아 있고 가짜 토큰을 거절했다 = 정상
# RA 몫은 ⚠(bad) — 포털이 고칠 수 없는 것을 ✗ 로 두면 매 실행이 빨갛다. 포털 몫과 불통은 ✗(fail). 숫자는 RA 담당에게 그대로 전한다.
# RA 사용자 위임 점검의 판정 — 포털 /internal/connections 가 게이트웨이 GW_TOKEN 에 준 코드 → "ok|fail<TAB>문구".
# 포털 쪽 정본: backend/app/auth/routes/connections.py internal_connection(503 미설정 · 403 불일치 · 404 미등록).
_ra_conn_verdict() {
  case "$1" in
    404) printf 'ok\tRA 사용자 위임    게이트웨이가 포털 연결 조회에 통과(공유 시크릿 짝 맞음) — 등록한 사람은 본인 명의로 쓴다\n' ;;
    403) printf 'fail\tRA 사용자 위임    게이트웨이 GW_TOKEN ≠ 포털 GATEWAY_SHARED_TOKEN(403) — 지금 신원 있는 RA 호출(읽기·쓰기)이 전부 거부된다. ./infra/scripts/wire-gateway-shared-token.sh 후 포털 재기동\n' ;;
    503) printf 'fail\tRA 사용자 위임    포털에 GATEWAY_SHARED_TOKEN 이 없다(503) — 지금 신원 있는 RA 호출(읽기·쓰기)이 전부 거부된다. ./infra/scripts/wire-gateway-shared-token.sh 후 포털 재기동\n' ;;
    *)   printf 'fail\tRA 사용자 위임    포털 연결 조회 응답 %s — 포털(:8723)이 떠 있는지·이 라우트가 있는지 확인\n' "$1" ;;
  esac
}
_ra_cb_verdict() {  # $1=코드 $2=본문 파일 → "ok|bad|fail<TAB>문구"
  local code="$1" body="$2" jwks="http://${_lan:-<이 박스 주소>}:8088/.well-known/jwks.json" html=0
  grep -qiE '<!doctype html|<html' "$body" 2>/dev/null && html=1
  case "$code/$html" in
    30[1-8]/*|400/*|401/*) printf 'ok\tRA 포털 로그인 콜백 살아 있음(%s) — 라우트·RA 새 판·SSO 켜짐·도달 네 조각이 다 섰다\n' "$code" ;;
    200/1) printf 'fail\tRA 포털 로그인 콜백이 **포털 SPA 로 떨어진다**(200 HTML) — nginx 에 report-archive 라우트가 없다. routes.local.env 의 report-archive= 와 §2 gen-nginx 출력을 보라\n' ;;
    200/0) printf 'bad\tRA 포털 로그인 콜백이 200 을 냈다(리다이렉트가 아니다) — 표에 없는 모양. RA 담당에게 본문을 전한다: %s\n' "$(head -c 120 "$body" 2>/dev/null | tr -d '\n')" ;;
    404/1) printf 'fail\tRA 라우트가 nginx 404 로 끝난다 — 경로가 어긋났다(routes.local.env 의 report-archive= 끝 / 와 §2 nginx 확인)\n' ;;
    404/0) printf 'bad\tRA 는 새 판인데 **포털 SSO 가 꺼져 있다**(404) — RA 담당 몫: RA .env 에 PORTAL_JWKS_URL=%s 를 적고 재시작(그 주소가 RA 서버에서 닿는지 먼저)\n' "$jwks" ;;
    405/*) printf 'bad\tRA 가 **옛 판**이다(콜백 경로 없음, 405) — RA 담당 몫: -portal 번들로 RA 서버 update. 포털은 할 일이 없다\n' ;;
    502/*|503/*|504/*|000/*) printf 'fail\t포털이 RA(%s:%s)에 못 닿는다(%s) — RA 서버 방화벽 :%s · RA 프로세스 상태를 RA 담당과 확인\n' "${RA_HOST:-?}" "${RA_PORT:-3000}" "$code" "${RA_PORT:-3000}" ;;
    *) printf 'bad\tRA 포털 로그인 콜백 응답 %s — 표에 없는 값. RA 담당에게 이 숫자를 전한다\n' "$code" ;;
  esac
}
if [ -n "${RA_HOST:-}" ]; then
  _lan="$(hostname -I 2>/dev/null | awk '{print $1}')"
  _ra_cb_body="$(mktemp)"
  _ra_cb_code="$(curl -s -o "$_ra_cb_body" -w '%{http_code}' -m 8 -X POST "http://127.0.0.1:8088/report-archive/api/auth/portal-callback" -d token=probe-not-a-token 2>/dev/null || echo 000)"
  IFS=$'\t' read -r _ra_cb_lvl _ra_cb_msg <<< "$(_ra_cb_verdict "${_ra_cb_code:-000}" "$_ra_cb_body")"
  case "$_ra_cb_lvl" in ok) ok "$_ra_cb_msg" ;; bad) bad "$_ra_cb_msg" ;; *) fail "$_ra_cb_msg" ;; esac
  echo "      RA 담당에게 줄 숫자: portal-callback → ${_ra_cb_code:-000} · 포털 JWKS: http://${_lan:-<이 박스 주소>}:8088/.well-known/jwks.json"
  rm -f "$_ra_cb_body"
fi
# 서빙 중인 SPA 가 지금 소스로 빌드된 것인가 — dist 는 git 이 아니라 Drive 로 온다. 낡으면 화면이
# 옛 API 를 불러 조용히 깨진다(2026-09-14 워크벤치→절차 개명 뒤 실제로 그랬다). 빌드 때 박아 둔
# frontend 트리 해시와 지금 체크아웃의 트리 해시를 대조한다.
_dist_src="$(cat "$SELF_REPO/frontend/dist/.build-src" 2>/dev/null || true)"
_head_src="$(git -C "$SELF_REPO" rev-parse HEAD:frontend 2>/dev/null || true)"
if [ -z "$_dist_src" ]; then
  bad "SPA dist 에 빌드 표식(.build-src)이 없다 — dev 에서 ./infra/scripts/build-all-to-drive.sh portal 로 다시 빌드해 올린다(비치명)"
elif [ -n "$_head_src" ] && [ "$_dist_src" != "$_head_src" ]; then
  fail "SPA dist 가 지금 소스와 다르다(dist=${_dist_src:0:12} · HEAD=${_head_src:0:12}) — dev 에서 pnpm build + images-to-drive.sh 뒤 다시 배포한다"
else
  ok "SPA dist 가 지금 소스와 같다 (${_head_src:0:12})"
fi
# aidh MCP 드리프트 스모크 — 코드는 최신인데 구버전 프로세스가 살아있는 경우를 감지(비치명 경고).
# 판정 앵커: list_agents 스키마의 compact 파라미터(2026-07 additive 보강)가 tools/list 에 보이는가.
mcpj() { curl -sk -m 4 -X POST http://127.0.0.1:8001/mcp/ \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' -d "$1" 2>/dev/null; }
mcpj '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"update-all","version":"1"}}}' >/dev/null
mcpj '{"jsonrpc":"2.0","method":"notifications/initialized"}' >/dev/null
AIDH_TL="$(mcpj '{"jsonrpc":"2.0","id":1,"method":"tools/list"}')"
if printf '%s' "$AIDH_TL" | grep -q '"list_agents"'; then
  if printf '%s' "$AIDH_TL" | grep -q '"compact"'; then
    ok "aidh MCP 스키마 최신 (list_agents.compact 노출)"
  else
    bad "aidh MCP 스키마 구버전 — 배포 드리프트 (AIDataHub update.sh 재실행 필요)"
  fi
else
  bad "aidh MCP tools/list 무응답 — /mcp/ 상태 확인 (비치명)"
fi
# heax MCP 앱 실효성 — '등록됨'과 '쓸 수 있음'은 다르다. 앱의 MCP 프로세스가 죽으면 Caddy 가
# 같은 경로에서 앱 정적 HTML 을 200 으로 돌려주고, 레지스트리는 기동 이력만 보므로 계속 노출한다.
# 그러면 게이트웨이에 도구 0개 백엔드가 붙고, 사용자에겐 앱 목록에 이름만 있고 쓸 기능이 없다
# (실측: web_design_agents 가 mcp 2.0 의 fastmcp 제거로 8/3~8/8 죽은 채 등록돼 있었다).
# 앱 하나의 장애로 포털 배포를 막지는 않는다 — 대신 이름과 조치 명령을 찍는다.
# 웹 리서치 브로커 — 이 조직의 유일한 외부 출구다. 조용히 죽으면 "인터넷 검색이 안 되네"로만
# 보이고 원인을 못 찾는다. 전역 모드와 소스 가용성을 함께 찍는다.
WRC="$(curl -s -m 6 http://127.0.0.1:9009/search-capability 2>/dev/null || true)"
if [ -n "$WRC" ]; then
  WRC="$WRC" python3 - <<'PYWR' || true
import json, os
try:
    src = (json.loads(os.environ["WRC"]).get("sources") or {})
except Exception:
    raise SystemExit
if not src:
    print("  \u00b7 \u26a0 \uc6f9 \ub9ac\uc11c\uce58 \uc18c\uc2a4 \uc815\ubcf4 \uc5c6\uc74c \u2014 web-research-mcp \uac00 \uac8c\uc774\ud2b8\uc6e8\uc774\uc5d0 \uc548 \ubd99\uc5c8\uc744 \uc218 \uc788\ub2e4")
    raise SystemExit
on = [k for k, v in src.items() if v.get("available")]
off = [k for k, v in src.items() if not v.get("available")]
print("  \u00b7 \uc6f9 \ub9ac\uc11c\uce58 \uc18c\uc2a4 \u2014 \uc0ac\uc6a9\uac00\ub2a5 %s / \ubbf8\uc81c\uacf5 %s" % (on or "\uc5c6\uc74c", off or "\uc5c6\uc74c"))
if not on:
    print("  \u00b7 \u26a0 \uc778\ud130\ub137 \uac80\uc0c9\uc774 \uc804\ubd80 \uaebc\uc838 \uc788\ub2e4. \uc758\ub3c4\ud55c \uac83\uc774\uba74 \ubb34\uc2dc, \uc544\ub2c8\uba74 web-research-mcp \ub9e4\ub2c8\ud398\uc2a4\ud2b8\uc758 SEARCH_MODE \ub97c \ud655\uc778\ud558\ub77c")
PYWR
fi
TM="$(curl -s -m 6 http://127.0.0.1:9110/tools-map 2>/dev/null || true)"
if [ -n "$TM" ]; then
  # 도구 지도는 파일로 넘긴다 — 환경 변수 한 줄은 128 KiB(MAX_ARG_STRLEN)가 상한이라 cae00 의 150 KB 지도에서 python 이 아예 뜨지
  # 못했고 `|| true` 가 그것을 삼켰다(docs/request-1027 HP-06). 아래 두 곳(갱신 전후 비교 · MCP_COUNTS)도 같다.
  _tmf="$(mktemp)"; printf '%s' "$TM" > "$_tmf"
  python3 - "$_tmf" <<'PY' || bad "heax MCP 앱 도구 수를 보지 못했다 — /tools-map 해석 실패"
import json, sys
try:
    apps = (json.load(open(sys.argv[1], encoding="utf-8")).get("apps") or [])
except Exception:
    raise SystemExit(1)
heax = [a for a in apps if str(a.get("app", "")).startswith("heax-")]
if not heax:
    print("  · ⚠ heax MCP 앱이 게이트웨이에 하나도 없다 — heax_registry 폴링/PAT 확인")
    raise SystemExit
dead = [a for a in heax if not (a.get("tool_count") or 0)]
print("  · heax MCP 앱 %d개 중 도구 노출 %d개" % (len(heax), len(heax) - len(dead)))
for a in dead:
    slug = str(a["app"])[len("heax-"):]
    print("  · ⚠ %s — 도구 0개(%s). 앱 MCP 프로세스 확인: "
          "infra/scripts/check-mcp-registration.sh %s"
          % (a["app"], "연결안됨" if not a.get("reachable") else "연결됨", slug))
PY
  rm -f "$_tmf"
fi
# ⚠ :17370 은 **정적 프론트**라 API 가 죽어도 200 이 나온다(services.yaml 주석에도
#   "프론트(:17370)도 정적이라 /zzz 가 200 이다" 라고 적혀 있다). 그것만 보면 '초록인데
#   안 되는' 판정이 된다. 실제로 무엇이 도는지는 API 헬스가 말한다 — 둘 다 본다.
probe "signalforge    :17370(프론트)" http://127.0.0.1:17370/ 0 "200 302 401"
probe "signalforge    :18000(API)" http://127.0.0.1:18000/health 0 "200"
if [ "${PACKAGEFORGE_EXPECTED:-0}" = 1 ]; then
  probe "packageforge   :8741(API)" http://127.0.0.1:8741/api/health 0 "200"
fi
if [ "${INTERCONNECTFORGE_EXPECTED:-0}" = 1 ]; then
  probe "interconnectforge :8742(API)" http://127.0.0.1:8742/api/health 0 "200"
fi
if [ "${MAGNETICSFORGE_EXPECTED:-0}" = 1 ]; then
  probe "magneticsforge :8744(API)" http://127.0.0.1:8744/api/health 0 "200"
fi
if [ "${DROPFORGE_EXPECTED:-0}" = 1 ]; then
  probe "dropforge :8752(API)" http://127.0.0.1:8752/api/health 0 "200"
fi
if [ "${PCBFORGE_EXPECTED:-0}" = 1 ]; then
  probe "pcbforge :8745(API)" http://127.0.0.1:8745/api/health 0 "200"
fi
if [ "${BATTERYFORGE_EXPECTED:-0}" = 1 ]; then
  probe "batteryforge :8751(API)" http://127.0.0.1:8751/api/health 0 "200"
fi
# HousingForge는 별도 MCP 없이 기존 StepForge 권한을 사용한다.
if "$SVC" enabled housingforge; then
  probe "housingforge :8759(API)" http://127.0.0.1:8759/api/health 0 "200"
elif [ "$?" != 1 ]; then
  fail "HousingForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
# ComputerForge는 HTTP 서비스다. MCP 게이트웨이 기대 목록과 복구에는 넣지 않는다.
if "$SVC" enabled computerforge; then
  probe "computerforge :8746(API)" http://127.0.0.1:8746/api/health 0 "200"
elif [ "$?" != 1 ]; then
  fail "ComputerForge 설치 여부를 판정하지 못했다. 서비스 매니페스트를 확인한다."
fi
if [ "${THERMALFORGE_EXPECTED:-0}" = 1 ]; then
  probe "thermalforge :8743(API)" http://127.0.0.1:8743/api/health 0 "200"
fi
# searxng — 종전엔 프로브도 복구도 없었다. 죽으면 웹 리서치가 조용히 멈추는데
# update-all 은 아무 말도 안 했다(WEB_PROVIDER=searxng 일 때 앱이 이 주소로만 나간다).
# ⚠ **이 박스 대상인지 먼저 묻는다.** searxng 는 `only_on: smarttwincluster` 라 cae00 엔 없는데,
# 검사 쪽이 그걸 안 보고 두드려 `✗ searxng → 000` 을 찍고 바로 다음 줄에서 복구 쪽이
# "이 박스 대상 아님" 으로 건너뛰었다(2026-09-20 cae00 로그). 한 화면에서 같은 서비스를 두고
# "죽었다" 와 "여기 얘기 아니다" 가 동시에 찍히면, 사람은 그걸 진짜 고장으로 읽는다.
# 판정은 셸에 호스트명 비교를 복제하지 않고 **정본(services.yaml)에 묻는다**.
if "$SVC" enabled searxng; then
  probe "searxng        :8888" http://127.0.0.1:8888/ 0 "200 302"
  if [ "$(http_code http://127.0.0.1:8888/ 4)" = "000" ]; then
    echo "  · searxng 다운 → 기동"
    "$SVC" up searxng || bad "searxng 기동 실패 — 웹 리서치가 막힌다(수동 확인)"
  fi
else
  ok "searxng — 이 박스 대상 아님(services.yaml only_on). 검사하지 않는다."
fi
# Smart Twin Explorer — 백엔드가 이 박스에 없다(헤드노드에 있다). 그래서 둘 다 비치명이다:
# 헤드노드가 꺼져 있거나 망이 닫힌 상태는 포털 배포의 실패가 아니다.
#   ① 헤드노드 백엔드 직결 — /api/health 는 무인증 공개 경로다(update-all 이 토큰 없이 부른다)
#   ② 포털 프록시 경유 — 여기서는 상태코드를 보면 안 된다. nginx location 이 안 붙어도
#      포털 catch-all 이 SPA(index.html)를 200 으로 돌려주므로 코드만으로는 라우트가 먹었는지
#      알 수 없다(실측 확인: 반영 전 /ste/api/health 가 200 + HTML). 그래서 본문을 본다.
# ⚠ 주소는 박스마다 다르다. gen-nginx-conf.sh 는 routes.local.env 오버레이를 반영해 라우트를
#   만드는데, 이 프로브만 base routes.env 를 보면 서로 다른 주소를 검사하게 된다 — cae00 에서
#   오버레이로 바꿔 놔도 dev 주소를 찔러 매번 경고가 뜬다. 같은 우선순위를 쓴다.
#   local 에 `ste=` 를 빈 값으로 두면 '이 박스에서는 STE 를 서빙하지 않음' 이다(라우트도 안 생긴다).
_ROUTES_LOCAL="$SELF_REPO/backend/config/routes.local.env"
if grep -q '^[[:space:]]*ste=' "$_ROUTES_LOCAL" 2>/dev/null; then
  _STE_URL="$(sed -n 's|^[[:space:]]*ste=[[:space:]]*\(.*\)|\1|p' "$_ROUTES_LOCAL" | head -1 | xargs)"
  _STE_SRC="routes.local.env"
else
  _STE_URL="$(sed -n 's|^[[:space:]]*ste=[[:space:]]*\(.*\)|\1|p' "$ROUTES_ENV" 2>/dev/null | head -1 | xargs)"
  _STE_SRC="routes.env"
fi
STE_UP="$(printf '%s' "$_STE_URL" | sed -n 's|^http://\([^/]*\)/\?.*|\1|p')"
if [ -n "$STE_UP" ]; then
  echo "  · ste 주소 출처: $_STE_SRC ($STE_UP)"
  # R4 — cae00 은 ste 헤드노드로 직결 경로가 없어 SSH 터널(127.0.0.1:15810)을 쓴다. 루프백이면 "직결"이
  #   실경로를 오해시키므로 "터널 경유"로 라벨하고, 실패 시 터널 서비스 상태를 힌트로 붙인다.
  case "$STE_UP" in
    127.0.0.1:*|localhost:*|\[::1\]:*)
      _stecode="$(http_code "http://$STE_UP/api/health")"
      if [ "${_stecode:-000}" = "200" ]; then
        ok "ste 백엔드      터널 경유 → $_stecode"
      else
        bad "ste 백엔드      터널 경유 → ${_stecode:-000}  (http://$STE_UP/api/health)"
        echo "    힌트: ste-tunnel = $(systemctl --user is-active ste-tunnel 2>/dev/null || echo unknown)"
        echo "    코드 갱신: 2c) 가 direct 박스는 자동으로 한다. 에어갭(teleport)은 명시 실행이다 —"
        echo "               STE_DEPLOY=1 infra/scripts/deploy-ste.sh  (Drive 스테이징 경유, 런북 §11)"
      fi ;;
    *)
      probe "ste 백엔드      직결" "http://$STE_UP/api/health" 0 "200" ;;
  esac
  # ── ste 자격 중계가 **양쪽 다** 설정됐나 ────────────────────────────────
  # 포털에 로그인하면 ste 도 열리는 기능은 **같은 시크릿을 양쪽이 쥐어야** 성립한다. 포털 쪽은
  # start.sh 가 만들어 채우고, ste 헤드노드 쪽은 2c) 가 `sync-sso-secret.sh` 로 심는다.
  # 여기는 **심은 결과를 판정하는 자리**다 — 심는 쪽과 판정하는 쪽을 갈라 둔다. 같은 코드가
  # 심고 판정하면 "심었다고 했으니 됐다" 가 되고, 실제로 열리는지는 아무도 안 본다.
  #
  # 아무 값이나 보내 **상태코드와 헤더**로 판정한다(비밀을 알 필요도, 남길 필요도 없다).
  #   · 404                         → 엔드포인트는 있는데 시크릿이 없다(그 경로가 꺼져 있다)
  #   · 401 (www-authenticate 없음)  → 핸들러가 틀린 시크릿을 거절했다 = **설정됨**
  #   · 401 (www-authenticate 있음)  → 인증 **미들웨어**가 낸 것이다. 그 경로를 모르는
  #                                    옛 판이 떠 있다는 뜻 → 아직 배포 안 됨
  #
  # ⚠ 처음엔 401 을 그냥 "설정됨" 으로 읽었다가 **가짜 초록**을 낼 참이었다. dev 의 옛 ste 가
  #   그 경로를 몰라 미들웨어 401 을 냈고, 겉모습이 똑같았다. 헤더로 갈라야 한다(실측 확인).
  _ste_sso_hdr="$(curl -s -D - -o /dev/null -m 4 -X POST \
      -H 'X-Heax-Gateway-Secret: probe-not-a-secret' -H 'X-Heax-User-Email: probe@invalid' \
      "http://127.0.0.1:8088/ste/api/auth/sso" 2>/dev/null || true)"
  _ste_sso_code="$(printf '%s' "$_ste_sso_hdr" | sed -n 's|^HTTP/[0-9.]* \([0-9]*\).*|\1|p' | tail -1)"
  if printf '%s' "$_ste_sso_hdr" | grep -qi '^www-authenticate:'; then _ste_sso_mw=1; else _ste_sso_mw=0; fi
  case "${_ste_sso_code:-000}/$_ste_sso_mw" in
    401/0) # 1차: 핸들러가 살아 있고 시크릿이 **어떤 값이든** 설정돼 있다. 그런데 이것만으로는
           # **포털과 같은 값인지** 모른다 — 포털 start.sh 와 헤드 installer 가 각자 난수를 만드므로
           # 불일치는 정상 경로에서 생기고, 그 상태면 "로그인은 되는데 ste 만 401" 인 채로 초록이었다
           # (2026-09-24 적대 검토). 그래서 2차로 **실제 값**을 verify 에 친다(루프백 8088 — 박스 밖으로
           # 안 나간다). 204 = 같다 · 401 = 다르다 · 404 = 헤드에 verify 가 없는 옛 판.
           if [ -n "${STE_SSO_SECRET:-}" ]; then
             # 시크릿은 argv 로 넘기지 않는다(ps 에 보인다) — curl 설정을 stdin 으로 준다(-K -).
             _ste_vfy="$(printf 'header = "X-Heax-Gateway-Secret: %s"\n' "$STE_SSO_SECRET" \
                 | curl -s -o /dev/null -w '%{http_code}' -m 4 -X POST -K - \
                 "http://127.0.0.1:8088/ste/api/auth/sso/verify" 2>/dev/null || echo 000)"
             case "$_ste_vfy" in
               204) ok "ste 자격중계    양쪽 설정됨 **그리고 같은 값** (verify 204)" ;;
               401) fail "ste 자격중계    **양쪽 시크릿이 다르다**(verify 401) — 로그인은 되는데 ste 만 401 인 상태"
                    echo "    맞추기: FORCE_SSO_SECRET=1 SmartTwinExplorer/deploy/sync-sso-secret.sh  (포털 값으로 덮는다)" ;;
               404) bad "ste 자격중계    설정은 됐는데 헤드 판이 verify 를 모른다(404) — 일치 여부 미확인. 헤드 코드 갱신 뒤 다시 본다" ;;
               *)   bad "ste 자격중계    verify 응답 $_ste_vfy — 일치 여부 미확인" ;;
             esac
           else
             bad "ste 자격중계    핸들러는 살아 있는데 포털 쪽 값이 비어 일치 여부를 못 본다"
           fi ;;
    401/1) fail "ste 자격중계    ste 에 **옛 판이 떠 있다** — /api/auth/sso 를 모른다(미들웨어가 401)"
           echo "    (cae00) infra/scripts/deploy-ste.sh — Drive 스테이징의 새 코드를 헤드노드에 반영" ;;
    404/*) fail "ste 자격중계    **ste 헤드노드에 시크릿이 없다**(404) — 포털 로그인으로 ste 가 열리지 않는다"
           echo "    (cae00) SmartTwinExplorer/deploy/refresh-code.sh 가 포털 infra/.env 의 값을 헤드에 심는다" ;;
    000/*) bad "ste 자격중계    확인 못 함(프록시 무응답) — 위 ste 라우트 항목을 먼저 본다" ;;
    *)     bad "ste 자격중계    예상 못 한 응답 ${_ste_sso_code:-000} — 401/404 가 아니다" ;;
  esac
  if [ -z "${STE_SSO_SECRET:-}" ]; then
    fail "ste 자격중계    **포털 쪽 시크릿이 비었다** — 포털을 재기동하면 start.sh 가 만든다"
  fi

  # R1 — 프록시 프로브는 본문만 보면 서로 다른 실패(라우트 미반영 vs upstream 도달불가)를 한
  #   메시지로 뭉갠다. 상태코드로 분기해 오진을 막는다.
  STE_RESP="$(curl -s -m 4 -w '\n%{http_code}' http://127.0.0.1:8088/ste/api/health 2>/dev/null || true)"
  STE_CODE="${STE_RESP##*$'\n'}"; STE_BODY="${STE_RESP%$'\n'*}"
  if printf '%s' "$STE_BODY" | grep -q 'smart-twin-explorer'; then
    ok  "ste 프록시      :8088 → 백엔드 응답 확인"
  elif [ -z "$STE_CODE" ] || [ "$STE_CODE" = "000" ] || { [ "$STE_CODE" -ge 502 ] 2>/dev/null; }; then
    bad "ste 프록시      :8088 → upstream($STE_UP) 도달 불가 [$STE_CODE]. nginx 라우트는 정상. 비치명"
  else
    bad "ste 프록시      :8088 → 포털 SPA 가 돌아온다 (nginx /ste/ location 미반영, 비치명)"
  fi
elif [ "$_STE_SRC" = "routes.local.env" ]; then
  ok "ste — 이 박스에서는 서빙 안 함(routes.local.env 에서 비활성). 라우트도 만들지 않는다."
else
  hwax_skip "ste(SmartTwinExplorer)" "라우트 미설정 — routes.local.env 에 ste= 가 없어 프록시·자격중계·MCP 위임을 셋업하지 않았다" "teleport 박스: 1d 자동 기록(HWAX_STE_AUTOROUTE=1 기본, transport.env 필요) · direct 박스: routes.local.env 에 ste=http://<헤드>:15810/ 를 적고 재실행"
fi
# ── 사람별 위임 일반 앱(PER_USER_SSO_APPS — simflow · arp · odb-hub · MX 백서 …)의 비밀이 상대와 같은가(docs/request-1027 HP-26) ──
# ste 와 같은 꼴 — 게이트웨이가 **실제로 쥔** 위임(config 의 per_user_sso 중 managed_by=PER_USER_SSO_APPS)마다 위임 주소의 /verify 에 그
# 비밀을 친다. 204 같다 · 401 다르다 · 404 · 405 상대에 verify 창구가 없다. 상대가 비밀을 바꾸면 사람 호출만 실패하고 업데이트는 초록이던
# 자리다. 비밀은 파이썬이 config 에서 읽어 헤더로만 보낸다(argv · 화면에 싣지 않는다). 프록시는 이 셸의 설정을 따른다(게이트웨이와 같다).
_gw_cfg="${GW_DIR:+$GW_DIR/gateway_config.json}"
if [ -n "$_gw_cfg" ] && [ -f "$_gw_cfg" ]; then
  _vrows="$(python3 - "$_gw_cfg" <<'PY' 2>/dev/null
import json, sys, urllib.error, urllib.request
try:
    pu = (json.load(open(sys.argv[1], encoding="utf-8")).get("heax_registry") or {}).get("per_user_sso") or {}
except Exception:
    raise SystemExit(1)
for k, c in sorted(pu.items()):
    if not isinstance(c, dict) or c.get("managed_by") != "PER_USER_SSO_APPS" or not c.get("sso_url") or not c.get("secret"):
        continue
    req = urllib.request.Request(str(c["sso_url"]).rstrip("/") + "/verify", data=b"", method="POST",
                                 headers={"X-Heax-Gateway-Secret": str(c["secret"])})
    try:
        code = urllib.request.urlopen(req, timeout=6).status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception:
        code = 0
    print(k, code)
PY
)" || _vrows=""
  while read -r _vk _vc; do
    [ -n "$_vk" ] || continue
    case "$_vc" in
      204) ok "사람별 위임 $_vk  비밀이 상대와 같다(verify 204)" ;;
      401) fail "사람별 위임 $_vk  **비밀이 상대와 다르다**(verify 401) — 그 앱의 사람별 호출이 전부 실패한다. 상대 앱의 위임 비밀과 HWAXMcpGateway/provision.env 의 그 앱 <접두>_SSO_SECRET 을 맞추고 update-all" ;;
      404|405) hwax_skip "사람별 위임 $_vk 비밀 대조" "상대에 verify 창구가 없다(HTTP $_vc) — 비밀이 어긋나면 사람 호출이 실패해서야 드러난다" \
                 "상대 앱이 POST <위임 주소>/verify(같으면 204 · 다르면 401)를 갖추면 update-all 이 본다" ;;
      0)   bad "사람별 위임 $_vk  verify 에 닿지 못했다 — 일치 여부 미확인(상대가 내려갔거나 주소 · 프록시 · 인증서 문제)" ;;
      *)   bad "사람별 위임 $_vk  verify 응답 HTTP $_vc — 일치 여부 미확인" ;;
    esac
  done <<<"$_vrows"
fi
H="$(gw_health)"
if [ -n "$H" ] && json_ok "$H"; then
  # HEAX Hub 앱 0개는 집계에 든다(docs/request-1027 HP-09) — 종전엔 print 만 해서 heax 앱 9개가 챗에서 빠져도 초록이었다.
  # 2 = 레지스트리는 있는데 앱을 못 찾음(⚠ — 기동 직후 폴링 전일 수 있다) · 3 = 레지스트리 없음(허브가 있는 박스면 ✗).
  _hx=0
  H="$H" python3 - <<'PY' || _hx=$?
import json, os
h = json.loads(os.environ["H"])
backends = h.get("backends") or {}
parts = " ".join(k + "=" + ("up" if v else "DOWN") for k, v in sorted(backends.items()))
print(f"  · gateway {h.get('tools')} tools | {parts}")
# HEAX Hub 앱은 heax_registry 폴링으로 heax-* 백엔드로 동적 발견된다 — 하나도 없으면 등록/폴링 문제.
heax = {k: v for k, v in backends.items() if k.startswith("heax") and k != "heax_registry"}
if heax:
    print("  · HEAX Hub 앱 발견: " + ", ".join(f"{k}={'up' if v else 'DOWN'}" for k, v in sorted(heax.items())))
elif "heax_registry" in backends:
    raise SystemExit(2)
else:
    print("      §5 가 heax-hub 에서 MCP 토큰을 자동 발급해 heax_registry 를 만드는데 실패했을 수 있다:")
    print("      heax-hub 백엔드(:4040)·DB 기동과 admin 유저 존재를 확인하라(provision-config.sh 로그의")
    print("      'heax MCP 토큰' 라인). 최후 수동: provision.env 에 HEAX_MCP_TOKEN 설정 후 재실행.")
    raise SystemExit(3)
PY
  case "$_hx" in
    2) bad "HEAX Hub 앱 0개 발견 — heax_registry 는 있으나 폴링이 앱을 못 찾음(레지스트리에 앱 미등록/미기동?). 챗에 열충격·재료·적층 도구가 안 뜬다" ;;
    3) if [ -n "$(find_repo HEAXHub)" ]; then
         fail "HEAX Hub 앱 0개 — heax_registry 미구성(토큰 · 앱 목록 주소 없음). 챗에서 리스크 · StepForge · DynaForge · 재료 도구가 빠졌다"
       else
         bad "HEAX Hub 앱 0개 — heax_registry 미구성(이 박스엔 HEAXHub 가 없다)"
       fi ;;
  esac
  # ── ste 가 이 박스에서 쓰이면(STE_ROUTED=1) 게이트웨이 ste 백엔드가 **떠 있어야** 한다 ──────
  # /health.backends[k] 는 DOWN 이어도 **키는 남고 값만 false** 다. §5 는 키 유무만 봐서 "빠진 백엔드
  # 없음" 을 내고, DOWN 분기는 "매핑된 서비스 없음(수동 확인)" 에 그친다 — 그래서 cae00 에서 ste MCP 가
  # 죽어 있어도 exit 0 이었다(2026-09-24 적대 검토). 여기서 값을 보고 fail 을 세운다.
  if [ "${STE_ROUTED:-0}" = 1 ]; then
    _ste_gw="$(H="$H" python3 -c 'import json,os;b=(json.loads(os.environ["H"]).get("backends") or {});print("up" if b.get("ste") is True else ("absent" if "ste" not in b else "down"))' 2>/dev/null || echo unknown)"
    case "$_ste_gw" in
      up)     ok "ste MCP         게이트웨이가 ste 백엔드에 붙어 있다 (도구 8종)" ;;
      down|absent)
        # 원인 대부분은 게이트웨이가 ste MCP(:15812)에 못 닿는 것이다. cae00 은 SSH 터널이라
        # 15810 만 열고 15812 를 안 열면 **정확히 이 모양**이다 — 그래서 포트를 직접 찔러 가른다.
        # 살아 있으면 GET /mcp 가 406(Accept 없음) 또는 200, 죽었으면 000 (dev 실측).
        # `|| echo 000` 을 붙이지 않는다 — curl 은 연결 실패에도 -w 로 이미 000 을 찍어 둘이 겹쳐 '000000' 이 됐다(사용자 화면 실측).
        _mcp_probe="$(curl -s -o /dev/null -w '%{http_code}' -m 4 "${STE_MCP_URL:-http://127.0.0.1:15812/mcp}" 2>/dev/null)" || true
        _mcp_probe="${_mcp_probe:-000}"
        case "$_mcp_probe" in
          200|405|406) fail "ste MCP         :15812 는 살아 있는데 게이트웨이 ste 백엔드가 $_ste_gw — 게이트웨이 재기동 필요(정적 백엔드는 /refresh 로 안 붙는다)" ;;
          *) fail "ste MCP         ${STE_MCP_URL:-http://127.0.0.1:15812/mcp} 에 아무것도 없다($_mcp_probe) — ste 도구 8종이 통째로 안 뜬다"
             case "${STE_MCP_URL:-}" in *127.0.0.1*|*localhost*)
               # §2d 가 이미 터널을 세우려 시도했다. 그래도 000 이면 남은 원인은 로컬 리스너 유무로 갈린다 —
               # 리스너가 없으면 터널이 그 포트를 못 열었고(§2d 출력), 있으면 헤드에서 15812 로 가는 연결이 거부된 것이다.
               echo "    (cae00) §2d 가 터널을 세우려 했는데도 000 이다. 로컬 리스너: $(ss -ltn 2>/dev/null | grep -c '127.0.0.1:15812 ')개"
               echo "    · 0개면 터널이 그 포트를 못 열었다 — 위 §2d 의 journal·'유닛이 아닌 pid' 줄을 보라"
               echo "    · 1개면 헤드에서 127.0.0.1:15812 로 가는 연결이 거부됐다 — 진단 한 화면: ./infra/scripts/ste-doctor.sh"
               echo "      (그 화면이 헤드의 listen 주소와 '헤드 자기 자신 curl /mcp' 결과를 같이 보여 준다)" ;;
             esac ;;
        esac ;;
      *) bad "ste MCP         게이트웨이 /health 를 못 읽어 판정 불가" ;;
    esac
    # ── 게이트웨이의 ste 사용자 위임·사람 신분 실호출(docs/ste-cae00 D-30) ────────────────────────────
    # 위 '자격중계' 는 **포털**의 시크릿이다. 게이트웨이는 provision 때 복사한 값을 쥔다 — 위임이 없거나 값이 갈리면
    # ste 도구가 "Error executing tool …" 로 실패하는데 위 항목은 전부 초록이었다. 실호출은 그 사람 명의로 ste 토큰을
    # 받으므로 이메일이 있어야 한다 — 없으면 안 켠 기능으로 남긴다.
    if [ "$_ste_gw" = up ]; then
      _dj="$(STE_SSO_SECRET="${STE_SSO_SECRET:-}" GATEWAY_CONFIG="${GW_DIR:-/nonexistent}/gateway_config.json" \
             python3 "$SELF_REPO/infra/scripts/ste-gateway-check.py" deleg --json 2>/dev/null)"; _drc=$?
      _dd="$(printf '%s' "$_dj" | python3 -c 'import json,sys;print(json.load(sys.stdin).get("detail",""))' 2>/dev/null)"
      case "$_drc" in
        0) ok "ste 사용자 위임  게이트웨이 설정 있음 · $_dd" ;;
        1) fail "ste 사용자 위임  $_dd" ;;
        *) bad "ste 사용자 위임  판정 불가 — ${_dd:-ste-gateway-check.py 출력 없음}" ;;
      esac
      _probe_as="$(_ra_envv HWAX_STE_PROBE_EMAIL)"
      _mcppy="${AGENT_DIR:+$AGENT_DIR/.venv/bin/python}"
      if [ -z "$_probe_as" ]; then
        hwax_skip "ste 사람 신분 실호출" "infra/.env 에 HWAX_STE_PROBE_EMAIL 이 없어 잡 목록·cluster_info 를 사람 명의로 불러 보지 않았다(토큰 경로·slurm 경로 미확인)" "infra/.env 에 HWAX_STE_PROBE_EMAIL=<ste 권한이 있는 본인 이메일>"
      elif [ ! -x "${_mcppy:-/nonexistent}" ]; then
        bad "ste 사람 신분   mcp 모듈이 있는 python(${_mcppy:-HWAXAgentServer/.venv})을 못 찾아 실호출을 못 했다"
      else
        _pj="$(GATEWAY_CONFIG="${GW_DIR:-/nonexistent}/gateway_config.json" "$_mcppy" "$SELF_REPO/infra/scripts/ste-gateway-check.py" probe --as "$_probe_as" --json 2>/dev/null)"
        while IFS=$'\t' read -r _pk _pv _pd; do
          [ -n "$_pk" ] || continue
          if [ "$_pv" = ok ]; then ok "ste 사람 신분   $_pk — $_probe_as 로 실호출 성공 $_pd"
          else fail "ste 사람 신분   $_pk — $_probe_as: $_pv $_pd"; fi
        done <<<"$(printf '%s' "$_pj" | python3 -c '
import json,sys
d=json.load(sys.stdin)
if d.get("error"): print("접속\tfail\t"+d["error"][:300])
for s in d.get("steps",[]):
    print(("토큰 경로" if s["what"]=="token" else "slurm 경로")+"\t"+s["verdict"]+"\t"+(s.get("detail") or "").replace("\t"," ")[:300])
' 2>/dev/null)"
        [ -n "$_pj" ] || fail "ste 사람 신분   ste-gateway-check.py probe 가 아무것도 내지 않았다"
      fi
    fi
  fi
  # ── 포털 권한 정책이 게이트웨이에 **실려 있어야** 한다 ────────────────────────────────
  # 안 실리면 `_backend_allowed` 가 정책 없음 = 전원 허용으로 판정한다. 그 상태에서 per_user 백엔드
  # (ste·kooremapper)를 부르면 시크릿을 쥔 게이트웨이가 **임의 이메일로 계정을 JIT 생성**한다.
  # 새 클론(캐시 파일 없음)·옛 포털(404) 에서 생기고, 아무도 이 값을 안 봤다.
  _pol="$(H="$H" python3 -c 'import json,os;print(int(json.loads(os.environ["H"]).get("access_policy_loaded") or 0))' 2>/dev/null || echo -1)"
  if [ "$_pol" = "0" ]; then
    fail "권한 정책        게이트웨이에 포털 권한 정책이 **안 실렸다**(access_policy_loaded=0) — 전 백엔드가 전원에게 열린다"
    echo "    포털 /internal/access/policy 가 200 인지, 게이트웨이가 GATEWAY_SHARED_TOKEN 으로 그것을 받는지 본다(60초마다 재시도)"
  fi
  # ── 이 박스의 게이트웨이 백엔드가 **전부** 권한 표(access.yaml)에 있어야 한다 ─────────────────────
  # 표에 없는 백엔드는 allowed_groups 가 비면 **아무나**, 있으면 그 키를 발급할 수 없어 **아무도** 못 쓴다(2026-10-01 cae00:
  # simflow 도구 21개 전원 공개 · plm-defect 전원 차단, 5차 요청 §2). CI 시험은 dev 백엔드만 본다 — cae00 에만 있는 백엔드는 여기서만
  # 잡힌다. 대조 상대는 게이트웨이의 60초 캐시가 아니라 **포털의 지금 표**다(방금 표를 고친 실행이 옛 캐시로 빨개지지 않게).
  if [ -n "${GW_DIR:-}" ] && [ -f "$GW_DIR/gateway_config.json" ]; then
    # 시크릿은 argv 에 싣지 않는다 — curl 설정을 stdin(-K -)으로 준다
    _apol="$(python3 -c 'import json,sys;print("header = \"Authorization: Bearer %s\"" % json.load(open(sys.argv[1]))["_gateway"]["token"])' \
               "$GW_DIR/gateway_config.json" 2>/dev/null \
             | curl -s -m 5 -K - http://127.0.0.1:8723/internal/access/policy 2>/dev/null || true)"
    _unlisted="$(H="$H" P="$_apol" python3 -c '
import json, os
pol = (json.loads(os.environ["P"]) or {}).get("backends")
if not isinstance(pol, dict): raise SystemExit(1)
print(" ".join(sorted(set(json.loads(os.environ["H"]).get("backends") or {}) - set(pol))))' 2>/dev/null)" || _unlisted="?"
    case "$_unlisted" in
      "?") bad "권한 표 대조     포털 /internal/access/policy 를 못 읽었다(공유 시크릿·포털 상태) — 표에 없는 백엔드를 못 본다" ;;
      "")  ok "권한 표 대조     게이트웨이 백엔드가 전부 access.yaml 에 있다" ;;
      *)   fail "권한 표 구멍     access.yaml 에 없는 게이트웨이 백엔드: $_unlisted — 아무나 쓰거나 아무도 못 쓴다"
           echo "    backend/config/access.yaml 의 플랫폼 gateway: 에 더한다(재기동 불필요 — 게이트웨이가 60초 안에 받는다)"
           echo "    이 박스에만 있는 백엔드면 추적 파일 대신 backend/config/access.local.yaml(gitignore 오버레이)에 적는다" ;;
    esac
  else
    hwax_skip "권한 표 대조" "게이트웨이 리포(gateway_config.json)를 못 찾았다 — 공유 시크릿 없이는 포털 정책을 못 읽는다" "HWAXMcpGateway 를 형제 리포로 두고 재실행"
  fi
  # ── RA 사용자 위임 — 게이트웨이가 포털에 '이 사람의 RA 토큰' 을 물을 수 있어야 한다 ───────────────
  # 못 물으면 연결을 등록한 사람의 RA 글도 서비스 토큰 주인 명의로 올라갔다(2026-09-29 — config 의 portal.api_base 가
  # --force 로 사라져 게이트웨이가 묻지도 않았다). 지금 게이트웨이는 못 물으면 RA 호출을 **거부**한다 — 그래서 배포가
  # 공유 시크릿 짝(게이트웨이 GW_TOKEN = 포털 GATEWAY_SHARED_TOKEN)을 직접 본다. 없는 이메일로 물어 404 면 통과다.
  if [ -n "${GW_DIR:-}" ] && [ -f "$GW_DIR/gateway_config.json" ] \
     && python3 -c 'import json,sys;sys.exit(0 if "reportarchive" in json.load(open(sys.argv[1])) else 1)' "$GW_DIR/gateway_config.json" 2>/dev/null; then
    # 게이트웨이가 실제로 묻는 주소 — gateway.py _portal_api_base() 와 같은 규칙(api_base, 없으면 jwks_url 의 origin)
    _conn_base="$(python3 -c 'import json,re,sys;p=json.load(open(sys.argv[1])).get("portal") or {};b=p.get("api_base");m=re.match(r"^(https?://[^/]+)",p.get("jwks_url") or "");print(str(b).rstrip("/") if b else (m.group(1) if m else ""))' \
                    "$GW_DIR/gateway_config.json" 2>/dev/null)"
    # 시크릿은 argv 에 싣지 않는다 — curl 설정을 stdin(-K -)으로 준다
    _conn_code="$(python3 -c 'import json,sys;print("header = \"Authorization: Bearer %s\"" % json.load(open(sys.argv[1]))["_gateway"]["token"])' \
                    "$GW_DIR/gateway_config.json" 2>/dev/null \
                  | curl -s -o /dev/null -w '%{http_code}' -m 5 -K - \
                      "${_conn_base:-http://127.0.0.1:8723}/internal/connections/reportarchive?email=hwax-probe%40invalid" 2>/dev/null)"
    IFS=$'\t' read -r _cv _ct <<<"$(_ra_conn_verdict "${_conn_code:-000}")"
    # 짝이 맞아도 떠 있는 게이트웨이가 옛 판이면(§4 의 갱신 실패 — 살아 있으면 재기동을 생략한다) 못 물을 때 조용히
    # 공용 토큰으로 폴백한다. ✓ 는 두 조건이 다 설 때만 — §4 뒤에는 디스크 코드가 떠 있는 코드다(지문·리스너 판정).
    if [ "$_cv" = ok ] && ! grep -q '_ConnLookupError' "$GW_DIR/gateway.py" 2>/dev/null; then
      _cv=fail; _ct="RA 사용자 위임    공유 시크릿 짝은 맞지만 게이트웨이가 옛 판이다(못 물으면 공용 토큰으로 폴백) — §4 의 mcp-gateway 갱신 실패부터 고친다"
    fi
    case "$_cv" in ok) ok "$_ct" ;; *) fail "$_ct" ;; esac
  else
    hwax_skip "RA 사용자 위임 점검" "게이트웨이 config 에 reportarchive 백엔드가 없다(또는 게이트웨이 리포를 못 찾았다)" "RA 에서 PAT(rat_…)를 발급해 HWAXMcpGateway/provision.env 에 RAT_TOKEN=<값> 을 적고 재실행(§5)"
  fi
  # ste 관련 빨강이 하나라도 있으면 한 화면 진단을 가리킨다 — 항목마다 어떻게 쟀는지까지 찍는다.
  if [ "${STE_ROUTED:-0}" = 1 ] && printf '%s' "${FAIL_ITEMS:-}" | grep -q "ste"; then
    echo "    진단 한 화면: ./infra/scripts/ste-doctor.sh   (--report 로 JSON)"
  elif [ "$_pol" != "-1" ]; then
    ok "권한 정책        게이트웨이에 백엔드 ${_pol}개분 적재됨"
  fi
fi

# heax-hub dist base 검증 — 앱 '열기'는 window.open(BASE_URL + '/apps/<id>/') 로 열린다.
# dist 가 base=/ 로 잘못 빌드되면 BASE_URL=/ → '/apps/<id>/' 로 포털 루트에서 열려 404 가 난다
# (정상은 base=/heax-hub/ → '/heax-hub/apps/<id>/'). 서빙 HTML 의 자산 경로로 base 를 판정한다.
HH="$(curl -s -m 4 http://127.0.0.1:4180/ 2>/dev/null || true)"
if [ -n "$HH" ]; then
  if printf '%s' "$HH" | grep -q '/heax-hub/assets/'; then
    ok "heax-hub dist base=/heax-hub/ — 앱 '열기' 링크 정상"
  elif printf '%s' "$HH" | grep -q '"/assets/\|src="/assets'; then
    bad "heax-hub dist base=/ 로 잘못 빌드 — 앱 '열기'가 /apps/<id>/ 로 열려 포털 루트 404."
    echo "      해결: (빌드호스트) VITE_BASE_PATH=/heax-hub/ pnpm --dir frontend build →"
    echo "            build-all-to-drive.sh heax → cae00 에서 deploy-all-from-drive.sh 재배포."
  fi
fi

# 호스팅 웹앱 실제 서빙 프로브 — MCP 앱(thermal_shock·laminate)은 위 gateway backend 로 판정되지만,
# 순수 웹앱(materialtwin_web·voice_recorder)은 Caddy 가 /apps/<id>/ 로 직접 서빙해 게이트웨이엔
# 안 잡힌다. SIF 교체 후 앱 인스턴스가 미기동이면 여기서 404 로 잡힌다(과거엔 루트만 봐서 조용히 통과).
# reconcile 이 부팅 직후 도는 데 시간이 걸릴 수 있어 몇 번 재시도.
# 과거엔 (a) 하드코딩한 2개만, (b) Caddy(:4180) 직접만, (c) HTML 루트만 봤다. 그래서 실제
# 파손 — 브라우저가 요청하는 자산이 nginx(:8088)에서 포털 SPA 로 떨어져 JS 자리에 HTML 이
# 200 으로 오던 것 — 을 전부 통과시켰다. 이제 (a) 등록된 앱 전체를, (b) 사용자와 같은
# nginx 경유로, (c) 첫 자산까지 받아 Content-Type 이 HTML 로 바뀌지 않는지 본다.
# 경로를 하드코딩하면 안 된다 — cae00 은 ~/Projects/HEAXHub 라 여기가 어긋나 폴백 목록
# ("materialtwin_web voice_recorder") 2개만 검사했다(cae00 실행 로그로 확인).
HEAX_STATE_DIR="${HEAX_STATE_DIR:-${HEAX_DIR:-$HOME/claude/HEAXHub}/var/integration_state}"
heax_apps=""
[ -d "$HEAX_STATE_DIR" ] && heax_apps="$(ls "$HEAX_STATE_DIR"/*.json 2>/dev/null | while read -r f; do basename "$f" .json; done)"
[ -n "$heax_apps" ] || heax_apps="materialtwin_web voice_recorder"
# HP-77 — 매니페스트(integrations/<앱> · ext_<앱> · 박스 manifest.local.yaml)가 없는 앱의 상태 파일은 걷어 낸 앱의 잔재다.
#   ✗ 로 세지 않고(종료코드 1 을 세우던 것) '남은 상태 파일' ⚠ 로 알린다. 이름은 상태 파일이 _ · 폴더가 - 일 수 있어 둘 다 본다.
_heax_root="$(dirname "$(dirname "$HEAX_STATE_DIR")")"
_heax_has_manifest() {
  local a="$1" d="${1//_/-}" m
  for m in "$_heax_root/integrations/$a" "$_heax_root/integrations/$d" "$_heax_root/integrations/ext_$a" "$_heax_root/integrations/ext_$d" \
           "$_heax_root/ext_$a" "$_heax_root/ext_$d"; do
    [ -d "$m" ] && return 0
  done
  find "$_heax_root" -maxdepth 3 -name manifest.local.yaml 2>/dev/null | xargs -r grep -qsE "(^|[^a-z0-9_-])($a|$d)([^a-z0-9_-]|\$)" && return 0
  return 1
}
heax_stale=""
if [ -d "$_heax_root/integrations" ]; then
  _kept=""
  for _a in $heax_apps; do
    if _heax_has_manifest "$_a"; then _kept="$_kept $_a"; else heax_stale="$heax_stale $_a"; fi
  done
  heax_apps="${_kept# }"
fi

# ── 외부 MCP 카탈로그 최신화 ─────────────────────────────────────────────────
# 앱을 재배포해도 게이트웨이 카탈로그는 재활 주기(기본 60s)가 돌아야 바뀐다. 그 전에
# 판정하면 **옛 도구 목록으로 초록을 찍는다.** 실제로 그렇게 놓쳤다 — StepForge 가 intake·
# set_project_meta 를 추가했는데 배포된 SIF 가 낡아 게이트웨이에 없었고, 포털이 그 도구를
# 부르다 'unknown tool: intake' 로 터졌다(2026-09-01).
#
# 그래서 여기서 즉시 갱신시키고(POST /refresh — 주기 루프와 같은 코드), 무엇이 늘고
# 줄었는지 **도구 이름으로** 보고한다. 수만 보면 1개 추가 + 1개 삭제가 '변화 없음'이 된다.
# 트리거가 없는 옛 게이트웨이면 한 주기를 기다렸다가 넘어간다(기능 저하 없이 동작).
_tm_snapshot() { curl -s -m 6 http://127.0.0.1:9110/tools-map 2>/dev/null || true; }
TM_BEFORE="$(_tm_snapshot)"
GW_TOK="$(python3 - "$GW_DIR/gateway_config.json" <<'PY' 2>/dev/null || true
import json, sys
try: print(json.load(open(sys.argv[1]))["_gateway"].get("token", ""))
except Exception: pass
PY
)"
if [ -n "$GW_TOK" ]; then
  # ⚠ 타임아웃을 넉넉히 잡는다. /refresh 는 백엔드마다 liveness(10s) + 재연결(10s)을 쓸 수
  #   있어 14개가 모두 불통이면 최악 280s 다 — 그리고 **배포 직후가 정확히 그 상황**이라
  #   이 스크립트가 가장 자주 만나는 조건이다. 90s 로 자르면 성공할 갱신을 '실패'로 보고
  #   폴백 sleep 까지 더 하게 된다(느려지고 결과도 틀린다).
  RF="$(curl -s -m "${GATEWAY_REFRESH_TIMEOUT:-300}" -X POST -H "Authorization: Bearer $GW_TOK" \
        http://127.0.0.1:9110/refresh 2>/dev/null || true)"
  if [ -n "$RF" ] && json_ok "$RF"; then
    echo "  · MCP 카탈로그 갱신: $(RF="$RF" python3 -c '
import json, os
d = json.loads(os.environ["RF"])
if not d.get("ok"): print("실패 —", d.get("error", "?")); raise SystemExit
down = [k for k, v in (d.get("backends") or {}).items() if not v]
# f-string 안 \" 는 셸 홑따옴표 래핑을 거치면 SyntaxError 다(cae00 실측) — 문자열 조립로 회피.
msg = "도구 %s→%s" % (d.get("tools_before"), d.get("tools"))
if d.get("changed"): msg += " (변화 있음)"
if down: msg += " · 불통 백엔드 %d: %s" % (len(down), " ".join(sorted(down)))
print(msg)')"
  else
    echo "  · /refresh 미지원 또는 실패 — 재활 주기를 기다린다(${GATEWAY_REVIVE_WAIT:-65}s)"
    sleep "${GATEWAY_REVIVE_WAIT:-65}"
  fi
else
  echo "  · 게이트웨이 토큰을 못 읽어 카탈로그 갱신을 생략했다(gateway_config.json 확인)"
fi

# MCP 노출 앱은 /apps/<id>/ 루트 코드로 판정할 수 없다 — MCP 는 하위경로(/mcp)라 루트가
# 404/401 인 게 정상이다(실측: kooremapper_mcp·web_research_mcp 404, laminate·thermal 401).
# 그래서 게이트웨이 /tools-map 의 도구 수로 본다. DynaForge 처럼 프록시 대상 업스트림이
# 죽으면 '등록은 멀쩡한데 도구가 0개'가 되는데, 루트 코드만 보면 이걸 영영 못 잡는다.
TM="$(_tm_snapshot)"

# 갱신 전후 도구 **이름** 차이 — 외부 MCP 가 무엇을 새로 내놓았고 무엇을 거뒀는지.
if [ -n "$TM_BEFORE" ] && [ -n "$TM" ] && json_ok "$TM_BEFORE" && json_ok "$TM"; then
  _tmb="$(mktemp)"; _tma="$(mktemp)"; printf '%s' "$TM_BEFORE" > "$_tmb"; printf '%s' "$TM" > "$_tma"
  _dtc=0; _dt="$(python3 - "$_tmb" "$_tma" <<'PY'
import json, sys
a = json.load(open(sys.argv[1], encoding="utf-8")).get("map") or {}
b = json.load(open(sys.argv[2], encoding="utf-8")).get("map") or {}
added, gone = sorted(set(b) - set(a)), sorted(set(a) - set(b))
if not added and not gone:
    raise SystemExit
by = {}
for n in added: by.setdefault(b[n], {"+": [], "-": []})["+"].append(n)
for n in gone:  by.setdefault(a[n], {"+": [], "-": []})["-"].append(n)
print("· 도구 변화:")
for bk, d in sorted(by.items()):
    bits = []
    if d["+"]: bits.append("+" + " +".join(d["+"][:8]) + (" …" if len(d["+"]) > 8 else ""))
    if d["-"]: bits.append("-" + " -".join(d["-"][:8]) + (" …" if len(d["-"]) > 8 else ""))
    print(f"    {bk}: " + "  ".join(bits))
PY
)" || _dtc=$?
  rm -f "$_tmb" "$_tma"
  [ -n "$_dt" ] && printf '%s\n' "$_dt" | sed 's/^/  /'
  [ "$_dtc" = 0 ] || bad "도구 변화(갱신 전후)를 견주지 못했다 — 지도 해석 실패(rc $_dtc)"
fi
MCP_COUNTS=""   # "<id> <도구수> <연결1/0>" 줄 목록
TM_OK=1
if [ -n "$TM" ] && json_ok "$TM"; then
  _tmf="$(mktemp)"; printf '%s' "$TM" > "$_tmf"; _mcrc=0
  MCP_COUNTS="$(python3 - "$_tmf" <<'PY'
import json, sys
for a in json.load(open(sys.argv[1], encoding="utf-8")).get("apps") or []:
    name = a.get("app") or ""
    if name.startswith("heax-"):
        print(name[5:], a.get("tool_count") or 0, 1 if a.get("reachable") else 0)
PY
)" || _mcrc=$?
  rm -f "$_tmf"
  # 비어 있으면 아래 is_mcp 가 0 이 되어 MCP 앱의 정상 404 를 실패로 센다 — 못 읽었으면 그렇다고 말한다(조용한 빈 값 금지).
  [ "$_mcrc" = 0 ] || { TM_OK=0; fail "게이트웨이 /tools-map 을 해석하지 못함(rc $_mcrc) — MCP 앱 도구 수를 판정할 수 없다"; }
else
  TM_OK=0
  fail "게이트웨이 /tools-map 을 읽지 못함 — MCP 앱 도구 수를 판정할 수 없다(게이트웨이 확인)."
fi
# ── 새 앱 점검 — 처음 본 앱을 infra/.state/app-checks.json 에 적고, 붙은 지 14일 동안 영역 · 권한 행 · 이름 겹침 · 인자 설명을 본다 ──
# 지금은 손 체크리스트뿐이었다(docs/request-1029 E-6). 막지 않는다(⚠) — 권한 행이 없는 백엔드는 위 '권한 표 구멍' 이 ✗ 로 막는다.
# 기록이 없던 첫 실행은 지금 앱을 전부터 있던 것으로 적기만 한다. 권한 정책은 위 '권한 표 대조' 가 받은 것(_apol)을 파일로 넘긴다.
if [ "$TM_OK" = 1 ]; then
  _acm="$(mktemp)"; printf '%s' "$TM" > "$_acm"
  _acp=""; if [ -n "${_apol:-}" ]; then _acp="$(mktemp)"; printf '%s' "$_apol" > "$_acp"; fi
  _acrc=0
  _aco="$(python3 "$SELF_REPO/infra/scripts/app-checks.py" --tools-map "$_acm" ${_acp:+--policy "$_acp"} \
            --state "$SELF_REPO/infra/.state/app-checks.json")" || _acrc=$?
  rm -f "$_acm"; [ -n "$_acp" ] && rm -f "$_acp"
  while IFS=$'\t' read -r _ack _act; do
    case "$_ack" in ok) ok "$_act" ;; warn) bad "$_act" ;; info) echo "  · $_act" ;; esac
  done <<<"$_aco"
  [ "$_acrc" = 0 ] || bad "새 앱 점검을 하지 못했다(rc $_acrc) — python3 infra/scripts/app-checks.py 를 손으로 돌려 본다"
fi
# ── 리스크 앱이 사람의 읽기 전용 PAT 로 부르는 남의 앱 조회 도구 — 게이트웨이 읽기 판정(/tools-map tool_class)을 지나는가(docs/request-1125 HP-59) ──
# 11-01 에 odb-hub find_job 이 읽기 전용 PAT 로 막혀 리스크 앱 ECAD 가 약 48분 멈췄는데 verify 204 · 스모크 3/3 은 초록이었다. 지나지 못하면 ✗.
if [ "$TM_OK" = 1 ]; then
  _rcm="$(mktemp)"; printf '%s' "$TM" > "$_rcm"; _rcrc=0
  _rco="$(python3 "$SELF_REPO/infra/scripts/risk-cross-reads.py" --tools-map "$_rcm")" || _rcrc=$?
  rm -f "$_rcm"
  while IFS=$'\t' read -r _rck _rct; do
    case "$_rck" in ok) ok "$_rct" ;; fail) fail "$_rct" ;; info) echo "  · $_rct" ;; esac
  done <<<"$_rco"
  [ "$_rcrc" = 0 ] || bad "리스크 앱 조회 도구 점검을 하지 못했다(rc $_rcrc) — python3 infra/scripts/risk-cross-reads.py --tools-map <파일> 을 손으로 돌려 본다"
fi
# ── HE팀 운영자 점검 — 실행마다, 재기동 · 재프로비저닝을 마친 게이트웨이로 본다(docs/request-1030 HP-51 · HP-53) ──
# '! ' 는 이 박스 AIDataHub 의 운영자(dev 덤프로 들어온 것 포함)가 모는 앱이 이 게이트웨이에 없다는 줄이다 — 조직도에서 고를 수는 있어도
# 챗을 보낸 뒤에야 주의가 떴다(DW-12). '목록 밖 쓰기' 는 운영자 앱의 쓰기 꼴 도구가 정본 writes · confirm 어디에도 없다는 줄이다. '읽기를 쓰기로'
# 는 거꾸로 두 목록이 게이트웨이가 읽기로 확인한 도구를 막는다는 줄이다 — 에이전트 서버의 확인 관문(HA-29)이 그 조회마다 카드를 세운다(C-15).
# 막지 않는다(⚠). '덧씌우기' 줄은 이 박스의 he-team.local.json(docs/he-team-overlay) — 깨져 버렸으면 ✗(기본 정의로 돈다), 그 밖은 그대로 찍고
# 합친 정의의 지문을 §7 로 넘겨 에이전트 서버 확인 관문의 지문과 견준다(둘이 다르면 한쪽이 옛 판이거나 아직 다시 읽기 전이다).
# §3 의 운영자 미리보기(HP-35)는 새 덤프를 병합한 실행에만 돌고 갱신 전 게이트웨이를 본다 — 거기에 두면 덤프가 그대로인 실행은 말이 없다.
if [ "$TM_OK" = 1 ]; then
  _hpc_rc=0; _hpc="$(python3 "$SELF_REPO/infra/scripts/sync-he-personas.py" --check 2>&1)" || _hpc_rc=$?
  _hpc_gone="$(printf '%s\n' "$_hpc" | grep -E '^  ! ' || true)"
  _hpc_loose="$(printf '%s\n' "$_hpc" | grep -E '^  · 목록 밖 쓰기 he-' || true)"
  _hpc_readish="$(printf '%s\n' "$_hpc" | grep -E '^  · 읽기를 쓰기로 he-' || true)"
  # 정의의 unlisted_writes 에 까닭과 함께 일부러 둔 쓰기 — ⚠ 가 아니라 ○ 로 보이기만 한다(11-23 사용자 결정 — C-30 셋이 실행마다 ⚠ 로 서 다시 넘어왔다)
  _hpc_held="$(printf '%s\n' "$_hpc" | grep -E '^  ○ 목록 밖에 둔 쓰기 he-' || true)"
  # 선택 앱 없이 만든 운영자(정의의 optional — 이 박스 게이트웨이에 그 앱 · 도구가 없다, 11-24 cae00 넘김 1). 조직도에서 고를 수 있는 운영자가 그 칸
  # (예: 리스크 운영자의 RA 초안 도구) 없이 돈다 — 막지 않지만 사람이 알아야 한다. 옮기는 · 줄은 이것 하나다 — '· 건너뜀 he-…' 은 운영자가 이 박스에
  # 아예 만들어지지 않아 고를 수 없고(dev 덤프로 들어온 행은 위 '! ' 가 실행마다 알린다), '? 정본에 없는 he-*' 는 동기화가 손대지 않는 행이다.
  # §3 에는 두지 않는다 — §3 은 병합이 돈 실행에만 · 갱신 전 게이트웨이로 돌고, 알림은 재기동을 마친 게이트웨이로 여기 한 곳에서만 올린다(두 번 찍지 않는다 —
  # test_he_personas 의 '§3 은 어긋남만 본다' 시험).
  _hpc_part="$(printf '%s\n' "$_hpc" | grep -E '^  · 일부 he-' || true)"
  _hpc_skip="$(printf '%s\n' "$_hpc" | grep -E '^  · (목록 밖 쓰기 점검 건너뜀|AIDataHub 전문가 목록을 못 읽었다)' || true)"
  _hpc_ovl="$(printf '%s\n' "$_hpc" | grep -E '^  (·|✗) 덧씌우기' | head -1 || true)"
  HWAX_HE_FP="$(printf '%s\n' "$_hpc_ovl" | grep -oE '지문 [0-9a-f]{12}' | head -1 | cut -d' ' -f2 || true)"
  if [ "$_hpc_rc" != 0 ]; then
    bad "HE팀 운영자 점검을 하지 못했다(rc $_hpc_rc) — python3 infra/scripts/sync-he-personas.py --check 를 손으로 돌려 본다"
  elif [ -z "$_hpc_gone$_hpc_loose$_hpc_readish$_hpc_skip" ]; then
    ok "HE팀 운영자 — 모는 앱이 다 이 게이트웨이에 있고 목록 밖 쓰기 도구 · 읽기를 막는 목록이 없다"
  fi
  if [ -n "$_hpc_gone" ]; then
    bad "HE팀 운영자 $(printf '%s\n' "$_hpc_gone" | grep -c .)명의 앱이 이 게이트웨이에 없다 — 조직도에서 고르면 그 앱 도구 없이 답한다"
    printf '%s\n' "$_hpc_gone" | head -10 | sed 's/^/  /'
  fi
  if [ -n "$_hpc_loose" ]; then
    bad "HE팀 운영자 $(printf '%s\n' "$_hpc_loose" | grep -c .)명의 앱에 writes · confirm 어디에도 없는 쓰기 도구가 있다 — 이 박스에만 있는 앱이면 infra/personas/he-team.local.json, 두 박스에 다 있으면 he-team.json 의 맞는 쪽에 넣는다(docs/he-team-overlay)"
    printf '%s\n' "$_hpc_loose" | head -10 | sed 's/^/  /'
  fi
  if [ -n "$_hpc_readish" ]; then
    bad "HE팀 운영자 $(printf '%s\n' "$_hpc_readish" | grep -c .)명의 writes · confirm 이 게이트웨이가 읽기로 확인한 도구를 막는다 — 확인 관문이 그 조회마다 카드를 세운다. infra/personas/he-team.json 에서 맞는지 본다"
    printf '%s\n' "$_hpc_readish" | head -10 | sed 's/^/  /'
  fi
  [ -z "$_hpc_skip" ] || printf '%s\n' "$_hpc_skip"
  if [ -n "$_hpc_part" ]; then
    printf '%s\n' "$_hpc_part"
    # 끝 요약(○ '있는데 안 켠 것')에는 한 줄로 — 그 박스에서 켜지지 않은 운영자 기능이다(사용자 지시 09-25 '안 켠 것도 전부'). 운영자마다 한 줄씩 두면
    # 박스 내내 같은 줄 여럿이 요약을 채운다 — 운영자 키만 모으고 자세한 것은 위 줄에 둔다.
    _hpc_pk="$(printf '%s\n' "$_hpc_part" | sed -E 's/^  · 일부 ([^:]+):.*/\1/' | paste -sd, - | sed 's/,/ · /g')"
    hwax_skip_record "HE팀 운영자 선택 칸" "$(printf '%s\n' "$_hpc_part" | grep -c .)명을 이 박스에 없는 선택 앱 · 도구 없이 만든다($_hpc_pk — §6 의 '· 일부' 줄)" \
      "그 앱 · 도구를 이 박스 게이트웨이에 붙인 뒤 python3 infra/scripts/sync-he-personas.py --apply(이 박스에 둘 수 없는 앱이면 그대로 둔다)"
  fi
  [ -z "$_hpc_held" ] || printf '%s\n' "$_hpc_held"
  case "$_hpc_ovl" in
    "  ✗ "*) bad "HE팀 운영자 박스 덧씌우기를 버렸다 — 기본 정의로 돈다(확인 관문도 기본 목록만). infra/personas/he-team.local.json 을 고친다(docs/he-team-overlay/server-setup.md)"
            printf '%s\n' "$_hpc_ovl" | sed 's/^/  /' ;;
    "") ;;
    *) printf '%s\n' "$_hpc_ovl" ;;
  esac
fi

# 도구 수는 tools/list 의 응답 길이일 뿐이다 — tools/list 는 답하면서 tools/call 은 전부
# 거절하는 백엔드가 실재한다(DynaForge MCP: 도구 22개 표시, 호출 성공 0건, 2026-08-01~08-12).
# 그래서 백엔드마다 읽기 전용 도구를 실제로 몇 개 불러 본다. 판정은 백엔드 단위 '0성공'이다 —
# 개별 도구가 인자 없이 실패하는 건 정상일 수 있어서다(예: plot_curves).
SMOKE_PY="$AGENT_DIR/.venv/bin/python"    # mcp 모듈이 있는 venv(게이트웨이가 쓰는 것과 동일)

# 스모크 1회 실행 — 출력은 들여쓰기해 찍고, rc 를 그대로 돌려준다.
run_smoke() {
  local out rc
  out="$(mktemp)"
  "$SMOKE_PY" "$SELF_REPO/infra/scripts/mcp-smoke.py" >"$out" 2>&1
  rc=$?
  sed 's/^/  /' "$out"
  rm -f "$out"
  return $rc
}

# 0성공 백엔드를 고쳐 본다. 지금까지 확인된 원인은 둘이다.
#   ① kr_ PAT 만료·취소 → 재프로비저닝이 살아있는지 확인 후 재발급(provision-config.sh)
#   ② 게이트웨이가 옛 토큰을 물고 있음 → config 는 기동 시 1회만 읽으므로 재기동이 필요
# 둘 다 무해한 조치라 조건 없이 순서대로 시도하고, 마지막에 다시 검증한다.
repair_mcp() {
  # 재프로비저닝 · 게이트웨이 재기동은 도는 심의의 도구 호출을 몇 초 끊고 heax · mxwp 토큰을 다시 찍는다(docs/request-1027 HP-08 —
  # §5 의 재프로비저닝과 같은 확인). 심의가 돌거나 줄 서 있으면 건너뛴다(1). 모르면(에이전트가 답하지 않음) 종전처럼 고친다.
  local _dbusy _drc=0
  _dbusy="$(hwax_delib_busy http://127.0.0.1:9009/health)" || _drc=$?
  if [ "$_drc" = 0 ]; then
    hwax_skip "MCP 자동 복구" "도는 · 줄 선 심의(진행 대기 $_dbusy) — 재프로비저닝 · 게이트웨이 재기동이 그 도구 호출을 끊는다" \
      "심의가 끝난 뒤 update-all 을 다시 돌린다(지금 하려면 AGENT_RESTART_FORCE=1)"
    return 1
  fi
  # 게이트웨이 재기동이 한 벌이다 — 받은 판이 SDK 2.x 를 고정하는데 전용 venv 가 서지 않으면 아래 kill 뒤 start.sh 가 띄우지 않아 게이트웨이가 통째로
  # 내려간다(docs/mcp-modernize M4). 맞추고(지어야 하면 짓는다), 못 하면 아무것도 하지 않고 1 — ✗ 는 여기서 센다(○ 미룸이 아니라 사람 몫이다).
  local _gwv_note
  if command -v hwax_gw_venv_ensure >/dev/null 2>&1 && ! hwax_gw_venv_ensure "${GW_DIR:-}"; then
    _gwv_note="$(hwax_gw_venv_note_take)" || _gwv_note="위 ✗ 줄"
    fail "MCP 자동 복구(재프로비저닝 → 게이트웨이 재기동)를 하지 않았다 — 게이트웨이 전용 venv 가 서지 않았다: $_gwv_note"
    return 1
  fi
  echo "  · 자동 복구 시도 — 재프로비저닝 → 게이트웨이 재기동 → 재검증"
  # ⚠ 순서가 중요하다. --force 는 .bak 을 덮어쓰므로, 직전 config 에서 토큰을 건져 오는
  #   sync-provision-env 를 **먼저** 돌려야 한다. 반대로 하면 RAT/ODB 토큰을 못 건져
  #   reportarchive·odb-hub 가 통째로 빠진다(cae00 실사고 2026-08-12).
  if [ -n "$GW_DIR" ] && [ -x "$GW_DIR/sync-provision-env.sh" ]; then
    bash "$GW_DIR/sync-provision-env.sh" --write 2>&1 | sed 's/^/      /' || true
  fi
  if [ -n "$GW_DIR" ] && [ -f "$GW_DIR/provision-config.sh" ]; then
    ( [ -f "$GW_DIR/provision.env" ] && set -a && . "$GW_DIR/provision.env" && set +a
      bash "$GW_DIR/provision-config.sh" --force ) 2>&1 | sed 's/^/      /' || true
  fi
  if [ -n "$GW_DIR" ] && [ -x "$GW_DIR/start.sh" ]; then
    local pid port
    # 포트를 9110 으로 가정하면 안 된다 — 다른 포트를 쓰는 박스에서는 PID 를 못 찾아 kill 이
    # 조용히 지나가고, start.sh 가 "이미 응답 중"이라며 기동을 생략해 옛 토큰이 그대로 남는다.
    port="$(python3 -c 'import json,sys
try: print(json.load(open(sys.argv[1]))["_gateway"].get("port",9110))
except Exception: print(9110)' "$GW_DIR/gateway_config.json" 2>/dev/null || echo 9110)"
    pid="$(ss -tlnpH "sport = :$port" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)"
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 20); do ss -tlnH "sport = :$port" 2>/dev/null | grep -q . || break; sleep 0.5; done
    bash "$GW_DIR/start.sh" --bg 2>&1 | sed 's/^/      /' || true
    sleep 5
  fi
}

if [ -x "$SMOKE_PY" ] && [ -f "$SELF_REPO/infra/scripts/mcp-smoke.py" ]; then
  echo "  · MCP 도구 실호출 스모크"
  if run_smoke; then
    :
  else
    rc=$?
    if [ "$rc" = 3 ]; then
      # 드리프트는 토큰 문제가 아니다 — 재프로비저닝으로 안 고쳐진다. 배포본이 낡은 것이라
      # 그 앱을 재기동/재빌드해야 한다. 엉뚱한 복구를 돌리지 않고 조치만 정확히 알린다.
      fail "MCP 앱이 코드보다 오래된 배포본으로 돌고 있다(위 ✗ 줄) — 호출은 되지만 새 도구가 빠져 있다."
      if _koorm_elsewhere; then
        echo "      DynaForge(kooremapper_mcp): 이 박스 밖에서 돈다 — 운영 노드 쪽 KooRemapper 를 다시 띄운다(이 박스의 koorm_mcp 는 멈춰 둔 사본)"
      else
        echo "      DynaForge(kooremapper_mcp): (KooRemapper) apptainer instance stop koorm_mcp && bash platform/infra/scripts/start.sh"
      fi
      echo "      heax 등록 앱:              (HEAXHub) bash deploy/apptainer/redeploy-app.sh <slug> --rebuild"
      echo "      둘 다 소스가 bind-mount 라 재기동만으로 최신 코드가 물린다(빌드형은 --rebuild)."
    elif [ "$rc" = 1 ] && ! repair_mcp; then
      # 복구를 하지 않았다 — 심의가 돌아 미뤘거나(○ 장부에 까닭 — 실패로 세지 않는다) 게이트웨이 전용 venv 가 서지 않았다(repair_mcp 가 ✗ 로 이미 셌다).
      # 0성공 백엔드는 남아 있으니 경고로 보인다.
      bad "MCP 백엔드 중 호출이 전량 실패하는 것이 있다(위 ✗ 줄) — 자동 복구는 하지 않았다(위 ○ 줄 — 심의가 끝난 뒤로 미뤘다, 또는 ✗ 줄 — 게이트웨이 전용 venv)"
    elif [ "$rc" = 1 ]; then
      # 검출만 하고 끝내면 사람이 손으로 고칠 때까지 죽어 있다 — 위 repair_mcp 가 고쳤다(재프로비저닝 → 재기동).
      echo "  · 복구 후 재검증"
      if run_smoke; then
        ok "자동 복구 성공 — 0성공 백엔드가 사라졌다"
      else
        rc=$?
        case "$rc" in
          1) fail "MCP 백엔드 중 호출이 전량 실패하는 것이 있다(위 ✗ 줄) — 자동 복구로도 못 살렸다." ;;
          3) fail "토큰은 살아났지만 배포본이 코드보다 오래됐다(위 ✗ 줄) — 해당 앱을 재기동/재빌드하라." ;;
          *) fail "복구 후 MCP 스모크를 돌리지 못했다(rc=$rc) — 도구 동작 여부는 판정되지 않았다." ;;
        esac
      fi
    else
      fail "MCP 도구 스모크를 돌리지 못했다(rc=$rc) — 도구 동작 여부는 판정되지 않았다."
    fi
  fi
else
  # 검사를 못 돌린 것과 통과한 것은 다르다 — 조용히 넘어가면 '항상 통과'가 된다.
  # 예전엔 echo 만 했다. 그래서 cae00 처럼 venv 경로가 다른 박스에서는 스모크가 통째로
  # 생략된 채 초록으로 끝났고, DynaForge 가 죽어 있는 걸 아무도 못 봤다. 이제 실패로 센다.
  fail "MCP 실호출 스모크를 생략했다(python=$SMOKE_PY, script=$SELF_REPO/infra/scripts/mcp-smoke.py) — 도구 동작 미확인"
fi

# 등록 안 된 /apps/<id>/ 는 404 가 아니라 200 이 나온다 — Caddy catch-all 이 허브 SPA 를
# 돌려주기 때문이다. 자산 검사도 못 잡는다(그 SPA 의 /assets/*.js 는 실재해서 정상 판정).
# 그래서 '첫 화면 title 이 그대로 오면 미서빙'으로 본다. 제목을 하드코딩하지 않고 실제
# 첫 화면에서 읽어 둔다 — 문구가 바뀌어도 검사가 조용히 죽지 않게.
# 부분일치는 쓸 수 없다: 데모들이 'HEAXHub Dash Demo' 처럼 접두사를 공유한다(실측). 완전일치다.
_title_of() { curl -s -L -m 6 "$1" 2>/dev/null | grep -oiE '<title>[^<]*' | head -1; }
FALLBACK_TITLES="$(printf '%s\n%s\n' "$(_title_of http://127.0.0.1:4180/)" "$(_title_of http://127.0.0.1:8088/)" | grep -v '^$')"

for _s in $heax_stale; do
  bad "heax 앱 $_s → 매니페스트가 없는 남은 상태 파일($HEAX_STATE_DIR/$_s.json) — 걷어 낸 앱이면 HEAXHub deploy/apptainer/_deprovision_app.py $_s 로 지운다(HP-77)"
done
for app in $heax_apps; do
  # 데모는 참고용이라 실패해도 배포를 막지 않는다. 그 외 앱은 실패를 종료코드로 올린다.
  case "$app" in heax_demo_*) crit=0 ;; *) crit=1 ;; esac
  tools="$(printf '%s\n' "$MCP_COUNTS" | awk -v id="$app" '$1==id {print $2; exit}')"
  reach="$(printf '%s\n' "$MCP_COUNTS" | awk -v id="$app" '$1==id {print $3; exit}')"
  is_mcp=0; [ -n "$tools" ] && is_mcp=1

  # ① MCP 면 도구 수로 먼저 판정 — 웹 UI 유무와 무관하다(materialtwin_web 은 둘 다 갖는다).
  if [ "$is_mcp" = 1 ]; then
    if [ "$reach" != "1" ] || [ "${tools:-0}" -eq 0 ]; then
      app_bad "$crit" "heax MCP 앱 $app → 도구 ${tools:-0}개 / 연결 $([ "$reach" = 1 ] && echo O || echo X) — 등록은 됐으나 기능이 0개다."
      if _koorm_elsewhere; then
        echo "      프록시형 앱은 업스트림 서버가 죽으면 이 모양이 된다."
        case "$app" in kooremapper*) _koorm_where ;; esac
      else
        echo "      프록시형 앱은 업스트림 서버가 죽으면 이 모양이 된다(DynaForge=kooremapper_mcp → :8701)."
      fi
      echo "      진단: $SELF_REPO/infra/scripts/check-mcp-registration.sh $app"
    else
      ok "heax MCP 앱 $app → 도구 ${tools}개 (정상)"
    fi
  fi

  code=000; spa=0
  for _try in 1 2 3 4 5; do
    code=$(curl -s -o /dev/null -w '%{http_code}' -L -m 6 "http://127.0.0.1:8088/apps/$app/" 2>/dev/null || echo 000)
    if [ "$code" = "200" ] || [ "$code" = "304" ]; then
      atitle="$(_title_of "http://127.0.0.1:8088/apps/$app/")"
      if [ -n "$FALLBACK_TITLES" ] && [ -n "$atitle" ] \
         && printf '%s\n' "$FALLBACK_TITLES" | grep -qxF "$atitle"; then
        spa=1
      else
        spa=0; break
      fi
    fi
    # MCP 전용 앱의 루트 404/401 은 정상이라 재시도할 이유가 없다(앱마다 15초씩 버리던 것).
    { [ "$is_mcp" = 1 ] && { [ "$code" = "404" ] || [ "$code" = "401" ] || [ "$code" = "403" ]; }; } && break
    sleep 3
  done
  if [ "$spa" = 1 ]; then
    app_bad "$crit" "heax 앱 $app → 200 이지만 허브 첫 화면이 돌아왔다 — 실제로는 미서빙(route 미등록/앱 미기동)."
    echo "      상태코드는 200 이라 겉으론 정상으로 보인다. 등록/기동을 확인하라."
    continue
  fi
  if [ "$code" != "200" ] && [ "$code" != "304" ]; then
    # 401/403 = 비공개(visibility) 앱이거나 UI 없는 MCP 전용 — 파손이 아니라 정책이다.
    if [ "$code" = "401" ] || [ "$code" = "403" ]; then
      # ⚠ 다만 '정책 401' 로 넘기면 그 뒤가 죽어도 안 보인다. portal_auth 앱(DynaForge)은
      #   익명이면 게이트에서 401 이 나므로, 업스트림이 통째로 죽어 있어도 똑같이 401 이다.
      #   그래서 Caddy 에 등록된 업스트림 주소를 꺼내 직접 두드려 본다. 게이트 앞에서 막힌
      #   401 과, 뒤가 죽어서 못 쓰는 401 을 구분하지 못하면 '초록인데 안 되는' 상태가 된다.
      _up="$(_caddy_dial_of "$app")"
      if [ -n "$_up" ]; then
        _uc="$(curl -s -o /dev/null -m 6 -w '%{http_code}' "http://$_up/" 2>/dev/null || echo 000)"
        if [ "$_uc" = "000" ]; then
          app_bad "$crit" "heax 앱 $app → $code 인데 업스트림($_up)이 응답하지 않는다 — 정책이 아니라 죽은 것이다."
          echo "      조치: bash $SELF_REPO/infra/scripts/deploy-all-from-drive.sh $(echo "$app" | tr '_' '-')"
        else
          ok "heax 앱 $app → $code (로그인 필요 — 정상 정책, 업스트림 $_up 응답 $_uc)"
        fi
      else
        ok "heax 앱 $app → $code (비공개/UI 없음 — 정상 정책)"
      fi
    elif [ "$is_mcp" = 1 ] && [ "$code" = "404" ]; then
      ok "heax 앱 $app → 404 (MCP 전용, UI 없음 — 위 도구 수로 판정함)"
    elif [ "$code" = "502" ] || [ "$code" = "503" ] || [ "$code" = "504" ]; then
      # 502/503/504 는 404 와 원인이 정반대다 — 라우트는 살아 있고 그 너머가 죽은 것이다.
      # 같은 문구를 주면 없는 라우트를 찾아 헤매게 된다.
      app_bad "$crit" "heax 앱 $app → $code — 라우트는 살아 있고 업스트림이 죽었다(등록 문제 아님)."
      echo "      프록시형 앱이면 SIF 가 아니라 별도로 떠 있어야 할 서버가 없는 것이다."
      if _koorm_elsewhere; then
        case "$app" in kooremapper*) _koorm_where ;; esac
      else
        echo "      DynaForge(kooremapper/kooremapper_mcp) → :8700 웹 / :8701 MCP."
        echo "      조치: bash $SELF_REPO/infra/scripts/deploy-all-from-drive.sh kooremapper"
      fi
    elif [ "$TM_OK" = 0 ] && [ "$code" = "404" ]; then
      # 게이트웨이가 죽어 MCP 여부를 모르는 상태다. MCP 전용 앱은 루트 404 가 정상이므로
      # 여기서 '미서빙'이라 단정하면 멀쩡한 앱을 범인으로 지목하게 된다(게이트웨이는 이미 위에서 계상).
      bad "heax 앱 $app → 404 — MCP 전용인지 판정 불가(게이트웨이 미응답). 게이트웨이부터 살려라."
    else
      app_bad "$crit" "heax 앱 $app → $code — /apps/$app/ 미서빙(앱 인스턴스 미기동/route 미등록)."
      echo "      재기동: (heax 레포) bash deploy/apptainer/stop.sh && HEAX_NO_BUILD=1 bash deploy/apptainer/start.sh"
      echo "              또는 앱 하나만: bash deploy/apptainer/redeploy-app.sh $(echo "$app" | tr '_' '-')"
    fi
    continue
  fi
  # 첫 자산을 브라우저와 동일하게 환산해 받아 본다 — HTML 이 오면 SPA 폴백에 먹힌 것이다.
  html="$(curl -s -L -m 6 "http://127.0.0.1:8088/apps/$app/" 2>/dev/null || true)"
  # 외부 CDN 자산(https://…, //…)은 제외하고 첫 동일출처 자산을 고른다 — 절대 URL 을 그대로
  # 로컬 경로에 이어붙이면 SPA 폴백 HTML 이 돌아와 멀쩡한 앱을 파손으로 오판한다(실측: 데모 2건).
  asset="$(printf '%s' "$html" | grep -oE '(src|href)="[^"]+\.(js|css)[^"]*"' | sed -E 's/^(src|href)="//; s/"$//' | grep -vE '^(https?:)?//' | head -1)"
  if [ -z "$asset" ]; then
    ok "heax 앱 $app → $code (외부 자산 없음 — 서빙 정상)"
    continue
  fi
  case "$asset" in
    /*)  aurl="http://127.0.0.1:8088$asset" ;;
    ./*) aurl="http://127.0.0.1:8088/apps/$app/${asset#./}" ;;
    *)   aurl="http://127.0.0.1:8088/apps/$app/$asset" ;;
  esac
  actype="$(curl -s -o /dev/null -w '%{content_type}' -m 6 "$aurl" 2>/dev/null || true)"
  case "$actype" in
    *text/html*)
      app_bad "$crit" "heax 앱 $app — 자산이 HTML 로 반환됨(SPA 폴백에 먹힘): $asset"
      echo "      원인: 앱이 /apps/<id>/ 루트절대 URL 을 쓰는데 nginx 에 /apps/ 라우트가 없거나,"
      echo "            Next 처럼 basePath 가 빌드에 안 구워진 경우. routes.env 의 apps= 라인 확인."
      ;;
    *) ok "heax 앱 $app → $code, 자산 $actype (서빙 정상)" ;;
  esac
done

# ── 6b) 등록 정합 — 배포·라우팅되는데 services.yaml 에 없는 서비스를 경고 ──
#   kooremapper 가 정확히 이 구멍으로 빠져 있었다. deploy-all 에만 있고 등록부엔 없어서, 죽어도
#   services.sh status 에 안 잡히고 '없다는 사실' 자체가 안 보였다(cae00 에서 502 로 드러남).
#   목록을 여기 하드코딩하면 같은 종류로 또 썩는다 — 실제 정의에서 읽어 대조한다.
hr "6b) 등록 정합 (services.yaml 누락 검사)"
REG="$(grep -oP '^\s+- name: \K\S+' "$SELF_REPO/infra/services.yaml" 2>/dev/null | sort -u)"
registered() { printf '%s\n' "$REG" | grep -qx "$1"; }
if [ -z "$REG" ]; then
  bad "services.yaml 을 읽지 못함 — 정합 검사 생략"
else
  MISS=0
  # ① deploy-all 이 실제로 배포하는 것. WANT 는 축약명이라 등록부 이름으로 환산한다.
  #    환산표에 없는 새 이름은 그대로 대조돼, 등록도 별칭도 없으면 여기서 걸린다.
  for w in $(sed -n 's/^WANT="\${\*:-\(.*\)}"/\1/p' "$SELF_REPO/infra/scripts/deploy-all-from-drive.sh"); do
    case "$w" in mxwp) n=mx-white-paper ;; heax) n=heax-hub ;; aidh) n=ai-data-hub ;; *) n="$w" ;; esac
    registered "$n" || { bad "deploy-all 이 배포하는 '$w' → services.yaml 에 '$n' 없음(죽어도 status 에 안 잡힌다)"; MISS=1; }
  done
  # ② 포털이 프록시하는 것. apps= 는 HEAX 하위경로라 서비스가 아니고, ste 는 원격 박스다.
  for k in $(sed -n 's/^\([a-z][a-z0-9-]*\)\(\/[a-z]*\)\?=.*/\1/p' "$ROUTES_ENV" 2>/dev/null | sort -u); do
    case "$k" in apps|ste) continue ;; esac
    registered "$k" || { bad "포털이 라우팅하는 '$k' 가 services.yaml 에 없음"; MISS=1; }
  done
  [ "$MISS" = 0 ] && ok "배포·라우팅 대상이 모두 services.yaml 에 등록돼 있다 (등록 $(printf '%s\n' "$REG" | wc -l)건)"
fi

# ── 7) 챗 스모크 — /health 는 프로세스 생존만 본다. 실제 문장 하나를 보내 AI 응답이 오는지
#      (agent → gateway 도구 로딩 → vLLM 전 체인)를 태운다. 실패 시 로그 꼬리를 함께 출력. ──
hr "7) 챗 스모크 (실제 응답 검증)"
CHAT_RES="$(python3 - <<'PY'
import json, urllib.request, sys
body = json.dumps({"message": "한 문장으로 자기소개 해주세요.",
                   "groups": ["ai-data-hub"], "history": []}).encode()
req = urllib.request.Request("http://127.0.0.1:9009/chat", data=body,
                             headers={"Content-Type": "application/json"})
try:
    # 900초 — 챗 서버 생각이 기본 켬(xhigh, 사용자 결정 10-18)이라 비스트리밍 호출은 생각하는 동안 한 바이트도 안 낸다(실측 한 번 1~2분).
    # 종전 60초면 정상 챗이 '챗 응답 실패' 로 찍힌다(docs/chat-depth-context).
    with urllib.request.urlopen(req, timeout=900) as r:
        raw = r.read().decode("utf-8", "replace")
except Exception as e:
    print("FAIL|요청 실패: %s" % e); sys.exit()
has_result = ('"type": "text"' in raw) or ("event: result" in raw)
has_error = "event: error" in raw
content = ""
for line in raw.splitlines():
    if line.startswith("data:") and '"content"' in line:
        try: content = json.loads(line[5:].strip()).get("content", "") or content
        except Exception: pass
if has_result and not has_error and content.strip():
    print("OK|%s" % content[:80].replace("\n", " "))
else:
    print("FAIL|error=%s result=%s len=%d | %s" % (has_error, has_result, len(content), raw[:400].replace("\n", " ")))
PY
)"
if [ "${CHAT_RES%%|*}" = "OK" ]; then
  ok "챗 응답 수신 — ${CHAT_RES#*|}"
else
  fail "챗 응답 실패 — ${CHAT_RES#*|}"
  echo "  --- agent-server 로그 꼬리 ---"
  tail -n 40 /tmp/hwax-services/agent-server.log 2>/dev/null \
    || tail -n 40 /tmp/agent-server.log 2>/dev/null \
    || echo "  (로그 파일 없음 — /tmp/hwax-services/agent-server.log 확인)"
fi
# 챗 도구 바인딩 가시성 — TOOL_MAX 가 게이트웨이 도구를 캡하면 heax-hub 등 일부 도구가 챗 에이전트에 안 실린다. 캡이 없어도(TOOL_MAX=0 — cae00)
# 도구 설명 예산을 넘는 만큼은 관련도 낮은 것부터 빠진다 — 그 예산 · 출처(CHAT_TOOL_SCHEMA_BUDGET, 없으면 챗 창의 45%) · 뺀 수를 말한다(docs/request-1030 HP-55).
AH="$(curl -s -m 4 http://127.0.0.1:9009/health 2>/dev/null || true)"
if [ -n "$AH" ]; then
  # 게이트웨이 도구 수는 여기서 다시 읽는다 — $H 는 6절 앞에서 받아 둔 것이라 6절의 재프로비저닝 뒤 수와 달랐다(657 → 665, 10-17 리뷰 P8).
  # 예산의 출처를 가를 손잡이 둘 — /health 는 값(tool_cut.budget)만 싣는다. 값은 에이전트 서버 start.sh 가 싣는 줄로 읽는다(맨 앞이 `KEY=` 인
  # 줄의 마지막 것 · 따옴표 · CR 을 벗긴다 — export · 들여쓴 줄은 그 서버가 건너뛴다, 3.5 의 TOOL_MAX 와 같다). 에이전트 서버 .env 를 모르는 박스는 비운다.
  # 이번 실행이 에이전트 서버 재기동을 미뤘으면(장부의 'agent-server 재기동 건너뜀' — update-sites) 그 프로세스는 아직 옛 .env 로 돈다.
  _ctsb=""; _tsb=""; _agstale=0
  if [ -n "${AGENT_ENV:-}" ] && [ -f "$AGENT_ENV" ]; then
    _ctsb="$(sed -n 's/^CHAT_TOOL_SCHEMA_BUDGET=//p' "$AGENT_ENV" 2>/dev/null | tail -1 | tr -d '"'"'"' \r')"
    _tsb="$(sed -n 's/^TOOL_SCHEMA_BUDGET=//p' "$AGENT_ENV" 2>/dev/null | tail -1 | tr -d '"'"'"' \r')"
  fi
  awk -F'\t' '$1 == "agent-server 재기동 건너뜀" { f = 1 } END { exit !f }' "${HWAX_SKIP_LEDGER:-/dev/null}" 2>/dev/null && _agstale=1
  AH="$AH" GH="$(gw_health 2>/dev/null || true)" CTSB="$_ctsb" TSB="$_tsb" AGSTALE="$_agstale" HEFP="${HWAX_HE_FP:-}" python3 - <<'PY' || true
import json, os
try:
    ah = json.loads(os.environ["AH"]); gh = json.loads(os.environ.get("GH") or "{}")
    tmax = ah.get("tool_max", 0); gtools = gh.get("tools")
    cut = ah.get("tool_cut") or {}
    # 도구 설명 예산의 출처 — 에이전트 서버 _select_tools 의 규칙이다. 캡이 안 걸리는 길(TOOL_MAX=0 · 도구가 TOOL_MAX 개 이하)은
    # CHAT_TOOL_SCHEMA_BUDGET 이 있으면 그 값, 없으면 챗 턴 창의 45%(바닥 4,000)이고, 캡 길(절단의 앞 수가 TOOL_MAX)은 TOOL_SCHEMA_BUDGET(기본 40,000)이다.
    # 챗 턴 창은 _agent_stream 의 셈이다 — 챗 전용 LLM 이면 그 창(chat_llm.ctx_tokens)과 context_tokens 중 작은 값에서 출력 몫을 떼되 창의 절반까지만,
    # 아니면 context_tokens. /health 는 예산의 값만 싣는다 — 값이 같은 출처만 말하고, 같은 것이 없으면 모른다고 한다(재기동을 미뤄 옛 손잡이로
    # 돈다 · 그 뒤 창이 바뀌었다 · 챗 턴 밖의 절단). 챗 서버 창을 아직 모르면(첫 챗 턴 전) 45% 값도 모른다.
    def _num(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return 0
    ctsb, tsb = _num(os.environ.get("CTSB")), _num(os.environ.get("TSB") or 40000)
    stale = os.environ.get("AGSTALE") == "1"
    cl = ah.get("chat_llm") or {}
    win = _num(ah.get("context_tokens"))
    if cl.get("enabled"):
        win = min(win, _num(cl.get("ctx_tokens")))
        win -= min(_num(cl.get("output_reserve") or cl.get("max_tokens")), win // 2)
    w45 = max(4000, int(win * 0.45)) if win > 0 else 0
    capped = bool(tmax) and _num(cut.get("before")) >= _num(tmax)

    def _src(b):
        # 캡 길은 TOOL_SCHEMA_BUDGET 을 먼저 본다 — 두 손잡이가 같은 값이어도 그 길의 상한은 이것이다. 캡이 안 걸린 길은 이것을 쓰지 않는다.
        for name, v in ((("TOOL_SCHEMA_BUDGET", tsb),) if capped else ()) + (("CHAT_TOOL_SCHEMA_BUDGET", ctsb), ("챗 창의 45%", w45)):
            if b > 0 and b == v:
                return name
        return "출처 모름 · 손잡이 값%s과 다르다%s" % (" · 챗 창의 45%% %s토큰" % format(w45, ",") if w45 else "",
                                                   " · 이번 실행이 에이전트 서버 재기동을 미뤄 옛 .env 로 돈다" if stale else "")
    if tmax and gtools and tmax < gtools:
        print("  · ⚠ 챗 도구 캡: TOOL_MAX=%s < 게이트웨이 %s개 → 일부 도구(heax-hub 등) 챗 미바인딩. 캡을 풀려면 TOOL_MAX=0"
              "(도구 설명 예산 안에서 질의 관련도 순으로 고른다)" % (tmax, gtools))
    elif gtools:
        # 값은 마지막 절단의 상한(그 프로세스의 값), 절단이 없으면 .env 의 CHAT_TOOL_SCHEMA_BUDGET 이다. 둘 다 없으면 출처(창의 45%)만 말한다.
        # .env 값은 이번 실행이 재기동을 미뤘으면 아직 그 프로세스의 것이 아닐 수 있다 — 미루지 않았으면 그 .env 로 떴다(지문에 .env 가 든다).
        b = cut.get("budget") or ctsb
        src = _src(b) if b > 0 else "챗 창의 45%"
        if stale and not cut.get("budget"):
            src += " — 이번 실행이 에이전트 서버 재기동을 미뤄 아직 안 실렸을 수 있다"
        print("  · 챗 도구: TOOL_MAX=%s (0=무제한) → 게이트웨이 %s개 — 도구 설명 예산%s(%s) 안에서 질의 관련도 순으로 싣는다"
              % (tmax, gtools, " %s토큰" % format(b, ",") if b > 0 else "", src))
    # 스키마 예산 절단 — 개수 캡이 없어도 창이 작으면 잘린다(stcx 262,144 → 상한 117,964 — 수정 제안서 F1 · F3). 마지막 챗 턴(위 7)의
    # 스모크 포함)의 값이다. 관련도 낮은 것부터 뺐고 안내대로 닿지만, 뺀 앱이 크면 사람이 안다.
    if cut.get("before") and cut.get("after") is not None and cut["after"] < cut["before"]:
        apps = " · ".join("%s %s" % (k, v) for k, v in list((cut.get("dropped_apps") or {}).items())[:8])
        print("  · ⚠ 챗 도구 절단: 마지막 챗 턴에서 %s개 중 %s개만 실었다(스키마 상한 %s토큰 — %s) · 뺀 것: %s"
              " — 관련도 낮은 것부터 뺐고 안내대(search_tools · invoke_tool)로 닿는다"
              % (cut["before"], cut["after"], format(cut.get("budget") or 0, ","), _src(cut.get("budget") or 0), apps or "?"))
    elif cut == {} and ah.get("tool_cut", 0) is None:
        print("  · 챗 도구 절단: 마지막 챗 턴에서 잘린 도구 없음")
    # 챗 자기검증(에이전트 HA-13) — 위 스모크 턴까지 센 결과 수 · 걸린 시간 · 마지막 실패. 옛 판은 칸이 없어 말하지 않는다(docs/request-1027 HP-24).
    sc = ah.get("self_check")
    if isinstance(sc, dict):
        if not sc.get("on"):
            print("  · 챗 자기검증: 꺼짐(에이전트 서버 CHAT_SELF_CHECK=0)")
        else:
            counts = sc.get("counts") or {}
            ms = sc.get("ms") or {}
            last = sc.get("last_error") or {}
            bad = sum(int(counts.get(k) or 0) for k in ("failed", "unreadable", "suspect"))
            line = " · ".join("%s %s" % (k, v) for k, v in sorted(counts.items())) or "아직 센 턴 없음"
            if ms.get("n"):
                line += " · %s/%sms(p50/p95, %s턴)" % (format(ms.get("p50") or 0, ","), format(ms.get("p95") or 0, ","), ms["n"])
            if last:
                line += " · 마지막 실패 %s: %s" % (last.get("status"), str(last.get("reason") or "")[:120])
            print("  · %s챗 자기검증: %s" % ("⚠ " if bad else "", line))
    # ── 10-30 챗 관문 넷과 허브 응답 접기(HA-27 · HA-28 · HA-29 · HA-30 · HA-34) — 옛 판은 칸이 없어 말하지 않는다. 칸 하나의 꼴이 이 구획과 달라도
    # 그 줄만 ⚠ 로 말하고 다음 줄로 간다 — 이 구획 전체를 싼 try 가 뒤의 검색 손잡이 · 코어 어휘표 지문 줄까지 말없이 삼키지 않게.
    def _line(name, fn, v):
        if not isinstance(v, dict):
            return
        try:
            fn(v)
        except Exception as e:
            print("  · ⚠ %s: 에이전트 서버 /health 칸의 꼴이 이 구획과 다르다(%s) — 이 줄만 건너뛴다" % (name, type(e).__name__))

    def _off(name, why, how):
        # 손잡이로 끈 관문 — 안 켠 기능도 로그에(사용자 지시 09-25). hwax_skip 과 같은 꼴로 찍고 장부에 적어 끝 요약에서 다시 말한다.
        print("  \033[1;35m○\033[0m %s — %s\n      켜려면: %s" % (name, why, how))
        if os.environ.get("HWAX_SKIP_LEDGER"):
            try:
                with open(os.environ["HWAX_SKIP_LEDGER"], "a", encoding="utf-8") as f:
                    f.write("%s\t%s\t%s\n" % (name, why, how))
            except OSError:
                pass

    def _how(knob, dflt):
        return "에이전트 서버 .env 의 %s=0 줄을 지우고(기본 %s) 에이전트 서버를 재기동한다(.env 는 기동 때 한 번 싣는다)" % (knob, dflt)

    def _sc_gate(gate, fr):
        # 자기검증 관문(HA-27) — 검토자의 고침을 원문과 대조해 넣음 · 짚음 · 버림. 버림 · 짚음이 늘고 고친 비율이 내려가면 관문이 도는 것이다.
        # 검토자 고침(관문 앞에서 검토자가 '고침' 이라 한 턴) ÷ 관문 턴이 지시 ③ 의 효과다(design-ha27 8.4 · 8.5).
        if str(gate.get("mode")) == "0":
            _off("챗 자기검증 관문", "꺼짐(에이전트 서버 CHAT_SELF_CHECK_GATE=0) — 검토자의 고침을 조회 결과 원문과 대조하지 않고 종전대로 다 넣는다",
                 _how("CHAT_SELF_CHECK_GATE", "1 — 수만 보려면 num"))
            return
        gc = gate.get("counts") or {}
        drops = sum(int(v or 0) for k, v in gc.items() if k.startswith("drop_"))
        demotes = sum(int(v or 0) for k, v in gc.items() if k.startswith("demote_"))
        print("  · 자기검증 관문: 모드 %s · 관문 턴 %s · 검토자 고침 %s · 넣음 %s · 짚음 %s · 버림 %s · 검토자 짚은 점 %s · 고친 비율 %s%s" % (
            gate.get("mode"), gate.get("turns", 0), gate.get("reviewer_fixed", 0), gc.get("applied", 0), demotes, drops,
            gc.get("reviewer_flags", 0), "-" if fr is None else fr,
            " — 원문이 잘린 턴 %s(CHAT_SELF_CHECK_RAW_CHARS 를 올린다)" % gate["raw_partial"] if gate.get("raw_partial") else ""))

    def _status_wait(sw):
        if not sw.get("on"):
            _off("챗 상태 기다림", "꺼짐(에이전트 서버 CHAT_STATUS_WAIT_MAX_S=0) — 이 턴에 건 잡의 상태 조회를 코드가 기다리지 않고 LLM 이 되풀이해 묻는다",
                 _how("CHAT_STATUS_WAIT_MAX_S", "600초"))
            return
        print("  · 상태 기다림: %s초 간격 · 턴 합 %s초 · 기다림 %s · 끝남 %s · 상한 %s · 실패 %s" % (
            sw.get("poll_s"), sw.get("max_s"), sw.get("waits", 0), sw.get("ended", 0), sw.get("capped", 0), sw.get("failed", 0)))

    def _confirm(cg):
        if not cg.get("on"):
            _off("챗 확인 관문", "꺼짐(에이전트 서버 CHAT_CONFIRM_GATE=0) — 잡 · 쓰기를 사람이 시키지 않아도 보낸다(프롬프트 규칙만 남는다)",
                 _how("CHAT_CONFIRM_GATE", "1"))
            return
        li = cg.get("lists") or {}
        # 에이전트 서버는 셈 일곱 칸을 늘 0 부터 채워 온다 — 0 이 아닌 것만 말한다(다 0 이면 아직 센 것이 없다)
        seen = " · ".join("%s %s" % (k, v) for k, v in sorted((cg.get("counts") or {}).items()) if v) or "아직 센 것 없음"
        line = "목록 잡 %s · 쓰기 %s · 확인 %s · 살아 있는 카드 %s · %s" % (
            li.get("jobs"), li.get("writes"), li.get("confirm"), cg.get("pending", 0), seen)
        if not li.get("loaded"):
            line += " — 운영자 목록을 못 읽었다(%s): 형제 리포 HWAXPortal/infra/personas/he-team.json · CONFIRM_LISTS_PATH 를 본다(바닥 목록만 돈다)" % (
                li.get("error") or "?")
        # 박스 덧씌우기(docs/he-team-overlay) — 옛 에이전트 서버는 칸이 없어 말하지 않는다. 동기화(§6)의 합친 정의 지문과 다르면 한쪽이 옛 판이다.
        ov = li.get("overlay")
        warn = not li.get("loaded")
        if isinstance(ov, dict):
            if ov.get("state") == "error":
                warn = True
                line += " · 덧씌우기를 버렸다(%s) — 기본 목록만 돈다" % str(ov.get("error") or "?")[:160]
            elif ov.get("state") == "ok":
                line += " · 덧씌우기(고침 %s · 더함 %s · 뺌 %s)" % tuple(len(ov.get(k) or []) for k in ("changed", "added", "removed"))
            else:
                line += " · 덧씌우기 없음"
            hefp = os.environ.get("HEFP") or ""
            if hefp and ov.get("fingerprint") and hefp != ov.get("fingerprint"):
                warn = True
                line += " — 지문 %s 가 동기화의 %s 와 다르다(에이전트 서버가 옛 판이거나 아직 다시 읽기 전 — 재기동 · 파일을 본다)" % (ov.get("fingerprint"), hefp)
        print("  · %s확인 관문: %s" % ("⚠ " if warn else "", line))

    def _xhub(xg):
        if not xg.get("on"):
            _off("챗 다른 허브 id 막이", "꺼짐(에이전트 서버 CHAT_XHUB_ID_GATE=0) — 다른 허브 결과에서만 본 id 를 실은 허브 호출을 막지 않는다",
                 _how("CHAT_XHUB_ID_GATE", "1"))
            return
        print("  · 다른 허브 id 막이: 켬 · 막은 호출 %s" % xg.get("blocked", 0))

    def _fold(hf):
        if hf.get("count"):
            print("  · 허브 응답 접기: %s번 · %s자 → %s자" % (format(hf["count"], ","), format(hf.get("chars_in") or 0, ","),
                                                         format(hf.get("chars_out") or 0, ",")))

    if isinstance(sc, dict) and sc.get("on"):
        _line("자기검증 관문", lambda g: _sc_gate(g, sc.get("fixed_ratio")), sc.get("gate"))
    _line("상태 기다림", _status_wait, ah.get("status_wait"))
    _line("확인 관문", _confirm, ah.get("confirm_gate"))
    _line("다른 허브 id 막이", _xhub, ah.get("xhub_gate"))
    _line("허브 응답 접기", _fold, ah.get("hub_fold"))
    # 검색 손잡이 · 코어 어휘표 지문(docs/request-1029 E-7 ③) — 박스 덧씌우기가 버려지지 않았나 · 게이트웨이와 에이전트가 같은 어휘표로 도나.
    # 지문이 다르면 한쪽이 옛 판이거나(재기동 전) 덧씌우기를 버렸다. 옛 판은 칸이 없어 말하지 않는다.
    st = gh.get("search_tuning")
    if isinstance(st, dict):
        ov = st.get("overlay") or {}
        why = ov.get("error") or st.get("error")
        tag = ("덧씌우기 %s · 건드린 칸 %s개" % (ov.get("fingerprint") or "?", len(ov.get("changed") or []))) if ov.get("present") else "덧씌우기 없음"
        print("  · %s검색 손잡이: 지문 %s(기본값 %s · %s)%s" % ("⚠ " if why else "", st.get("fingerprint"), st.get("base"), tag,
                                                          " — %s" % str(why)[:160] if why else ""))
    gv, av = gh.get("core_vocab") or {}, ah.get("core_vocab") or {}
    if gv.get("fingerprint") or av.get("fingerprint"):
        same = gv.get("fingerprint") == av.get("fingerprint")
        print("  · %s코어 어휘표 지문: 게이트웨이 %s · 에이전트 %s%s" % ("" if same else "⚠ ", gv.get("fingerprint") or "?",
              av.get("fingerprint") or "?", "" if same else " — 다르다(한쪽이 옛 판이거나 덧씌우기를 버렸다 — 재기동 · 덧씌우기 파일을 본다)"))
        for who, v in (("게이트웨이", gv), ("에이전트", av)):
            if (v.get("overlay") or {}).get("error"):
                print("  · ⚠ 코어 어휘표 덧씌우기(%s): %s" % (who, str(v["overlay"]["error"])[:160]))

    # ── MCP 현대화 확인 세 줄(docs/mcp-modernize MM-16) — 받은 편지함이 손으로 묻던 세대 · 판정 · 목적 예산 수를 여기서 찍는다. cae00 은 이 세 줄을
    # 붙여 보내면 된다(사용자 12-01 「업데이트 때 다 체크해 볼 토큰이 많지 않다」). 옛 판은 칸이 없어 말하지 않고, 칸 하나의 꼴이 달라도 그 줄만 건너뛴다.
    def _hline(name, fn, v):
        if not isinstance(v, dict):
            return
        try:
            fn(v)
        except Exception as e:
            print("  · ⚠ %s: /health 칸의 꼴이 이 구획과 다르다(%s) — 이 줄만 건너뛴다" % (name, type(e).__name__))

    def _mcp(m):
        by = {}
        for b, e in sorted((m.get("backend_eras") or {}).items()):
            by.setdefault(str(e) if e else "모름", []).append(b)   # 아직 못 붙은 백엔드는 세대가 비어 온다

        def _names(k):
            bs = by.get(k) or []
            return ", ".join(bs[:12]) + (" …" if len(bs) > 12 else "")
        print("  · MCP: 게이트웨이 SDK %s · 백엔드 세대 %s%s%s" % (
            m.get("sdk") or "?", " · ".join("%s %d" % (e, len(bs)) for e, bs in sorted(by.items())) or "없음",
            (" — legacy(1.x 앱이면 맞다): " + _names("legacy")) if by.get("legacy") else "",
            (" — 모름(못 붙음 — 아래 헬스게이트를 본다): " + _names("모름")) if by.get("모름") else ""))

    def _tool_class(c):
        wc = c.get("would_close") or {}
        apps = sorted((wc.get("by_app") or {}).items(), key=lambda kv: -kv[1])
        print("  · 읽기/쓰기 한 판정: %s · 엄격이었으면 닫혔을 도구 %s%s" % (
            c.get("tool_class_unified") or "?", wc.get("total", "?"),
            ("(" + " · ".join("%s %s" % kv for kv in apps[:6]) + (" …" if len(apps) > 6 else "") + ")") if apps else ""))

    def _purpose(p):
        t, c = p.get("table") or {}, p.get("chat") or {}
        def _n(v):
            return "-" if v is None else format(v, ",") if isinstance(v, int) else str(v)
        line = "목적 표 %s · 챗 %s · 턴 %s · 목적 맞음 %s · 입구 놓침 지금 %s / 목적 예산 %s · 평균 토큰 지금 %s → 목적 예산 %s" % (
            ("목적 %s" % t.get("count")) if t.get("present") else "없음(첫 챗 턴 전이거나 옛 게이트웨이)",
            c.get("mode") or "?", _n(c.get("turns")), _n(c.get("matched")), _n(c.get("entry_missing_now")),
            _n(c.get("entry_missing_purpose")), _n(c.get("avg_tokens_now")), _n(c.get("avg_tokens_purpose")))
        rest = [("좌석", p.get("seat"), "rounds"), ("위임", p.get("offload"), "runs"), ("루틴", p.get("routine"), "runs")]
        line += " · " + " · ".join("%s %s(%s · 맞음 %s)" % (k, (v or {}).get("mode") or "?", _n((v or {}).get(n)), _n((v or {}).get("matched")))
                                   for k, v, n in rest)
        print("  · 목적 예산: " + line)

    # PC 폴더 · PC 에이전트 GLM 길(docs/local-workspace) — 웹 챗 폴더 왕복의 셈과 Claude Code → GLM 번역 창구의 셈. PC GLM 길을 켜는 것은 포털
    # infra/.env PC_LLM_ENABLED 다(에이전트 서버 칸은 켜든 끄든 있다 — 끈 박스는 호출 0 이 맞다).
    def _local(lf):
        print("  · 웹 챗 폴더: %s · 호출 %s · 기한 넘김 %s · 거절된 답 %s · 기다리는 중 %s" % (
            "켬" if lf.get("on") else "꺼짐(에이전트 서버 CHAT_LOCAL_FOLDER=0)", format(int(lf.get("calls") or 0), ","),
            int(lf.get("timeouts") or 0), int(lf.get("rejected") or 0), int(lf.get("pending") or 0)))

    def _pc(pc):
        bm = sorted((pc.get("by_model") or {}).items(), key=lambda kv: -kv[1])
        print("  · PC GLM 길: 호출 %s · 오류 %s · 한도 429 %s · 지금 %s%s" % (
            format(int(pc.get("calls") or 0), ","), int(pc.get("errors") or 0), int(pc.get("rate_limited") or 0), int(pc.get("inflight") or 0),
            (" (" + " · ".join("%s %s" % kv for kv in bm[:4]) + ")") if bm else " — 켜는 것은 포털 infra/.env PC_LLM_ENABLED(server-setup)"))

    _hline("MCP 세대", _mcp, gh.get("mcp"))
    _hline("읽기/쓰기 한 판정", _tool_class, gh.get("contract"))
    _hline("목적 예산", _purpose, ah.get("purpose"))
    _hline("웹 챗 폴더", _local, ah.get("local_folder"))
    _hline("PC GLM 길", _pc, ah.get("pc_llm"))
except Exception:
    pass
PY
fi

# §1b 가 뒤에서 뜬 AIDataHub 덤프 — 끝나기를 기다려 결과를 센다(SE-2 ①). 실패는 종전 §1b 와 같은 비치명(⚠ — 배포는 이미 했다).
# 뜨지 않고 그날 일일 덤프를 롤백 지점으로 다시 썼으면(③) 그 파일을 다시 말한다.
if [ -n "${HWAX_AIDH_BACKUP_RC:-}" ]; then
  _aidh_bk_wait="${HWAX_AIDH_BACKUP_WAIT_S:-3600}"; [[ "$_aidh_bk_wait" =~ ^[0-9]+$ ]] || _aidh_bk_wait=3600
  _t0="$(date +%s)"
  while [ ! -f "$HWAX_AIDH_BACKUP_RC" ] && [ "$(( $(date +%s) - _t0 ))" -lt "$_aidh_bk_wait" ]; do sleep 5; done
  if [ ! -f "$HWAX_AIDH_BACKUP_RC" ]; then
    bad "AIDataHub 사전 덤프가 ${_aidh_bk_wait}초 안에 끝나지 않았다 — 뒤에서 계속 돈다(로그 $HWAX_AIDH_BACKUP_LOG)"
  elif [ "$(cat "$HWAX_AIDH_BACKUP_RC")" = 0 ]; then
    # backup-local 의 ✓ 는 색 글자 사이에 있다(✓ 와 이름 사이에 \033[0m) — '✓ aidh →' 로 찾으면 늘 비어 꼬리 없이 찍혔다. 이름부터 찾는다.
    ok "AIDataHub 사전 덤프 — $(grep -m1 -E 'aidh → ' "$HWAX_AIDH_BACKUP_LOG" | sed 's/^.*aidh → //')"
  else
    bad "AIDataHub 사전 덤프 실패(rc $(cat "$HWAX_AIDH_BACKUP_RC")) — 아래 줄(로그 $HWAX_AIDH_BACKUP_LOG)"
    grep -E '✗' "$HWAX_AIDH_BACKUP_LOG" | sed 's/^/    /'
  fi
elif [ -n "${_aidh_reused:-}" ]; then
  ok "AIDataHub 배포 전 롤백 지점 — 일일 덤프 재사용 — $_aidh_reused(SE-2 ③ — 새로 뜨지 않았다)"
fi

# ○ 옵션·설정이 없어 안 켠 기능은 성공·실패 어느 쪽 끝에서도 다시 말한다 — 조용히 지나가면 그 기능이
#   있는 줄도 모른다(사용자 지시 2026-09-25). 실패 목록과 섞이지 않게 먼저, 다른 표식으로 낸다.
[ "${HWAX_UPDATE_ALL_STOP:-0}" = 1 ] && echo "  · 종료 요청이 있었지만 남은 §가 없어 끝까지 갔다 — 아래 요약은 전부 실제로 한 것이다" >&2
# 1h 비우기 끝맺음 — 장부(미룬 재기동 줄)를 읽으므로 요약·장부 지우기 앞이다.
_hwax_drain_finish
_hwax_delib_pause_finish   # §2·§4 가 재기동 앞에서 기다리며 세운 새 심의 멈춤(O1 · A25) — 다시 선 줄이 이제 든다
_hwax_board_resume      # 1b2 의 경보 멈춤 — 5b 가 이미 풀었으면 아무것도 하지 않는다
# 박스 훅 — 모든 배포 · 끝맺음 뒤라 훅이 멈춤 깃발 아래서 돌지 않는다. ○ 요약 앞이라 건너뛴 ○ 가 요약에 든다. § 머리(hr)는 부르지 않는다 —
#   남의 비우기 깃발이 있으면 그 틱이 새 깃발을 세우는데 여기서는 내릴 곳이 없다(docs/core-link CK-6).
hwax_post_update_hooks "$SELF_REPO"
hwax_skip_summary
rm -f "$HWAX_SKIP_LEDGER" ${HWAX_DELIB_GATE:+"$HWAX_DELIB_GATE"}   # 한 번 기다리기의 판정 파일도 함께(머리에서 장부 옆에 정했다)
# 받은 편지함 — §1 뒤에 찍은 새 글을 끝에서 다시 낸다(수백 줄을 거슬러 오르지 않아도 보이게). 경고가 아니라 경고 수 · 종료코드에 들지 않는다.
# 다시 낸 뒤에야 그 판을 알린 판으로 적는다 — 끝 요약 앞에서 끊긴 실행은 다음 실행이 다시 알린다(실패로 끝나는 실행도 여기는 지난다).
[ -z "${INBOX_NOTE:-}" ] || printf '%s' "$INBOX_NOTE"
_inbox_mark
# 박스 훅 결과 — 경고 수 · 종료코드에 들지 않는 따로 줄(요청서 SRC-12 '종료 코드에 섞지 않고 요약에 줄 하나로 따로').
[ -z "${HWAX_HOOKS_NOTE:-}" ] || printf '%s' "$HWAX_HOOKS_NOTE"
# ⚠ 경고 요약 — 종료코드에는 안 들어가지만 실패 목록처럼 끝에 다시 낸다(위로 거슬러 올라가지 않아도 보이게).
if [ -n "${WARN_ITEMS:-}" ]; then
  printf '  \033[1;33m⚠\033[0m 경고 %s건 — 아래는 종료코드에 들어가지 않는 비치명 항목이다\n' "$(printf '%s' "$WARN_ITEMS" | grep -c '^  · ' || true)"
  printf '%s' "$WARN_ITEMS"
fi
if [ "$FAIL" = 1 ]; then
  # ⚠ **무엇이 실패했는지 여기서 다시 말한다.** "위의 ✗ 를 보라" 는 수백 줄을 거슬러 올라가라는
  # 뜻이라, 사람은 대개 안 올라간다(그리고 ⚠ 경고와 ✗ 실패를 섞어 읽는다). fail 이 모아 둔 목록을 낸다.
  printf '  \033[1;31m✗\033[0m %s\n' "핵심 체인 실패 — 아래가 종료코드를 세운 항목이다(⚠ 경고는 포함되지 않는다)"
  printf '%s' "${FAIL_ITEMS:-  · (목록이 비었다 — fail 을 거치지 않고 FAIL 이 세워졌다)}"
  echo "  재시도: 같은 명령 재실행"
  exit 1
fi
if [[ "${INBOX_NOTE:-}" == *"docs/cae00-inbox/2026-12-30-stepforge-vc-auto-view.md"* ]]; then
  echo "  · 플랫폼 연동 시험 제안 — 포털 앱 → VC 세트 검증에서 실제 제품을 선택하고 ‘사본 생성 및 검증’을 누르세요. 전용 마디 없이 섞인 윅·기둥은 제안된 경로를 확인하거나 ‘흩어진 부품 직접 묶기’에서 고르세요. 부품별 솔리드 묶음과 원래 조립 배치를 유지합니다. 기준판이 없으면 원본 STEP에서 만들고 실체별 형상·3D 갱신·접촉·간섭을 검사합니다. 자동 실행하지 않습니다."
fi
ok "전체 최신화 완료 — 운영 준비 상태"
