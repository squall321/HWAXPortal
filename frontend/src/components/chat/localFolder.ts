// 웹 챗 「내 PC 폴더」 브라우저 실행기 — 사람이 연 폴더 손잡이를 쥐고, 에이전트가 부른 훑기 · 읽기 · 찾기 · 쓰기 · 받기 · 올리기를 그 폴더에서 실행해 답을 돌려준다(docs/local-workspace §2.2)
//
// 손잡이는 이 탭의 메모리에만 있다(마지막 손잡이만 IndexedDB 에 — 「최근 폴더 다시 열기」, 권한은 누를 때 다시 묻는다). 원본 파일은 서버에 올리지 않는다 —
// 도구가 읽은 글만 답으로 간다(LW-3). 크기 상한은 두지 않는다(사용자 결정 12-01 — LW-13): 모델이 한 번에 볼 양은 에이전트 서버가 창에 맞춘다.
// 화면 부품(LocalFolderBar · LocalWriteCard)은 subscribeFolder · folderSnap 으로 이 상태를 읽는다. 이 파일은 React 를 모른다(시험이 node 로 돌린다).
import { classify, extOf, isEncryptedOffice } from './docAttach';
import { fetchLocalStatus, fetchSameOrigin, postLocalResult, type LocalResult } from '../../api/localFolder.api';
import type { LocalCallEvent, LocalFolderWire } from '../../types/chat';

// ── File System Access API 의 쓰는 부분만 — lib.dom 에 없는 칸(entries · 권한)을 여기서 적는다. 시험은 같은 꼴의 가짜를 넣는다 ──
type Mode = 'read' | 'readwrite';
interface Writable {
  write(data: Blob | string): Promise<void>;
  close(): Promise<void>;
  abort?(): Promise<void>;
}
export interface FileLike {
  kind: 'file';
  name: string;
  getFile(): Promise<File>;
  createWritable?(): Promise<Writable>;
}
export interface DirLike {
  kind: 'directory';
  name: string;
  entries(): AsyncIterable<[string, DirLike | FileLike]>;
  getDirectoryHandle(name: string, o?: { create?: boolean }): Promise<DirLike>;
  getFileHandle(name: string, o?: { create?: boolean }): Promise<FileLike>;
  queryPermission?(d: { mode: Mode }): Promise<PermissionState>;
  requestPermission?(d: { mode: Mode }): Promise<PermissionState>;
}

/** 훑기 · 찾기가 건너뛰는 폴더 — 이것들과 점으로 시작하는 폴더(§2.2). */
export const SKIP_DIRS = ['.git', 'node_modules', '__pycache__'];
/** 쓰기 · 받기 카드의 미리보기 줄 수(§2.2). */
export const PREVIEW_LINES = 40;
/** 포털 결과 창구의 오류 글 상한(LocalResultIn.error) — 넘으면 답 전체가 422 로 떨어진다. 글(text)에는 상한이 없다. */
const ERROR_MAX = 2000;
/** 브라우저가 못 읽는 오피스 · PDF — 같은 폴더의 <이름>.hwax.md(문서 추출 도우미 산출물)를 대신 읽는다(LW-5). HTML 은 글이라 그대로 읽는다. */
const MARKUP_EXTS = ['htm', 'html', 'mht', 'mhtml'];
const OFFICE_EXTRA = ['xlsx', 'xls'];

const WRITE_OFF = '「쓰기 허용」이 꺼져 있다 — 사람이 폴더 막대의 「쓰기 허용」을 켜야 쓴다';
const NO_FOLDER = '열린 폴더가 없다 — 사람이 폴더를 닫았거나 다른 탭에서 연 폴더다';

class OpError extends Error {}
class NotText extends Error {}
const fail = (m: string): never => {
  throw new OpError(m);
};
const errName = (e: unknown): string => (e && typeof e === 'object' && 'name' in e ? String((e as { name: unknown }).name) : '');
export const errText = (e: unknown): string => (e instanceof Error ? e.message : String(e));

/** File System Access API 의 예외를 사람이 읽을 한 줄로. */
function why(e: unknown, rel: string): string {
  if (e instanceof OpError) return e.message;
  switch (errName(e)) {
    case 'NotFoundError':
      return `없는 경로다 — 「${rel}」`;
    case 'TypeMismatchError':
      return `「${rel}」 의 종류가 다르다 — 파일 자리에 폴더가(또는 폴더 자리에 파일이) 있다`;
    case 'NotAllowedError':
    case 'SecurityError':
      return '브라우저가 이 폴더의 권한을 거두었다 — 사람이 폴더를 다시 열어야 한다';
    case 'NoModificationAllowedError':
    case 'InvalidModificationError':
      return `「${rel}」 를 바꿀 수 없다 — 다른 프로그램이 그 파일을 쥐고 있을 수 있다`;
    case 'TypeError':
      return `이름으로 쓸 수 없는 글자가 있다 — 「${rel}」`;
    default:
      return errText(e);
  }
}

// ── 경로 ─────────────────────────────────────────────────────────────────────────────────────────────

