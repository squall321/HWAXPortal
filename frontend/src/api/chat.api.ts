import { apiFetch } from './client';
import { rejectedMessage, streamCutMessage } from '../lib/chatErrors';
import type { AgentCatalog, ChatTargetWire, ConfirmCard, ConfirmEditWire, DelibEvent, ErrorEvent, LocalCallEvent, LocalFolderWire, ResultBlock, RoutineEvent, RoutineRequest, StatusEvent, ThinkEvent, TokenEvent, ToolCatalog, TurnMeta, UiResourceEvent } from '../types/chat';

// Streaming chat client. EventSource cannot be used here: POST /agent/chat needs the
// X-CSRF-Token header (double-submit) and EventSource only does GET with cookies.
// So we drive the stream by hand: fetch(POST) -> response.body.getReader() and parse
// the `event:`/`data:` SSE frames manually. CSRF/credentials match api/client.ts.

function getCookie(name: string): string | null {
  const m = document.cookie.match(new RegExp('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)'));
  return m ? decodeURIComponent(m[2]) : null;
}

export interface StreamHandlers {
  onStatus?: (e: StatusEvent) => void;
  onToken?: (e: TokenEvent) => void;
  onResult?: (block: ResultBlock) => void;
  onDelib?: (e: DelibEvent) => void;
  /** 띵킹 모드(SSE think) — 좌석별 예심·자기판정·답변·위임. kind 로 종류가 갈린다. */
  onThink?: (e: ThinkEvent) => void;
  /** 도구 카탈로그(SSE tools) — '/도구' 검색 응답. 선택 카드 렌더용. */
  onTools?: (e: ToolCatalog) => void;
  /** 전문가 카탈로그(SSE agents) — '/전문가' 검색 응답. 선택 카드 렌더용. */
  onAgents?: (e: AgentCatalog) => void;
  onError?: (e: ErrorEvent) => void;
  /** 치명적이지 않은 경고(SSE warning) — 자격증명 강등 등. 응답은 계속된다. */
  onWarning?: (e: { code?: string; message: string }) => void;
  /** 챗 서버의 생각 글 조각(SSE reasoning) — 접힌 '생각 중' 칸으로. */
  onReasoning?: (e: { delta: string }) => void;
  /** 턴 끝 — 답한 모델 · 생각 설정(SSE meta). */
  onMeta?: (e: TurnMeta) => void;
  /** 이 발화에 올린 그림을 서버가 저장한 주소(SSE user_images) — 사람 메시지에 남겨 다음 턴 이력에 싣는다. */
  onUserImages?: (e: { urls: string[] }) => void;
  /** 분석 루틴 실행(SSE routine) — plan · step · step_done · gate · report · done 을 kind 로 가른다(docs/analysis-routines R3). */
  onRoutine?: (e: RoutineEvent) => void;
  /** 확인 카드(SSE confirm, 10-30 HA-29) — 에이전트 서버가 보내지 않고 멈춘 잡 · 쓰기. 단추가 승인 · 거절 글을 다음 말로 보낸다. */
  onConfirm?: (e: ConfirmCard) => void;
  /** MCP Apps 패널(SSE ui_resource, docs/request-1027 HA-20) — 패널 도구를 부른 호출 하나에 하나. 화면이 그 답 안에 패널을 연다. */
  onUiResource?: (e: UiResourceEvent) => void;
  /** 뷰어 카드(SSE embeds, docs/chat-embeds) — 답 끝에 한 번. items 는 화면이 다시 거른다(chatStore.embedsFromMeta). */
  onEmbeds?: (e: { items?: unknown }) => void;
  /** 진행 카드(SSE job_card, docs/request-1125 WD-13) — 확인 뒤 건 잡 하나. 화면이 다시 거른다(chatStore.jobCardsFromMeta). */
  onJobCard?: (e: unknown) => void;
  /** 폴더 도구(SSE local_call, docs/local-workspace) — 브라우저가 연 폴더에서 실행하고 답을 /agent/local/result 로 돌려준다. */
  onLocalCall?: (e: LocalCallEvent) => void;
  onDone?: () => void;
  /** 프레임이 하나 올 때마다(이벤트 이름) — 서버 heartbeat(`ping`)를 포함한다. 내용이 아니라 '살아 있다' 는 신호다. */
  onSignal?: (event: string) => void;
  signal?: AbortSignal;
}

interface SseFrame {
  event: string;
  data: string;
}

// Parse one SSE block (frames separated by a blank line) into {event, data}.
function parseFrame(block: string): SseFrame | null {
  let event = 'message';
  const dataLines: string[] = [];
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim();
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
  }
  if (dataLines.length === 0) return null;
  return { event, data: dataLines.join('\n') };
}

