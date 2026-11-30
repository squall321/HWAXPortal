// 상호작용 기록 API — 박스 상태(켜졌나 · 알림 문구) · 내 기록 · 지우기 청구 · 분석가 검색 · 원문 열기(docs/interaction-data contract §6)
import { apiFetch, errorDetail } from './client';

/** 켜진 박스에서만 온다 — 꺼진 박스는 404 라 null 이다(메뉴 · 알림을 그리지 않는다). */
export interface InteractionStatus {
  enabled: true;
  notice: string;
  analyst: boolean;
  /** 지식 후보 승인자(feat:interaction-knowledge-approver — grant_only) — 있을 때만 온다 */
  approver?: boolean;
  share_max_mb: number;
  health?: { ok: boolean; problems: string[]; sources: Record<string, { state: string; last_ok: number | null }> };
  counts?: { events: number; shared: number };
  /** detail=1 — 관리자인가 · 가공층의 수 · 가공층 배치 단계별 상태(켠 박스만) */
  admin?: boolean;
  layer?: { processed: number; llm: Record<string, number>; vectors: number };
  process?: Record<string, { state: string; why: string | null; last_ok: number | null; fails: number; rows: number }> & {
    window?: string | null;
  };
}

export interface InteractionRow {
  id: string;
  ts: number;
  surface: string;
  actor: string | null;
  affiliation: string | null;
  client: string | null;
  conv_id: string | null;
  app: string | null;
  tool: string | null;
  model: string | null;
  status: string | null;
  ms: number | null;
  via: string | null;
  input_preview: string | null;
  output_preview: string | null;
  output_chars: number | null;
}

export interface InteractionPage {
  items: InteractionRow[];
  more: boolean;
  next_before: string | null;
}

export interface SharedSession {
  id: string;
  session_id: string;
  title: string | null;
  client: string | null;
  kind: 'tool' | 'transcript';
  messages: { role: string; content: string; tools?: string[] }[];
  chars: number;
  raw_available: boolean;
}

export interface InteractionFull extends Omit<InteractionRow, 'input_preview' | 'output_preview'> {
  input: string | null;
  output: string | null;
  output_sha256: string | null;
  corr: string | null;
  rid: string | null;
  meta: Record<string, unknown> | null;
  shared?: SharedSession | null;
}

/** 겉면 이름표 — 원장의 surface 낱말(contract §2)을 사람 말로 */
export const SURFACE_LABEL: Record<string, string> = {
  web_chat: '웹 챗',
  web_delib: '웹 심의',
  think: '띵킹',
  routine: '분석 루틴',
  procedure: '절차',
  mcp_call: 'MCP 도구 호출',
  tool_search: '도구 검색',
  shared_claude: '공유한 Claude 대화',
  risk: '리스크 심사',
};

let statusOnce: Promise<InteractionStatus | null> | null = null;

/** 박스 상태 — 한 탭에 한 번만 묻는다(헤더 · 챗 첫 화면 · 토큰 화면이 같이 쓴다). 못 받으면 null(꺼진 것으로 그린다). */
export function fetchInteractionStatus(): Promise<InteractionStatus | null> {
  if (!statusOnce) {
    statusOnce = apiFetch('/interactions/status')
      .then((r) => (r.ok ? (r.json() as Promise<InteractionStatus>) : null))
      .catch(() => null);
  }
  return statusOnce;
}

/** 분석가 화면 머리 — 수집 상태(코드) · 원장의 수까지(detail=1). 탭 사이에 나눠 쓰지 않는다. */
export function fetchInteractionDetail(): Promise<InteractionStatus | null> {
  return apiFetch('/interactions/status?detail=1')
    .then((r) => (r.ok ? (r.json() as Promise<InteractionStatus>) : null))
    .catch(() => null);
}

async function readJson<T>(res: Response, fallback: string): Promise<T> {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(errorDetail((err as { detail?: unknown }).detail, `${fallback} (${res.status})`));
  }
  return (await res.json()) as T;
}

function qs(p: Record<string, string | number | undefined>): string {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== '') u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : '';
}

export async function listMine(p: { q?: string; surface?: string; before?: string }): Promise<InteractionPage> {
  return readJson(await apiFetch(`/interactions/me${qs(p)}`), '내 기록을 불러오지 못했습니다');
}

export async function getMine(id: string): Promise<InteractionFull> {
  return readJson(await apiFetch(`/interactions/me/${encodeURIComponent(id)}`), '기록을 열지 못했습니다');
}

export const ERASE_CONFIRM = '전부 지웁니다';

export async function eraseMine(): Promise<{ events: number; shared: number }> {
  return readJson(
    await apiFetch('/interactions/me', {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm: ERASE_CONFIRM }),
    }),
    '지우지 못했습니다',
  );
}

export async function adminSearch(p: {
  q?: string;
  actor?: string;
  surface?: string;
  app?: string;
  days?: number;
  before?: string;
}): Promise<InteractionPage> {
  return readJson(await apiFetch(`/interactions/admin/search${qs(p)}`), '검색하지 못했습니다');
}

export async function adminGet(id: string): Promise<InteractionFull> {
  return readJson(await apiFetch(`/interactions/admin/${encodeURIComponent(id)}`), '원문을 열지 못했습니다');
}

/** 설정 배치의 공유 칸 옆 한 줄 — portal: 이 박스가 상호작용 기록을 켰나, capture: 게이트웨이 원문 수집(모르면 null) */
export interface ShareBox {
  portal: boolean;
  capture: boolean | null;
}

export async function fetchShareBox(): Promise<ShareBox> {
  return readJson(await apiFetch('/auth/pat/share'), '박스 스위치를 읽지 못했습니다');
}

