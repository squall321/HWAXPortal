"""API response models for the auth surface."""

from pydantic import BaseModel


class UserProfile(BaseModel):
    """What GET /auth/me returns — the current user as the SPA sees it."""

    subject: str
    email: str
    display_name: str | None = None
    groups: list[str] = []
    department: str = ""  # users 원장(가입 입력 또는 RA 연결 자동 채움) — 세션 JWT 에는 없음
    dept_id: str = ""  # 부서 코드(IdP 의 DeptId) — users 원장
    affiliation: str = ""  # 소속(관리자 지정) — 권한 계산의 입력(docs/access-control)
    entitlements: list[str] = []  # 요청 시점에 계산한 권한 키(feat:·plat:) — 메뉴·입구를 숨기는 근거
    # SSO 가 보낸 그룹 — 보기만 한다(권한과 무관, docs/sso-groups-view). SAML_ATTR_GROUPS_VIEW 를 켠 박스에서만 응답에 실린다.
    # at 이 null = 아직 SSO 로 안 들어왔다 · at 만 있고 목록이 null = 항목이 안 왔다 · [] = 왔지만 0개다.
    sso_groups: list[str] | None = None
    sso_groups_count: int | None = None  # 자르기 전 개수
    sso_groups_truncated: bool = False
    sso_groups_at: str | None = None  # 받은 시각(한국 시각 ISO)
