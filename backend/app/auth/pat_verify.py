# 포털이 발급한 PAT(RS256, scope=api)를 로컬 keystore 공개키로 검증해 Principal 을 돌려주는 헬퍼
"""Verify a portal-issued PAT locally (the portal is the issuer, so no JWKS round-trip).

Signature is checked with the public key for the token's `kid` from the keystore; the token
must carry `aud` containing the required audience, `scope == "api"`, be unexpired, and its
`jti` must not be in the token_store revocation denylist. Returns a Principal on success.
"""

import jwt

from app.auth.provider import Principal


def verify_pat(token: str, *, keystore, revoked_jtis, audience: str) -> Principal:
    return pat_principal(verify_pat_claims(token, keystore=keystore, revoked_jtis=revoked_jtis,
                                           audience=audience))


def verify_pat_claims(token: str, *, keystore, revoked_jtis, audience: str) -> dict:
    """`verify_pat` 과 같은 검사를 하고 클레임을 그대로 돌려준다.

    토큰 교환이 원 PAT 의 aud·scopes·exp·jti 를 본다."""
    kid = jwt.get_unverified_header(token).get("kid")
    if not kid:
        raise ValueError("PAT has no kid")
    public_pem = keystore.public_pem(kid)  # unknown kid → FileNotFoundError (treated as invalid)
    claims = jwt.decode(
        token, public_pem, algorithms=["RS256"], audience=audience,
        options={"require": ["exp", "aud", "sub", "jti"]}, leeway=30,
    )
    if claims.get("scope") != "api":
        raise ValueError("PAT is not scope=api")
    if claims["jti"] in set(revoked_jtis):
        raise ValueError("PAT revoked")
    return claims


def pat_principal(claims: dict) -> Principal:
    return Principal(
        subject=claims["sub"],
        email=claims.get("email", ""),
        display_name=claims.get("name") or claims.get("email") or claims["sub"],
        groups=list(claims.get("groups") or []),
    )


def is_read_only(claims: dict) -> bool:
    """읽기 전용 PAT 인가 — scopes 에 read 가 있고 write 가 없을 때만. 게이트웨이 `rest_proxy.is_read_only` 와 같은 규칙이다
    (칸이 없는 옛 PAT 과 챗 · 절차 PAT 의 `["chat"]` 은 읽기 전용이 아니다)."""
    raw = claims.get("scopes")
    if not isinstance(raw, list):
        return False
    scopes = {str(x).strip().lower() for x in raw}
    return "read" in scopes and "write" not in scopes
