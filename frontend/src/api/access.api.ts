// 소속·허가 API 클라이언트 — 내 권한 표·허가 요청(사용자), 소속·개별 허가·요청 결정(관리자)
import { apiFetch } from './client';

export interface AccessRow {
  key: string; // feat:deliberation · plat:stepforge
  id: string;
  label: string;
  desc: string;
  allowed: boolean;
  /** 허가 이유(사람용) — 관리자·개별 허가·소속 기본(CAE그룹)·모든 사용자 기본·○○에 포함. */
  reason: string;
  /** 가장 최근 요청 — 없으면 null. */
  request: { id: number; status: 'pending' | 'approved' | 'rejected'; created_at: number } | null;
  /** 게이트웨이 백엔드가 딸린 항목 — PAT(개인 Claude)로 열리는 것이 이것들이다. */
  tools: boolean;
}

export interface MyAccess {
  affiliation: string;
  affiliation_label: string;
  is_admin: boolean;
  features: AccessRow[];
  platforms: AccessRow[];
}

export interface AccessPolicy {
  features: { key: string; label: string; desc: string; implies: string[] }[];
  platforms: { key: string; label: string; desc: string }[];
  affiliations: { id: string; label: string; grants: string[] }[];
  default_grants: string[];
}

export interface AccessRequest {
  id: number;
  email: string;
  key: string;
  note: string;
  status: 'pending' | 'approved' | 'rejected';
  created_at: number;
  decided_at: number | null;
  decided_by: string | null;
}

async function detail(res: Response, fallback: string): Promise<Error> {
  const b = (await res.json().catch(() => ({}))) as { detail?: unknown };
  return new Error(typeof b.detail === 'string' ? b.detail : fallback);
}

export async function fetchMyAccess(): Promise<MyAccess> {
  const res = await apiFetch('/auth/access');
  if (!res.ok) throw await detail(res, '권한 표를 불러오지 못했습니다.');
  return (await res.json()) as MyAccess;
}

export async function requestAccess(key: string, note: string): Promise<void> {
  const res = await apiFetch('/auth/access/requests', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ key, note }),
  });
  if (!res.ok) throw await detail(res, '요청을 보내지 못했습니다.');
}

/** 허브에 보일 앱 — 게이트웨이 앱 하나. 끄면 개인 Claude 의 허브 도구 목록·검색에서 빠진다(docs/mcp-app-toggle). */
export interface HubApp {
  app: string;
  label: string;
  description: string;
  tool_count: number;
  reachable: boolean;
  /** 포털 권한 표 기준 — 권한이 없는 앱은 끄지 않아도 안 보인다. */
  allowed: boolean;
  muted: boolean;
  /** 꺼 둔 앱이 지금 게이트웨이에 없다(잠시 내려감 등). */
  absent?: boolean;
}

export interface HubApps {
  apps: HubApp[];
  muted: string[];
  note: string;
}

export async function fetchHubApps(): Promise<HubApps> {
  const res = await apiFetch('/auth/access/apps');
  if (!res.ok) throw await detail(res, '앱 목록을 불러오지 못했습니다.');
  return (await res.json()) as HubApps;
}

