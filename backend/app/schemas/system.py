"""Linked-system catalog models.

A LinkedSystem describes one tile on the portal home. `integration_type` drives how the
launch (Phase 4) behaves:
  - external-url : a plain bookmark; the SPA opens `url` directly, no identity propagated.
  - jwt-handoff  : portal mints a short-lived audience-scoped JWT and hands it off.
  - saml-handoff : portal issues a SAML assertion (downstream SAML-IdP; deferred).
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

# external-url : tile opens the URL directly (new tab) — for services with their own real address.
# proxy        : tile opens <portal>/<id>/ — nginx reverse-proxies to the routes.env destination,
#                passing the /<id>/ prefix (the service must serve under that base path).
IntegrationType = Literal["external-url", "proxy", "jwt-handoff", "saml-handoff"]
HandoffMode = Literal["redirect", "auto_post"]
Status = Literal["available", "coming_soon"]
# Signature gradient theme per platform (frontend maps these to colors).
Accent = Literal["violet", "cyan", "amber", "emerald", "sky", "rose", "indigo", "teal"]


class LinkedSystem(BaseModel):
    id: str
    name: str
    description: str | None = None  # the rich paragraph shown on the card
    tagline: str | None = None  # short punchy line under the name
    icon: str | None = None  # emoji fallback; the SPA draws a custom SVG logo by id
    accent: Accent = "indigo"  # signature gradient theme
    category: str | None = None
    status: Status = "available"  # "coming_soon" → tile renders but does not launch yet
    url: str | None = None  # base/launch URL (absent until the link is wired)
    integration_type: IntegrationType = "external-url"
    audience: str | None = None  # token `aud` for jwt/saml handoff
    handoff_mode: HandoffMode = "auto_post"
    handoff_param: str = "token"  # form field / query param the downstream expects
    required_role: str | None = None  # gate: hide tile unless user has this group/role
    enabled: bool = True
    sort_order: int = 100
    # 목적지(routes 파일·SYS_<ID>_URL)가 없는 박스에서는 '곧 공개' 로도 보이지 않게 **숨긴다** — 사내 전용 연계처럼
    # 그 박스에서 영영 열릴 일이 없는 타일용(docs/chat-actions). 목적지로 열리는 proxy 와, 주소(systems.local.yaml)가
    # 있는 박스에서만 여는 external-url(박스마다 있고 없는 남의 서비스, docs/sso-delegation)에 쓴다.
    # jwt-handoff 에도 쓴다 — 핸드오프 타일은 콜백 url 이 추적 파일에 늘 있어 url 만으로는 '이 박스에 붙었는지' 를 모른다.
    # 표식을 달면 **라우트가 있을 때만** 켠다(registry._apply_route — 라우트를 박스 파일에 손으로 적는 aireadyportal).
    hide_unless_routed: bool = False
    # 진입 토큰에 그 사람의 포털 소속(`affiliation` 클레임)을 싣는다 — 소속 단위로 읽기 범위를 가르는 앱만 켠다(docs/mxwp-wiki MW-D3).
    # 플랫폼 권한(plat:)은 켜지 않아도 이미 `groups` 에 실린다(deps.entitled). 소속은 쓰지 않는 앱에 퍼지지 않게 시스템마다 고른다.
    claims_affiliation: bool = False
    # 로그인 콜백이 제 첫 화면으로만 보내는 허브 아래의 앱 — 진입을 마친 뒤 새 탭이 갈 같은 출처 경로다(docs/forge-rollout FR-3).
    # 없으면 종전대로 콜백이 보내는 곳으로 간다.
    landing: str | None = Field(default=None, pattern=r"^/[A-Za-z0-9][A-Za-z0-9._/-]*$")

    @model_validator(mode="after")
    def _landing_needs_handoff(self):
        if self.landing and (self.integration_type != "jwt-handoff" or self.handoff_mode != "auto_post"):
            raise ValueError(f"{self.id}: landing 은 auto_post 핸드오프 타일에만 쓴다")
        return self

    @model_validator(mode="after")
    def _hide_needs_proxy(self):
        if self.hide_unless_routed and self.integration_type not in ("proxy", "external-url", "jwt-handoff"):
            raise ValueError(f"{self.id}: hide_unless_routed 는 proxy·external-url·jwt-handoff 타일에만 쓴다")
        return self


class CatalogFile(BaseModel):
    """Top-level shape of config/systems.yaml — validated on load (fail fast on typos)."""

    systems: list[LinkedSystem] = Field(default_factory=list)


class SystemRead(BaseModel):
    """Tile as the SPA sees it (no internal handoff secrets beyond what it needs)."""

    id: str
    name: str
    description: str | None = None
    tagline: str | None = None
    icon: str | None = None
    accent: Accent = "indigo"
    category: str | None = None
    status: Status = "available"
    integration_type: IntegrationType
    # For external-url the SPA opens this directly; for handoffs it calls /systems/{id}/launch.
    url: str | None = None