function dispatch(frame: SseFrame, h: StreamHandlers): void {
  // 프레임이 왔다는 사실이 먼저다 — 내용을 읽기 전에 알린다. 엔진 heartbeat(`ping`)는 여기로만 지나간다:
  // 아래 switch 에 자리가 없어 모르는 이벤트와 같이 조용히 버려지고, 화면의 내용은 하나도 안 바뀐다.
  h.onSignal?.(frame.event);
  let payload: unknown;
  try {
    payload = frame.data ? JSON.parse(frame.data) : {};
  } catch {
    return; // ignore malformed data lines
  }
  switch (frame.event) {
    case 'status':
      h.onStatus?.(payload as StatusEvent);
      break;
    case 'token':
      h.onToken?.(payload as TokenEvent);
      break;
    case 'result':
      h.onResult?.(payload as ResultBlock);
      break;
    case 'delib':
      h.onDelib?.(payload as DelibEvent);
      break;
    case 'think':
      h.onThink?.(payload as ThinkEvent);
      break;
    case 'tools':
      h.onTools?.(payload as ToolCatalog);
      break;
    case 'agents':
      h.onAgents?.(payload as AgentCatalog);
      break;
    case 'warning':
      h.onWarning?.(payload as { code?: string; message: string });
      break;
    case 'reasoning':
      h.onReasoning?.(payload as { delta: string });
      break;
    case 'meta':
      h.onMeta?.(payload as TurnMeta);
      break;
    case 'user_images':
      h.onUserImages?.(payload as { urls: string[] });
      break;
    case 'routine':
      h.onRoutine?.(payload as RoutineEvent);
      break;
    case 'confirm':
      h.onConfirm?.(payload as ConfirmCard);
      break;
    case 'ui_resource':
      h.onUiResource?.(payload as UiResourceEvent);
      break;
    case 'job_card':
      h.onJobCard?.(payload);
      break;
    case 'embeds':
      h.onEmbeds?.(payload as { items?: unknown });
      break;
    case 'local_call':
      h.onLocalCall?.(payload as LocalCallEvent);
      break;
    case 'error':
      h.onError?.(payload as ErrorEvent);
      break;
    case 'done':
      h.onDone?.();
      break;
  }
}

// 멀티턴 계약(agent-server): 오래된 것→최신 순, 이번 message는 history에 넣지 않는다.
export interface HistoryMessage {
  role: 'user' | 'assistant';
  content: string;
  /** 그 턴에 도구가 조회한 결과(어시스턴트 항목) — 에이전트 서버가 다음 턴 이력과 띵킹 좌석의 세션 맥락에 싣는다(docs/chat-depth-context). */
  evidence?: HistoryEvidence[];
  /** 그 발화에 올린 그림의 서버 주소(사람 항목, /agent/artifacts/…) — 챗 · 띵킹 · 심의가 앞 대화의 그림으로 다시 싣는다(T5). */
  images?: string[];
}

// 앞 턴의 조회 근거 하나 — 포털 ChatHistoryEvidence 와 같은 모양(tool 200자 · args 8,000자).
export interface HistoryEvidence {
  tool: string;
  args?: string;
  result: string;
  /** upload = 사람이 챗 화면에서 올려 보낸 결과(보내기 알림의 근거, docs/chat-ppt PP-D3). 없으면 조회 근거. */
  kind?: 'upload';
}

// ── 심의 전 전문가 선정 미리보기 ────────────────────────────────────────────
export interface RecommendedExpert {
  key: string;
  name: string;
  role: string;
  score?: number | null;
  why?: string;
  tags?: string[];
  /** 이 좌석을 찾아낸 축들("도메인 · 구절"). 없으면 화두 질의로 나온 좌석이다. */
  axes?: string[];
}
export interface PoolExpert {
  key: string;
  name: string;
  tags: string[];
}
export interface ToolEntry {
  name: string;
  desc: string;
  score?: number;
  /** 소유 MCP 앱 키(게이트웨이 백엔드) — 계층 선택용. */
  group?: string;
  /** 사람이 읽는 앱 이름(예: 열충격 해석). */
  group_label?: string;
  /** 영역(하는 일) — CAD·형상 제어, 시뮬레이션 실행·잡 … (게이트웨이 tool_areas.json). */
  area?: string;
  area_label?: string;
}

export interface ExpertsTools {
  /** 주제 관련도순 추천 도구 — 선택하면 심의에서 실제 호출돼 정량 근거로 주입. */
  recommended: ToolEntry[];
  /** 심의 파이프라인이 자동 사용하는 도구(정보 표시 — 항상 돌아감). */
  pipeline: string[];
  /** 전문가가 쓰는 도구 — AIDH 가 관리하는 도구↔에이전트 연결(compatible_agents). */
  expert_tools?: (ToolEntry & { agents?: string[] })[];
  /** 전체 도구 카탈로그 — 검색 추가용. */
  all: ToolEntry[];
  /** 앱 목록 — 앱 단위 선택(pinned_apps)용. 구 서버 응답에는 없다. */
  apps?: { app: string; label: string; desc?: string; tool_count: number }[];
  /** 영역 목록 — 하는 일로 고르는 1단 필터. 구 서버 응답에는 없다. */
  areas?: { area: string; label: string; desc?: string; tool_count: number }[];
}

