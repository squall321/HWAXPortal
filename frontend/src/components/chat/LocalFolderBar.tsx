// 입력창의 「내 PC 폴더」 — 도구 줄의 폴더 열기 · 최근 폴더 알약과 열린 폴더 막대(이름 · 쓰기 허용 · 폴더 파일 올리기 · 닫기 · Claude 알림 · 저장 알림)(docs/local-workspace §2.4)
import { useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { claudePick } from './claudePick';
import { IconFolder } from './icons';
import {
  clearNotice,
  closeFolder,
  errText,
  folderSnap,
  initLocalFolder,
  listFolderFiles,
  openFolder,
  pickerBlocked,
  readFolderFile,
  reopenRecent,
  setWrite,
  subscribeFolder,
} from './localFolder';

/** 폴더 상태(이 탭) — 막대 · 알약 · 허락 카드가 같이 본다. */
export function useFolder() {
  return useSyncExternalStore(subscribeFolder, folderSnap);
}

const OPEN_HELP = 'PC 폴더를 열면 챗이 그 폴더를 훑고 · 읽고 · 찾습니다. 쓰기 · 받기는 막대의 「쓰기 허용」을 켜고 한 건마다 허락해야 합니다.';
// 폴더 파일 고르기 목록에 한 번에 그리는 줄 — 파일이 아주 많은 폴더에서 화면이 멈추지 않게(파일 수 · 크기 상한이 아니다 — 찾기 칸으로 좁힌다)
const SHOW_ROWS = 300;
const NOTICE_MS = 10_000;

/** 도구 줄 — 폴더가 닫혀 있을 때 「폴더 열기」(지원하지 않는 브라우저는 까닭과 함께 잠금)와 「최근 폴더 다시 열기」. 열린 뒤에는 막대가 맡는다. */
export function LocalFolderPill() {
  const f = useFolder();
  useEffect(() => {
    initLocalFolder();
  }, []);
  if (f.enabled !== true || f.open) return null;
  const blocked = pickerBlocked();
  return (
    <>
      <span className="lf-pill-wrap" title={blocked ? `폴더 열기 — ${blocked}` : OPEN_HELP}>
        <button
          type="button"
          className="tool-pill"
          disabled={Boolean(blocked)}
          aria-label={blocked ? `폴더 열기 — ${blocked}` : '폴더 열기'}
          onClick={() => void openFolder()}
        >
          <IconFolder width={15} height={15} />
          폴더 열기
        </button>
      </span>
      {!blocked && f.recent && (
        <button
          type="button"
          className="tool-pill lf-recent"
          title={`최근 폴더 다시 열기 — ${f.recent}(권한을 다시 묻습니다)`}
          aria-label={`최근 폴더 다시 열기 (${f.recent})`}
          onClick={() => void reopenRecent()}
        >
          <span className="tool-pill-text">↺ {f.recent}</span>
        </button>
      )}
    </>
  );
}

/** 열린 폴더 막대 — 입력창 위. 닫혀 있으면 알림(저장한 곳 · 실패 까닭)만 잠깐 보인다. onUpload 는 끌어 놓기와 같은 올리기 길이다. */
export function LocalFolderBar({ onUpload, canUpload }: { onUpload: (files: File[]) => void; canUpload: boolean }) {
  const f = useFolder();
  const [picking, setPicking] = useState(false);
  useEffect(() => {
    if (!f.notice) return;
    const t = window.setTimeout(clearNotice, Math.max(0, f.notice.at + NOTICE_MS - Date.now()));
    return () => window.clearTimeout(t);
  }, [f.notice]);
  useEffect(() => {
    if (!f.open) setPicking(false);
  }, [f.open]);
  if (f.enabled !== true) return null;
  const notice = f.notice && (
    <div className={`lf-notice${f.notice.warn ? ' is-warn' : ''}`} role="status">
      {f.notice.warn ? '⚠ ' : ''}
      {f.notice.text}
    </div>
  );
  if (!f.open) return notice || null;
  // 웹 챗 Claude 대상이면(입력창의 Claude 칸이 목록을 받은 사람) 폴더 글도 그 사외 API 로 간다 — 숨기지 않는다
  const claude = claudePick() !== null;
  return (
    <div className="lf-wrap">
      <div className="lf-bar" role="group" aria-label="열린 PC 폴더">
        <span className="lf-name" title={`열린 PC 폴더 — ${f.name}. 챗이 이 폴더 안에서만 훑고 · 읽고 · 찾습니다`}>
          <IconFolder width={14} height={14} />
          <span className="lf-name-text">{f.name}</span>
        </span>
        <label className="lf-write" title="켜면 챗이 이 폴더에 쓰고 받을 수 있습니다 — 한 건마다 화면에서 허락해야 씁니다">
          <input type="checkbox" checked={f.write} onChange={(e) => void setWrite(e.target.checked)} />
          쓰기 허용
        </label>
        {canUpload && (
          <button type="button" className="lf-btn" aria-expanded={picking} onClick={() => setPicking((p) => !p)}>
            폴더 파일 올리기
          </button>
        )}
        <span className="lf-gap" />
        <button type="button" className="composer-pin-x lf-x" onClick={closeFolder} aria-label="폴더 닫기" title="폴더 닫기">
          ×
        </button>
      </div>
      {claude && <p className="lf-claude">폴더에서 읽은 글도 Claude(사외)로 갑니다</p>}
      {picking && (
        <FolderFilePicker
          onClose={() => setPicking(false)}
          onPick={(fs) => {
            setPicking(false);
            onUpload(fs);
          }}
        />
      )}
      {notice}
    </div>
  );
}

/** 폴더 파일 고르기 — 목록(찾기 칸)에서 고른 파일을 끌어 놓기 · ‘+’ 와 같은 올리기 흐름에 싣는다(LW-12). */
function FolderFilePicker({ onPick, onClose }: { onPick: (files: File[]) => void; onClose: () => void }) {
  const [files, setFiles] = useState<string[] | null>(null);
  const [err, setErr] = useState('');
  const [q, setQ] = useState('');
  const [sel, setSel] = useState<Set<string>>(() => new Set());
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    listFolderFiles()
      .then((v) => live && setFiles(v))
      .catch((e) => {
        if (live) {
          setErr(errText(e));
          setFiles([]);
        }
      });
    return () => {
      live = false;
    };
  }, []);
  const shown = useMemo(() => {
    const n = q.trim().toLowerCase();
    return (files ?? []).filter((p) => !n || p.toLowerCase().includes(n));
  }, [files, q]);
  const toggle = (p: string) =>
    setSel((s) => {
      const next = new Set(s);
      if (next.has(p)) next.delete(p);
      else next.add(p);
      return next;
    });
  const go = async () => {
    setBusy(true);
    setErr('');
    try {
      onPick(await Promise.all([...sel].map(readFolderFile)));
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="lf-pick" role="group" aria-label="폴더 파일 올리기">
      <div className="lf-pick-head">
        <b>폴더 파일 올리기</b>
        <input
          type="search"
          className="lf-pick-q"
          placeholder="찾기 — 이름 · 경로"
          aria-label="폴더 파일 찾기"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          autoFocus
        />
        <button type="button" className="upl-x" onClick={onClose} aria-label="닫기">
          ✕
        </button>
      </div>
      {err && (
        <p className="upl-err" role="alert">
          ⚠ {err}
        </p>
      )}
      {files === null ? (
        <p className="lf-pick-note">파일 목록을 읽는 중…</p>
      ) : (
        <ul className="lf-pick-list">
          {shown.slice(0, SHOW_ROWS).map((p) => (
            <li key={p}>
              <label>
                <input type="checkbox" checked={sel.has(p)} onChange={() => toggle(p)} />
                <span className="lf-pick-path">{p}</span>
              </label>
            </li>
          ))}
        </ul>
      )}
      {files !== null && shown.length > SHOW_ROWS && (
        <p className="lf-pick-note">{(shown.length - SHOW_ROWS).toLocaleString()}개 더 있습니다 — 찾기 칸으로 좁히세요</p>
      )}
      {files !== null && !shown.length && <p className="lf-pick-note">{files.length ? '맞는 파일이 없습니다' : '파일이 없습니다'}</p>}
      <div className="lf-pick-foot">
        <span className="lf-pick-note">끌어 놓기 · ‘+’ 와 같은 길로 올립니다 — 그림은 여럿, 그 밖은 한 번에 하나</span>
        <button type="button" className="btn-primary" disabled={!sel.size || busy} onClick={() => void go()}>
          올리기{sel.size ? ` (${sel.size})` : ''}
        </button>
      </div>
    </div>
  );
}
