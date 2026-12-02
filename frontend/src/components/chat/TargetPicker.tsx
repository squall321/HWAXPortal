// 입력창 도구 줄의 「대상」 알약 — 이 대화의 리스크 과제 · 보드 판 · 넷을 고정한다(docs/request-1125 WD-10 (가))
import { useEffect, useMemo, useState } from 'react';
import { listRiskProjects, resolveTarget, type RiskProjectRow } from '../../api/chatTarget.api';
import { useChat } from '../../state/ChatContext';
import type { ChatTargetWire } from '../../types/chat';
import { Modal } from '../ui/Modal';
import { IconTarget } from './icons';

// 리스크 앱 과제 역할 낱말 → 화면 글(모르는 낱말은 그대로)
const ROLE: Record<string, string> = { owner: '주인', editor: '편집자', viewer: '보기' };

const HELP =
  '이 대화의 리스크 과제 · 보드 판 · 넷을 고정합니다. 고정하면 모델이 도구를 부를 때 이 값을 쓰고, 질문이 다른 대상을 가리키면 먼저 묻습니다. ' +
  '도구 권한 · 확인 카드는 그대로입니다.';

/** 고정한 대상의 한 줄 — 알약 title · 대화 상자 요약이 같이 쓴다. */
function targetLines(t: ChatTargetWire): [string, string][] {
  const rows: [string, string | undefined][] = [
    ['과제', [t.code, t.name].filter(Boolean).join(' ') || t.risk_project_id],
    ['단계', t.stage],
    ['전작 과제', t.predecessor_project_id],
    ['ECAD 보드', t.ecad_job_id && [t.ecad_name || t.ecad_job_id, t.ecad_revision && `판 ${t.ecad_revision}`].filter(Boolean).join(' · ')],
    ['MCAD', t.mcad_project_id && `StepForge ${t.mcad_project_id}`],
    ['해석 모델', (t.dyna_session_id || t.dyna_file_id) &&
      ['DynaForge', t.dyna_session_id && `세션 ${t.dyna_session_id}`, t.dyna_file_id && `파일 ${t.dyna_file_id}`].filter(Boolean).join(' ')],
    ['비교 스냅숏', t.base_snapshot_id && t.target_snapshot_id ? `${t.base_snapshot_id} → ${t.target_snapshot_id}` : undefined],
    ['넷', t.net],
  ];
  return rows.filter((r): r is [string, string] => Boolean(r[1]));
}

export function TargetPicker() {
  const { chatTarget, setChatTarget } = useChat();
  const [open, setOpen] = useState(false);
  const label = chatTarget ? chatTarget.code || chatTarget.name || '과제' : '대상';
  const title = chatTarget
    ? `대화 대상 — ${targetLines(chatTarget).map(([k, v]) => `${k} ${v}`).join(' · ')}. 눌러서 바꾸기`
    : HELP;
  return (
    <div className="tool-wrap tool-target">
      <button type="button" className={`tool-pill${chatTarget ? ' is-on' : ''}`} onClick={() => setOpen(true)} title={title}>
        <IconTarget width={15} height={15} />
        <span className="tool-pill-text">{label}{chatTarget?.net ? ` · ${chatTarget.net}` : ''}</span>
      </button>
      {chatTarget && (
        <button type="button" className="tool-x" onClick={() => setChatTarget(null)} aria-label="대화 대상 해제" title="대화 대상 해제">
          ×
        </button>
      )}
      {open && (
        <TargetDialog
          current={chatTarget}
          onPick={(t) => {
            setChatTarget(t);
            setOpen(false);
          }}
          onClose={() => setOpen(false)}
        />
      )}
    </div>
  );
}