/** 웹 리서치 소스 가용성 — 전역이 꺼져 있으면 토글을 비활성으로 그린다. */
export interface SearchCapability {
  sources: Record<string, { available: boolean }>;
  note?: string;
}

/** 웹 챗 Claude 의 고를 수 있는 모델 · 생각 깊이(docs/chat-llm-claude CC-8) — Claude 대상이 아니면 eligible false 만 온다. */
export interface ChatModels {
  claude: {
    eligible: boolean;
    models?: { id: string; label: string }[];
    efforts?: string[];
    default_model?: string;
    default_effort?: string;
  };
}

export async function fetchChatModels(signal?: AbortSignal): Promise<ChatModels> {
  const r = await apiFetch('/agent/claude-models', { signal });
  if (!r.ok) throw new Error(`claude-models ${r.status}`);
  return (await r.json()) as ChatModels;
}

export async function fetchSearchCapability(signal?: AbortSignal): Promise<SearchCapability> {
  const r = await apiFetch('/agent/search-capability', { signal });
  if (!r.ok) throw new Error(`search-capability ${r.status}`);
  return (await r.json()) as SearchCapability;
}

/** 좌석 검색 축 — 풀의 도메인 분류에서 고른 것(자유 생성이 아니다). */
export interface SeatAxis {
  domain: string;
  phrase: string;
  seats?: string[];
}

export interface ExpertsResponse {
  recommended: RecommendedExpert[];
  /** 풀에 이 주제를 맡을 전문가가 없을 가능성이 높다는 신호.
   *  AIDataHub 가 역할/설명 어휘 일치로 판정한다 — 점수로는 못 한다(e5 코사인은
   *  무관한 문장끼리도 0.87~0.90 이라 어떤 질의든 그럴듯한 값이 나온다).
   *  실제 사고: "OCA 의 산소 확산 계수" 질의에 백플레인 TFT·안테나 OTA 가 추천됐고,
   *  랭킹 버그가 아니라 762명 풀에 그 전문성이 아예 없었다. */
  low_confidence?: boolean;
  /** 질문 연관도순 후보(상위 ~40) — 수동 추가 기본 노출·검색 우선순위에 사용. */
  candidates?: RecommendedExpert[];
  pool: PoolExpert[];
  /** 도구 정보 — 자동 파이프라인 + 주제 추천 + 전체 카탈로그. */
  tools?: ExpertsTools;
  /** 대화에서 고른 도메인 축. 빈 배열이면 화두 한 줄로만 추천했다는 뜻이다. */
  axes?: SeatAxis[];
  error?: string;
  /** error 의 사람용 사유 — agent_timeout 이면 포털이 초와 손잡이(AGENT_UNARY_TIMEOUT_S)를 말한다. */
  message?: string;
}

/** 화두로 추천 전문가 + 전체 풀을 받아온다(비스트리밍). 수동 선정 패널이 사용. */
export async function fetchDeliberateExperts(
  message: string,
  signal?: AbortSignal,
  // 대화 전체 — 축 분해에만 쓴다. 서버가 통째로 임베딩 질의에 넣지 않는다(그러면 추천이 나빠진다).
  history?: HistoryMessage[],
  // 조직도 1단계 — 명부(키·이름)만 받아 트리를 먼저 그린다(태그·도구 카탈로그는 생략).
  light?: boolean,
): Promise<ExpertsResponse> {
  const csrf = getCookie('hwax_csrf');
  try {
    const res = await apiFetch('/agent/deliberate/experts', {
      method: 'POST',

      headers: {
        'Content-Type': 'application/json',
        ...(csrf ? { 'X-CSRF-Token': csrf } : {}),
      },
      body: JSON.stringify({ message, ...(history?.length ? { history } : {}), ...(light ? { light: true } : {}) }),
      signal,
    });
    if (!res.ok) return { recommended: [], pool: [], error: `http_${res.status}` };
    return (await res.json()) as ExpertsResponse;
  } catch {
    return { recommended: [], pool: [], error: 'network' };
  }
}

// ── 심의 전 되묻기 — 메커니즘 분석 최소 정보 중 빈 칸 ──────────────────────
export interface ClarifySlot {
  key: string;
  label: string;
  hint: string;
  /** 화두·대화에 실제로 적혀 있다(서버가 원문 대조로 판정 — LLM 자기판정이 아니다). */
  present: boolean;
  value: string;
  question: string;
  options: string[];
}
export interface ClarifyResult {
  applicable: boolean;
  slots: ClarifySlot[];
  /** 물을 칸 키(최대 4). 비었으면 묻지 않는다. */
  ask: string[];
  error?: string;
}

/** 챗 대화 → 심의 화두 제안. 실패는 **fallback 그대로**다 — 브리프가 못 열리면 안 된다. */
export interface TopicSuggestion { topic: string; why: string; options: string[]; error?: string; message?: string }