/** 연 폴더 기준 상대경로를 마디로 — 절대경로 · 드라이브 문자(와 주소 꼴) · `..` 는 거절한다. `\` 는 `/` 로 읽고, '' · '.' 은 폴더 자신이다. */
export function splitPath(raw: unknown): { parts: string[] } | { error: string } {
  if (raw !== undefined && raw !== null && typeof raw !== 'string') return { error: '경로는 글이어야 한다' };
  const s = String(raw ?? '').replace(/\\/g, '/').trim();
  if (/^[A-Za-z][A-Za-z0-9+.-]*:/.test(s)) return { error: `드라이브 문자 · 주소 꼴 경로는 받지 않는다 — 연 폴더 기준 상대경로로 준다(「${s}」)` };
  if (s.startsWith('/')) return { error: `절대경로는 받지 않는다 — 연 폴더 기준 상대경로로 준다(「${s}」)` };
  const parts = s.split('/').filter((p) => p !== '' && p !== '.');
  if (parts.includes('..')) return { error: `「..」 로 폴더 밖에 닿는 경로는 받지 않는다(「${s}」)` };
  if (parts.some((p) => p.includes('\0'))) return { error: '경로에 NUL 글자가 있다' };
  // 제어 · 보이지 않는 글자(방향 바꿈 U+202E · 폭 없는 글자) — 허락 카드에 보이는 이름과 실제 이름이 달라진다(12-04 반대 검토). 에이전트 서버 _rel 과 같은 갈래(Cc · Cf)
  if (/[\p{Cc}\p{Cf}]/u.test(s)) return { error: '경로에 보이지 않는 글자(제어 · 방향 바꿈 · 폭 없는 글자)가 있다 — 보이는 글자로만 준다' };
  return { parts };
}

function pathOf(raw: unknown): string[] {
  const sp = splitPath(raw);
  return 'error' in sp ? fail(sp.error) : sp.parts;
}

async function dirAt(root: DirLike, parts: string[]): Promise<DirLike> {
  let d = root;
  for (const p of parts) d = await d.getDirectoryHandle(p);
  return d;
}

async function fileAt(root: DirLike, parts: string[]): Promise<{ dir: DirLike; fh: FileLike; rel: string }> {
  const rel = parts.join('/');
  if (!parts.length) fail('파일 경로가 비었다 — 연 폴더 기준 상대경로로 준다');
  try {
    const dir = await dirAt(root, parts.slice(0, -1));
    return { dir, fh: await dir.getFileHandle(parts[parts.length - 1]), rel };
  } catch (e) {
    return fail(why(e, rel));
  }
}

export function skipDir(name: string): boolean {
  return name.startsWith('.') || SKIP_DIRS.includes(name);
}

/** 한 폴더의 항목 — 폴더 먼저, 이름 차례. */
async function children(dir: DirLike): Promise<[string, DirLike | FileLike][]> {
  const out: [string, DirLike | FileLike][] = [];
  for await (const e of dir.entries()) out.push(e);
  return out.sort((a, b) => (a[1].kind === b[1].kind ? a[0].localeCompare(b[0]) : a[1].kind === 'directory' ? -1 : 1));
}

function int(v: unknown, lo: number, hi: number, dflt: number): number {
  const n = typeof v === 'number' ? v : typeof v === 'string' && v.trim() ? Number(v) : NaN;
  return Number.isFinite(n) ? Math.min(hi, Math.max(lo, Math.trunc(n))) : dflt;
}

export function humanSize(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 ** 2) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 ** 3) return `${(n / 1024 ** 2).toFixed(1)} MB`;
  return `${(n / 1024 ** 3).toFixed(2)} GB`;
}

/** 글자 수(코드 포인트) — 그림 글자를 둘로 세지 않는다. */
function codePoints(s: string): number {
  let n = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0xd800 || c > 0xdbff) n++;
  }
  return n;
}

// ── 글 읽기 — UTF-8 이고 NUL 이 없어야 글이다(§2.2). 줄 끝을 남긴 채 한 줄씩 흘려 큰 파일도 통째로 쥐지 않는다 ─────────────

async function* textLines(file: Blob): AsyncGenerator<string> {
  const dec = new TextDecoder('utf-8', { fatal: true });
  const reader = file.stream().getReader();
  let carry = '';
  let finished = false;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      let s: string;
      try {
        s = done ? dec.decode() : dec.decode(value, { stream: true });
      } catch {
        throw new NotText('UTF-8 글이 아니다');
      }
      if (s.includes('\0')) throw new NotText('NUL 바이트가 있다 — 바이너리 파일이다');
      carry += s;
      let start = 0;
      for (let i = carry.indexOf('\n'); i >= 0; i = carry.indexOf('\n', start)) {
        yield carry.slice(start, i + 1);
        start = i + 1;
      }
      carry = carry.slice(start);
      if (done) {
        finished = true;
        break;
      }
    }
    if (carry) yield carry;
  } finally {
    if (!finished) void reader.cancel().catch(() => undefined);
  }
}

async function readLines(file: Blob, offset: number, limit: number, label: string): Promise<string> {
  const out: string[] = [];
  let n = 0;
  try {
    for await (const ln of textLines(file)) {
      if (n >= offset) out.push(ln);
      n++;
      if (limit > 0 && n >= offset + limit) break;
    }
  } catch (e) {
    if (e instanceof NotText) fail(`글이 아닌 파일이다 — 「${label}」(${e.message})`);
    throw e;
  }
  if (!out.length) return n === 0 ? `(빈 파일 — 「${label}」)` : `(줄 ${offset + 1} 부터 읽을 것이 없다 — 「${label}」 은 ${n}줄이다)`;
  return out.join('');
}

