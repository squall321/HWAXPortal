// 폴더 쓰기 · 받기 · 올리기 허락 카드 — 에이전트가 부른 local_write · local_download · local_upload 한 건마다 경로 · 새 파일/덮어씀 · 크기 · 글이면 앞 40줄을 보이고 사람이 허용 · 거절한다(docs/local-workspace §2.2)
import { useEffect, useState } from 'react';
import { approveLocal, humanSize, settleApproval, type Approval } from './localFolder';
import { useFolder } from './LocalFolderBar';

/** 이 답(msgId)에 걸린 카드들 — 카드는 이 탭의 메모리에만 있다(서버 사본 · 저장소에 남지 않는다). 답이 끝나면 거둔다(ChatContext onDone). */
export function LocalWriteCards({ msgId }: { msgId: string }) {
  const f = useFolder();
  const mine = f.approvals.filter((a) => a.msgId === msgId);
  if (!mine.length) return null;
  return (
    <>
      {mine.map((a) => (
        <LocalWriteCard key={a.id} a={a} folder={f.name} />
      ))}
    </>
  );
}

function LocalWriteCard({ a, folder }: { a: Approval; folder: string }) {
  const [now, setNow] = useState(() => Date.now());
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);
  const left = Math.max(0, Math.ceil((a.deadline - now) / 1000));
  const what = a.kind === 'write' ? '폴더에 쓰기' : a.kind === 'download' ? '폴더로 받기' : '포털로 올리기';
  const upload = a.kind === 'upload';
  const facts = [
    ...(upload ? ['원본이 포털에 올라가 입력창의 올리기 카드에 붙습니다'] : [a.isNew ? '새 파일' : '덮어씀']),
    a.bytes !== undefined ? humanSize(a.bytes) : '크기는 받은 뒤에 압니다',
    ...(a.chars !== undefined ? [`${a.chars.toLocaleString()}자`] : []),
    ...(a.ctype ? [a.ctype] : []),
    ...(a.source ? [`받을 곳 ${a.source}`] : []),
  ];
  return (
    <div className={`lf-card${a.isNew || upload ? '' : ' is-overwrite'}`} role="group" aria-label={`${what} — 허락이 필요합니다`}>
      <div className="lf-card-head">
        <b>{what}</b>
        <code className="lf-card-path">
          {folder}/{a.path}
        </code>
      </div>
      {!a.isNew && !upload && (
        <p className="lf-card-warn" role="alert">
          ⚠ 같은 이름의 파일이 있습니다 — 허용하면 덮어씁니다
        </p>
      )}
      <div className="lf-card-facts">{facts.join(' · ')}</div>
      {a.preview !== undefined && (
        <pre className="lf-card-preview" aria-label="앞 40줄">
          {a.preview}
          {a.previewMore ? '\n…' : ''}
        </pre>
      )}
      <div className="msg-confirm">
        <button
          type="button"
          className="btn-primary"
          disabled={busy}
          onClick={() => {
            setBusy(true);
            void approveLocal(a.id);
          }}
        >
          허용
        </button>
        <button type="button" className="btn-secondary" disabled={busy} onClick={() => settleApproval(a.id, false, '사람이 거절했다')}>
          거절
        </button>
        <span className="msg-confirm-note">{left}초 뒤 저절로 거절</span>
      </div>
    </div>
  );
}