export async function fetchDeliberateTopic(
  history: HistoryMessage[],
  fallback: string,
  job: string,
  signal?: AbortSignal,
): Promise<TopicSuggestion> {
  const csrf = getCookie('hwax_csrf');
  const none: TopicSuggestion = { topic: fallback, why: '', options: [] };
  try {
    const res = await apiFetch('/agent/deliberate/topic', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify({ history, fallback, job }),
      signal,
    });
    if (!res.ok) return none;
    const b = (await res.json()) as Partial<TopicSuggestion>;
    return {
      topic: (b.topic || fallback).trim() || fallback, why: b.why ?? '', options: b.options ?? [],
      // 서버가 폴백으로 답한 사유(agent_timeout 등) — 버리면 '왜 첫 발화 그대로인지' 를 화면이 말할 수 없다.
      ...(b.error ? { error: b.error } : {}), ...(b.message ? { message: b.message } : {}),
    };
  } catch {
    return none;   // 취소·네트워크 실패 — 첫 발화로 연다
  }
}

export async function fetchDeliberateClarify(
  message: string,
  job: string,
  history?: HistoryMessage[],
  signal?: AbortSignal,
): Promise<ClarifyResult> {
  const csrf = getCookie('hwax_csrf');
  const none: ClarifyResult = { applicable: false, slots: [], ask: [] };
  try {
    const res = await apiFetch('/agent/deliberate/clarify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify({ message, job, ...(history?.length ? { history } : {}) }),
      signal,
    });
    if (!res.ok) return { ...none, error: `http_${res.status}` };
    return (await res.json()) as ClarifyResult;
  } catch {
    return { ...none, error: 'network' };
  }
}

// ── 도는 웹 심의 멈춤(docs/leftovers-1017 triage A24) ─────────────────────────
/** 멈춤의 답 — 포털 POST /agent/deliberate/cancel 이 에이전트 서버의 답(code · message · status)을 그대로 넘긴다. 포털이 막은 것(인증 ·
 *  CSRF)은 {detail} 꼴이라 같은 칸으로 펴서 준다. http 0 은 닿지 못한 것이다. */
export interface DelibCancelResult {
  ok: boolean;
  http: number;
  code: string;
  message: string;
  /** cancelling(접는 중) · cancelled(이미 멈췄다) · done · error · interrupted(409 already_finished — 이미 끝났다) · running(409 finishing) */
  status?: string;
  already?: boolean;
  /** 포털이 서버 대화에 남긴 멈춤 글(받는 중계가 없을 때 — 받기가 끊긴 심의). 받는 중인 심의는 멈춤 사건이 그 글을 가져온다. */
  stopNote?: string;
}

/** 그 심의(runId — 첫 심의 사건의 run_id) 하나를 서버에서 멈춘다. 대화 id 만으로는 보내지 않는다 — 같은 대화의 다른 심의를 접지 않게. */
export async function cancelDeliberation(conversationId: string, runId: string): Promise<DelibCancelResult> {
  try {
    const res = await apiFetch('/agent/deliberate/cancel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ conversation_id: conversationId, run_id: runId }),
    });
    const b = (await res.json().catch(() => ({}))) as Record<string, unknown>;
    const d = b.detail;
    const dd = d && typeof d === 'object' ? (d as Record<string, unknown>) : {};
    return {
      ok: res.ok,
      http: res.status,
      code: String(b.code ?? dd.code ?? (res.ok ? '' : `http_${res.status}`)),
      message: String(b.message ?? dd.message ?? (typeof d === 'string' ? d : '')),
      ...(typeof b.status === 'string' ? { status: b.status } : {}),
      ...(b.already === true ? { already: true } : {}),
      ...(typeof b.stop_note === 'string' && b.stop_note ? { stopNote: b.stop_note } : {}),
    };
  } catch (e) {
    return { ok: false, http: 0, code: 'network', message: String(e) };
  }
}

// ── 심의 전 'VOC 먼저 보기' ────────────────────────────────────────────────
export interface VocItem {
  id: number | string;
  keyword: string;
  product: string;
  platform: string;
  country: string;
  date: string;
  sentiment: string;
  score?: number | null;
  text: string;
  url: string;
}
export interface VocPreview {
  keywords: string[];
  items: VocItem[];
  total?: number;
  /** 이 사용자에게 VOC 도구가 없다(권한·연결) — '없음'과 다르다. */
  unavailable?: boolean;
  /** 물어봤는데 도구가 실패했다 — '없음'과 다르다. */
  degraded?: boolean;
  partial?: boolean;
  note?: string;
  error?: string;
}

export async function fetchDeliberateVoc(
  message: string,
  keywords?: string[],
  signal?: AbortSignal,
): Promise<VocPreview> {
  const csrf = getCookie('hwax_csrf');
  try {
    const res = await apiFetch('/agent/deliberate/voc', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify({ message, ...(keywords?.length ? { keywords } : {}) }),
      signal,
    });
    if (!res.ok) return { keywords: [], items: [], error: `http_${res.status}` };
    return (await res.json()) as VocPreview;
  } catch {
    return { keywords: [], items: [], error: 'network' };
  }
}

