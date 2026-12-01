// 대화 메시지 목록 — 클로드 스타일(어시스턴트 좌측 와이드/유저 버블), 스티키 자동 스크롤 + 하단 이동 버튼
import { useEffect, useRef, useState } from 'react';
import { sendTurnToWiki, type WikiMode } from '../../api/wiki.api';
import { useCan } from '../../auth/useCan';
import { friendlyError } from '../../lib/chatErrors';
import { useChat } from '../../state/ChatContext';
import type { Message, SelfCheck, TurnMeta } from '../../types/chat';
import { copyText } from './clipboard';
import { wikiNotice } from './uploadNotice';
import { AgentCatalogBlock } from './AgentCatalogBlock';
import { ConfirmCard } from './ConfirmCard';
import { McpAppPanels } from './McpAppPanel';
import { EmbedCards } from './EmbedCard';
import { JobCards } from './JobCard';
import { LocalWriteCards } from './LocalWriteCard';
import { interceptFolderDownload } from './exportChat';
import { confirmState, type ConfirmState } from './confirm';
import { DelibView } from './DelibView';
import { DeckNoticeTools } from './DeckNoticeTools';
import { DeckSpot } from './DeckSpot';
import { deckReportOf } from './deck';
import { RoutineView } from './RoutineView';
import { ThinkView } from './ThinkView';
import { ToolCatalogBlock } from './ToolCatalogBlock';
import { IconArrowDown, IconCheck, IconCopy } from './icons';
import { colorOf, initialOf, shortName } from './personaColor';
import { StreamPulse } from './StreamPulse';
import { useWikiEnabled } from './useWikiEnabled';
import { TextBlock } from './renderers/TextBlock';
import { splitEvidence } from './evidence';
import { Figure } from './renderers/Figure';
import { config } from '../../config';

function ErrorBlock({ raw }: { raw: string }) {
  const { retryLast, streaming } = useChat();
  const { title, hint, retry } = friendlyError(raw);
  return (
    <div className="chat-error">
      <div className="chat-error-title">⚠ {title}</div>
      {hint && <div className="chat-error-hint">{hint}</div>}
      {retry && (
        <button type="button" className="chat-error-retry" onClick={retryLast} disabled={streaming}>
          다시 시도
        </button>
      )}
    </div>
  );
}

