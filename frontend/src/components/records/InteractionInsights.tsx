// 상호작용 기록의 활용 탭들 — 집계 · 실패 지도 · 지식 후보 · 내보내기 · 용량(가공층만 · 가린 것만, docs/interaction-data M6 · M7)
import { type ReactNode, useCallback, useEffect, useState } from 'react';
import { ErrorBanner } from '../common/ErrorBanner';
import {
  SIGNAL_LABEL,
  SURFACE_LABEL,
  addKnowledge,
  decideKnowledge,
  downloadExport,
  fetchAggregate,
  fetchCapacity,
  fetchFailureMap,
  fetchFailureRequest,
  listKnowledge,
  sendKnowledge,
  type Aggregate,
  type CapacityTrend,
  type FailureMap,
  type KnowledgeCandidate,
} from '../../api/interactions.api';

const errText = (e: unknown, fb: string) => (e instanceof Error ? e.message : fb);
const when = (ts: number | null) => (ts ? new Date(ts * 1000).toLocaleString() : '—');

function bytes(n: number | null | undefined): string {
  if (n === null || n === undefined) return '—';
  const u = ['B', 'KB', 'MB', 'GB', 'TB'];
  let v = n;
  let i = 0;
  while (v >= 1024 && i < u.length - 1) {
    v /= 1024;
    i += 1;
  }
  return `${v.toFixed(i ? 1 : 0)} ${u[i]}`;
}

function Days({
  value,
  onChange,
  id,
}: {
  value: number;
  onChange: (d: number) => void;
  id: string;
}) {
  return (
    <select
      id={id}
      value={value}
      onChange={(e) => onChange(Number(e.target.value))}
      aria-label="기간"
    >
      {[7, 30, 90, 365].map((d) => (
        <option key={d} value={d}>
          최근 {d}일
        </option>
      ))}
    </select>
  );
}