// ── 심의 전 '온톨로지 먼저 보기'(docs/ontology-first M4) ─────────────────────────────────────────────
/** 정본 허브 한 객체(SP ResolveHit 를 줄인 것) — 닻 · 후보. */
export interface OntoHit {
  id: string;
  key: string | null;
  label: string;
  type: string;
  status: string;
  matched_by: string;
}
/** 닻과 바로 이어진 이웃 한 행 — line 은 포털이 줄인 글(타입 · key · 이름 · 관계(방향))이다. */
export interface OntoRow {
  id: string;
  type: string;
  type_label: string;
  key: string | null;
  label: string;
  rel: string;
  line: string;
}
export interface OntoCall {
  tool: string;
  args: Record<string, unknown>;
}
export interface OntoPreview {
  /** ok(이웃 행) · unavailable(부를 수 없다) · unconfirmed(주제 과제를 확인 못 함) · candidates · none(허브가 없다고 말했다) · mismatch ·
   *  error(호출 실패 · 답 꼴을 읽지 못함 — '없음' 이 아니라 '못 물어봄'). */
  state: 'ok' | 'unavailable' | 'unconfirmed' | 'candidates' | 'none' | 'mismatch' | 'error';
  why?: string;
  note?: string;
  notes?: string[];
  sp_task?: string;
  canonical?: { app: string; label: string };
  calls?: { resolve?: OntoCall; neighbors?: OntoCall };
  anchor?: OntoHit & { line: string };
  candidates?: OntoHit[];
  rows?: OntoRow[];
  total?: number;
  shown?: number;
  hub_truncated?: boolean;
}

/** 그 사람의 PAT 로 정본 허브에서 주제 과제의 한 걸음 이웃을 본다. 서버가 주제 과제를 M1 과 같은 풀이로 다시 확인한다(여기 key 는 근거가 아니다). */
export async function fetchOntoPreview(spTask: string, chairTemplate?: string, signal?: AbortSignal): Promise<OntoPreview> {
  const csrf = getCookie('hwax_csrf');
  try {
    const res = await apiFetch('/agent/deliberate/onto-preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify({ sp_task: spTask, ...(chairTemplate ? { chair_template: chairTemplate } : {}) }),
      signal,
    });
    if (!res.ok) {
      let detail = '';
      try {
        const b = (await res.json()) as { detail?: unknown };
        detail = typeof b.detail === 'string' ? b.detail : '';
      } catch {
        detail = '';
      }
      return { state: 'error', why: detail || `http_${res.status}` };
    }
    return (await res.json()) as OntoPreview;
  } catch {
    return { state: 'error', why: 'network' };
  }
}

// ── 심의 주제 고르기 — 허브 과제 찾기(docs/project-insight-graph M1) ─────────────────────────────
/** 허브 과제 한 행 — key 는 결과 행의 key 칸 그대로다. */
export interface SubjectTaskRow {
  key: string;
  label?: string | null;
  task_code?: string | null;
  project?: string | null;
  active?: boolean;
}
export interface SubjectSearch {
  rows: SubjectTaskRow[];
  count: number;
  /** 0건의 까닭(허브 설정 안 됨 · 맞는 것 없음 …) — StepForge 가 말한 그대로. */
  why?: { cause?: string | null; message?: string | null };
  /** 찾지 못한 까닭(권한 · 게이트웨이 · 도구 오류) — 있으면 rows 는 비었다. */
  error?: string;
}

/** 그 사람의 PAT 로 허브 과제를 찾는다(포털이 StepForge find_plm_task 를 부른다). 고른 행은 심의 시작 때 서버가 다시 확인한다. */
export async function searchSubjectTasks(query: string, signal?: AbortSignal): Promise<SubjectSearch> {
  const csrf = getCookie('hwax_csrf');
  try {
    const res = await apiFetch('/agent/deliberate/subject/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify({ query }),
      signal,
    });
    if (!res.ok) {
      let detail = '';
      try {
        const b = (await res.json()) as { detail?: unknown; message?: unknown };
        detail = String(b.detail ?? b.message ?? '');
      } catch {
        detail = '';
      }
      return { rows: [], count: 0, error: detail || `http_${res.status}` };
    }
    return (await res.json()) as SubjectSearch;
  } catch {
    return { rows: [], count: 0, error: 'network' };
  }
}

