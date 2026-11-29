// 과제 인사이트 API — 과제 목록 · 과제 보기 · 내 카드 · 카드 하나 · 주인의 확인과 쓰기(포털 /insights-api, docs/project-insight-graph M2)
import { apiFetch, errorDetail } from './client';

export type InsightStatus = 'waiting' | 'draft' | 'confirmed' | 'disputed';
export type InsightPath = 'web' | 'mcp-job' | 'mcp-workflow';

export interface InsightArtifact {
  kind: string;
  id: string;
  app?: string;
  rev?: string;
}

export interface InsightSubject {
  sp_task: string | null;
  sp_state: 'confirmed' | 'claimed' | 'none' | null;
  sp_why?: string | null;
  round: string | null;
  round_by: string | null;
  text: string;
  artifacts: InsightArtifact[];
}

export interface InsightCall {
  ref: string;
  tool: string;
  app: string | null;
  args: string;
  sha256: string;
  ok: boolean;
}

/** 뒤 판의 리스크 변경 심사 줄 — 리스크 앱이 그 사람 시야로 낸 것 그대로다(카드 하나를 열 때만 온다). */
export interface InsightRiskDiff {
  target_key: string;
  mcad_project_id: string;
  risk_project: { project_id: string; code: string; name: string };
  total?: number;
  by_kind?: Record<string, number>;
  lines?: string[];
  truncated?: boolean;
  error?: string;
}

/** 판 표지 — 읽을 때 셈한 것이다(저장하지 않는다). 기구 CAD 의 뒤 판 · 내용 바뀜만 안다(보드 · 해석은 셈하지 않는다). */
export interface InsightStale {
  state: 'stale' | 'current' | 'unknown' | 'not_checked';
  say: string;
  items: {
    kind: string;
    id: string;
    rev?: string | null;
    state: string;
    why?: string;
    reasons?: string[];
    /** 뒤 판(이 CAD 과제를 앞 판으로 가리키는 개정) — 있으면 그 판의 리스크 변경 심사를 물을 수 있다 */
    next?: { project_id: string; rev_label: string | null }[];
  }[];
  risk_diffs?: InsightRiskDiff[];
  risk_note?: string;
}

/** RA 투영(M5) — 카드의 RA 보고서에 단 SP 과제 객체 태그. 박스 스위치(INSIGHT_RA_PROJECT)가 켜진 화면 읽기에만 온다. */
export interface InsightRa {
  state: 'projected';
  report_id: number;
  entity_id: number;
  type_slug: string;
  value: string;
  added: boolean | null;
  at: number;
  by: string;
}

/** 카드 한 장 — 서버가 읽는 사람 기준으로 거른 뒤의 꼴이다(보이지 않는 카드는 오지 않는다). */
export interface InsightCard {
  id: string;
  path: InsightPath;
  source_id: string;
  stage: string;
  owner: string;
  mine: boolean;
  status: InsightStatus;
  subject: InsightSubject;
  claim: string;
  claim_from: string;
  claim_edited_by?: string | null;
  claim_edited_at?: number | null;
  tally?: { agree: number; conditional: number; oppose: number; abstain: number };
  report_id?: number | string | null;
  report_url?: string | null;
  model?: string;
  tools?: string[];
  apps?: string[];
  apps_unknown?: string[];
  /** 범위를 모르는 입력 — evidence(도구 없는 근거 글) · note(사람 의견) · summary(앞 회차 요약) · images(그림) */
  untracked?: string[];
  refs?: string[];
  calls_n: number;
  calls?: InsightCall[];
  scope: string[];
  scope_note?: string | null;
  evidence_known: boolean;
  created_at: number;
  updated_at: number;
  confirmed_at?: number | null;
  continues?: string | null;
  disputed_by?: { by: string | null; note: string; at: number }[];
  disputes?: string[];
  /** 설계 판이 바뀌었나 — 설계 자료가 있는 카드에만 온다(과제 보기 · 카드 하나 · 검토 줄) */
  stale?: InsightStale;
  /** 같은 칸에서 주장 글이 같은 다른 카드 — 내가 볼 수 있는 것만 센다(묶어 보일 뿐 합치지 않는다) */
  same?: { n: number; ids: string[] };
  /** RA 투영 — 칸이 없으면 박스에서 꺼져 있다(단추를 그리지 않는다), null 이면 아직 달지 않았다 */
  ra?: InsightRa | null;
}

/** 리스크 앱 등록부의 앞 행 — 그 사람이 risk_get_registry 로 받는 행과 같은 문을 지났다(칸 값 · 상태 낱말 그대로). */
export interface RiskRegistryRow {
  target_key: string;
  cluster_key?: string;
  status?: string | null;
  severity?: string | null;
  attention?: string | null;
  claim?: string | null;
}

