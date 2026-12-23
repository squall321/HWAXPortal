# 2026-12-24 — 설계 연구의 덱 · 모프 기저를 계산 클러스터에 넣기(기본 꺼짐 · 켜는 차례)

> **지금 켜라는 글이 아니다.** 받기만 하면 전과 같다. 설계 연구(`study_create`)를 이 박스에서 돌려 볼 때 이 차례로 한다.
> 까닭은 [`../cad-revision-loop/context-notes.md`](../cad-revision-loop/context-notes.md) RL-D46.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 이 박스 | 2절 명령의 두 줄 | 붙어 있음 · 안 붙음 / 켜짐 · 꺼짐 / 입력 창구의 숫자 |
| Q2 | 계산 클러스터 헤드 | 대시보드의 위임 비밀이 있는지(3절 1번) | `404`(없음) · `401`(있음) |
| Q3 | 이 박스 | SmartTwin 호출이 모두 사람 명의로 바뀌어도 되는지(4절) | 된다 · 안 된다(까닭) |

## 1. 무엇을 하나

설계 연구는 기준 덱과 모프 기저를 클러스터 안의 파일 경로로 받는다. 그 파일은 DynaForge 세션과 StepForge 에 있다. 게이트웨이 도구 `artifact_to_cluster_input` 이 부르는 사람 명의로 옮기고 경로를 돌려준다.
사람이 손으로 옮겨도 연구는 돈다. 이 도구가 없어도 되는 박스면 그대로 둔다.

## 2. 지금 상태 보기

```bash
cd ../HWAXMcpGateway && .venv/bin/python - 2>/dev/null <<'PY'
import gateway as g, httpx
b = g._smarttwin_rest_base()
print("SmartTwin MCP", "붙어 있음" if b else "안 붙음", "· 사람별 위임", "켜짐" if g._cluster_in_on() else "꺼짐")
if b:
    try: print("입력 창구", httpx.post(b + "/v1/inputs", timeout=10, trust_env=False).status_code)
    except Exception as e: print("입력 창구 닿지 않음", type(e).__name__)
PY
```

| 입력 창구 | 뜻 |
|---|---|
| `401` | 서 있다 |
| `404` · `405` | SmartTwin MCP 가 옛 판이거나 REST 경로가 다르다. KooSlurm `2691e2aa` 뒤 판이어야 한다. 경로만 다르면 게이트웨이 `provision.env` 에 `GATEWAY_SMARTTWIN_REST_BASE` 를 적는다 |
| 닿지 않음 | 터널 · 앞단을 본다 |

**여러 파일(모프 기저)은 그다음 판부터다.** 한 폴더에 이름 그대로 두는 `folder` 칸을 SmartTwin MCP 에 청해 두었다. 그 전 판에서는 덱 하나씩만 들어가고, 기저를 넣으면 「창구가 folder 를 모르는 판」 이라고 말한다.

## 3. 켜기

1. 계산 클러스터 대시보드에 위임 비밀 `HEAX_GATEWAY_SECRET` 이 있는지 본다. DynaForge 로 해석을 내느라 이미 넣었으면 그 값을 쓴다. 헤드에서 —

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:5010/api/auth/sso/verify
   ```

2. 게이트웨이 `provision.env` 에 적는다. `PER_USER_SSO_APPS` 는 **이미 있는 줄의 끝에 덧붙인다**. 새 줄을 만들면 앞의 앱들이 빠진다.
   - `PER_USER_SSO_APPS="<있던 것> smart-twin-mcp:SMARTTWIN"`
   - `SMARTTWIN_SSO_SECRET` — 1번의 비밀
   - `SMARTTWIN_SSO_URL` — 이 박스에서 대시보드의 `/api/auth/sso` 에 닿는 주소. MCP 와 포트가 다르다(대시보드 백엔드 5010 · MCP 5013)
   - `SMARTTWIN_SSO_CLIENT=gateway-smart-twin-mcp` — 빠뜨리면 대시보드가 모르는 이름이라며 토큰을 주지 않는다
3. update-all 을 한 번 돌린다. `SMARTTWIN_MCP_URL: smart-twin-mcp — 이 파일이 만드는 백엔드 이름이라 덮지 않는다` 라는 줄은 정상이다.
4. 2절을 다시 돌려 「켜짐」 인지 본다.

## 4. 켜면 함께 바뀌는 것

SmartTwin MCP 의 **모든** 호출이 부르는 사람 명의로 나간다. 지금은 서비스 계정 하나로 나간다.

- 잡과 연구의 주인이 그 사람이 된다. 전에 서비스 계정으로 만든 연구 · 잡은 그 사람 것으로 보이지 않을 수 있다. 도는 연구가 있으면 끝난 뒤에 켠다.
- 메일 `@` 앞부분이 32자를 넘거나 영문 · 숫자 · `.` · `_` · `-` 밖의 글자가 있는 사람은 대시보드가 토큰을 주지 않는다. 그 사람은 SmartTwin 도구를 못 쓴다.

끄기 — 넣은 쌍과 `SMARTTWIN_SSO_*` 줄을 지우고 update-all.

주소 · 계정 · 과제 이름은 적지 않는다.