function needsSidecar(name: string): boolean {
  const e = extOf(name);
  return (classify(name) === 'needs-com' && !MARKUP_EXTS.includes(e)) || OFFICE_EXTRA.includes(e);
}

const stemOf = (name: string) => (name.lastIndexOf('.') > 0 ? name.slice(0, name.lastIndexOf('.')) : name);

/** `*` · `?` 만 쓰는 이름 틀 — 대소문자를 가리지 않는다(Windows 폴더). `/` 가 있으면 경로에, 없으면 파일 이름에 맞춘다. 정규식으로 옮기지 않고
 *  두 바늘로 맞춘다(마지막 `*` 로만 되짚는다 — 이름 길이 × 틀 길이 안). 정규식은 `*a*a*a*a*a*b` 꼴에서 되짚기가 별마다 열 배씩 늘어 탭이 몇 분 멈췄다(12-04 반대 검토). */
export function globMatch(glob: string, name: string): boolean {
  const g = Array.from(glob.replace(/\\/g, '/').toLowerCase());
  const s = Array.from(name.toLowerCase());
  let i = 0;
  let j = 0;
  let star = -1;
  let mark = 0;
  while (j < s.length) {
    if (i < g.length && (g[i] === '?' || (g[i] !== '*' && g[i] === s[j]))) {
      i++;
      j++;
    } else if (i < g.length && g[i] === '*') {
      star = i++;
      mark = j;
    } else if (star >= 0) {
      i = star + 1;
      j = ++mark;
    } else {
      return false;
    }
  }
  while (i < g.length && g[i] === '*') i++;
  return i === g.length;
}

// ── op 넷(읽기 쪽) — 연 폴더(root)와 인자를 받아 답 글을 돌려준다. 틀리면 OpError ──────────────────────────────────

export async function opList(root: DirLike, args: Record<string, unknown> = {}): Promise<string> {
  const parts = pathOf(args.path);
  const depth = int(args.depth, 1, 3, 1);
  const base = parts.join('/');
  let start: DirLike;
  try {
    start = await dirAt(root, parts);
  } catch (e) {
    return fail(why(e, base || '.'));
  }
  const lines: string[] = [];
  const walk = async (dir: DirLike, prefix: string, level: number): Promise<void> => {
    for (const [name, h] of await children(dir)) {
      const rel = prefix ? `${prefix}/${name}` : name;
      if (h.kind === 'directory') {
        if (skipDir(name)) continue;
        lines.push(`${rel}/`);
        if (level < depth) await walk(h, rel, level + 1);
        continue;
      }
      let size: string;
      try {
        size = `${(await h.getFile()).size.toLocaleString('en-US')} B`;
      } catch {
        size = '크기 모름';
      }
      lines.push(`${rel} (${size})`);
    }
  };
  await walk(start, base, 1);
  return lines.length ? lines.join('\n') : `(빈 폴더 — 「${base || '.'}」)`;
}

export async function opRead(root: DirLike, args: Record<string, unknown> = {}): Promise<string> {
  const { dir, fh, rel } = await fileAt(root, pathOf(args.path));
  const offset = int(args.offset, 0, Number.MAX_SAFE_INTEGER, 0);
  const limit = int(args.limit, 0, Number.MAX_SAFE_INTEGER, 0);
  let file: File;
  try {
    file = await fh.getFile();
  } catch (e) {
    return fail(why(e, rel));
  }
  if (!needsSidecar(fh.name)) return readLines(file, offset, limit, rel);
  const side = `${stemOf(fh.name)}.hwax.md`;
  const sideRel = [...rel.split('/').slice(0, -1), side].join('/');
  let sideFile: File | null = null;
  try {
    sideFile = await (await dir.getFileHandle(side)).getFile();
  } catch {
    sideFile = null;
  }
  if (sideFile) {
    const body = await readLines(sideFile, offset, limit, sideRel);
    return `(「${rel}」 대신 같은 폴더의 「${sideRel}」 — 문서 추출 도우미가 뽑은 글이다)\n\n${body}`;
  }
  if (await isEncryptedOffice(file))
    fail(`DRM 으로 잠겼거나 옛 형식(OLE)인 문서다 — 「${rel}」. 문서 추출 도우미(PC 의 Office)로 「${sideRel}」 를 만들면 읽는다`);
  return fail(`브라우저가 못 읽는 형식 — 문서 추출 도우미로 「${sideRel}」 를 만들면 읽는다(「${rel}」)`);
}