function TargetDialog({ current, onPick, onClose }: {
  current: ChatTargetWire | null;
  onPick: (t: ChatTargetWire) => void;
  onClose: () => void;
}) {
  const [rows, setRows] = useState<RiskProjectRow[] | null>(null);
  const [truncated, setTruncated] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [q, setQ] = useState('');
  const [picked, setPicked] = useState<ChatTargetWire | null>(current);
  const [net, setNet] = useState(current?.net ?? '');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    listRiskProjects()
      .then((r) => {
        if (!live) return;
        setRows(r.rows);
        setTruncated(r.truncated);
      })
      .catch((e: Error) => live && setErr(e.message));
    return () => {
      live = false;
    };
  }, []);

  const shown = useMemo(() => {
    const k = q.trim().toLowerCase();
    if (!rows || !k) return rows ?? [];
    return rows.filter((r) => [r.code, r.name, r.id].some((x) => (x ?? '').toLowerCase().includes(k)));
  }, [rows, q]);

  const choose = async (id: string) => {
    setBusy(true);
    try {
      const r = await resolveTarget(id);
      setPicked(r.target);
      setErr(null);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const pin = () => {
    if (!picked) return;
    const n = net.trim().slice(0, 120);
    onPick({ ...picked, net: n || undefined });
  };

  return (
    <Modal onClose={onClose} label="대화 대상">
      <div className="pp-backdrop" onClick={onClose}>
        <div className="pp-card tg-card" onClick={(e) => e.stopPropagation()}>
          <div className="pp-head">
            <span className="pp-title">대화 대상</span>
            <button type="button" className="pp-x" onClick={onClose} aria-label="닫기">×</button>
          </div>
          <p className="pp-hint">{HELP}</p>
          {err && <p className="sp-warn" role="alert">{err}</p>}
          {picked ? (
            <div className="tg-picked">
              <dl className="tg-facts">
                {targetLines({ ...picked, net: undefined }).map(([k, v]) => (
                  <div key={k} className="tg-fact">
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              {!picked.ecad_job_id && <p className="pp-hint">이 과제에는 ECAD 보드가 붙어 있지 않습니다 — 리스크 앱에서 보드를 붙이면 판까지 고정됩니다.</p>}
              <label className="tg-net">
                <span>넷(선택)</span>
                <input
                  id="chat-target-net"
                  className="pp-search"
                  value={net}
                  maxLength={120}
                  placeholder="예 — 전원 넷 이름"
                  onChange={(e) => setNet(e.target.value)}
                />
              </label>
              <div className="tm-actions">
                <button type="button" className="pp-clear tm-submit" onClick={pin}>이 대상으로 고정</button>
                <button type="button" className="pp-clear" onClick={() => setPicked(null)}>다른 과제 고르기</button>
              </div>
            </div>
          ) : (
            <>
              <input
                id="chat-target-search"
                className="pp-search"
                value={q}
                placeholder="과제 코드 · 이름으로 거르기"
                onChange={(e) => setQ(e.target.value)}
              />
              <div className="pp-body">
                {!rows && !err && <p className="pp-empty">내 리스크 과제를 불러오는 중…</p>}
                {rows && rows.length === 0 && <p className="pp-empty">볼 수 있는 리스크 과제가 없습니다.</p>}
                {rows && rows.length > 0 && shown.length === 0 && <p className="pp-empty">맞는 과제가 없습니다.</p>}
                {shown.length > 0 && (
                  <ul className="pp-list">
                    {shown.map((r) => (
                      <li key={r.id}>
                        <button type="button" className={`pp-row${current?.risk_project_id === r.id ? ' is-on' : ''}`}
                                disabled={busy} onClick={() => void choose(r.id)}>
                          <span className="pp-row-body">
                            <span className="pp-row-name">{[r.code, r.name].filter(Boolean).join(' ') || r.id}</span>
                            <span className="pp-row-sub">{[r.stage, r.my_role && `내 역할 ${ROLE[r.my_role] ?? r.my_role}`].filter(Boolean).join(' · ')}</span>
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {truncated && <p className="pp-hint">과제가 많아 앞의 200개만 보입니다.</p>}
              </div>
            </>
          )}
        </div>
      </div>
    </Modal>
  );
}