// ── 전문가 상세 + 보유 지식(카탈로그 브라우즈) ─────────────────────────────
export interface AgentDetail {
  key: string;
  name: string;
  role: string;
  tags: string[];
  samples: string[];
  /** 미리보기 20건. 실제 수는 records_total — 전체는 fetchAgentRecords 로 넘긴다. */
  records: { id: string; title: string; data_type: string }[];
  records_total?: number | null;
  /** 역할 문서 전문(허브 공용 안내는 뗀 것). 비었으면 역할 문서가 없는 전문가다. */
  prompt?: string;
  /** HE팀 MCP 운영자 — 지식카드가 아니라 이 앱들의 도구로 답한다. connected=false 면 이 서버 게이트웨이에 없다. */
  operator?: boolean;
  apps?: { key: string; label: string; tool_count: number; connected: boolean | null }[];
  error?: string;
  /** 보유 지식 목록을 못 받았다(에이전트서버 records_failed) — '0건'이 아니다. */
  records_error?: string;
}

export async function fetchAgentDetail(key: string): Promise<AgentDetail> {
  const csrf = getCookie('hwax_csrf');
  const empty: AgentDetail = { key, name: key, role: '', tags: [], samples: [], records: [] };
  try {
    const res = await apiFetch('/agent/catalog/agent', {
      method: 'POST',

      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify({ key }),
    });
    if (!res.ok) return { ...empty, error: `http_${res.status}` };
    return { ...empty, ...(await res.json()) };
  } catch {
    return { ...empty, error: 'network' };
  }
}

// ── 전문가 심층 보기 — 지식카드 전체(검색·쪽)와 카드 한 장 ──────────────────────
export interface AgentRecordRow {
  id: string;
  title: string;
  data_type: string;
  doc_type: string;
  year: number | null;
  tags: string[];
  summary: string;
}

export interface AgentRecordsPage {
  total: number;
  offset: number;
  items: AgentRecordRow[];
  /** 있으면 '0건'이 아니라 '못 불러왔다' 다 — 화면이 둘을 다르게 말해야 한다. */
  error?: string;
}

export interface RecordView extends AgentRecordRow {
  agents: string[];
  sections: { id: string; title: string; level: number; text: string }[];
  table: {
    caption: string;
    headers: string[];
    rows: (string | number | boolean | null)[][];
    total_rows: number;
    notes: string;
  } | null;
  sources: { title: string; doi: string; url: string; kind: string; authors: string; year: number | null }[];
  /** 본문·표를 앞쪽만 실었다 — 전부인 척 보이지 않게 화면이 알린다. */
  truncated: boolean;
  /** 원문 총량(블록을 푼 절 기준) — 에이전트서버가 아직 안 주면 없다. */
  total_sections?: number;
  total_chars?: number;
  /** 다음 부분 위치 — null 이면 절은 끝까지 실었다. char > 0 이면 다음 쪽 첫 절은 이 쪽 마지막 절의 뒷부분이다. */
  next?: { section: number; char: number } | null;
  error?: string;
}

async function postJson<T>(path: string, body: unknown, fallback: T): Promise<T> {
  const csrf = getCookie('hwax_csrf');
  try {
    const res = await apiFetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
      body: JSON.stringify(body),
    });
    if (!res.ok) return { ...fallback, error: `http_${res.status}` };
    return { ...fallback, ...(await res.json()) };
  } catch {
    return { ...fallback, error: 'network' };
  }
}

export function fetchAgentRecords(
  key: string,
  opts: { q?: string; offset?: number; limit?: number } = {},
): Promise<AgentRecordsPage> {
  const { q = '', offset = 0, limit = 50 } = opts;
  return postJson('/agent/catalog/agent/records', { key, q, offset, limit }, { total: 0, offset, items: [] });
}

export function fetchRecord(id: string, at?: { section: number; char: number }): Promise<RecordView> {
  return postJson('/agent/catalog/record', { id, section_offset: at?.section ?? 0, char_offset: at?.char ?? 0 }, {
    id, title: '', data_type: '', doc_type: '', year: null, tags: [], summary: '', agents: [],
    sections: [], table: null, sources: [], truncated: false,
  });
}

