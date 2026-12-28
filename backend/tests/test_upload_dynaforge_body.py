# 챗 「덱 올리기」 — DynaForge 로 경로가 아니라 본문을 게이트웨이 REST 다리로 보낸다(운영 박스 회신 12-27)
"""왜 — 운영 박스의 DynaForge 는 다른 노드에서 돌아 포털의 올리기 폴더를 못 본다. 경로만 넘기던 종전 길은 세션만 만들고 덱을 넣지 못했다.
게이트웨이는 MockTransport 로만 부른다(test_request_1027_upload 의 SimFlow 와 같은 장치). 사이트 PAT 은 진짜 RSA 키로 찍고 풀어 본다."""
import httpx
import jwt as _jwt
import pytest

from app.auth.errors import AuthError
from tests.test_ra_sso import _mock_ra
from tests.test_request_1027_upload import _keystore, _sf_box, _sf_settings

_URL = "http://gw.test/api/dyna-forge/api/v1/sessions/s-1/files"
_DECK = b"*KEYWORD\n" * 8


def _box(monkeypatch, tmp_path):
    R, req, _b, principal, audit, sleeps = _sf_box(monkeypatch, tmp_path, name="set.k")
    (tmp_path / "set.k").write_bytes(_DECK)
    calls: list[tuple[str, dict]] = []

    async def _mcp(url, pat, tool, args, timeout=90.0):
        calls.append((tool, args))
        return {"id": "s-1"} if tool == "create_session" else {"result": [{"id": 9}]}
    monkeypatch.setattr(R._upload, "mcp_call", _mcp)
    body = R.UploadDispatchReq(staging_id="s1", filename="set.k", destination="dynaforge", project_name="세트")
    return R, req, body, principal, audit, sleeps, calls


def _row(size=len(_DECK)):
    return {"id": 3, "filename": "set.k", "size_bytes": size, "sha256": "x"}


@pytest.mark.anyio
async def test_덱_본문을_그_사람_명의로_방금_만든_세션에_넣는다(monkeypatch, tmp_path):
    seen = _mock_ra(monkeypatch, lambda r: httpx.Response(201, json={"success": True, "data": [_row()]}))
    R, req, body, principal, audit, _sl, calls = _box(monkeypatch, tmp_path)
    out = await R._dispatch_audited(req, body, principal, _sf_settings())
    assert out == {"stage": "done", "destination": "dynaforge", "session_id": "s-1", "created": True, "result": {"result": [_row()]}}
    assert [t for t, _a in calls] == ["create_session"], "경로를 넘기는 도구를 부르지 않는다"
    (r,) = seen
    assert r.method == "POST" and str(r.url) == _URL
    raw = r.read()
    assert b'name="files"; filename="set.k"' in raw and _DECK in raw
    claims = _jwt.decode(r.headers["authorization"].removeprefix("Bearer "), _keystore()[1], algorithms=["RS256"], audience="dyna-forge")
    assert claims["aud"] == ["dyna-forge"] and claims["email"] == "kim@corp.com" and claims["scope"] == "api"
    assert audit.rows[-1]["meta"] == {"destination": "dynaforge", "session_id": "s-1", "via": "rest"}


@pytest.mark.anyio
async def test_낡은_토큰은_한_번만_다시_보낸다(monkeypatch, tmp_path):
    answers = [httpx.Response(401, headers={"X-Gateway-Token-Evicted": "1"}), httpx.Response(201, json={"data": [_row()]})]
    seen = _mock_ra(monkeypatch, lambda r: answers.pop(0))
    R, req, body, principal, _audit, _sl, _c = _box(monkeypatch, tmp_path)
    assert (await R._dispatch_audited(req, body, principal, _sf_settings()))["stage"] == "done" and len(seen) == 2
    assert _DECK in seen[1].read(), "다시 보낼 때 본문을 처음부터 싣는다"


@pytest.mark.anyio
@pytest.mark.parametrize("answer", [httpx.Response(404, json={"error": "unknown site: dyna-forge"}),
                                    httpx.Response(405, json={"error": "method not allowed for this site"})])
