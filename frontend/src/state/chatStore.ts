// 대화 이력 localStorage 영속 계층 — 저장 스키마(role/content/ts)와 런타임 Message를 상호 변환
import type { ActivityItem, ChatTargetWire, ConfirmCard, Conversation, DelibData, DelibOpts, EmbedPointer, JobCard, Message, PanelPointer, Role, RoutineState, ThinkData, TurnMeta } from '../types/chat';

// prefix 로 이력 네임스페이스를 가른다 — 일반 챗 'hwax.chat', 심의 페이지 'hwax.delib'.
const DEFAULT_PREFIX = 'hwax.chat';
const SIDEBAR_KEY = 'hwax.chat.sidebar'; // 사이드바 접힘은 페이지 공통 UI 선호라 공유
const MAX_CONVERSATIONS = 100;

// Persisted shape (plan: {role, content, ts}). Transient fields (streaming/status)
// are intentionally dropped; `error` is kept so failed turns stay explainable.
// `activity`(도구·전문가 활동 로그)는 활동 패널이 과거 대화에서도 보이도록 영속한다.
interface StoredMessage {
  role: Role;
  content: string;
  ts: number;
  error?: string;
  activity?: ActivityItem[];
  delib?: DelibData;
  think?: ThinkData;
  /** 이 답을 낸 전문가(페르소나). 없으면 일반 어시스턴트 답이다. */
  persona?: { key: string; name?: string };
  /** 이 턴에 답한 모델 · 생각 설정 — 작아서 남긴다(생각 글은 남기지 않는다). */
  meta?: TurnMeta;
  /** 이 발화에 올린 그림의 서버 주소 — 주소만 남긴다(그림 원본 · data URL 은 남기지 않는다 — 쿼터). */
  images?: string[];
  /** 분석 루틴 턴의 실행(단계 요약 · 상태) — 단계 12개 · 요약 600자까지라 작다. 정본은 포털 원장이다. */
  routine?: RoutineState;
  /** 확인 카드(HA-29) — 단추를 다시 그린다. 작다. */
  confirm?: ConfirmCard;
  /** MCP Apps 패널 포인터(HA-20) — 포인터와 작은 입력만(결과 · _meta 는 남기지 않는다 — B-4 · B-6). */
  panels?: PanelPointer[];
  /** 뷰어 카드 포인터(docs/chat-embeds) — 같은 출처 경로 · 제목만. 작다. */
  embeds?: EmbedPointer[];
  /** '/보고서' 가 만든 RA 보고서 · 발표자료 알림의 잡(docs/wda-deck) — 작다. 없으면 새로고침 뒤 단추가 서버를 다시 읽을 때까지 사라진다. */
  raReport?: { id: number; title: string };
  deckJob?: string;
  /** 진행 카드(docs/request-1125 WD-13) — 잡 id · 상태 · 링크뿐이라 작다. */
  jobCards?: unknown;
}
/** 자기검증의 버린 고침(dropped)과 관문 수(gate)는 QA 용이라 브라우저 사본에 남기지 않는다(10-30 HA-27 — 화면에 보이지 않는다). */
function storedMeta(meta: TurnMeta): TurnMeta {
  const sc = meta.self_check;
  if (!sc || (sc.dropped === undefined && sc.gate === undefined)) return meta;
  const keep = { ...sc };
  delete keep.dropped;
  delete keep.gate;
  return { ...meta, self_check: keep };
}

interface StoredConversation {
  id: string;
  title: string;
  messages: StoredMessage[];
  createdAt: number;
  updatedAt: number;
  serverId?: string; // 서버 정본 id — 캐시 재로드 후에도 서버 병합·이어쓰기가 이어지게 영속
  source?: 'mcp'; // 서버 대화의 출처가 MCP 다 — 사이드바 표지 · 거르기(docs/request-1125 WD-03). web 은 적지 않는다
  // 아래 저장 한도로 무엇이든 줄였으면 true — 열 때 서버 정본에서 되채운다. 표식 없이 줄이면 줄인 판이 원본처럼 쓰인다.
  cacheTrimmed?: true;
  // 지정 앱·도구·전문가 — 영속하지 않으면 새로고침에 조용히 풀려, 사용자는 여전히 지정된 줄 안다.
  pinnedApps?: string[];
  pinnedTools?: string[];
  pinnedAgent?: string;
  pinnedAgentName?: string;
  // 보조 전문가 — 주 전문가(pinnedAgent) 뒤에 서서 판단 기준·도구만 빌려준다(한 목소리로 답한다).
  pinnedHelpers?: { key: string; name?: string }[];
}