function CopyAction({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const onCopy = () => {
    void copyText(text).then((ok) => {
      if (!ok) return;
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    });
  };
  return (
    <button type="button" className="msg-copy" onClick={onCopy} aria-label="응답 복사">
      {copied ? <IconCheck width={14} height={14} /> : <IconCopy width={14} height={14} />}
      <span>{copied ? '복사됨' : '복사'}</span>
    </button>
  );
}

/** 답을 MX 백서 LLM 위키로 — '위키에 남기기'(내 소속 범위로 바로) · '해결됨'(나만 보는 후보, MX 백서에서 범위를 골라 승인).
 *  서버가 저장된 턴으로 봉투를 짓고 그 사람 명의로 보낸다(docs/mxwp-wiki P6 · P7). 결과는 대화에 알림으로 남긴다 — 다음 턴이 안다. */
function WikiActions({ msg }: { msg: Message }) {
  const can = useCan();
  const { activeConversation, addUploadNotice } = useChat();
  const [busy, setBusy] = useState<WikiMode | null>(null);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const wikiOn = useWikiEnabled(can('plat:mxwhitepaper'));
  const sid = activeConversation?.serverId;
  // 위키가 꺼진 박스에서는 숨긴다 — 보이는데 누르면 502 였다(HP-16). 모르면(null) 종전대로 보인다.
  if (!can('plat:mxwhitepaper') || !sid || wikiOn === false) return null;
  const model = msg.meta?.chat_model || Object.keys(msg.meta?.models ?? {})[0] || null;
  const send = (mode: WikiMode) => {
    setBusy(mode);
    setNote(null);
    void sendTurnToWiki(sid, { text: msg.text, mode, model })
      .then((r) => {
        addUploadNotice(wikiNotice(r));
        setNote({ ok: true, text: mode === 'candidate' ? '후보로 보냈습니다' : r.dedup ? '이미 남아 있습니다' : '위키에 남겼습니다' });
      })
      .catch((e: unknown) => setNote({ ok: false, text: e instanceof Error ? e.message : String(e) }))
      .finally(() => setBusy(null));
  };
  return (
    <>
      <button type="button" className="msg-copy msg-wiki" disabled={busy !== null} onClick={() => send('button')}
        title="이 답을 MX 백서 LLM 위키에 남깁니다 — 내 소속 범위로, 질문 · 답 · 조회 근거가 원천이 됩니다">
        <span>{busy === 'button' ? '남기는 중…' : '위키에 남기기'}</span>
      </button>
      <button type="button" className="msg-copy msg-wiki" disabled={busy !== null} onClick={() => send('candidate')}
        title="해결된 답으로 표시합니다 — MX 백서에 나만 보는 후보로 가고, MX 백서 '내 후보' 에서 범위를 골라 승인하면 위키에 들어갑니다">
        <span>{busy === 'candidate' ? '보내는 중…' : '해결됨'}</span>
      </button>
      {note && <span className={`msg-wiki-note${note.ok ? '' : ' is-err'}`} role="status">{note.text}</span>}
    </>
  );
}

/** 그 발화에 올린 그림 — 서버 주소(images)가 오면 그것(포털 프록시가 낸다), 오기 전엔 보낼 때의 썸네일(localImages). */
function UserImages({ msg }: { msg: Message }) {
  const srcs = msg.images?.length ? msg.images.map((u) => `${config.apiBase}${u}`) : (msg.localImages ?? []);
  if (!srcs.length) return null;
  return (
    <div className="msg-images">
      {srcs.map((src, i) => (
        <Figure key={`${i}-${src.slice(-24)}`} src={src} alt={`올린 그림 ${i + 1}`} />
      ))}
    </div>
  );
}

function Row({ msg, card }: { msg: Message; card?: ConfirmState }) {
  if (msg.role === 'user') {
    return (
      <div className="msg user">
        <div className="msg-bubble">
          <TextBlock text={msg.text} />
        </div>
        <UserImages msg={msg} />
      </div>
    );
  }

  // 심의 메시지는 구조화 라이브 뷰(스테퍼·회의·수렴)로 — 텍스트 스트림 대신 DelibView 가 본문.
  const hasDelib = Boolean(msg.delib && (msg.delib.stages?.length || msg.delib.turns?.length));
  // 띵킹 메시지도 마찬가지 — 좌석이 하나라도 소집되면 ThinkView 가 본문이다.
  const hasThink = Boolean(msg.think?.seats?.length);

  // ⚠ 이 지역 변수의 뜻은 '스트리밍 중인데 아직 내용이 없다' 이지 띵킹 모드가 아니다.
  //   이름이 겹치므로 헷갈리지 말 것(모드 쪽은 hasThink). 루틴 턴은 RoutineView 가 진행을 그린다.
  const thinking = Boolean(msg.streaming) && !msg.text && !hasDelib && !hasThink && !msg.routine;
  // A finished assistant turn with no text/error (e.g. the model only called a tool
  // and produced no closing text) would otherwise render empty — show a fallback.
  const emptyDone =
    !msg.streaming && !msg.text && !msg.error && !msg.status && !hasDelib && !hasThink &&
    !msg.toolCatalog && !msg.agentCatalog && !msg.routine;

  // 페르소나 말풍선 — 지정 전문가로 보낸 발화의 답이면 심의 회의록처럼 '누가 말했는지'를 세운다.
  // 심의·띵킹 메시지에는 붙이지 않는다 — 그쪽은 좌석마다 자기 버블을 이미 그린다.
  // 색은 키로 뽑는다 — 회의록 · 관계도 · 띵킹과 같은 입력이어야 같은 사람이 같은 색이다(personaColor.ts).
  const persona = !hasDelib && !hasThink ? msg.persona : undefined;
  const deck = deckReportOf(msg);
  const who = persona ? persona.name || persona.key : '';

  return (
    <div className={`msg assistant${persona ? ' is-persona' : ''}`}>
      {persona && (
        <div className="msg-who">
          <span className="msg-av" style={{ background: colorOf(persona.key) }} aria-hidden="true">
            {initialOf(who)}
          </span>
          <span className="msg-who-name" title={who}>{shortName(who)}</span>
          <span className="msg-who-key">{persona.key}</span>
        </div>
      )}
      <div
        className="msg-content"
        style={persona ? { borderLeftColor: colorOf(persona.key) } : undefined}
      >
        {/* 챗 서버의 생각 글 — 접힌 칸. 답이 나오기 전엔 '생각 중' 으로(1~2분 동안 화면이 멈춰 보이지 않게, docs/chat-depth-context C2). */}
        {msg.reasoning && <ReasoningBlock text={msg.reasoning} live={Boolean(msg.streaming) && !msg.text} />}
        {/* 분석 루틴 — 단계 칩 · 고를 것 · 이어서 · 멈춤. 보고서는 아래 글 칸(token)이다(docs/analysis-routines R3 §6). */}
        {msg.routine && (
          <RoutineView
            msg={msg}
            // 발표자료로(docs/wda-deck M2) — 루틴 칸이 원장과 맞댄 실행을 넘긴다(초안 번호는 원장이 더 새것이다). 단추는 초안 줄 아래에 선다
            raExtra={(rt) => {
              const rep = deckReportOf({ ...msg, routine: rt });
              return rep ? <DeckSpot report={rep} /> : null;
            }}
          />
        )}
        {hasDelib ? (
          <DelibView msg={msg} />
        ) : hasThink ? (
          <ThinkView msg={msg} />
        ) : (
          msg.text && <AnswerText text={msg.text} streaming={Boolean(msg.streaming)} />
        )}
        {/* MCP Apps 패널(HA-20 · HP-42) — 앱이 그린 화면. 이 탭이 받은 사건이면 바로 열고, 기록에서 온 것은 '다시 열기' 카드다. */}
        {msg.panels && msg.panels.length > 0 && <McpAppPanels panels={msg.panels} />}
        {/* 뷰어 카드(docs/chat-embeds) — 도구가 준 같은 출처 화면을 격리 창으로. 이 탭이 받은 것은 연 채로, 기록에서 온 것은 접힌 채다. */}
        {msg.embeds && msg.embeds.length > 0 && <EmbedCards embeds={msg.embeds} live={Boolean(msg.embedsLive)} />}
        {/* 진행 카드(docs/request-1125 WD-13) — 확인 뒤 건 잡 · 엔진 이어하기. 심의 잡은 진행을 다시 물어 끝나면 결과로 바꾼다. */}
        {msg.jobCards && msg.jobCards.length > 0 && <JobCards cards={msg.jobCards} />}
        {/* 도구 카탈로그('/도구' 검색) — 사용자가 직접 선택·변경해 지정 도구로 확정하는 카드. */}
        {msg.toolCatalog && <ToolCatalogBlock catalog={msg.toolCatalog} />}
        {/* 전문가 카탈로그('/전문가' 검색) — 도구와 같은 대우. 여기서 바로 페르소나를 지정한다. */}
        {msg.agentCatalog && <AgentCatalogBlock catalog={msg.agentCatalog} />}
        {/* 토큰이 흐른 뒤에도 도구 호출 등으로 status가 다시 올 수 있다 — 텍스트 아래에 표시. */}
        {msg.text && msg.status && <div className="msg-status-text">{msg.status}</div>}
        {thinking && (
          <div className="msg-thinking" aria-label="응답 생성 중">
            {msg.status ? (
              <span className="msg-status-text">{msg.status}</span>
            ) : (
              <span className="typing-dots" aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
            )}
          </div>
        )}
        {/* 도는 턴 아래의 생존 표시 — 진행이 멎었을 때만 말한다(살아 있음 / 신호 없음). 스트림은 끊지 않는다. */}
        {msg.streaming && <StreamPulse />}
        {emptyDone && <div className="msg-status-text">(응답이 없습니다)</div>}
        {msg.warn && (
          <div className="msg-warn" role="status">⚠ {msg.warn}</div>
        )}
        {msg.error && <ErrorBlock raw={msg.error} />}
        {!msg.streaming && msg.confirm && card && <ConfirmCard card={msg.confirm} state={card} />}
        {/* PC 폴더 쓰기 · 받기 허락 카드(docs/local-workspace) — 이 탭의 메모리에만 있다(저장 · 서버 사본에 남지 않는다) */}
        <LocalWriteCards msgId={msg.id} />
        {!msg.streaming && msg.meta?.self_check && <CheckNote check={msg.meta.self_check} />}
      </div>
      {/* '/보고서' 저장 답 · RA 보내기 알림의 보고서를 발표자료로(docs/wda-deck) — 심의 결과는 DelibView 가 결과 카드 옆에, 분석 루틴의 RA 초안은
          위의 루틴 칸 안(초안 줄 아래 — raExtra)에 둔다 */}
      {!hasDelib && !msg.routine && deck && <DeckSpot report={deck} />}
      {/* 발표자료 알림(서버가 남긴 끝 알림 — 새로고침 뒤에도 남는다) 아래의 도구 줄 — 미리보기 · 다시 시도 · 사본 지우기(M2) */}
      {!msg.streaming && msg.deckJob && <DeckNoticeTools jobId={msg.deckJob} />}
      {!msg.streaming && msg.text && (
        <div className="msg-actions">
          <CopyAction text={msg.text} />
          {/* 심의 · 띵킹 답은 따로(P8), 업로드 알림은 사람이 보낸 결과라 답이 아니다 */}
          {!hasDelib && !hasThink && !msg.error && !msg.activity?.some((a) => a.origin === 'upload') && <WikiActions msg={msg} />}
          {msg.meta && <ModelBadge meta={msg.meta} />}
          {msg.meta?.self_check && <CheckBadge check={msg.meta.self_check} />}
        </div>
      )}
    </div>
  );
}

/** 답 본문 — 끝의 근거 블록(실제로 조회한 도구 · 출처 없는 값)은 떼어 접은 칸으로 그린다(대화를 가리지 않게, 사용자 요청 11-12).
 *  복사 · 저장 · 다음 턴의 출처 판정은 나누지 않은 원문 그대로다 — 여기는 그리기만 바꾼다. */
function AnswerText({ text, streaming }: { text: string; streaming: boolean }) {
  const { body, evidence, calls, unsourced } = splitEvidence(text);
  return (
    <>
      <TextBlock text={body} cursor={streaming && !evidence} />
      {evidence && <EvidenceBlock evidence={evidence} calls={calls} unsourced={unsourced} />}
    </>
  );
}

/** 근거 블록 — 기본은 접는다. 출처 없는 값이 있으면 접힌 줄에 그 건수를 늘 보인다(그대로 인용하면 안 되는 수라 숨기지 않는다). */
function EvidenceBlock({ evidence, calls, unsourced }: { evidence: string; calls: number; unsourced: number }) {
  return (
    <details className={`msg-evidence${unsourced ? ' warn' : ''}`}>
      <summary>
        근거 · 조회 {calls}건{unsourced ? ` · ⚠ 출처 없는 값 ${unsourced}건` : ''}
      </summary>
      <div className="msg-evidence-body">
        <TextBlock text={evidence} />
      </div>
    </details>
  );
}

/** 챗 서버의 생각 글 — 접어 둔다(수만 자일 수 있다). 도는 동안은 '생각 중 · N자' 로 진행만 보인다. */
function ReasoningBlock({ text, live }: { text: string; live: boolean }) {
  return (
    <details className="msg-reasoning">
      <summary>{live ? '생각 중' : '생각'} · {text.length.toLocaleString()}자</summary>
      <div className="msg-reasoning-body">{text}</div>
    </details>
  );
}

/** 이 턴에 답한 모델 · 생각 설정 — 넘김(챗 서버 → GLM)이 섞였으면 그렇게 말한다(같은 질문에 답의 깊이가 달라진다, C3). */
function ModelBadge({ meta }: { meta: TurnMeta }) {
  const names = Object.keys(meta.models ?? {});
  if (!names.length) return null;
  const main = meta.chat_model && names.includes(meta.chat_model) ? meta.chat_model : names[0];
  const others = names.filter((n) => n !== main);
  const effort = meta.thinking ? ` · 생각 ${meta.effort ?? '켬'}` : meta.thinking === false ? ' · 생각 끔' : '';
  const label = `${main}${effort}${others.length ? ` · 넘김 ${others.map((n) => `${n} ${meta.models[n]}회`).join(', ')}` : ''}`;
  // 고른 모델 · 깊이가 이 박스 목록 밖이라 기본으로 답했으면 그렇다고 말한다(CC-8)
  const note = meta.claude_note ? ` · 고른 값 대신 기본` : '';
  return (
    <span className="msg-model" title={meta.claude_note ? `이 답을 낸 모델(호출 수) — ${meta.claude_note}` : '이 답을 낸 모델(호출 수)'}>
      {label}
      {note}
    </span>
  );
}

const secs = (c: SelfCheck) => (typeof c.ms === 'number' ? ` · ${(c.ms / 1000).toFixed(1)}초` : '');

/** 자기검증 — 고쳤거나 검증하지 못했으면 답 아래에 늘 보인다(펼치면 무엇을 왜). 초안은 '생각' 칸에 남아 있다(docs/chat-self-check). */
function CheckNote({ check }: { check: SelfCheck }) {
  const fixes = check.fixes ?? [];
  const flags = check.flags ?? [];
  if (check.status === 'ok' || check.status === 'skipped') return null;
  if (check.status === 'fixed') {
    return (
      <details className="msg-check">
        <summary>검증에서 {fixes.length ? `${fixes.length}곳을` : '답을'} 고쳤습니다{secs(check)}</summary>
        {fixes.length > 0 && <ul>{fixes.map((f, i) => <li key={i}>{f}</li>)}</ul>}
        {flags.length > 0 && <FlagList flags={flags} />}
        <p>고치기 전 초안은 위 &lsquo;생각&rsquo; 칸에 있습니다.</p>
      </details>
    );
  }
  if (check.status === 'flagged') {
    // 짚기만 한 턴(HA-27) — 검토자의 고침이 조회 결과 원문과 어긋나 넣지 않았거나 검토자가 짚기만 했다. 본문은 초안 그대로다
    const list = flags.length ? flags : fixes;
    return (
      <details className="msg-check warn">
        <summary>검증에서 {list.length ? `${list.length}곳을` : '답을'} 짚었습니다 — 답은 고치지 않았습니다{secs(check)}</summary>
        {list.length > 0 && <ul>{list.map((f, i) => <li key={i}>{f}</li>)}</ul>}
        <p>{check.reason || '조회 결과 원문과 대조해 고치지 않고 짚기만 했습니다.'}</p>
      </details>
    );
  }
  // 검증 못 함 — 본문이 초안이라 고친 점도 짚은 곳도 반영하지 않았다. 한 목록으로 보인다(같은 고침이 두 머리 아래 두 번 서지 않게).
  const unapplied = mergeUnapplied(fixes, flags);
  return (
    <details className="msg-check warn">
      <summary>검증하지 못해 초안을 그대로 보였습니다{secs(check)}</summary>
      <p>{check.reason || '까닭을 받지 못했습니다.'}</p>
      {unapplied.length > 0 && (
        <>
          <p>검토자가 짚은 곳(반영하지 않음)</p>
          <ul>{unapplied.map((f, i) => <li key={i}>{f}</li>)}</ul>
        </>
      )}
    </details>
  );
}

/** 고친 점(fixes)과 짚은 곳(flags)을 한 목록으로. 관문이 짚은 쌍은 flags 에 '<고친 점> — 반영 안 함: 까닭' 으로 또 온다(에이전트 서버
 *  _sc_judge_gated 의 suspect) — 그 고친 점 자리에 까닭이 붙은 줄을 한 번만 두고, 나머지 짚은 곳(검토자의 [짚은 점])은 뒤에 둔다. */
function mergeUnapplied(fixes: string[], flags: string[]): string[] {
  const used = new Set<number>();
  const out = fixes.map((f) => {
    const j = flags.findIndex((g, k) => !used.has(k) && g.startsWith(f));
    if (j < 0) return f;
    used.add(j);
    return flags[j];
  });
  return [...out, ...flags.filter((_, k) => !used.has(k))];
}

/** 짚은 곳(반영하지 않음) — 고친 답의 고친 곳 아래에 따로 붙는다(HA-27 flags). 검증 못 한 답은 mergeUnapplied 가 고친 점과 한 목록으로 보인다. */
function FlagList({ flags }: { flags: string[] }) {
  return (
    <>
      <p>짚은 곳(반영하지 않음)</p>
      <ul>{flags.map((f, i) => <li key={i}>{f}</li>)}</ul>
    </>
  );
}

/** 고칠 것이 없었거나 건너뛴 턴 — 모델 표시 옆에 조용히. */
function CheckBadge({ check }: { check: SelfCheck }) {
  if (check.status === 'ok') {
    return <span className="msg-model" title="답을 질문 · 조회 결과 · 수치와 대조했고 고칠 곳이 없었습니다">검증 ✓{secs(check)}</span>;
  }
  if (check.status === 'skipped') {
    return <span className="msg-model" title={check.reason || '근거도 수치도 없는 짧은 답'}>검증 생략</span>;
  }
  return null;
}

export function MessageList({ messages }: { messages: Message[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  // Auto-scroll only when the user is already near the bottom, so streaming tokens don't
  // yank the view down while they're scrolled up reading earlier messages.
  const stickRef = useRef(true);
  const [stuck, setStuck] = useState(true);

  const onScroll = () => {
    const el = bodyRef.current;
    if (!el) return;
    const near = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    stickRef.current = near;
    setStuck(near);
  };

  useEffect(() => {
    if (stickRef.current) endRef.current?.scrollIntoView({ block: 'end' });
  }, [messages]);

  const jumpToEnd = () => {
    stickRef.current = true;
    setStuck(true);
    endRef.current?.scrollIntoView({ block: 'end', behavior: 'smooth' });
  };

  // 확인 카드는 바로 다음 말 하나로만 답한다 — 뒤에 무엇이든 붙었으면 단추를 잠근다(confirm.ts — 서버의 답 판정과 같은 조건)
  const now = Date.now();

  return (
    // 메시지 안의 <a download>(발표자료 파일 등)는 PC 폴더가 열려 있으면 그 폴더로 받는다(docs/local-workspace LW-11) — 입력창(PC 도우미 받기)은 밖이다
    <div className="msg-wrap" onClickCapture={interceptFolderDownload}>
      <div className="chat-body" ref={bodyRef} onScroll={onScroll}>
        <div className="chat-col">
          {messages.length === 0 && (
            <div className="msg assistant">
              <div className="msg-content">
                <TextBlock text="무엇을 도와드릴까요?" />
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <Row key={m.id} msg={m} card={m.confirm ? confirmState(messages, i, now) : undefined} />
          ))}
          <div ref={endRef} />
        </div>
      </div>
      {!stuck && (
        <button type="button" className="msg-jump" onClick={jumpToEnd} aria-label="맨 아래로 이동">
          <IconArrowDown width={15} height={15} />
        </button>
      )}
    </div>
  );
}