/** 리스크 앱의 과제 — 리스크 앱이 그 사람 시야로 낸 것을 그대로 싣는다(상태 낱말을 번역하지 않는다). */
export interface RiskProject {
  project_id: string;
  code?: string;
  name?: string;
  stage?: string | null;
  round?: string | null;
  sp_task?: string | null;
  my_role?: string | null;
  targets?: { target_key: string; kind?: string; level?: string | null; verdict_candidate?: string | null; verdict_final?: string | null }[];
  registry_top?: RiskRegistryRow[];
  registry_total?: number;
}

/** 자동 파이프라인 실행 — 권한 feat:auto-pipeline 이 있을 때만 칸이 온다(docs/auto-pipeline M5). 보고서는 RA 게시 번호 · 상태만. */
export interface AutoRunRef {
  id: string;
  rule_id: string;
  rule_title: string;
  version_no: number;
  project: string;
  revision: string;
  stage: string;
  state: string;
  created_at: number;
  ended_at?: number | null;
  reports: { step: string; ra_report_id?: string | null; ra_state?: string | null }[];
}

export interface ProjectCell {
  round: string | null;
  cards: InsightCard[];
  risk: RiskProject[];
  auto?: AutoRunRef[];
}

export interface ProjectView {
  sp_task: string;
  rounds: ProjectCell[];
  risk_error?: string;
  /** 창이 차면 — '최근 N장만 봤다' */
  truncated?: boolean;
  note_rows?: string;
  /** 이 과제의 옛 key(이름 바뀜 · 합쳐짐) — 그 key 로 남은 카드를 함께 모았다 */
  previous_keys?: string[];
  keys_note?: string;
  note: string;
}

export type ReviewReason = 'waiting' | 'disputed' | 'stale' | 'draft' | 'round_unknown' | 'admin_disputed';

/** 검토 줄 — 내가 손댈 카드와 까닭(관리자에게는 반박이 달린 남의 카드도). */
export interface ReviewView {
  items: { reasons: ReviewReason[]; say: string; card: InsightCard }[];
  counts: Partial<Record<ReviewReason, number>>;
  truncated?: boolean;
  note: string;
}

export interface ProjectRow {
  sp_task: string;
  rounds: Record<string, number>;
  total: number;
  latest_at: number;
  risk: number;
  /** 자동 파이프라인 실행 수 — 권한 feat:auto-pipeline 이 있을 때만 */
  auto?: number;
}

export interface MineView {
  waiting: InsightCard[];
  draft: InsightCard[];
  shared: InsightCard[];
  note: string;
}

async function call<T>(path: string, what: string, init?: RequestInit): Promise<T> {
  const res = await apiFetch(`/insights-api${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(errorDetail((body as { detail?: unknown }).detail, `${what} 실패 (${res.status})`));
  }
  return (await res.json()) as T;
}

function post<T>(path: string, what: string, body: unknown = {}): Promise<T> {
  return call<T>(path, what, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}

const card = (id: string) => `/cards/${encodeURIComponent(id)}`;

export const fetchProjects = (q = '') =>
  call<{ projects: ProjectRow[]; risk_error?: string; truncated?: boolean; note_rows?: string; note: string }>(
    `/projects?${new URLSearchParams({ q })}`,
    '과제 목록',
  );
export const fetchProject = (spTask: string) =>
  call<ProjectView>(`/project?${new URLSearchParams({ sp_task: spTask })}`, '과제 보기');
export const fetchMine = () => call<MineView>('/mine', '내 카드');
export const fetchReview = () => call<ReviewView>('/review', '검토 줄');
export const fetchCard = (id: string) => call<InsightCard & { note: string }>(card(id), '카드');

export const confirmCard = (id: string) => post<InsightCard>(`${card(id)}/confirm`, '확인');
export const setCardSubject = (id: string, spTask: string, round?: string) =>
  post<InsightCard & { confirmed: boolean }>(`${card(id)}/subject`, '주제 확인', { sp_task: spTask, ...(round ? { round } : {}) });
export const setCardRound = (id: string, round: string) => post<InsightCard>(`${card(id)}/round`, '차수 달기', { round });
export const setCardClaim = (id: string, claim: string) => post<InsightCard>(`${card(id)}/claim`, '주장 고치기', { claim });
export const widenCard = (id: string) => post<InsightCard>(`${card(id)}/widen`, '조직에 열기', { to: 'org' });
export const disputeCard = (id: string, byCard: string, note: string) =>
  post<InsightCard>(`${card(id)}/dispute`, '반박 표시', { ...(byCard ? { by_card: byCard } : {}), note });
export const withdrawCard = (id: string) =>
  post<{ id: string; status: string; ra?: { state: 'withdrawn'; report_id: number; note: string } }>(`${card(id)}/withdraw`, '거두기');
export const projectCardToRa = (id: string) =>
  post<{ id: string; ra: InsightRa; already: boolean; note: string }>(`${card(id)}/ra`, 'RA 과제 객체에 달기');
