# 부품 포지의 자격 — AI와 스크립트가 부를 때

PackageForge · InterconnectForge · ThermalForge · MagneticsForge · BatteryForge · PCBForge · DropForge가 똑같이 따른다. 정한 날 2026-12-25(FR-9 · FR-10 · FR-14 · FR-15).

| 부르는 쪽 | 길 | 자격 | 앱이 적는 사람 | 이력 표시 |
|---|---|---|---|---|
| 사람 | 브라우저 화면 | 포털 로그인 쿠키(지금 그대로) | 이메일 | 화면 |
| 스크립트 · 개인 PC의 AI | `https://<포털>/<앱>/api/…` | 포털 토큰 `Authorization: Bearer` | 토큰 주인의 이메일 | 토큰 |
| 웹 챗 · 개인 Claude의 MCP | 게이트웨이 → `127.0.0.1:<포트>/mcp/` | 게이트웨이가 실은 `x-hwax-user` | 부른 사람의 이메일 | AI |

포털 토큰은 사람이 포털의 토큰 화면에서 내는 그 토큰이다. 게이트웨이(MCP)에 이미 쓰는 것과 같은 한 장이라 새로 받을 것이 없다. 앱은 토큰을 따로 만들지 않는다.

## 1. REST — 포털 토큰

앱은 토큰을 스스로 풀지 않는다. 받은 머리를 그대로 포털에 넘겨 묻는다.

```
GET http://127.0.0.1:8723/systems/<앱>/access
Authorization: Bearer <받은 그대로>
```

| 답 | 뜻 | 앱이 할 일 |
|---|---|---|
| 200 `{"system","email","name","read_only"}` | 이 앱을 쓸 수 있는 사람 | `email`로 적고 통과. `read_only`가 참이면 GET · HEAD만 |
| 401 `{"detail":{"code","message"}}` | 토큰이 없거나 만료 · 폐기 · 다른 용도 | 같은 코드와 `message`로 거절 |
| 403 `{"detail":{"code","message"}}` | 앱 권한 없음 · 정지된 계정 | 같은 코드와 `message`로 거절 |
| 그 밖 · 응답 없음 | 포털이 옛 판이거나 멈춤 | 503으로 거절 |

권한은 토큰에 박힌 값이 아니라 지금의 포털 권한이다. 토큰을 폐기하거나 권한을 거두면 다음 요청부터 막힌다. 그래서 답을 기억해 두지 않고 요청마다 묻는다.

문지기에 넣을 코드다.

```python
async def by_token(request):
    """포털 토큰(Authorization: Bearer)으로 온 요청. 거절이면 응답을, 괜찮으면 사람을 적어 두고 None을 돌려준다."""
    refuse = lambda code, text: JSONResponse({"detail": text}, code)
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=4) as client:
            answer = await client.get(f"{PORTAL}/systems/{SLUG}/access",
                                      headers={"Authorization": request.headers["authorization"]})
        body = answer.json()
        if answer.status_code in (401, 403):
            return refuse(answer.status_code, body["detail"]["message"])
        if answer.status_code != 200:
            return refuse(503, "포털 권한을 확인할 수 없습니다.")
        email, read_only = body["email"], body["read_only"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return refuse(503, "포털 권한을 확인할 수 없습니다.")
    if read_only and request.method not in {"GET", "HEAD"}:
        return refuse(403, "읽기 전용 토큰입니다. 쓰기 범위가 있는 토큰으로 다시 부르세요.")
    who.set(email)
    via.set("토큰")


async def guard(request, call_next):
    refused = await refuse(request)    # 지금 문지기의 모든 검사. 거절이면 응답, 괜찮으면 None
    if refused is None:
        return await call_next(request)
    async for _ in request.stream():   # 받다 말고 끊으면 nginx가 거절을 502로 바꾼다
        pass
    return refused


# refuse 안 — X-Forwarded-Prefix와 /mcp 검사 뒤, 쿠키 검사 앞
if headers.get("authorization", "")[:7].lower() == "bearer ":
    return await by_token(request)
```

- **거절할 때는 언제나 본문을 끝까지 받고 버린다**(고친 날 2026-12-25). 토큰 거절만이 아니라 로그인 만료 · CSRF · 권한 없음 · 크기 초과가 모두 그렇다. BatteryForge가 nginx와 300 MB 본문으로 재 보니, 받다 말고 끊은 거절은 전부 502가 되어 화면이 로그인 만료를 알 수 없었다. 본보기는 MagneticsForge `server/gateway.py`의 `portal_guard`와 `server/files.py`다.
- `Bearer`가 있으면 쿠키와 CSRF는 보지 않는다. 둘 다 온 요청도 토큰으로만 판단한다.
- 이 길로 온 사람은 화면에서와 **같은 권한**을 갖는다. 관리자 이메일이면 관리자, 아니면 자기 것만이다.
- 포털 길로 들어온 `x-hwax-user`는 누구나 적을 수 있는 머리다. 읽지 않는다.

## 2. MCP — 부른 사람

지금까지 게이트웨이는 포지에 사람을 알리지 않았다. 이제 일곱 앱의 도구를 부를 때마다 `x-hwax-user`에 그 사람의 이메일을 싣는다. 권한과 읽기 전용 토큰은 게이트웨이가 먼저 거른다.