export async function opSearch(root: DirLike, args: Record<string, unknown> = {}): Promise<string> {
  const query = typeof args.query === 'string' ? args.query : '';
  if (!query.trim()) fail('찾을 글(query)이 비었다');
  const needle = query.toLowerCase();
  const glob = typeof args.glob === 'string' ? args.glob.trim() : '';
  const pick = glob ? (n: string) => globMatch(glob, n) : null;
  const byPath = glob.includes('/') || glob.includes('\\');
  const hits: string[] = [];
  let files = 0;
  let notText = 0;
  let unread = 0;
  const walk = async (dir: DirLike, prefix: string): Promise<void> => {
    for (const [name, h] of await children(dir)) {
      const rel = prefix ? `${prefix}/${name}` : name;
      if (h.kind === 'directory') {
        if (!skipDir(name)) await walk(h, rel);
        continue;
      }
      if (pick && !pick(byPath ? rel : name)) continue;
      let file: File;
      try {
        file = await h.getFile();
      } catch {
        unread++;
        continue;
      }
      files++;
      const found: string[] = [];
      let no = 0;
      try {
        for await (const ln of textLines(file)) {
          no++;
          const line = ln.replace(/\r?\n$/, '');
          if (line.toLowerCase().includes(needle)) found.push(`${rel}:${no}: ${line}`);
        }
      } catch (e) {
        if (e instanceof NotText) notText++;
        else unread++;
        continue;
      }
      hits.push(...found);
    }
  };
  await walk(root, '');
  const foot = [
    `찾은 줄 ${hits.length}`,
    `훑은 파일 ${files}`,
    ...(notText ? [`글이 아닌 파일 ${notText} 건너뜀`] : []),
    ...(unread ? [`읽지 못한 파일 ${unread}`] : []),
  ].join(' · ');
  return hits.length ? `${hits.join('\n')}\n— ${foot}` : `(「${query}」 를 찾지 못했다 — ${foot})`;
}

// ── 쓰기 쪽 — 자리 보기(새 파일 / 덮어씀) · 쓰기 · 같은 이름 피하기 ─────────────────────────────────────────────

export interface Target {
  parts: string[];
  rel: string;
  isNew: boolean;
}

/** 쓸 자리를 본다 — 아직 아무것도 만들지 않는다(사람이 허락한 뒤 commitWrite 가 중간 폴더까지 만든다). */
export async function planTarget(root: DirLike, raw: unknown): Promise<Target> {
  const parts = pathOf(raw);
  const rel = parts.join('/');
  if (!parts.length) fail('쓸 파일 경로가 비었다 — 연 폴더 기준 상대경로로 준다');
  let dir: DirLike;
  try {
    dir = await dirAt(root, parts.slice(0, -1));
  } catch (e) {
    if (errName(e) === 'NotFoundError') return { parts, rel, isNew: true }; // 중간 폴더가 없다 — 허락하면 만든다
    return fail(why(e, rel));
  }
  try {
    await dir.getFileHandle(parts[parts.length - 1]);
    return { parts, rel, isNew: false };
  } catch (e) {
    if (errName(e) === 'NotFoundError') return { parts, rel, isNew: true };
    if (errName(e) === 'TypeMismatchError') fail(`「${rel}」 는 폴더다 — 파일 이름을 준다`);
    return fail(why(e, rel));
  }
}

/** 쓴다 → 쓰기 전에 그 이름의 파일이 있었나. expectNew 면(카드가 「새 파일」 로 허락받았다) 그 사이 같은 이름이 생겼을 때 덮어쓰지 않고 실패한다 —
 *  나란한 두 쓰기의 카드가 모두 「새 파일」 이었고 둘째가 첫째를 말없이 덮었다(12-04 반대 검토). */
export async function commitWrite(root: DirLike, parts: string[], data: Blob | string, expectNew = false): Promise<boolean> {
  const rel = parts.join('/');
  const last = parts[parts.length - 1];
  let w: Writable | null = null;
  try {
    let dir = root;
    for (const p of parts.slice(0, -1)) dir = await dir.getDirectoryHandle(p, { create: true });
    let existed = false;
    try {
      await dir.getFileHandle(last);
      existed = true;
    } catch (e) {
      if (errName(e) !== 'NotFoundError') throw e;
    }
    if (existed && expectNew) fail(`허락한 뒤 그 자리에 같은 이름의 파일이 생겼다 — 덮어쓰지 않았다(「${rel}」). 다시 물어 덮어쓸지 사람이 고르게 한다`);
    const fh = await dir.getFileHandle(last, { create: true });
    if (!fh.createWritable) fail('이 브라우저는 파일 쓰기를 지원하지 않는다');
    w = await fh.createWritable!();
    await w.write(data);
    await w.close();
    w = null;
    return existed;
  } catch (e) {
    if (w) await w.abort?.().catch(() => undefined); // 반쯤 쓴 내용을 남기지 않는다(쓰기 스트림은 닫을 때 바뀐다)
    return fail(why(e, rel));
  }
}

/** 같은 이름이 있으면 ` (1)` · ` (2)` … 를 붙인 이름(사람이 누른 내려받기 — LW-11). */
export async function uniqueName(dir: DirLike, name: string): Promise<string> {
  const dot = name.lastIndexOf('.');
  const stem = dot > 0 ? name.slice(0, dot) : name;
  const ext = dot > 0 ? name.slice(dot) : '';
  for (let i = 0; i < 100_000; i++) {
    const cand = i ? `${stem} (${i})${ext}` : name;
    try {
      await dir.getFileHandle(cand);
    } catch (e) {
      if (errName(e) === 'NotFoundError') return cand;
      if (errName(e) !== 'TypeMismatchError') throw e;
    }
  }
  return fail('같은 이름이 너무 많다');
}