// ── MCP Apps 패널 포인터의 저장 꼴(docs/request-1027 HP-42) — 포인터와 작은 입력만 남긴다(결과 · _meta 는 그 탭에만 — B-4 · B-6 (가)).
// 이 파일에 두는 까닭 — 이 파일과 conversations.api.ts 는 시험이 따로 옮겨 적어(transpileModule) 돌리므로 다른 모듈을 새로 읽으면 그 시험들이
// 'Cannot find module' 로 깨진다(10-31 재개 점검 — 포털 묶음에서 실패 38 · 설정 오류 8). 이 탭의 결과를 다루는 panelPointer 는 components/chat/panels.ts 에 있다.
// 브라우저 사본에 남기는 입력의 JSON 길이 위쪽 — 다시 열 때 tool-input 으로 보낸다. 넘으면 남기지 않는다(쿼터 · 큰 입력은 그 탭에만).
const PANEL_INPUT_KEEP_CHARS = 4096;

function panelInput(v: unknown): v is Record<string, unknown> {
  return !!v && typeof v === 'object' && !Array.isArray(v);
}

/** 저장된 포인터 → 화면 포인터. 서버 사본(meta.panels)에는 입력이 없다(다른 기기에서 다시 열면 입력 없이 연다) — 브라우저 사본을 읽을 때만
 *  keepInput 으로 입력을 되살린다. */
export function panelsFromMeta(raw: unknown, keepInput = false): PanelPointer[] | undefined {
  if (!Array.isArray(raw)) return undefined;
  const out = raw
    .filter((p): p is Record<string, unknown> => !!p && typeof p === 'object')
    .filter((p) => typeof p.uri === 'string' && p.uri.startsWith('ui://') && typeof p.tool === 'string' && p.tool)
    .map((p) => ({
      call: String(p.call ?? ''),
      tool: String(p.tool),
      app: String(p.app ?? ''),
      uri: String(p.uri),
      ...(typeof p.title === 'string' && p.title ? { title: p.title } : {}),
      ...(keepInput && panelInput(p.input) ? { input: p.input } : {}),
    }));
  return out.length ? out.slice(0, 8) : undefined;
}

// ── 뷰어 카드 포인터(docs/chat-embeds CE-2) — 같은 출처 /apps/<앱>/… 경로만. 에이전트 서버 · 포털 중계(app/agent/embeds.py)와 같은 규칙이다.
const EMBED_PATH = /^\/apps\/[a-z0-9][a-z0-9_-]{0,63}\/[A-Za-z0-9._~!$&()*+,;=:@/%-]*(?:\?[A-Za-z0-9._~!$&()*+,;=:@/?%-]*)?$/;
// 경로를 벗어나는 꼴 — 점 마디 · 겹 빗금 · 인코딩한 점 · 빗금 · 역슬래시(브라우저는 %2e 를 점 마디로 푼다)
const EMBED_ESCAPE = /(?:^|\/)\.\.?(?:\/|$|\?)|\/\/|%2e|%2f|%5c/i;

/** 격리 창으로 띄울 수 있는 같은 출처 경로인가. */
export function isEmbedPath(url: unknown): url is string {
  if (typeof url !== 'string' || !url || url.length > 2048 || !EMBED_PATH.test(url)) return false;
  return !EMBED_ESCAPE.test(url.split('?', 1)[0].slice(1));
}