export async function streamChat(
  message: string,
  opts: {
    systemId?: string;
    mode?: string;
    history?: HistoryMessage[];
    /** 서버 대화 저장소 정본 id — 있으면 백엔드가 이 대화에 user+assistant 를 서버 저장. */
    conversationId?: string;
    /** 심의 손잡이 오버라이드(웹 토글) — 켠 것만. 심의(/심의) 요청에서만 의미.
     *  스칼라 손잡이 외에 이어하기 필드(human_note·continue_summary·personas·tools)도 실린다. */
    delibOpts?: Record<string, unknown>;
    /** 사용자 지정 우선 도구(챗) — 도구 카탈로그에서 선택. 서버가 우선 사용을 강제. */
    pinnedTools?: string[];
    pinnedApps?: string[];
    searchSources?: string[];
    /** 사용자 지정 전문가(agent_type) — 이 전문가 페르소나로 대화. */
    pinnedAgent?: string;
    /** 표시용 이름 — 서버 대화에 같이 적어 두었다가 다른 기기에서 되살린다. */
    pinnedAgentName?: string;
    /** 여러 명을 한 목소리로 — [주 전문가, ...보조]. 첫 명이 목소리고 나머지는 렌즈·도구다. */
    pinnedAgents?: string[];
    /** 띵킹 모드 — 답할 수 있는 전문가만 각자 답한다. 매 발화에 실린다(슬래시 접두사 아님). */
    thinking?: boolean;
    /** 붙인 문서의 **추출문**. 원본 파일은 올라가지 않는다 — DRM 때문에 추출은 PC 의
     *  Office COM 에서 끝난다(docs/doc-deliberate). 서버가 예산에 맞춰 다시 자른다. */
    documents?: { name: string; kind?: string; text: string }[];
    /** 이 발화에 올린 그림(긴 변 1,568px 로 줄인 data URL). 서버가 저장하고 주소를 user_images 로 돌려준다. */
    images?: { name: string; mime: string; data: string }[];
    /** 분석 루틴 — 새 실행 {id, version?, inputs, note?} 또는 이어서 · 다시 붙기 {run_id}(RA 초안 올리기는 upload_ra 를 더한다). 본문 맨 위 칸
     *  `routine` 으로 간다(delib_opts 가 아니다). */
    routine?: RoutineRequest;
    /** 이 화면이 MCP Apps 패널을 그릴 수 있다는 표지(HA-20) — 포털이 박스 손잡이 · feat:panels 를 보고 에이전트 서버에 옮긴다. */
    uiHost?: string;
    /** 웹 챗 Claude 의 고른 모델 · 생각 깊이(CC-8) — 고를 수 있는 사람만 싣는다. 비면 박스 기본. */
    claudeModel?: string;
    claudeEffort?: string;
    /** 확인 카드에서 바꾼 칸(docs/request-1125 WD-06) — 승인 말에만. 바꾼 칸이 없으면 싣지 않는다. */
    confirmEdit?: ConfirmEditWire;
    /** 사람이 연 PC 폴더(docs/local-workspace) — 폴더가 열려 있을 때만. 포털이 스위치 · 권한 · 세션을 다시 본다. */
    localFolder?: LocalFolderWire;
    /** 대화 대상 핀(docs/request-1125 WD-10) — 고정했을 때만. 포털이 칸을 닫고(extra=forbid) 리스크 권한을 다시 본다. */
    target?: ChatTargetWire;
  } & StreamHandlers = {},
): Promise<void> {
  // Default = real relay (Agent Server → vLLM). Pass mode:'echo' only for local UI debugging
  // when the chat stack isn't up.
  const { systemId, mode, history, conversationId, delibOpts, pinnedTools, pinnedApps, pinnedAgent, pinnedAgentName, pinnedAgents, searchSources, thinking, documents, images, routine, uiHost, claudeModel, claudeEffort, confirmEdit, localFolder, target, signal, ...handlers } = opts;
  const csrf = getCookie('hwax_csrf');
  const qs = mode ? `?mode=${encodeURIComponent(mode)}` : '';

  // ⚠ raw fetch 를 쓰면 안 된다. access token 수명이 900초라 화면을 15분만 띄워 둬도
  // 다음 전송이 401 이 되는데, raw fetch 에는 갱신도 재시도도 없어 그대로 실패한다.
  // 다른 화면은 apiFetch 를 타서 멀쩡하고 챗만 안 되는, "가끔 되고 오래 두면 안 되는"
  // 증상이 이것이었다. apiFetch 는 401 이면 /auth/refresh 한 번 후 재시도하고 Response 를
  // 그대로 돌려주므로 스트리밍에도 그대로 쓸 수 있다.
  const res = await apiFetch(`/agent/chat${qs}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(csrf ? { 'X-CSRF-Token': csrf } : {}),
    },
    body: JSON.stringify({
      message,
      ...(systemId ? { system_id: systemId } : {}),
      ...(history && history.length > 0 ? { history } : {}),
      ...(conversationId ? { conversation_id: conversationId } : {}),
      ...(delibOpts && Object.keys(delibOpts).length > 0 ? { delib_opts: delibOpts } : {}),
      ...(pinnedTools && pinnedTools.length > 0 ? { pinned_tools: pinnedTools.slice(0, 12) } : {}),
      // 앱은 서버가 도구로 펼치므로 12개 캡이 아니라 앱 수 캡(3)을 쓴다.
      ...(pinnedApps && pinnedApps.length > 0 ? { pinned_apps: pinnedApps.slice(0, 3) } : {}),
      ...(pinnedAgent ? { pinned_agent: pinnedAgent } : {}),
      // 키가 아니라 사람이 읽을 이름으로 되살아나게. agent-server 로는 안 넘어간다.
      ...(pinnedAgent && pinnedAgentName ? { pinned_agent_name: pinnedAgentName } : {}),
      // 보조까지 고른 경우에만 실린다(한 명이면 종전 계약 그대로). 서버 상한과 같은 5명.
      ...(pinnedAgents && pinnedAgents.length > 1 ? { pinned_agents: pinnedAgents.slice(0, 5) } : {}),
      // 빈 배열도 의미가 있다(전부 끔) — undefined 와 반드시 구분해서 보낸다.
      ...(searchSources !== undefined ? { search_sources: searchSources } : {}),
      // 켠 것만 보낸다(서버 기본값 false). 끄면 키 자체가 안 나간다.
      ...(thinking ? { thinking: true } : {}),
      ...(documents && documents.length > 0 ? { documents: documents.slice(0, 10) } : {}),
      // 장수는 붙이는 자리(Composer · IMAGES_MAX)가 막는다 — 넘으면 포털이 422 로 알린다.
      ...(images && images.length > 0 ? { images } : {}),
      // 패널 표지 — 호스트 부품이 있는 이 화면만 싣는다(포털이 손잡이 · 권한 · 세션을 다시 본다)
      ...(uiHost ? { ui_host: uiHost } : {}),
      // 웹 챗 Claude 의 모델 · 생각 깊이(CC-8) — 고른 것만. 포털은 꼴만 보고, 에이전트 서버가 목록 밖이면 기본으로 돌린다.
      ...(claudeModel ? { claude_model: claudeModel } : {}),
      ...(claudeEffort ? { claude_effort: claudeEffort } : {}),
      // 확인 카드 고침(WD-06) — 바꾼 칸이 있을 때만. 포털이 꼴을 보고(extra=forbid) 에이전트 서버가 값을 다시 본다
      ...(confirmEdit && Object.keys(confirmEdit.set).length ? { confirm_edit: confirmEdit } : {}),
      // 사람이 연 PC 폴더(docs/local-workspace §2.2) — 이름 · 쓰기 허용. 포털 칸은 모르는 칸을 422 로 거절한다(extra=forbid) — 두 칸만 싣는다
      ...(localFolder ? { local_folder: { name: localFolder.name, write: localFolder.write } } : {}),
      // 대화 대상 핀(WD-10) — 고정했을 때만. 칸은 포털 ChatTarget 과 같다(모르는 칸은 422)
      ...(target ? { target } : {}),
      // 분석 루틴(R3) — 포털 RoutineReq 는 모르는 칸을 422 로 거절한다(extra=forbid). 아는 칸만 골라 싣는다 — 이어서는 run_id 하나(다른 칸은
      // 서버가 안 본다 — RA 초안 올리기만 upload_ra 를 참으로 더한다), 새 실행은 id · version · inputs · 덧붙인 말(note, 비면 싣지 않는다).
      ...(routine?.run_id
        ? { routine: { run_id: routine.run_id, ...(routine.upload_ra === true ? { upload_ra: true } : {}) } }
        : routine?.id
          ? {
              routine: {
                id: routine.id,
                ...(routine.version ? { version: routine.version } : {}),
                inputs: routine.inputs ?? {},
                ...(routine.note ? { note: routine.note } : {}),
              },
            }
          : {}),
    }),
    signal,
  });

  if (!res.ok || !res.body) {
    // 422 는 본문이 어느 칸이 무엇을 어겼는지 말한다(loc·msg) — 읽어서 보인다. 종전에는 'Request failed (422)' 뿐이라
    // 범위를 넘은 옵션 하나로 심의가 시작조차 안 됐는데 화면은 이유를 말하지 못했다.
    const body = res.status === 422 ? await res.json().catch(() => null) : null;
    handlers.onError?.({ code: `http_${res.status}`, message: rejectedMessage(res.status, body) });
    handlers.onDone?.();
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  // 서버가 done 이벤트 없이 스트림을 끊어도(제너레이터 사망 등) 호출측 잠금이 풀리도록,
  // 스트림 종료 시 onDone 을 반드시 1회 보장한다(중복 방지).
  let doneFired = false;
  const guarded: StreamHandlers = {
    ...handlers,
    onDone: () => {
      if (doneFired) return;
      doneFired = true;
      handlers.onDone?.();
    },
  };

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      // Frames are separated by a blank line (\n\n). Process complete ones, keep the rest.
      let sep: number;
      while ((sep = buffer.indexOf('\n\n')) !== -1) {
        const block = buffer.slice(0, sep);
        buffer = buffer.slice(sep + 2);
        const frame = parseFrame(block);
        if (frame) dispatch(frame, guarded);
      }
    }
    // Flush any trailing frame without a closing blank line.
    const frame = parseFrame(buffer);
    if (frame) dispatch(frame, guarded);
  } catch (err) {
    // 중지(AbortError)는 그대로 올린다 — 호출부가 '취소됨' 으로 적는다. 나머지는 응답이 흐르던 **중의** 절단이다
    // (프록시의 침묵 한도, 서버 재기동). 연결조차 못 한 것과 다르다 — 심의는 서버에서 계속 돌 수 있다.
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    guarded.onError?.({ code: 'stream_cut', message: streamCutMessage(String(err)) });
  } finally {
    reader.releaseLock();
    guarded.onDone?.();
  }
}