```python
from urllib.parse import unquote

def caller(mcp):
    """MCP 도구 안에서 부른 사람. 게이트웨이가 사람을 알 때만 이메일이고, 모르면 @mcp다."""
    request = mcp.get_context().request_context.request
    return unquote(request.headers.get("x-hwax-user", "")).strip().lower() or "@mcp"


async def run(function, *args):
    person = caller(mcp)               # 스레드로 넘기기 전에 읽는다

    def inside():
        a, b = who.set(person), via.set("AI")
        try:
            return function(*args)
        finally:
            who.reset(a), via.reset(b)
    return await run_in_threadpool(inside)
```

- 이 머리를 믿어도 되는 것은 `/mcp`가 장비 안(`127.0.0.1`)에서만 열리고 포털 길로는 막히기 때문이다. 그 두 검사를 풀지 않는다.
- **머리가 없으면 읽기만** 준다. 만들기 · 고치기 · 지우기는 "누가 부르는지 알 수 없어 저장하지 않았습니다."로 거절한다. `@local`(관리자)로 올리지 않는다.
- MCP로 온 사람도 화면에서와 같은 권한이다. 남의 것을 지우거나 되살리는 일은 여전히 만든 사람과 관리자만 한다.
- 도구마다 `readOnlyHint`를 맞게 적는다. 게이트웨이가 읽기 전용 토큰을 거를 때 이 표시를 본다.

## 3. 파일 올리기

파일 본문은 MCP로 나르지 않는다. `<앱>_upload_instructions`가 아래를 돌려주고, AI는 그대로 실행한다.

| 칸 | 예 |
|---|---|
| `method` · `path` | `POST` · `/thermalforge/api/files?name=<파일 이름>` |
| `origin` | "지금 연결한 게이트웨이와 같은 주소(`/mcp-gw/mcp` 앞부분)". 앱은 포털 주소를 모르므로 짐작해 적지 않는다 |
| `auth` | "`Authorization: Bearer <포털 토큰>`. 게이트웨이에 쓰는 토큰과 같은 것이다. 토큰 값을 대화에 적지 말고 환경 변수로 쓴다" |
| `body` · `max_bytes` · `accepts` | 본문 그대로인지 폼인지 · 상한 · 받는 확장자 |
| `example` | `curl -fsS -H "Authorization: Bearer $HWAX_GATEWAY_PAT" --data-binary @part.step "$PORTAL/thermalforge/api/files?name=part.step"` |
| `next` | 돌려받은 번호를 넣을 다음 도구 |

- 올리기 하나에 요청 하나다. 화면이 여러 번 나눠 부르는 길이면 스크립트용으로 한 번에 끝나는 길을 둔다.
- 짧은 글(CSV · 표 몇십 줄)은 도구 인자로 받아도 된다.
- 웹 챗의 AI는 사용자의 파일을 REST로 올릴 수 없다. 그때는 화면의 올리는 자리를 안내한다.

## 4. 포털 세션에 알려 줄 것

앱이 올리기 길을 정하면 게이트웨이 목록(`rest_catalog(part='ingest')`)에 싣는다. 길마다 아래를 보내면 포털 세션이 적는다. 새 앱의 저장소에서 게이트웨이를 고치지 않는다.

`label`(무엇을 올리나) · `method` · `path`(포털 주소 뒤 경로) · `content_type` · `fields` · `max_file_bytes` · `max_bytes` · 정한 문서나 도구 이름.

수백 MB를 올리는 앱은 포털 nginx가 본문을 쌓지 않고 흘리게 해야 한다. InterconnectForge와 ThermalForge는 되어 있다. 나머지는 필요하면 상한과 함께 알려 준다.

## 5. 하지 말 것

- 토큰을 기록 · 이력 · 오류 문구 · 작업 파일에 남기지 않는다. 다른 앱에 넘기지도 않는다. 포털에 묻는 한 번에만 쓴다.
- 앱 전용 토큰, 공유 비밀, "장비 안이면 관리자" 같은 우회를 새로 만들지 않는다.
- 토큰을 주소의 쿼리로 받지 않는다. 접근 기록에 남는다.

## 6. 확인

앱마다 시험으로 남긴다. 포털은 가짜로 세워도 된다.

1. 쓰기 토큰 — 올리기와 고치기가 되고 이력에 이메일과 「토큰」이 남는다.
2. 읽기 전용 토큰 — 읽기는 되고 쓰기는 403이다.
3. 401 · 403 · 포털 응답 없음 — 큰 본문을 보내도 502가 아니라 그 코드가 온다.
4. 포털 길의 `x-hwax-user` — 무시된다.
5. MCP에 `x-hwax-user`가 있을 때 — 그 사람과 「AI」로 남는다. 없을 때 — 읽기만 된다.

예시 코드는 `mcp` 1.27.2 · `fastapi` 0.121.3의 작은 앱으로 돌려 봤다. 쓰기 · 읽기 전용 · 틀린 토큰, 위조한 머리, MCP 신원이 있을 때와 없을 때다. nginx를 거친 큰 본문의 거절(3번)은 BatteryForge가 돌려 봤다.