/** 서버 사본(meta.embeds) · SSE embeds 의 items · 브라우저 사본 → 화면 포인터. 규칙 밖은 버리고 같은 주소는 하나, 8개까지. */
export function embedsFromMeta(raw: unknown): EmbedPointer[] | undefined {
  if (!Array.isArray(raw)) return undefined;
  const seen = new Set<string>();
  const out: EmbedPointer[] = [];
  for (const p of raw) {
    if (!p || typeof p !== 'object') continue;
    const r = p as Record<string, unknown>;
    if (!isEmbedPath(r.url) || seen.has(r.url)) continue;
    seen.add(r.url);
    const app = typeof r.app === 'string' && /^[a-z0-9][a-z0-9_.-]{0,63}$/.test(r.app) ? r.app : r.url.split('/')[2];
    const tool = typeof r.tool === 'string' ? r.tool.slice(0, 120) : '';
    const title = (typeof r.title === 'string' && r.title.trim() ? r.title.trim() : `${app} · ${tool}`).slice(0, 120);
    out.push({ app, tool, url: r.url, title });
    if (out.length >= 8) break;
  }
  return out.length ? out : undefined;
}

// ── 진행 카드(docs/request-1125 WD-13) — 포털 중계(mcp_delib.card_pointer)와 같은 규칙: 아는 칸만, 다시 묻기는 심의 잡의 deliberate_status 만,
// 링크는 http(s) · 포털 안 경로만. 이 파일에 두는 까닭은 위 패널 포인터와 같다(conversations.api.ts 와 함께 옮겨 적는 시험들).
const JOB_ID = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/;
const JOB_LINK = /^(?:https?:\/\/[^\s"'<>\\]{1,490}|\/(?!\/)[^\s"'<>\\]{0,498})$/;

/** 링크로 그려도 되는 주소인가(http(s) · 포털 안 경로). */
export function isJobLink(v: unknown): v is string {
  return typeof v === 'string' && JOB_LINK.test(v);
}

/** SSE job_card 한 건 · 서버 사본(meta.job_cards) · 브라우저 사본 → 화면 카드. 잡 id 가 없으면 버린다. 8개까지. */
export function jobCardsFromMeta(raw: unknown): JobCard[] | undefined {
  const list = Array.isArray(raw) ? raw : raw && typeof raw === 'object' ? [raw] : [];
  const out: JobCard[] = [];
  for (const x of list) {
    if (!x || typeof x !== 'object') continue;
    const r = x as Record<string, unknown>;
    const ids = (Array.isArray(r.job_ids) ? r.job_ids : []).map(String).filter((v) => JOB_ID.test(v)).slice(0, 5);
    if (!ids.length) continue;
    const kind = r.kind === 'deliberation' ? 'deliberation' : 'job';
    const sc = r.status_call as { tool?: unknown; args?: { job_id?: unknown } } | undefined;
    const scJob = sc && sc.tool === 'deliberate_status' && typeof sc.args?.job_id === 'string' && ids.includes(sc.args.job_id) ? sc.args.job_id : null;
    const str = (v: unknown, cap: number) => (typeof v === 'string' ? v.slice(0, cap) : '');
    out.push({
      kind, job_ids: ids, tool: str(r.tool, 120), phase: r.phase === 'end' ? 'end' : 'run', state: str(r.state, 40),
      ...(typeof r.progress === 'number' && r.progress >= 0 && r.progress <= 100 ? { progress: r.progress } : {}),
      ...(str(r.detail, 200) ? { detail: str(r.detail, 200) } : {}),
      ...(str(r.app, 80) ? { app: str(r.app, 80) } : {}),
      ...(str(r.call, 80) ? { call: str(r.call, 80) } : {}),
      ...(str(r.continued_from, 128) ? { continued_from: str(r.continued_from, 128) } : {}),
      ...(isJobLink(r.link) ? { link: r.link } : {}),
      ...(kind === 'deliberation' && scJob ? { status_call: { tool: 'deliberate_status' as const, args: { job_id: scJob } } } : {}),
    });
    if (out.length >= 8) break;
  }
  return out.length ? out : undefined;
}

/** 브라우저 사본(localStorage)에 남길 꼴 — 포인터와 작은 입력만. */
export function storedPanels(list: PanelPointer[] | undefined): PanelPointer[] | undefined {
  if (!list?.length) return undefined;
  return list.slice(0, 8).map((p) => {
    const keep = p.input && JSON.stringify(p.input).length <= PANEL_INPUT_KEEP_CHARS;
    return { call: p.call, tool: p.tool, app: p.app, uri: p.uri, ...(p.title ? { title: p.title } : {}), ...(keep ? { input: p.input } : {}) };
  });
}

let seq = 0;
/** 충돌 확률이 무시 가능한 로컬 전용 id (crypto.randomUUID는 비보안 컨텍스트에서 없음). */
export function newId(): string {
  return `${Date.now().toString(36)}-${(++seq).toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

export function loadConversations(prefix: string = DEFAULT_PREFIX): Conversation[] {
  try {
    const raw = localStorage.getItem(`${prefix}.conversations`);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const convs: Conversation[] = [];
    for (const c of parsed as StoredConversation[]) {
      if (!c || typeof c.id !== 'string' || !Array.isArray(c.messages)) continue;
      const messages: Message[] = [];
      for (const m of c.messages) {
        if (!m || (m.role !== 'user' && m.role !== 'assistant')) continue;
        messages.push({
          id: newId(),
          role: m.role,
          text: typeof m.content === 'string' ? m.content : '',
          ts: typeof m.ts === 'number' ? m.ts : undefined,
          ...(m.error ? { error: m.error } : {}),
          ...(Array.isArray(m.activity) ? { activity: m.activity } : {}),
          ...(m.delib && typeof m.delib === 'object' ? { delib: m.delib } : {}),
          ...(m.think && typeof m.think === 'object' ? { think: m.think } : {}),
          ...(m.persona && typeof m.persona.key === 'string' ? { persona: m.persona } : {}),
          ...(m.meta && typeof m.meta.models === 'object' ? { meta: m.meta } : {}),
          ...(Array.isArray(m.images) && m.images.length
            ? { images: m.images.filter((u): u is string => typeof u === 'string' && u.startsWith('/agent/artifacts/')) }
            : {}),
          // 실행 id 가 없는 것은 버린다 — 화면이 그 id 로 포털에서 단계를 다시 읽는다
          ...(m.routine && typeof m.routine === 'object' && typeof m.routine.run_id === 'string' && m.routine.run_id
            ? { routine: { ...m.routine, steps: Array.isArray(m.routine.steps) ? m.routine.steps : [] } }
            : {}),
          ...(m.confirm && typeof m.confirm.id === 'string' && Array.isArray(m.confirm.calls) ? { confirm: m.confirm } : {}),
          ...(m.raReport && Number.isInteger(m.raReport.id) && m.raReport.id > 0
            ? { raReport: { id: m.raReport.id, title: typeof m.raReport.title === 'string' ? m.raReport.title : '' } }
            : {}),
          ...(typeof m.deckJob === 'string' && m.deckJob ? { deckJob: m.deckJob } : {}),
          ...(() => {
            const jobCards = jobCardsFromMeta(m.jobCards);
            return jobCards ? { jobCards } : {};
          })(),
          // 패널 포인터(HA-20) — 입력은 이 브라우저 사본에만 있다(다시 열 때 tool-input 으로 보낸다)
          ...(() => {
            const panels = panelsFromMeta(m.panels, true);
            return panels ? { panels } : {};
          })(),
          // 뷰어 카드(docs/chat-embeds) — 기록에서 온 카드는 접힌 채다(embedsLive 는 남기지 않는다)
          ...(() => {
            const embeds = embedsFromMeta(m.embeds);
            return embeds ? { embeds } : {};
          })(),
        });
      }
      convs.push({
        id: c.id,
        title: typeof c.title === 'string' && c.title ? c.title : '새 대화',
        messages,
        createdAt: typeof c.createdAt === 'number' ? c.createdAt : Date.now(),
        updatedAt: typeof c.updatedAt === 'number' ? c.updatedAt : Date.now(),
        ...(typeof c.serverId === 'string' ? { serverId: c.serverId } : {}),
        ...(c.source === 'mcp' ? { source: 'mcp' as const } : {}),
        ...(c.cacheTrimmed ? { cacheTrimmed: true } : {}),
        ...(Array.isArray(c.pinnedApps) ? { pinnedApps: c.pinnedApps.filter((x) => typeof x === 'string') } : {}),
        ...(Array.isArray(c.pinnedTools) ? { pinnedTools: c.pinnedTools.filter((x) => typeof x === 'string') } : {}),
        ...(typeof c.pinnedAgent === 'string' ? { pinnedAgent: c.pinnedAgent } : {}),
        ...(typeof c.pinnedAgentName === 'string' ? { pinnedAgentName: c.pinnedAgentName } : {}),
        ...(Array.isArray(c.pinnedHelpers)
          ? { pinnedHelpers: c.pinnedHelpers
              .filter((h: unknown): h is { key: string; name?: string } =>
                !!h && typeof h === 'object' && typeof (h as { key?: unknown }).key === 'string')
              .slice(0, 4) }
          : {}),
      });
    }
    return convs;
  } catch {
    return []; // 손상된 저장분은 조용히 버리고 빈 상태로 시작
  }
}

/** 띵킹 데이터 저장 트림 — 좌석 수와 답변 길이를 캡한다(심의 trimDelib 과 같은 이유). */
function trimThink(t: ThinkData): ThinkData {
  return {
    ...t,
    ...(t.seats
      ? {
          seats: t.seats.slice(0, 24).map((s) => ({
            ...s,
            ...(s.answer ? { answer: s.answer.slice(0, 4000) } : {}),
          })),
        }
      : {}),
  };
}

/** 심의 데이터 저장 트림 — turns/evidence 캡으로 localStorage 누적 증가를 통제한다. 줄였으면 cut.any 를 세운다. */
function trimDelib(d: DelibData, cut: { any: boolean }): DelibData {
  // evidence 는 배열(과거 저장분은 단일 객체) — 최근 4개, 항목당 2000자 캡.
  const evList = Array.isArray(d.evidence) ? d.evidence : d.evidence ? [d.evidence] : [];
  if ((d.turns?.length ?? 0) > 45 || evList.length > 4 || evList.some((e) => e.text.length > 2000) ||
      (d.turns ?? []).some((t) => t.sayFull || (t.rebut ?? []).length > 4 ||
        (t.rebut ?? []).some((r) => r.quote.length > 80 || r.counter.length > 160 || r.basis.length > 60))) {
    cut.any = true;
  }
  return {
    ...d,
    // 반박은 **관계만** 남긴다. quote·counter 원문은 say 안에 이미 있으므로(엔진이 산문으로도
    // 합성한다) 저장에 두 번 실으면 한 대화가 쿼터를 먹는다 — 쿼터를 넘기면 저장이 대화
    // 절반을 버리고 재시도하므로(saveConversations catch) 이력이 조용히 날아간다.
    // 관계도는 target·round 만 있으면 그려지고, 본문은 회의록에서 읽는다.
    // 줄이지 않은 발언(sayFull)은 브라우저에 두지 않는다 — 좌석당 수천~수만 자라 쿼터를 먹는다. 서버 사본이 본문으로 쥔다.
    ...(d.turns
      ? {
          turns: d.turns.slice(-45).map((t0) => {
            const t = { ...t0 };
            delete t.sayFull;
            return t.rebut?.length
              ? {
                  ...t,
                  rebut: t.rebut.slice(0, 4).map((r) => ({
                    target: r.target,
                    quote: r.quote.slice(0, 80),
                    counter: r.counter.slice(0, 160),
                    basis: r.basis.slice(0, 60),
                  })),
                }
              : t;
          }),
        }
      : {}),
    ...(evList.length
      ? { evidence: evList.slice(-4).map((e) => ({ ...e, text: e.text.slice(0, 2000) })) }
      : {}),
  };
}

// 심의 핸드오프용 날것(`result_full`)을 대화당 몇 자까지 영속할지. 쿼터를 넘기면 저장이
// **대화 절반을 버리고** 재시도하므로(아래 catch) 무겁게 만들면 이력이 조용히 날아간다.
// 핸드오프가 실제로 쓰는 양에 맞춘다 — 심의 챗근거 예산이 11KB고 항목 상한이 12건이다.
const HANDOFF_STORE_BUDGET = 14_000;

/** 예산 안에서만 `result_full` 을 남긴다. 예산을 넘긴 항목은 **날것만** 떨어뜨리고
 *  활동 기록 자체(step·tool·미리보기)는 그대로 둔다 — 패널 표시가 망가지면 안 된다. */
function keepHandoffBudget(acts: ActivityItem[], budget: { left: number }, cut: { any: boolean }): ActivityItem[] {
  return acts.map((a) => {
    if (!a.result_full) return a;
    if (budget.left >= a.result_full.length) {
      budget.left -= a.result_full.length;
      return a;
    }
    cut.any = true;
    // eslint-disable-next-line @typescript-eslint/no-unused-vars -- 날것(result_full)만 떼어 내는 구조 분해다(떼어 낸 값은 쓰지 않는다)
    const { result_full: _drop, ...rest } = a;
    return rest;
  });
}

export function saveConversations(convs: Conversation[], prefix: string = DEFAULT_PREFIX): void {
  try {
    const stored: StoredConversation[] = convs.slice(0, MAX_CONVERSATIONS).map((c) => {
      // 예산은 **대화 단위**다 — 한 대화가 전체를 먹지 않게. 오래된 활동부터 채운다
      // (핸드오프가 앞에서부터 뜨므로 앞쪽이 살아야 한다).
      const budget = { left: HANDOFF_STORE_BUDGET };
      // 무엇이든 줄였으면 표식을 남긴다(cacheTrimmed) — 열 때 서버 정본에서 되채운다.
      const cut = { any: false };
      const messages = c.messages
        // 스트리밍 도중 닫힌 빈 어시스턴트 placeholder는 저장하지 않는다.
        // 심의 메시지는 decision 도착 전까지 text가 비므로 delib 존재로도 보존한다(F5 소실 방지).
        // 루틴 턴도 보고서(token) 전까지 글이 비고 실행은 서버에서 계속 돈다 — 실행 id 를 잃지 않게 routine 으로도 남긴다.
        .filter((m) => m.text || m.error || m.delib || m.think || m.routine || m.panels?.length || m.role === 'user')
        .map((m) => {
          if ((m.activity?.length ?? 0) > 60) cut.any = true;
          return {
            role: m.role,
            content: m.text,
            ts: m.ts ?? c.updatedAt,
            ...(m.error ? { error: m.error } : {}),
            ...(m.activity && m.activity.length > 0
              ? { activity: keepHandoffBudget(m.activity.slice(-60), budget, cut) }
              : {}),
            ...(m.delib ? { delib: trimDelib(m.delib, cut) } : {}),
            ...(m.think ? { think: trimThink(m.think) } : {}),
            ...(m.persona ? { persona: m.persona } : {}),
            ...(m.meta ? { meta: storedMeta(m.meta) } : {}),
            ...(m.images?.length ? { images: m.images } : {}),
            ...(m.routine ? { routine: m.routine } : {}),
            ...(m.confirm ? { confirm: m.confirm } : {}),
            ...(m.panels?.length ? { panels: storedPanels(m.panels) } : {}),
            ...(m.embeds?.length ? { embeds: m.embeds.slice(0, 8) } : {}),
            ...(m.raReport ? { raReport: m.raReport } : {}),
            ...(m.deckJob ? { deckJob: m.deckJob } : {}),
            ...(m.jobCards?.length ? { jobCards: m.jobCards.slice(0, 8) } : {}),
          };
        });
      return {
      id: c.id,
      title: c.title,
      createdAt: c.createdAt,
      updatedAt: c.updatedAt,
      ...(c.serverId ? { serverId: c.serverId } : {}),
      ...(c.source === 'mcp' ? { source: 'mcp' as const } : {}),
      // 메모리의 표식을 잇는다 — 새로고침 직후 저장은 이미 줄인 메시지로 다시 판정해 아무것도 줄이지 않으므로, 그 판정만 믿으면
      // 되채우기 전에 표식이 지워져 다음 새로고침부터 줄인 판이 원본처럼 남는다. 되채운 뒤에는 메모리가 false 라 다시 판정한다.
      ...(cut.any || c.cacheTrimmed ? { cacheTrimmed: true as const } : {}),
      ...(c.pinnedApps?.length ? { pinnedApps: c.pinnedApps } : {}),
      ...(c.pinnedTools?.length ? { pinnedTools: c.pinnedTools } : {}),
      ...(c.pinnedAgent ? { pinnedAgent: c.pinnedAgent } : {}),
      ...(c.pinnedAgentName ? { pinnedAgentName: c.pinnedAgentName } : {}),
      ...(c.pinnedHelpers?.length ? { pinnedHelpers: c.pinnedHelpers } : {}),
      messages,
      };
    });
    try {
      localStorage.setItem(`${prefix}.conversations`, JSON.stringify(stored));
    } catch {
      // 쿼터 초과 — 오래된 대화 절반을 버리고 1회 재시도(무음 전면 저장 중단 방지)
      localStorage.setItem(
        `${prefix}.conversations`,
        JSON.stringify(stored.slice(0, Math.max(1, Math.floor(stored.length / 2)))),
      );
    }
  } catch {
    // 재시도까지 실패 — 채팅 자체는 계속 동작해야 하므로 무시
  }
}

export function loadActiveId(prefix: string = DEFAULT_PREFIX): string | null {
  try {
    return localStorage.getItem(`${prefix}.activeId`);
  } catch {
    return null;
  }
}

export function saveActiveId(id: string | null, prefix: string = DEFAULT_PREFIX): void {
  try {
    if (id) localStorage.setItem(`${prefix}.activeId`, id);
    else localStorage.removeItem(`${prefix}.activeId`);
  } catch {
    /* noop */
  }
}

export function loadSidebarOpen(): boolean {
  try {
    return localStorage.getItem(SIDEBAR_KEY) !== '0';
  } catch {
    return true;
  }
}

export function saveSidebarOpen(open: boolean): void {
  try {
    localStorage.setItem(SIDEBAR_KEY, open ? '1' : '0');
  } catch {
    /* noop */
  }
}

// 심의 손잡이(웹 토글) 영속 — prefix 네임스페이스로 심의 페이지 전용.
export function loadDelibOpts(prefix: string = DEFAULT_PREFIX): DelibOpts {
  try {
    const raw = localStorage.getItem(`${prefix}.delibOpts`);
    const o = raw ? JSON.parse(raw) : {};
    return o && typeof o === 'object' ? (o as DelibOpts) : {};
  } catch {
    return {};
  }
}

export function saveDelibOpts(opts: DelibOpts, prefix: string = DEFAULT_PREFIX): void {
  try {
    localStorage.setItem(`${prefix}.delibOpts`, JSON.stringify(opts));
  } catch {
    /* noop */
  }
}

// 호출당 타임아웃(timeout_s)의 요청 상한(초) — LLM 호출 1회 기준이고 심의 전체 시간이 아니다.
// 포털 DelibOpts.timeout_s 의 le · 엔진 DELIB_TIMEOUT_MAX_S 기본값과 같은 수여야 한다
// (backend/tests/test_delib_timeout_cap_contract.py). 입력칸 max(DelibOptsPanel)도 이 상수를 쓴다.
export const DELIB_TIMEOUT_MAX_S = 14400;

// 기준일 꼴 — 포털 DelibOpts.as_of 의 pattern · 엔진 _as_of_ok 와 같다(YYYY-MM-DD, ASCII 숫자). 꼴이 아니면 보내지 않는다 —
// 보내면 포털이 요청째 422 로 막는다. 달력에 없는 날(2025-02-30)은 date 입력칸이 만들지 않고, 손으로 넣은 것은 포털이 막는다.
export const AS_OF_RE = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;

// 손잡이 상태 → 서버 전송용(켠 것만). 나머지는 agent-server env 기본값 유지.
export function delibOptsToWire(o: DelibOpts): Record<string, number | string> {
  const w: Record<string, number | string> = {};
  for (const k of ['evidence_prepass', 'rebut_quote', 'prose_first', 'cross_exam', 'anchor', 'chair_cite'] as const) {
    if (o[k]) w[k] = 1;
  }
  if (o.chair_bestof && o.chair_bestof > 1) w.chair_bestof = Math.min(5, Math.max(1, o.chair_bestof));
  // 라운드 수 — 기본 3과 다를 때만 전송(같으면 서버 기본값). [2,8] 클램프(포털 DelibOpts 거부 방지).
  if (o.rounds != null && o.rounds !== 3) w.rounds = Math.min(8, Math.max(2, o.rounds));
  // 타임아웃은 여기서 [10, 상한] 클램프 — 포털 DelibOpts 는 범위를 '거부'(422)하므로(agent-server 는
  // 클램프) HTML min/max 를 우회한 키보드 입력(5·50000 등)이 심의 전체를 422 로 죽이는 것 방지.
  if (o.timeout_s != null && o.timeout_s > 0) w.timeout_s = Math.min(DELIB_TIMEOUT_MAX_S, Math.max(10, o.timeout_s));
  // 인간 체크포인트 — 1이면 초기 라운드에서 멈춘다. 패널 토글이라 **이 관문과 백엔드
  // DelibOpts 둘 다** 통과해야 한다. 한쪽만 있으면 에러 없이 조용히 사라진다(실제로
  // 그래서 이 토글이 죽어 있었다 — docs/delib-ux/context-notes.md D-1).
  if (o.stop_after_round === 1) w.stop_after_round = 1;
  // MX 백서 위키에도 결정문 남기기 — 백엔드 DelibOpts.wiki 와 짝이다(위와 같은 까닭으로 둘 다 있어야 한다).
  if (o.wiki) w.wiki = 1;
  // 기준일 — 백엔드 DelibOpts.as_of 와 짝이다(docs/request-1027 HA-11). 엔진이 그 날까지의 지식카드만 찾고 결정문 머리에 찍는다.
  if (o.as_of && AS_OF_RE.test(o.as_of)) w.as_of = o.as_of;
  return w;
}

/** 앞 회차의 기준일 — 엔진이 결정문(체크포인트 글 포함) 머리에 찍는 '■ 기준일 — YYYY-MM-DD.' 줄에서 읽는다(docs/request-1027 HA-11).
 *  머리는 '■ ' 로 시작하는 문단들이다(외부 응답자 · 봉인 줄이 그 위에 온다 — '■ 핵심 요약' 에서 멈춘다). 없으면 undefined — 기준일 없이 돈
 *  회차다. 서버에서 되살린 대화(다른 기기)도 결정문 글은 남아 같은 값을 읽는다. 웹 이어하기가 이 값을 잇는다(MCP 는 원장의 _CONT_CARRY). */
export function decisionAsOf(decision?: string): string | undefined {
  for (const para of (decision ?? '').split('\n\n').slice(0, 4)) {
    if (!para.startsWith('■ ') || para.startsWith('■ 핵심 요약')) break;
    const m = /^■ 기준일 — ([0-9]{4}-[0-9]{2}-[0-9]{2})\.(?: |$)/.exec(para);
    if (m && AS_OF_RE.test(m[1])) return m[1];
  }
  return undefined;
}

/** 대화 시작 전(랜딩)에 고른 전문가·도구. 새로고침에 날아가면 사용자는 **여전히 골라 둔 줄**
 *  알고 첫 발화를 던진다 — 그리고 아무것도 적용되지 않은 답을 받는다. delibOpts 와 같은 방식. */
export interface DraftPins {
  agent?: string;
  agentName?: string;
  helpers?: { key: string; name?: string }[];
  tools: string[];
  apps: string[];
  /** 대화 대상 핀(docs/request-1125 WD-10) — 새 대화에 옮겨 심는다. 화면의 고르기만 적는다(리스크 앱이 채운 아는 칸 + 넷). */
  target?: ChatTargetWire;
}

export function loadDraftPins(prefix: string = DEFAULT_PREFIX): DraftPins {
  try {
    const raw = localStorage.getItem(`${prefix}.draftPins`);
    const o = raw ? JSON.parse(raw) : null;
    if (!o || typeof o !== 'object') return { tools: [], apps: [] };
    return {
      ...(typeof o.agent === 'string' ? { agent: o.agent } : {}),
      ...(typeof o.agentName === 'string' ? { agentName: o.agentName } : {}),
      ...(Array.isArray(o.helpers) ? { helpers: o.helpers.slice(0, 4) } : {}),
      tools: Array.isArray(o.tools) ? o.tools.slice(0, 12) : [],
      apps: Array.isArray(o.apps) ? o.apps.slice(0, 3) : [],
      ...(o.target && typeof o.target === 'object' && typeof o.target.risk_project_id === 'string' ? { target: o.target } : {}),
    };
  } catch {
    return { tools: [], apps: [] };
  }
}

export function saveDraftPins(v: DraftPins, prefix: string = DEFAULT_PREFIX): void {
  try {
    localStorage.setItem(`${prefix}.draftPins`, JSON.stringify(v));
  } catch {
    /* noop */
  }
}
