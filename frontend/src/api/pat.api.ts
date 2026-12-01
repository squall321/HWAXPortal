// 포털 PAT(AI 토큰) 발급·목록·폐기를 감싸는 얇은 API 래퍼 (세션 쿠키 + CSRF는 apiFetch가 처리)
import { apiFetch, errorDetail } from './client';

export interface PatMeta {
  jti: string;
  name: string;
  audiences: string[];
  scopes: string[];
  created: number; // unix seconds
  exp: number; // unix seconds
  revoked: boolean;
  // 토큰 교환(/auth/pat/exchange)으로 받은 토큰이면 원 토큰의 jti — 리스크 앱 같은 앱이 자동으로 받는다.
  // 이 칸이 없던 백엔드가 새 dist 를 내는 창에서는 undefined 다.
  parent_jti?: string | null;
}

export interface PatCreated extends PatMeta {
  token: string; // 평문 JWT — 발급 응답에서 한 번만 노출, 서버·로컬 어디에도 저장하지 않음
  // 박스의 사내 프록시(infra/.env HWAX_FALLBACK_PROXY) — 설치 배치의 npm 레지스트리 폴백. 비었거나 이 칸이 없던 백엔드면 폴백 없이 직결만.
  fallback_proxy?: string;
}

export interface PatCreateBody {
  name: string;
  // 생략하면 서버 기본 청중(config.pat_default_audiences)이 실린다 — 토큰 하나가 MCP 도구와
  // 하위 사이트 REST 를 함께 덮는다. 좁히려는 의도가 있을 때만 적는다.
  audiences?: string[];
  scopes: string[];
  ttl_days?: number;
}

// 서버 LLM 에 일 맡기기(토큰 절감 2판 — docs/token-saving/offload-v2.md 3-4) — 이 박스의 스위치. 포털이 에이전트 서버 /health 의 offload
// 표지와 게이트웨이 /health 의 result_refs.enabled 를 읽어 준다. null 은 모름(서버가 표지를 주지 않았거나 닿지 못했다).
export interface OffloadBox {
  delegate: boolean | null;
  draft: boolean | null;
  transform: boolean | null;
  result_ask: boolean | null;
  result_refs: boolean | null;
}

export async function fetchOffloadBox(): Promise<OffloadBox> {
  const res = await apiFetch('/auth/pat/offload');
  if (!res.ok) throw new Error(`박스 스위치를 읽지 못했습니다 (${res.status})`);
  return (await res.json()) as OffloadBox;
}

// PC 에이전트 GLM 길(docs/local-workspace PLAN §3.4) — 이 박스의 스위치(PC_LLM_ENABLED)와 내 권한(feat:pc-llm, 운영자가 사람마다). 둘 다 참일 때만
// 토큰 화면이 「Claude Code 를 사내 GLM 으로」 칸을 그린다. 못 읽으면(옛 백엔드 · 오류) 칸을 그리지 않는다.
export interface PcLlmBox {
  enabled: boolean;
  eligible: boolean;
}

export async function fetchPcLlmBox(): Promise<PcLlmBox> {
  const res = await apiFetch('/auth/pat/pc-llm');
  if (!res.ok) throw new Error(`PC 에이전트 GLM 길 스위치를 읽지 못했습니다 (${res.status})`);
  return (await res.json()) as PcLlmBox;
}

// 배열 detail(검증 오류)도 읽는 공용 구현을 쓴다 — 사본을 두면 한쪽만 고쳐진다.
const detailMessage = errorDetail;

export async function createPat(body: PatCreateBody): Promise<PatCreated> {
  const res = await apiFetch('/auth/pat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(detailMessage(err.detail, `토큰 발급 실패 (${res.status})`));
  }
  return (await res.json()) as PatCreated;
}

export async function listPats(): Promise<PatMeta[]> {
  const res = await apiFetch('/auth/pat');
  if (!res.ok) throw new Error(`토큰 목록을 불러오지 못했습니다 (${res.status})`);
  return (await res.json()) as PatMeta[];
}

export async function revokePat(jti: string): Promise<void> {
  const res = await apiFetch(`/auth/pat/${encodeURIComponent(jti)}`, { method: 'DELETE' });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(detailMessage(err.detail, `토큰 폐기 실패 (${res.status})`));
  }
}

// ── 서비스 토큰(관리자 전용, docs/core-link design §2) — 사람이 아니라 박스 작업 하나(system:<작업>)의 게이트웨이 토큰 ──
// 회수는 사람 토큰과 같은 revokePat(관리자 회수 → revoked.json)이다.
export interface ServicePatMeta {
  jti: string;
  job: string;
  note: string;
  issued_by: string; // 발급한 관리자
  created_at: number; // unix seconds
  expires_at: number; // unix seconds
  revoked: boolean;
}

export interface ServicePatCreated {
  token: string; // 평문 JWT — 발급 응답에서 한 번만 노출, 서버·로컬 어디에도 저장하지 않음
  jti: string;
  job: string;
  expires_at: number; // unix seconds
}

export interface ServicePatCreateBody {
  job: string; // ^[a-z0-9][a-z0-9-]{0,39}$
  days: number; // 1..365 — 무기한 없음
  note?: string; // 200자까지
}

export async function createServicePat(body: ServicePatCreateBody): Promise<ServicePatCreated> {
  const res = await apiFetch('/auth/pat/service', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(detailMessage(err.detail, `서비스 토큰 발급 실패 (${res.status})`));
  }
  return (await res.json()) as ServicePatCreated;
}

export async function listServicePats(): Promise<ServicePatMeta[]> {
  const res = await apiFetch('/auth/pat/service');
  if (!res.ok) throw new Error(`서비스 토큰 목록을 불러오지 못했습니다 (${res.status})`);
  return (await res.json()) as ServicePatMeta[];
}