/** 이름 → 수 표 하나(많은 것부터) */
function CountTable({
  title,
  rows,
  label,
}: {
  title: string;
  rows: [string, number][];
  label?: (k: string) => string;
}) {
  return (
    <section className="adm-sec">
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p className="adm-hint">없음</p>
      ) : (
        <div className="adm-table-wrap">
          <table className="adm-table">
            <tbody>
              {rows.map(([k, n]) => (
                <tr key={k}>
                  <td>{label ? label(k) : k}</td>
                  <td className="adm-num">{n.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function useLoad<T>(
  load: () => Promise<T>,
  deps: unknown[],
): { data: T | null; error: string | null; reload: () => void } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    setError(null);
    load()
      .then((d) => live && setData(d))
      .catch((e: unknown) => live && setError(errText(e, '불러오지 못했습니다')));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, n]);
  return { data, error, reload: useCallback(() => setN((x) => x + 1), []) };
}

// ── 집계 ────────────────────────────────────────────────────────────────────────
export function AggregatePanel() {
  const [days, setDays] = useState(30);
  const { data, error } = useLoad<Aggregate>(() => fetchAggregate(days), [days]);
  return (
    <>
      <div className="adm-filter">
        <Days id="ix-ag-days" value={days} onChange={setDays} />
        <span className="adm-hint">
          가공층(가린 사본)만 셉니다 — 원문은 읽지 않습니다. 사람은 가명으로만, 소속은 5명 이상인
          것만 이름을 보입니다.
        </span>
      </div>
      {error && <ErrorBanner message={error} />}
      {data && (
        <>
          <p className="adm-meta">
            {data.since} 부터 · 사건 {data.events.toLocaleString()} · 사람{' '}
            {data.people.toLocaleString()} · 요지 · 의도를 채운 줄{' '}
            {data.llm_filled.toLocaleString()}
          </p>
          {data.events === 0 && (
            <p className="adm-hint">
              가공층이 비었습니다 — 가공층 밤 배치(INTERACTIONS_PROCESS_S)를 켠 박스에서 쌓입니다.
            </p>
          )}
          <CountTable
            title="결과 신호"
            rows={Object.entries(data.by_signal)}
            label={(k) => SIGNAL_LABEL[k] ?? k}
          />
          <CountTable
            title="어디서"
            rows={Object.entries(data.by_surface)}
            label={(k) => SURFACE_LABEL[k] ?? k}
          />
          <CountTable title="앱" rows={Object.entries(data.by_app)} />
          <CountTable title="의도" rows={Object.entries(data.by_intent)} />
          <CountTable
            title="주제(상위)"
            rows={data.topics.map((t) => [`${t.topic} · ${t.people}명`, t.events])}
          />
          <CountTable
            title="수요 지도 — 답할 도구를 못 찾은 주제"
            rows={data.demand.map((t) => [t.topic, t.not_found])}
          />
          <CountTable
            title={`소속(${data.k_min}명 이상)`}
            rows={data.affiliations.map((a) => [`${a.affiliation} · ${a.people}명`, a.events])}
          />
          {data.affiliations_hidden_events > 0 && (
            <p className="adm-hint">
              5명 미만인 소속의 사건 {data.affiliations_hidden_events.toLocaleString()}개는
              숨겼습니다.
            </p>
          )}
        </>
      )}
    </>
  );
}

// ── 실패 지도 ───────────────────────────────────────────────────────────────────
export function FailurePanel({ analyst }: { analyst: boolean }) {
  const [days, setDays] = useState(30);
  const { data, error } = useLoad<FailureMap>(() => fetchFailureMap(days), [days]);
  const [draft, setDraft] = useState<{ app: string; text: string } | null>(null);
  const [err2, setErr2] = useState<string | null>(null);
  const open = (app: string) => {
    setErr2(null);
    fetchFailureRequest(app, days)
      .then((text) => setDraft({ app, text }))
      .catch((e: unknown) => setErr2(errText(e, '요청서 초안을 만들지 못했습니다')));
  };
  return (
    <>
      <div className="adm-filter">
        <Days id="ix-fm-days" value={days} onChange={setDays} />
        <span className="adm-hint">
          앱마다 실패 신호의 수입니다. 요청서 초안은 가린 사례 앞부분이 실려 분석가만 만들고, 만들
          때 감사 기록이 남습니다.
        </span>
      </div>
      {(error || err2) && <ErrorBanner message={(error || err2) as string} />}
      {data && (
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead>
              <tr>
                <th>앱</th>
                <th>사건</th>
                <th>실패</th>
                <th>비율</th>
                <th>신호</th>
                {analyst && <th />}
              </tr>
            </thead>
            <tbody>
              {data.apps.map((a) => (
                <tr key={a.app}>
                  <td>{a.app}</td>
                  <td className="adm-num">{a.total.toLocaleString()}</td>
                  <td className="adm-num">{a.failures.toLocaleString()}</td>
                  <td className="adm-num">{(a.rate * 100).toFixed(1)}%</td>
                  <td className="adm-muted-cell">
                    {Object.entries(a.signals)
                      .filter(([k, n]) => n && k !== 'ok')
                      .map(([k, n]) => `${SIGNAL_LABEL[k] ?? k} ${n}`)
                      .join(' · ') || '—'}
                  </td>
                  {analyst && (
                    <td>
                      {a.failures > 0 && (
                        <button type="button" className="btn-secondary" onClick={() => open(a.app)}>
                          요청서 초안
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          {data.apps.length === 0 && <p className="adm-hint">가공층이 비었습니다.</p>}
        </div>
      )}
      {draft && (
        <section className="adm-sec">
          <h3>{draft.app} — 요청서 초안(사람이 다듬어 그 앱 세션에 보낸다)</h3>
          <textarea
            className="ix-draft"
            readOnly
            value={draft.text}
            rows={18}
            aria-label="요청서 초안"
          />
          <div className="adm-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => void navigator.clipboard?.writeText(draft.text)}
            >
              복사
            </button>
            <button type="button" className="btn-secondary" onClick={() => setDraft(null)}>
              닫기
            </button>
          </div>
        </section>
      )}
    </>
  );
}

// ── 지식 후보 ───────────────────────────────────────────────────────────────────
const STATE_LABEL: Record<KnowledgeCandidate['state'], string> = {
  proposed: '승인 대기',
  approved: '승인 — 아직 안 보냄',
  rejected: '반려',
  sent: 'AI 데이터 허브로 보냄',
  send_failed: '보내기 실패',
};

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="ix-field">
      <span>{label}</span>
      {children}
    </label>
  );
}

export function KnowledgePanel({
  analyst,
  approver,
  me,
}: {
  analyst: boolean;
  approver: boolean;
  me: string;
}) {
  const [state, setState] = useState('');
  const { data, error, reload } = useLoad(() => listKnowledge(state), [state]);
  const [msg, setMsg] = useState<string | null>(null);
  const [err2, setErr2] = useState<string | null>(null);
  const [f, setF] = useState({
    title: '',
    question: '',
    answer: '',
    event_ids: '',
    agent_key: '',
    note: '',
  });
  const act = (p: Promise<{ state: string; why?: string }>, ok: string) => {
    setErr2(null);
    p.then((r) => {
      setMsg(r.why ? `${ok} — ${r.why}` : ok);
      reload();
    }).catch((e: unknown) => setErr2(errText(e, '하지 못했습니다')));
  };
  const submit = () => {
    const ids = f.event_ids
      .split(/[\s,]+/)
      .map((x) => x.trim())
      .filter(Boolean);
    act(
      addKnowledge({
        ...f,
        event_ids: ids,
        agent_key: f.agent_key || undefined,
        note: f.note || undefined,
      }).then((r) => {
        setF({ title: '', question: '', answer: '', event_ids: '', agent_key: '', note: '' });
        return { state: 'proposed', why: `근거 사건 ${r.sources}개` };
      }),
      '후보를 올렸습니다',
    );
  };
  return (
    <>
      <p className="adm-hint">
        분석가가 되풀이되는 질문과 좋은 답을 후보로 올리고, 다른 승인자가 승인해야 AI 데이터 허브로
        가 다른 사람의 근거가 됩니다. 글은 서버가 비밀 · 개인정보를 한 번 더 가립니다. 올린 사람은
        자기 후보를 승인하지 못합니다.
      </p>
      {data && !data.send_ready && (
        <p className="adm-note">
          이 박스는 AI 데이터 허브 키(INTERACTIONS_AIDH_API_KEY)가 없어 승인해도 보내지 않고 「승인
          — 아직 안 보냄」 으로 둡니다.
        </p>
      )}
      {(error || err2) && <ErrorBanner message={(error || err2) as string} />}
      {msg && <p className="adm-meta">{msg}</p>}
      {analyst && (
        <section className="adm-sec">
          <h3>후보 올리기</h3>
          <div className="ix-form">
            <Field label="제목">
              <input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
            </Field>
            <Field label="질문">
              <textarea
                rows={3}
                value={f.question}
                onChange={(e) => setF({ ...f, question: e.target.value })}
              />
            </Field>
            <Field label="답">
              <textarea
                rows={5}
                value={f.answer}
                onChange={(e) => setF({ ...f, answer: e.target.value })}
              />
            </Field>
            <Field label="근거 사건 id(쉼표 · 빈칸)">
              <input
                value={f.event_ids}
                onChange={(e) => setF({ ...f, event_ids: e.target.value })}
              />
            </Field>
            <Field label="전문가 키(선택)">
              <input
                value={f.agent_key}
                onChange={(e) => setF({ ...f, agent_key: e.target.value })}
              />
            </Field>
            <Field label="메모(선택)">
              <input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} />
            </Field>
            <div className="adm-actions">
              <button
                type="button"
                className="btn-primary"
                disabled={!f.title || !f.question || !f.answer}
                onClick={submit}
              >
                올리기
              </button>
            </div>
          </div>
        </section>
      )}
      <div className="adm-filter">
        <select
          id="ix-kn-state"
          value={state}
          onChange={(e) => setState(e.target.value)}
          aria-label="상태"
        >
          <option value="">전부</option>
          {Object.entries(STATE_LABEL).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      {data?.items.length === 0 && <p className="adm-hint">후보가 없습니다.</p>}
      <ul className="adm-reqs">
        {data?.items.map((c) => (
          <li key={c.id}>
            <b>{c.title}</b>{' '}
            <span className="adm-muted">
              · {STATE_LABEL[c.state]} · {c.proposed_by} · {when(c.created)}
            </span>
            {c.source_erased && (
              <span className="adm-err">
                {' '}
                · 근거를 본인이 지웠습니다(이미 보낸 기록은 AI 데이터 허브에서 사람이 거둡니다)
              </span>
            )}
            <div className="rec-block">
              <h4>질문</h4>
              <pre>{c.question}</pre>
              <h4>답</h4>
              <pre>{c.answer}</pre>
            </div>
            <p className="adm-muted">
              근거 {c.event_ids.length}개{c.agent_key ? ` · 전문가 ${c.agent_key}` : ''}
              {c.decided_by ? ` · 정한 사람 ${c.decided_by}(${when(c.decided_at)})` : ''}
              {c.aidh_record ? ` · 기록 ${c.aidh_record.id}` : ''}
              {c.send_error ? ` · 실패 ${c.send_error}` : ''}
            </p>
            {approver && (
              <div className="adm-actions">
                {c.state === 'proposed' && c.proposed_by !== me && (
                  <>
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => act(decideKnowledge(c.id, 'approve'), '승인했습니다')}
                    >
                      승인
                    </button>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => act(decideKnowledge(c.id, 'reject'), '반려했습니다')}
                    >
                      반려
                    </button>
                  </>
                )}
                {(c.state === 'approved' || c.state === 'send_failed') && (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => act(sendKnowledge(c.id), '보냈습니다')}
                  >
                    AI 데이터 허브로 보내기
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

// ── 내보내기 ────────────────────────────────────────────────────────────────────
export function ExportPanel() {
  const [days, setDays] = useState(30);
  const [surface, setSurface] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = (kind: 'search-pairs' | 'replay') => {
    setError(null);
    downloadExport(kind, kind === 'replay' ? { days, surface } : { days })
      .then((n) => setMsg(`${n.toLocaleString()}줄을 내려받았습니다 — 감사 기록에 남았습니다.`))
      .catch((e: unknown) => setError(errText(e, '내보내지 못했습니다')));
  };
  return (
    <>
      <p className="adm-hint">
        가린 글만 냅니다. 받은 파일은 이 박스 안에서만 씁니다 — 도구 검색 정답 후보는 사람이 검토해
        관리 › 도구 검색 검토로 정답을 올리고, 재생 질문은 에이전트 서버 tools/delib_ab.py
        --questions 가 읽습니다.
      </p>
      {error && <ErrorBanner message={error} />}
      {msg && <p className="adm-meta">{msg}</p>}
      <div className="adm-filter">
        <Days id="ix-ex-days" value={days} onChange={setDays} />
        <button type="button" className="btn-secondary" onClick={() => run('search-pairs')}>
          도구 검색 정답 후보(JSONL)
        </button>
        <select
          id="ix-ex-surface"
          value={surface}
          onChange={(e) => setSurface(e.target.value)}
          aria-label="재생 질문 겉면"
        >
          <option value="">심의 · 띵킹 · 웹 챗</option>
          {['web_delib', 'think', 'web_chat'].map((k) => (
            <option key={k} value={k}>
              {SURFACE_LABEL[k]}
            </option>
          ))}
        </select>
        <button type="button" className="btn-secondary" onClick={() => run('replay')}>
          A/B 재생 질문(글)
        </button>
      </div>
    </>
  );
}

// ── 용량 ────────────────────────────────────────────────────────────────────────
export function CapacityPanel() {
  const { data, error } = useLoad<CapacityTrend>(() => fetchCapacity(30), []);
  const now = data?.now;
  return (
    <>
      {error && <ErrorBanner message={error} />}
      {now && (
        <p className="adm-meta">
          원장 {bytes(now.db_bytes)} · WAL {bytes(now.wal_bytes)} · 디스크 남은 자리{' '}
          {bytes(now.disk_free)} / {bytes(now.disk_total)} · 문턱{' '}
          {now.min_free_gb ? `${now.min_free_gb} GB` : '보지 않음'}
          {data?.growth_per_day !== null &&
            data?.growth_per_day !== undefined &&
            ` · 하루 평균 ${bytes(data.growth_per_day)} 증가`}
          {data?.days_to_full ? ` · 이대로면 약 ${data.days_to_full}일 뒤 디스크가 찬다` : ''}
        </p>
      )}
      {data && data.rows.length === 0 && (
        <p className="adm-hint">아직 날마다 남긴 줄이 없습니다 — 수집기가 하루 한 번 남깁니다.</p>
      )}
      {data && data.rows.length > 0 && (
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead>
              <tr>
                <th>날(KST)</th>
                <th>원장</th>
                <th>사건</th>
                <th>가공본</th>
                <th>임베딩</th>
                <th>디스크 남음</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map((r) => (
                <tr key={r.day}>
                  <td className="adm-nowrap">{r.day}</td>
                  <td className="adm-num">{bytes(r.db_bytes + r.wal_bytes)}</td>
                  <td className="adm-num">{r.events.toLocaleString()}</td>
                  <td className="adm-num">{r.processed.toLocaleString()}</td>
                  <td className="adm-num">{r.vectors.toLocaleString()}</td>
                  <td className="adm-num">{bytes(r.disk_free)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
