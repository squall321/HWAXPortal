# 결정과 까닭

- **FR-1 (12-25) 새 포지의 타일은 `systems.yaml` 에 적지 않는다.** 각 앱의 `scripts/register_hwax.py` 가 설치된 박스에서만 `systems.local.yaml` · `access.local.yaml` · `routes.local.env` · 게이트웨이 설정에 한 줄씩 더한다. 추적 파일에 같은 id 가 있으면 그 스크립트가 멈춘다(`systems.yaml` 에 그 id 가 없는지 먼저 본다). 그래서 추적 타일은 허브 앱인 StepForge · DynaForge 둘만 더한다.
- **FR-2 (12-25) 타일 id 는 `stepforge` · `dynaforge`.** 권한 표의 플랫폼 id 와 같다. 허브 앱 id(`step_forge` · `kooremapper`)와 게이트웨이 키(`heax-step_forge` · `heax-kooremapper_mcp`)는 바꾸지 않는다.
- **FR-3 (12-25) `landing` 은 새 탭의 `/launch/<id>` 가 처리한다.** 미리 심은 쿠키(SsoPrimer)를 믿고 `/apps/…` 를 바로 열면, 쿠키가 없거나 끝난 브라우저에서 401 한 줄만 뜬다. `/launch` 는 매번 새로 로그인시키고 가므로 그 경우가 없다. 허브 콜백에는 같은 출처 fetch 로 보낸다 — 쿠키는 그대로 심기고, 실패하면 까닭을 화면에 말할 수 있다.
- **FR-4 (12-25) 이 타일의 진입 토큰은 허브 청중(`heax-hub`)이다.** 리스크 심사 타일과 같다. StepForge 권한만 있고 허브 권한이 없는 사람도 허브 세션을 얻는다 — 허브 안에서 무엇을 여는지는 허브의 공개 범위가 정한다. 리스크 심사 타일 때부터의 성질이고 이번에 넓히거나 좁히지 않는다.
- **FR-5 (12-25) 게시본과 git 이 같은 커밋이어야 한다.** 각 앱의 `update.sh` 는 Drive `latest/RELEASE` 의 커밋이 받은 git 커밋과 다르면 멈춘다. 게시한 뒤 문서만 고쳐 push 해도 cae00 설치가 실패한다. 게시가 늘 마지막이어야 한다.
- **FR-6 (12-25) dev 에서 DynaForge 타일은 로그인 화면으로 떨어진다. 타일 탓이 아니다.** 12-23 에 DynaForge 쪽 공유 비밀(`platform/.env`)만 새 값으로 바뀌고 허브(`HEAXHub/backend/.env`)는 옛 값이라, 허브를 거친 자동 로그인이 403 이다. dev 에서 `sync-gateway-secret.sh --write` 를 돌리면 허브의 옛 값이 이겨 새 값을 덮으므로 돌리지 않는다. 새 값을 허브로 옮기고 허브를 다시 띄우는 것이 맞다. cae00 에서는 update-all 이 두 값을 맞춘다.
- **FR-7 (12-25) 리스크 심사 타일도 허브 첫 화면이 열린다.** 같은 까닭이고 `landing: /apps/hwax_risk/` 한 줄이면 고쳐진다. 요청 범위가 아니라 바꾸지 않고 알리기만 한다.
- **FR-8 (12-25) 새 포지 넷의 등록을 임시 폴더에서 함께 돌려 봤다.** 네 앱의 `register_hwax.py --apply` 를 추적 설정 사본 위에 차례로 두 번 돌리니 첫 번째에 줄이 더해지고 두 번째에는 바뀌는 것이 없었다. 그 결과를 포털 카탈로그가 읽어 여섯 타일(StepForge · DynaForge 포함)이 모두 `available` 이었다. 앱의 401 응답만 흉내 냈다. 실제 설치 예행은 각 앱 세션이 했다.