// ── 활용(M6) · 용량(M7) — docs/interaction-data IX-27 · IX-28 ─────────────────────────────────────────────────────
/** 결과 신호 이름표 — 가공층 signals 낱말(process.SIGNALS)을 사람 말로 */
export const SIGNAL_LABEL: Record<string, string> = {
  ok: '성공',
  tool_not_found: '도구 못 찾음',
  tool_error: '도구 오류',
  self_check_fixed: '자기검증이 고침',
  confirm_rejected: '확인 거절',
  no_evidence: '근거 없는 답',
  re_asked: '다시 물음',
};

export interface Aggregate {
  days: number;
  since: string;
  events: number;
  people: number;
  by_day: Record<string, number>;
  by_surface: Record<string, number>;
  by_app: Record<string, number>;
  by_intent: Record<string, number>;
  by_signal: Record<string, number>;
  topics: { topic: string; events: number; people: number }[];
  demand: { topic: string; not_found: number; events: number }[];
  app_intent: { app: string; intent: string; events: number }[];
  affiliations: { affiliation: string; events: number; people: number }[];
  affiliations_hidden_events: number;
  k_min: number;
  llm_filled: number;
}

export interface FailureMap {
  days: number;
  since: string;
  apps: {
    app: string;
    total: number;
    failures: number;
    rate: number;
    signals: Record<string, number>;
    tools: ({ tool: string; calls: number } & Record<string, number | string>)[];
  }[];
}

export interface CapacityTrend {
  rows: { day: string; db_bytes: number; wal_bytes: number; events: number; processed: number; vectors: number; disk_free: number | null }[];
  growth_per_day: number | null;
  days_to_full: number | null;
  now: { db_bytes?: number; wal_bytes?: number; disk_total?: number | null; disk_free?: number | null; min_free_gb?: number };
}

export interface KnowledgeCandidate {
  id: string;
  created: number;
  proposed_by: string;
  title: string;
  question: string;
  answer: string;
  agent_key: string | null;
  note: string | null;
  state: 'proposed' | 'approved' | 'rejected' | 'sent' | 'send_failed';
  decided_by: string | null;
  decided_at: number | null;
  decide_note: string | null;
  sent_at: number | null;
  aidh_record: { id: string; action?: string } | null;
  send_error: string | null;
  source_erased: boolean;
  event_ids: string[];
}

export async function fetchAggregate(days: number): Promise<Aggregate> {
  return readJson(await apiFetch(`/interactions/admin/aggregate${qs({ days })}`), '집계를 불러오지 못했습니다');
}

export async function fetchFailureMap(days: number): Promise<FailureMap> {
  return readJson(await apiFetch(`/interactions/admin/failure-map${qs({ days })}`), '실패 지도를 불러오지 못했습니다');
}

export async function fetchCapacity(days: number): Promise<CapacityTrend> {
  return readJson(await apiFetch(`/interactions/admin/capacity${qs({ days })}`), '용량을 불러오지 못했습니다');
}

/** 글 답(요청서 초안 · 내보내기)을 받는다 — 실패면 서버의 까닭으로 던진다 */
async function readText(res: Response, fallback: string): Promise<string> {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(errorDetail((err as { detail?: unknown }).detail, `${fallback} (${res.status})`));
  }
  return res.text();
}

export async function fetchFailureRequest(app: string, days: number): Promise<string> {
  return readText(await apiFetch(`/interactions/admin/failure-map/request${qs({ app, days })}`), '요청서 초안을 만들지 못했습니다');
}

/** 내보내기 — 받은 글을 파일로 저장하게 한다(박스 밖으로 보내는 것은 사람 몫이다) */
export async function downloadExport(kind: 'search-pairs' | 'replay', p: { days: number; surface?: string }): Promise<number> {
  const res = await apiFetch(`/interactions/admin/export/${kind}${qs(p)}`);
  const text = await readText(res, '내보내지 못했습니다');
  const name = kind === 'search-pairs' ? `interactions-search-pairs-${p.days}d.jsonl` : `interactions-replay-${p.days}d.txt`;
  const url = URL.createObjectURL(new Blob([text], { type: kind === 'search-pairs' ? 'application/x-ndjson' : 'text/plain' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
  return text.split('\n').filter((l) => l && !l.startsWith('#')).length;
}

export async function listKnowledge(state = ''): Promise<{ items: KnowledgeCandidate[]; send_ready: boolean }> {
  return readJson(await apiFetch(`/interactions/admin/knowledge${qs({ state })}`), '지식 후보를 불러오지 못했습니다');
}

export async function addKnowledge(body: {
  title: string;
  question: string;
  answer: string;
  event_ids?: string[];
  agent_key?: string;
  note?: string;
}): Promise<{ id: string; sources: number }> {
  return readJson(
    await apiFetch('/interactions/admin/knowledge', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
    '후보를 올리지 못했습니다',
  );
}

export interface KnowledgeResult {
  state: string;
  sent?: boolean;
  why?: string;
  record?: { id: string };
}

export async function decideKnowledge(id: string, verdict: 'approve' | 'reject', note = ''): Promise<KnowledgeResult> {
  return readJson(
    await apiFetch(`/interactions/admin/knowledge/${encodeURIComponent(id)}/decide`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ verdict, note }),
    }),
    '정하지 못했습니다',
  );
}

export async function sendKnowledge(id: string): Promise<KnowledgeResult> {
  return readJson(await apiFetch(`/interactions/admin/knowledge/${encodeURIComponent(id)}/send`, { method: 'POST' }), '보내지 못했습니다');
}