/** 앱 하나를 끄거나 켠다 — 목록을 통째로 보내지 않는다(두 탭이 서로의 선택을 덮지 않게). 서버가 게이트웨이 캐시를 바로 깬다. */
export async function saveHubApp(app: string, muted: boolean): Promise<HubApps> {
  const res = await apiFetch(`/auth/access/apps/${encodeURIComponent(app)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ muted }),
  });
  if (!res.ok) throw await detail(res, '저장하지 못했습니다.');
  return (await res.json()) as HubApps;
}

/** 개인 Claude 보기 — 허브 도구 목록(tools/list)만 줄인다. 검색 · 부르기 · 권한은 그대로다(docs/request-1029 E-4). */
export type HubViewMode = 'full' | 'bundle' | 'light' | 'purpose';

export interface HubViewArea {
  area: string;
  label: string;
  description: string;
  /** 내 권한 안의 도구 수 — 끈 앱 · 형제 허브 사본 · 허브 자체 도구는 세지 않는다(묶음이 실제로 싣는 셈). */
  tool_count: number;
}

/** 목적 묶음(게이트웨이 tool_purposes.json — docs/mcp-modernize M3) 한 줄. 서버가 `/tools-map` 의 purposes 에서 화면에 쓸 칸만 내린다. */
export interface HubViewPurpose {
  key: string;
  title: string;
  summary: string;
  /** multi(여러 앱을 잇는 목적) · app(한 앱의 길 안내). */
  kind: string;
  apps: { app: string; label: string }[];
  /** 이 박스에 단계가 하나라도 있나 — 없으면 고를 수 없다. */
  live: boolean;
  /** 내 권한 안의 단계 도구 수(끈 앱 · 허브 자체 도구는 세지 않는다). */
  tool_count: number;
  step_count: number;
}

/** 역할 묶음(게이트웨이 tool_areas.json roles — docs/token-saving TS-22) — 영역 위의 이름 붙은 묶음. 화면은 영역을 한 번에 고르는 단추로 쓴다. */
export interface HubViewRole {
  key: string;
  label: string;
  description: string;
  /** 이 역할의 영역(지금 게이트웨이에 있는 것만). */
  areas: string[];
  /** 보기를 고르지 않은 사람이 받는 기본 묶음의 역할인가. */
  default: boolean;
  /** 그 영역들의 내 권한 안 도구 수 합(영역 칸과 같은 셈). */
  tool_count: number;
}

export interface HubView {
  /** 사람이 고른 보기 — 고르지 않았으면 허브가 포털 연결에 주는 기본 보기(saved 가 false). */
  mode: HubViewMode;
  /** 사람이 고른 보기인가 — false 면 mode · areas 는 허브의 기본 보기다. */
  saved: boolean;
  /** 역할 단추 — 역할을 모르는 옛 게이트웨이면 빈 목록. */
  role_options: HubViewRole[];
  /** 묶음일 때 고른 영역(게이트웨이 tool_areas.json 의 키). */
  areas: string[];
  /** 저장해 둔 영역 가운데 지금 게이트웨이에 없는 것. */
  unknown_areas: string[];
  area_options: HubViewArea[];
  /** 목적일 때 고른 목적 키. */
  purposes: string[];
  /** 저장해 둔 목적 가운데 지금 게이트웨이 표에 없는 것. */
  unknown_purposes: string[];
  purpose_options: HubViewPurpose[];
  /** 게이트웨이가 목적 보기를 아나(`/tools-map` 의 views 에 purpose · 목적 표가 있다) — false 면 목적은 저장할 수 없다. */
  purpose_supported: boolean;
  /** 영역이 없는 도구 수 — 어느 묶음에도 들지 않는다(찾기로 닿는다). */
  unclassified: number;
  note: string;
  /** 게이트웨이가 보기를 아나(`/tools-map` 의 views) — false 면 저장은 되지만 게이트웨이를 새 판으로 올리기 전까지 목록은 전체다. */
  view_supported: boolean;
}

export async function fetchHubView(): Promise<HubView> {
  const res = await apiFetch('/auth/access/view');
  if (!res.ok) throw await detail(res, '보기 설정을 불러오지 못했습니다.');
  return (await res.json()) as HubView;
}

/** 보기를 바꾼다 — 서버가 영역을 게이트웨이 키로 확인하고 게이트웨이 캐시를 바로 깬다(새 연결부터 먹는다). */
export async function saveHubView(
  mode: HubViewMode,
  areas: string[],
  purposes: string[] = [],
): Promise<HubView> {
  const res = await apiFetch('/auth/access/view', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode, areas, purposes }),
  });
  if (!res.ok) throw await detail(res, '보기를 저장하지 못했습니다.');
  return (await res.json()) as HubView;
}

export async function fetchAccessPolicy(): Promise<AccessPolicy> {
  const res = await apiFetch('/auth/access/policy');
  if (!res.ok) throw await detail(res, '권한 정책을 불러오지 못했습니다.');
  return (await res.json()) as AccessPolicy;
}

export async function listAccessRequests(status = 'pending'): Promise<AccessRequest[]> {
  const res = await apiFetch(`/auth/access/requests?status=${encodeURIComponent(status)}`);
  if (!res.ok) throw await detail(res, '요청 목록을 불러오지 못했습니다.');
  return (await res.json()) as AccessRequest[];
}

export async function decideAccessRequest(id: number, approve: boolean): Promise<void> {
  const res = await apiFetch(`/auth/access/requests/${id}/decide`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approve }),
  });
  if (!res.ok) throw await detail(res, '요청을 처리하지 못했습니다.');
}

/** admin — 관리자 지정(true)·해제(false). 해제하면 서버가 그 사람의 개인 토큰도 폐기한다(pats_revoked). */
export async function setUserAccess(
  email: string,
  patch: { affiliation?: string; grants?: string[]; admin?: boolean },
): Promise<{
  email: string;
  affiliation: string;
  grants: string[];
  admin: boolean;
  pats_revoked: number;
}> {
  const res = await apiFetch(`/auth/access/users/${encodeURIComponent(email)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw await detail(res, '권한을 저장하지 못했습니다.');
  return (await res.json()) as {
    email: string;
    affiliation: string;
    grants: string[];
    admin: boolean;
    pats_revoked: number;
  };
}