async def test_그_다리가_없는_게이트웨이에서는_종전처럼_경로를_넘긴다(monkeypatch, tmp_path, answer):
    _mock_ra(monkeypatch, lambda r: answer)
    R, req, body, principal, audit, _sl, calls = _box(monkeypatch, tmp_path)
    out = await R._dispatch_audited(req, body, principal, _sf_settings())
    assert out["stage"] == "done" and out["session_id"] == "s-1"
    assert calls[1] == ("upload_local_path", {"session_id": "s-1", "path": str(tmp_path / "set.k"), "filename": "set.k"})
    assert audit.rows[-1]["meta"]["via"] == "path"


@pytest.mark.anyio
async def test_답만_늦은_덱은_세션에_나타날_때까지_본다(monkeypatch, tmp_path):
    lists = [[], [_row(size=1)], [_row()]]

    def _h(r):
        if r.method == "POST":
            return httpx.Response(504, json={"error": "upstream timeout"})
        assert str(r.url) == _URL
        return httpx.Response(200, json={"data": lists.pop(0)})
    seen = _mock_ra(monkeypatch, _h)
    R, req, body, principal, _audit, sleeps, _c = _box(monkeypatch, tmp_path)
    out = await R._dispatch_audited(req, body, principal, _sf_settings())
    assert out["stage"] == "done" and out["result"]["result"] == [_row()] and sleeps == [5, 5, 5]
    assert [r.method for r in seen] == ["POST", "GET", "GET", "GET"], "본문을 다시 보내지 않는다(같은 덱이 둘 들어간다)"
    monkeypatch.setattr(R, "_DF_LANDED_WAIT_S", 0)
    with pytest.raises(AuthError) as ei:
        await R._dispatch_audited(req, body, principal, _sf_settings())
    assert "s-1" in ei.value.message and "들어왔는지 확인" in ei.value.message


@pytest.mark.anyio
@pytest.mark.parametrize("answer, want", [
    (httpx.Response(413, json={"success": False, "message": "set.k: 파일이 너무 큽니다 (최대 512MB)"}), "최대 512MB"),
    (httpx.Response(404, json={"message": "세션을 찾을 수 없습니다."}), "세션을 찾을 수 없습니다"),
    (httpx.Response(403, json={"error": "forbidden: dyna-forge", "detail": "권한이 없습니다"}), "권한이 없습니다"),
    (httpx.Response(502, text="<html>bad gateway</html>"), "HTTP 502"),
    (httpx.Response(201, json={"data": [_row(size=1)]}), "크기가 보낸 것과 다릅니다"),
    (httpx.Response(201, json={"data": []}), "크기가 보낸 것과 다릅니다"),
])
async def test_못_넣었으면_까닭과_세션을_말하고_감사에_남긴다(monkeypatch, tmp_path, answer, want):
    _mock_ra(monkeypatch, lambda r: answer)
    R, req, body, principal, audit, _sl, calls = _box(monkeypatch, tmp_path)
    with pytest.raises(AuthError) as ei:
        await R._dispatch_audited(req, body, principal, _sf_settings())
    assert ei.value.status_code == 502 and "s-1" in ei.value.message and want in ei.value.message
    assert [t for t, _a in calls] == ["create_session"], "다리는 있는데 거절한 것이다 — 경로 길로 넘어가지 않는다"
    assert audit.rows[-1]["status"] == "failed"


@pytest.mark.anyio
async def test_게이트웨이에_안_닿으면_그렇게_말한다(monkeypatch, tmp_path):
    def _h(r):
        raise httpx.ConnectError("no")
    _mock_ra(monkeypatch, _h)
    R, req, body, principal, _audit, _sl, _c = _box(monkeypatch, tmp_path)
    with pytest.raises(AuthError) as ei:
        await R._dispatch_audited(req, body, principal, _sf_settings())
    assert "ConnectError" in ei.value.message