/** 파일 이름으로 쓸 수 없는 글자를 뺀다(경로 구분자 · Windows 금지 글자 · 제어 · 보이지 않는 글자). */
export function safeName(s: string): string {
  const t = s.replace(/[\\/:*?"<>|\p{Cc}\p{Cf}]+/gu, '_').trim().replace(/[. ]+$/, '');
  return t.slice(0, 200) || '받은 파일';
}

/** 받은 파일의 이름 — `<a download="이름">` · Content-Disposition(filename* · filename) · 경로 끝 순. */
export function filenameFrom(cd: string | null, url: string, attr = ''): string {
  if (attr.trim()) return attr.trim();
  const star = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(cd ?? '');
  if (star) {
    try {
      return decodeURIComponent(star[1].trim().replace(/^"|"$/g, ''));
    } catch {
      /* 아래 이름으로 */
    }
  }
  const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(cd ?? '');
  if (plain) return plain[1].trim();
  const last = url.split(/[?#]/)[0].split('/').filter(Boolean).pop() ?? '';
  try {
    return decodeURIComponent(last) || '받은 파일';
  } catch {
    return last || '받은 파일';
  }
}

/** 포털과 같은 출처의 경로만 — `/` 하나로 시작하고(`//` 은 다른 호스트), `\` · 제어 글자가 없고, 풀어도 같은 출처일 때 경로+질의를 돌려준다. */
export function sameOriginPath(raw: unknown, origin?: string): string | null {
  if (typeof raw !== 'string') return null;
  const s = raw.trim();
  // eslint-disable-next-line no-control-regex
  if (!s.startsWith('/') || s.startsWith('//') || s.includes('\\') || /[\u0000-\u001f]/.test(s)) return null;
  const base = origin ?? globalThis.location?.origin;
  if (!base) return null;
  try {
    const u = new URL(s, base);
    return u.origin === new URL(base).origin ? u.pathname + u.search : null;
  } catch {
    return null;
  }
}

export function previewOf(text: string): { preview: string; more: boolean } {
  const lines = text.split('\n');
  return { preview: lines.slice(0, PREVIEW_LINES).join('\n'), more: lines.length > PREVIEW_LINES };
}

// ── 상태(이 탭) — 화면 부품이 구독한다 ────────────────────────────────────────────────────────────────────

/** 쓰기 · 받기 · 올리기 한 건의 허락 카드. id 는 사건의 id 다. 받기 카드는 받기 전에 띄워 크기를 모른다(bytes 없음). */
export interface Approval {
  id: string;
  msgId: string;
  kind: 'write' | 'download' | 'upload';
  path: string;
  isNew: boolean;
  bytes?: number;
  chars?: number;
  ctype?: string;
  source?: string;
  preview?: string;
  previewMore?: boolean;
  deadline: number;
}

export interface FolderSnap {
  /** 박스 스위치 · 권한(/agent/local/status) — 모르면 null(그리지 않는다). */
  enabled: boolean | null;
  open: boolean;
  name: string;
  write: boolean;
  /** IndexedDB 에 기억한 마지막 폴더 이름 — 「최근 폴더 다시 열기」. */
  recent: string | null;
  approvals: Approval[];
  notice: { text: string; warn: boolean; at: number } | null;
}

let snap: FolderSnap = { enabled: null, open: false, name: '', write: false, recent: null, approvals: [], notice: null };
let handle: DirLike | null = null;
let recentHandle: DirLike | null = null;
const subs = new Set<() => void>();
const deciders = new Map<string, (ok: boolean, reason: string) => void>();

function emit(p: Partial<FolderSnap>): void {
  snap = { ...snap, ...p };
  subs.forEach((f) => f());
}
export const subscribeFolder = (fn: () => void): (() => void) => {
  subs.add(fn);
  return () => {
    subs.delete(fn);
  };
};
export const folderSnap = (): FolderSnap => snap;

export function note(text: string, warn = false): void {
  emit({ notice: { text, warn, at: Date.now() } });
}
export function clearNotice(): void {
  if (snap.notice) emit({ notice: null });
}

/** 폴더 입구를 그려도 되는가 — 박스 스위치 · 권한이 켜졌고 폴더가 열려 있다. */
export const folderOpen = (): boolean => snap.enabled === true && handle !== null;

/** 챗 요청에 실을 칸 — 폴더가 열려 있을 때만(포털 상한 200자 · 빈 이름 불가). */
export function localFolderWire(): LocalFolderWire | null {
  if (!folderOpen() || !handle) return null;
  return { name: Array.from(handle.name || '폴더').slice(0, 200).join(''), write: snap.write };
}

// IndexedDB — 마지막 손잡이 하나. 사생활 창 · 막힌 저장소에서는 기억하지 못할 뿐이다(모든 접근을 try 로 감싼다).
const IDB_NAME = 'hwax-local-folder';
const IDB_STORE = 'handles';
const IDB_KEY = 'last';

function idbOpen(): Promise<IDBDatabase | null> {
  return new Promise((res) => {
    try {
      const rq = indexedDB.open(IDB_NAME, 1);
      rq.onupgradeneeded = () => {
        try {
          rq.result.createObjectStore(IDB_STORE);
        } catch {
          /* 이미 있다 */
        }
      };
      rq.onsuccess = () => res(rq.result);
      rq.onerror = () => res(null);
      rq.onblocked = () => res(null);
    } catch {
      res(null);
    }
  });
}

async function idbDo<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T | null> {
  const db = await idbOpen();
  if (!db) return null;
  return new Promise<T | null>((res) => {
    try {
      const rq = fn(db.transaction(IDB_STORE, mode).objectStore(IDB_STORE));
      rq.onsuccess = () => res(rq.result ?? null);
      rq.onerror = () => res(null);
    } catch {
      res(null);
    }
  }).finally(() => {
    try {
      db.close();
    } catch {
      /* 닫지 못해도 그만이다 */
    }
  });
}

let inited = false;
/** 화면이 처음 그릴 때 한 번 — 상태를 묻고 기억한 폴더 이름을 읽는다. */
export function initLocalFolder(): void {
  if (inited) return;
  inited = true;
  void fetchLocalStatus().then((s) => emit({ enabled: Boolean(s?.enabled) }));
  void idbDo<DirLike>('readonly', (s) => s.get(IDB_KEY) as IDBRequest<DirLike>).then((h) => {
    if (h && typeof h === 'object' && h.kind === 'directory') {
      recentHandle = h;
      emit({ recent: h.name || '폴더' });
    }
  });
}

/** 지금 브라우저에서 폴더를 열 수 없는 까닭 — 열 수 있으면 빈 글. */
export function pickerBlocked(): string {
  const w = globalThis as unknown as { showDirectoryPicker?: unknown; isSecureContext?: boolean };
  if (typeof w.showDirectoryPicker === 'function') return '';
  if (w.isSecureContext === false) return 'https 로 연 포털에서만 됩니다';
  return 'Chrome · Edge 에서만 됩니다';
}

async function perm(h: DirLike, mode: Mode, ask: boolean): Promise<PermissionState> {
  try {
    const q = h.queryPermission ? await h.queryPermission({ mode }) : 'granted';
    if (q === 'granted' || !ask || !h.requestPermission) return q;
    return await h.requestPermission({ mode });
  } catch {
    return 'denied';
  }
}

function rejectAll(reason: string, which: (a: Approval) => boolean = () => true): void {
  for (const a of snap.approvals.filter(which)) settleApproval(a.id, false, reason);
}

function setHandle(h: DirLike): void {
  rejectAll('사람이 다른 폴더를 열었다');
  handle = h;
  recentHandle = h;
  emit({ open: true, name: h.name || '폴더', recent: h.name || '폴더' });
}

/** 「폴더 열기」 — 사람이 고른다. 쓰기를 켜 둔 채 폴더를 바꾸면 쓰기 권한으로, 아니면 읽기로 연다. */
export async function openFolder(): Promise<void> {
  const w = globalThis as unknown as { showDirectoryPicker?: (o: { mode: Mode }) => Promise<DirLike> };
  if (typeof w.showDirectoryPicker !== 'function') return note(pickerBlocked(), true);
  try {
    const h = await w.showDirectoryPicker({ mode: snap.write ? 'readwrite' : 'read' });
    setHandle(h);
    void idbDo('readwrite', (s) => s.put(h, IDB_KEY));
  } catch (e) {
    if (errName(e) !== 'AbortError') note(`폴더를 열지 못했습니다 — ${errText(e)}`, true);
  }
}

/** 「최근 폴더 다시 열기」 — 기억한 손잡이의 권한을 이 클릭에서 다시 묻는다. */
export async function reopenRecent(): Promise<void> {
  const h = recentHandle;
  if (!h) return note('기억한 폴더가 없습니다', true);
  if ((await perm(h, snap.write ? 'readwrite' : 'read', true)) !== 'granted') return note('브라우저가 그 폴더의 권한을 주지 않았습니다', true);
  setHandle(h);
}

export function closeFolder(): void {
  rejectAll('사람이 폴더를 닫았다');
  handle = null;
  emit({ open: false, name: '', write: false });
}

/** 「쓰기 허용」 — 켤 때 읽기로 연 폴더면 이 클릭에서 쓰기 권한을 묻는다. 끄면 기다리던 쓰기 · 받기 카드를 거절한다. */
export async function setWrite(on: boolean): Promise<void> {
  if (!on) {
    rejectAll('사람이 「쓰기 허용」을 껐다', (a) => a.kind !== 'upload');
    return emit({ write: false });
  }
  if (!handle) return note('열린 폴더가 없습니다', true);
  if ((await perm(handle, 'readwrite', true)) !== 'granted') return note('브라우저가 이 폴더의 쓰기 권한을 주지 않았습니다', true);
  emit({ write: true });
}

// ── 허락 카드 ───────────────────────────────────────────────────────────────────────────────────────────

function ask(a: Approval): Promise<{ ok: boolean; reason: string }> {
  return new Promise((res) => {
    const t = globalThis.setTimeout(() => settleApproval(a.id, false, '기한이 지나 저절로 거절했다'), Math.max(0, a.deadline - Date.now()));
    deciders.set(a.id, (ok, reason) => {
      globalThis.clearTimeout(t);
      deciders.delete(a.id);
      emit({ approvals: snap.approvals.filter((x) => x.id !== a.id) });
      res({ ok, reason });
    });
    emit({ approvals: [...snap.approvals.filter((x) => x.id !== a.id), a] });
  });
}

export function settleApproval(id: string, ok: boolean, reason = ''): void {
  deciders.get(id)?.(ok, reason);
}

/** 카드의 「허용」 — 그 클릭 안에서 쓰기 권한을 확인(필요하면 묻는다)한 뒤 푼다. */
export async function approveLocal(id: string): Promise<void> {
  if (!handle) return settleApproval(id, false, '폴더가 닫혔다');
  if (snap.approvals.find((a) => a.id === id)?.kind === 'upload') return settleApproval(id, true); // 올리기는 읽기만 한다 — 쓰기 권한을 묻지 않는다
  const ok = (await perm(handle, 'readwrite', true)) === 'granted';
  settleApproval(id, ok, ok ? '' : '브라우저가 쓰기 권한을 주지 않았다');
}

/** 답(턴)이 끝났다 — 그 답의 카드를 거둔다(에이전트는 이미 기다리지 않는다). */
export function dropApprovals(msgId: string, reason = '답이 끝나 카드를 닫았다'): void {
  for (const a of snap.approvals.filter((x) => x.msgId === msgId)) settleApproval(a.id, false, reason);
}

// ── 올리기 — 지금의 챗 올리기 흐름(입력창의 스테이징 → 목적지 고르기 → 보내기)에 싣는다(LW-12) ───────────────────────────

export interface StagedLike {
  filename: string;
  size: number;
  destinations?: { id: string; label: string }[];
}
type UploadSink = (file: File, destination: string) => Promise<StagedLike>;
const sinks: UploadSink[] = [];

/** 입력창이 올리기 카드를 띄울 수 있다고 알린다 — 마지막에 단 입력창이 받는다. 떼는 함수를 돌려준다. */
export function registerUploadSink(fn: UploadSink): () => void {
  sinks.push(fn);
  return () => {
    const i = sinks.lastIndexOf(fn);
    if (i >= 0) sinks.splice(i, 1);
  };
}

// ── 사람이 누른 내려받기를 연 폴더로(LW-11) — 「쓰기 허용」과 따로(그 클릭이 허락이다) ──────────────────────────────

/** 받은 것을 연 폴더 맨 위에 같은 이름이면 ` (1)` 을 붙여 쓴다. 쓰기 권한은 먼저(그 클릭 안에서) 묻는다 — 받기는 그 뒤다.
 *  못 쓰면 false — 부른 쪽이 종전처럼 브라우저 받은 파일함으로 받는다. */
export async function saveIntoFolder(get: () => Promise<{ name: string; blob: Blob }>): Promise<boolean> {
  const h = handle;
  if (!h || snap.enabled !== true) return false;
  if ((await perm(h, 'readwrite', true)) !== 'granted') {
    note('폴더에 쓸 권한을 받지 못해 브라우저 받은 파일함으로 받습니다', true);
    return false;
  }
  try {
    const { name, blob } = await get();
    const final = await uniqueName(h, safeName(name));
    await commitWrite(h, [final], blob);
    note(`「${h.name}/${final}」 에 저장했습니다`);
    return true;
  } catch (e) {
    note(`폴더에 저장하지 못해 브라우저 받은 파일함으로 받습니다 — ${errText(e)}`, true);
    return false;
  }
}

// ── 폴더 파일 올리기(사람이 고른다) — 목록 · 읽기 ─────────────────────────────────────────────────────────────

export async function listFolderFiles(): Promise<string[]> {
  const h = handle;
  if (!h) return fail(NO_FOLDER);
  const out: string[] = [];
  const walk = async (dir: DirLike, prefix: string): Promise<void> => {
    for (const [name, c] of await children(dir)) {
      const rel = prefix ? `${prefix}/${name}` : name;
      if (c.kind === 'directory') {
        if (!skipDir(name)) await walk(c, rel);
      } else out.push(rel);
    }
  };
  try {
    await walk(h, '');
  } catch (e) {
    fail(why(e, '.'));
  }
  return out;
}

export async function readFolderFile(rel: string): Promise<File> {
  if (!handle) return fail(NO_FOLDER);
  const { fh, rel: r } = await fileAt(handle, pathOf(rel));
  try {
    return await fh.getFile();
  } catch (e) {
    return fail(why(e, r));
  }
}

// ── 사건 하나를 실행하고 답한다 ────────────────────────────────────────────────────────────────────────────

async function execute(e: LocalCallEvent, msgId: string): Promise<string> {
  const root = handle ?? fail(NO_FOLDER);
  const args = (e.args && typeof e.args === 'object' ? e.args : {}) as Record<string, unknown>;
  const deadline = Date.now() + Math.max(5, (Number(e.timeout_s) || 300) - 3) * 1000;
  // 읽는 동안 사람이 폴더를 닫거나 바꿨으면 읽은 글을 보내지 않는다 — 닫은 폴더의 글이 그 뒤에 모델로 가지 않게
  const still = (text: string): string => (handle === root ? text : fail('사람이 폴더를 닫거나 바꿨다 — 읽은 글을 보내지 않았다'));
  switch (e.op) {
    case 'list':
      return still(await opList(root, args));
    case 'read':
      return still(await opRead(root, args));
    case 'search':
      return still(await opSearch(root, args));
    case 'write': {
      if (!snap.write) fail(WRITE_OFF);
      if (typeof args.content !== 'string') fail('content 는 글이어야 한다');
      const content = args.content as string;
      const t = await planTarget(root, args.path);
      const pv = previewOf(content);
      const r = await ask({
        id: e.id, msgId, kind: 'write', path: t.rel, isNew: t.isNew, bytes: new Blob([content]).size, chars: codePoints(content),
        preview: pv.preview, previewMore: pv.more, deadline,
      });
      if (!r.ok) fail(`사람이 쓰기를 허락하지 않았다 — 「${t.rel}」${r.reason ? `(${r.reason})` : ''}`);
      const existed = await commitWrite(root, t.parts, content, t.isNew);
      return `썼다 — 「${t.rel}」 · ${existed ? '덮어씀' : '새 파일'} · ${codePoints(content).toLocaleString('en-US')}자`;
    }
    case 'download': {
      if (!snap.write) fail(WRITE_OFF);
      const url = sameOriginPath(args.url) ?? fail(`포털과 같은 출처의 경로(/ 로 시작)만 받는다 — 「${String(args.url ?? '')}」`);
      // 사람이 허락한 뒤에 부른다 — 먼저 받으면 거절해도 그 사람 세션의 GET 이 이미 나갔다(12-04 반대 검토). 그래서 카드는 크기 · 내용을 모르고, 경로를
      // 비우면 이름은 주소 끝에서 짓는다(받은 답의 Content-Disposition 이름으로 바꾸지 않는다 — 허락한 경로 그대로 쓴다).
      let raw = typeof args.path === 'string' ? args.path : '';
      if (!raw.trim() || /[\\/]$/.test(raw.trim())) raw = `${raw.trim()}${safeName(filenameFrom(null, url))}`;
      const t = await planTarget(root, raw);
      const r = await ask({ id: e.id, msgId, kind: 'download', path: t.rel, isNew: t.isNew, source: url, deadline });
      if (!r.ok) fail(`사람이 받기를 허락하지 않았다 — 「${t.rel}」${r.reason ? `(${r.reason})` : ''}`);
      const res = await fetchSameOrigin(url);
      if (!res.ok) fail(`받지 못했다 — HTTP ${res.status}(「${url}」)`);
      const blob = await res.blob();
      const ctype = (res.headers.get('content-type') || blob.type || '').split(';')[0].trim();
      const existed = await commitWrite(root, t.parts, blob, t.isNew);
      return `받았다 — 「${t.rel}」 · ${humanSize(blob.size)} · ${ctype || '형식 모름'} · ${existed ? '덮어씀' : '새 파일'}`;
    }
    case 'upload': {
      const sink = sinks[sinks.length - 1] ?? fail('올리기 카드를 띄울 입력창이 없다 — 사람이 챗 화면을 연 채로 두어야 한다');
      const { fh, rel } = await fileAt(root, pathOf(args.path));
      let file: File;
      try {
        file = await fh.getFile();
      } catch (err) {
        return fail(why(err, rel));
      }
      // 사람이 허락한 뒤에 올린다 — 올리면 포털 스테이징 디스크에 원본이 남는다. 모델이 읽은 파일 · 결과에 든 지시로 비밀 파일이 사람 모르게 올라갔다
      // (12-04 반대 검토 — 카드는 전송이 끝난 뒤에 떴다). 쓰기 허용과는 상관없다(읽기만 한다)
      const r = await ask({ id: e.id, msgId, kind: 'upload', path: rel, isNew: true, bytes: file.size, deadline });
      if (!r.ok) fail(`사람이 올리기를 허락하지 않았다 — 「${rel}」${r.reason ? `(${r.reason})` : ''}`);
      const dest = typeof args.destination === 'string' ? args.destination.trim() : '';
      const st = await sink(file, dest);
      const ds = st.destinations ?? [];
      return [
        `스테이징했다 — 「${rel}」 · ${humanSize(st.size)}(${st.filename})`,
        ds.length
          ? `고를 수 있는 목적지: ${ds.map((d) => `${d.id}(${d.label})`).join(', ')}`
          : '이 파일을 받을 수 있는 목적지 가운데 이 사람에게 권한이 있는 곳이 없다',
        dest
          ? ds.some((d) => d.id === dest)
            ? `목적지 「${dest}」 를 미리 골라 두었다`
            : `목적지 「${dest}」 는 이 파일 · 이 사람에게 열려 있지 않아 고르지 않았다`
          : '',
        '사람이 화면의 올리기 카드에서 목적지를 골라 보낸다 — 보낸 결과는 대화의 업로드 알림으로 남는다',
      ]
        .filter(Boolean)
        .join('\n');
    }
    default:
      return fail(`모르는 폴더 동작이다 — 「${String(e.op)}」`);
  }
}

/** 에이전트가 부른 폴더 도구 하나를 실행하고 답을 포털로 보낸다. 같은 id 에 한 번만 답한다. 답을 넘기지 못하면(기한 지남 · 끊김) 에이전트가
 *  기한 뒤 '브라우저가 답하지 않았다' 로 턴을 이어 간다 — 화면은 더 할 일이 없다. */
export async function runLocalCall(e: LocalCallEvent, msgId: string): Promise<void> {
  const id = typeof e?.id === 'string' ? e.id : '';
  if (!id) return;
  let out: LocalResult;
  try {
    out = { id, ok: true, text: await execute(e, msgId), error: '' };
  } catch (err) {
    const m = errText(err) || '폴더 동작이 실패했다';
    out = { id, ok: false, text: '', error: Array.from(m).slice(0, ERROR_MAX).join('') };
  }
  try {
    await postLocalResult(out);
  } catch {
    /* 위 주석 — 할 일이 없다 */
  }
}
