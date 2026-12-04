# 웹 챗 「내 PC 폴더」 브라우저 실행기(components/chat/localFolder.ts)를 node 로 돌린다 — 경로 검사 · 여섯 op · 허락 카드 · 받기 이름 · 상한 없음(docs/local-workspace §2.2 · LW-11 ~ LW-13)
"""폴더 고르기 창(showDirectoryPicker)은 사람만 누를 수 있어 시험이 몰 수 없다 — 그래서 File System Access API 와 같은 꼴의 가짜 폴더(메모리 나무)를
넣고 실행기를 그대로 돌린다(화면 코드를 CommonJS 로 옮기는 tests/test_front_window_payload.py 의 _node). 포털 창구(apiFetch)는 시험이 바꿔 끼워 보낸
답을 모은다. 화면 부품의 배선은 소스로 단언한다."""
import re
import shutil

import pytest

from tests.test_front_window_payload import _FE, _SRC, _node

pytestmark = pytest.mark.skipif(
    not (_FE / "node_modules/typescript").exists() or not shutil.which("node"),
    reason="frontend node_modules(typescript) 또는 node 가 없다 — 화면 조각을 돌려 볼 수 없다",
)

_FILES = ["components/chat/localFolder.ts", "components/chat/docAttach.ts", "api/localFolder.api.ts"]

# 메모리 폴더 — 값이 글 · Uint8Array 면 파일, 객체면 폴더. 없는 이름은 NotFoundError, 종류가 다르면 TypeMismatchError(브라우저와 같은 이름).
_FAKE = r"""
const mkErr = (n) => { const e = new Error(n); e.name = n; return e; };
const isDir = (v) => typeof v === 'object' && !(v instanceof Uint8Array);
function fileH(n, parent) {
  return { kind: 'file', name: n,
    async getFile() { return new File([parent[n]], n); },
    async createWritable() { const buf = []; return {
      async write(d) { buf.push(typeof d === 'string' ? d : new Uint8Array(await d.arrayBuffer())); },
      async close() { parent[n] = new Uint8Array(await new Blob(buf).arrayBuffer()); },
      async abort() {} }; } };
}
function dirH(name, tree) {
  return { kind: 'directory', name,
    async *entries() { for (const [k, v] of Object.entries(tree)) yield [k, isDir(v) ? dirH(k, v) : fileH(k, tree)]; },
    async getDirectoryHandle(n, o = {}) {
      if (!(n in tree)) { if (o.create) tree[n] = {}; else throw mkErr('NotFoundError'); }
      if (!isDir(tree[n])) throw mkErr('TypeMismatchError');
      return dirH(n, tree[n]);
    },
    async getFileHandle(n, o = {}) {
      if (!(n in tree)) { if (o.create) tree[n] = ''; else throw mkErr('NotFoundError'); }
      if (isDir(tree[n])) throw mkErr('TypeMismatchError');
      return fileH(n, tree);
    } };
}
const asText = (v) => typeof v === 'string' ? v : new TextDecoder().decode(v);
const m = require('./components/chat/localFolder.js');
const client = require('./api/client.js');
const posts = [];
globalThis.location = { origin: 'http://portal.test' };
const fetched = [];
client.apiFetch = async (path, init = {}) => {
  if (path.startsWith('/files/')) fetched.push(path);
  if (path === '/agent/local/status') return new Response(JSON.stringify({ enabled: true, reason: null }), { status: 200 });
  if (path === '/agent/local/result') { posts.push(JSON.parse(init.body)); return new Response('{"ok":true}', { status: 200 }); }
  if (path.startsWith('/files/')) return new Response('첫 줄\n둘째 줄\n', { status: 200, headers: { 'content-type': 'text/plain; charset=utf-8',
    'content-disposition': "attachment; filename*=UTF-8''%EB%B3%B4%EA%B3%A0.txt" } });
  return new Response('nope', { status: 404 });
};
const tryOp = async (f) => { try { return await f(); } catch (e) { return 'ERR:' + e.message; } };
const tick = () => new Promise((r) => setTimeout(r, 20));
"""


def _run(script: str, data=None):
    return _node(_FILES, _FAKE + "(async () => {\n" + script + "\n})().catch((e) => out({ CRASH: String(e && e.stack || e) }));", data)


# ── 경로 검사 ─────────────────────────────────────────────────────────────────────────────────────────────────

def test_경로는_연_폴더_기준_상대경로만_받는다():
    cases = ["", ".", "a/b.txt", "a\\b.txt", "./a//b", "a/./b", "/etc/passwd", "\\\\server\\share\\x", "C:\\Windows", "c:x",
             "file:///etc", "..", "a/../b", "a/..", "x\u0000y", 5,
             "invoice\u202etxt.bat", "a\u200b.txt", "tab\there.md", "한글 이름 (2).hwp.hwax.md"]
    got = _run("out(input.map((p) => { const r = m.splitPath(p); return r.error ? 'ERR' : r.parts.join('|'); }));", cases)
    assert got == ["", "", "a|b.txt", "a|b.txt", "a|b", "a|b", "ERR", "ERR", "ERR", "ERR", "ERR", "ERR", "ERR", "ERR", "ERR", "ERR",
                   "ERR", "ERR", "ERR", "한글 이름 (2).hwp.hwax.md"], list(zip(cases, got))


def test_받기_주소는_같은_출처_경로만():
    cases = ["/agent/artifacts/a.png", "/a?b=1#frag", "//evil.example/x", "/\\evil.example/x", "https://portal.test/x", "javascript:alert(1)",
             "agent/x", "/a\nb", None]
    got = _run("out(input.map((u) => m.sameOriginPath(u)));", cases)
    assert got == ["/agent/artifacts/a.png", "/a?b=1", None, None, None, None, None, None, None], list(zip(cases, got))


# ── 읽기 쪽 op ────────────────────────────────────────────────────────────────────────────────────────────────

def test_훑기는_깊이만큼_건너뛸_폴더를_빼고_항목_수_상한이_없다():
    tree = {"src": {"main.py": "print(1)\n", "lib": {"deep": {"x.txt": "x"}}}, "README.md": "hi", ".git": {"HEAD": "r"},
            "node_modules": {"p": {}}, "__pycache__": {"a.pyc": "z"}, ".venv": {"bin": {}}, ".env": "S=1",
            "many": {f"f{i:04d}.txt": "1" for i in range(700)}}
    got = _run("""
      const root = dirH('proj', input);
      out({ d1: await m.opList(root, {}), d2: await m.opList(root, { path: 'src', depth: 2 }), d9: await m.opList(root, { path: 'src', depth: 9 }),
            many: (await m.opList(root, { path: 'many' })).split('\\n').length, empty: await m.opList(root, { path: 'node_modules/p' }),
            missing: await tryOp(() => m.opList(root, { path: 'nope' })), bad: await tryOp(() => m.opList(root, { path: '../x' })) });
    """, tree)
    assert got["d1"].split("\n") == ["many/", "src/", ".env (3 B)", "README.md (2 B)"], got["d1"]
    assert got["d2"].split("\n") == ["src/lib/", "src/lib/deep/", "src/main.py (9 B)"], got["d2"]
    assert got["d9"].split("\n") == ["src/lib/", "src/lib/deep/", "src/lib/deep/x.txt (1 B)", "src/main.py (9 B)"], "깊이는 3 까지"
    assert got["many"] == 700, "항목 수 상한이 없다(LW-13)"
    assert got["empty"].startswith("(빈 폴더"), "건너뛰는 폴더도 직접 고르면 연다"
    assert got["missing"].startswith("ERR:없는 경로") and got["bad"].startswith("ERR:「..」")


def test_읽기는_줄_단위이고_글이_아니면_거절하며_크기_상한이_없다():
    big = "가나다라마바사\n" * 400_000          # 3,200,000자 — 첫 판의 2,000,000자 상한보다 크다
    tree = {"a.txt": "l0\nl1\r\nl2\nl3", "empty.txt": "", "big.txt": big, "sub": {}}
    got = _run("""
      const root = dirH('proj', input.tree);
      input.tree['latin1.txt'] = new Uint8Array([0x63, 0x61, 0x66, 0xe9]);
      input.tree['nul.bin'] = new Uint8Array([0x61, 0x00, 0x62]);
      out({ all: await m.opRead(root, { path: 'a.txt' }), mid: await m.opRead(root, { path: 'a.txt', offset: 1, limit: 2 }),
            tail: await m.opRead(root, { path: 'a.txt', offset: 3 }), past: await m.opRead(root, { path: 'a.txt', offset: 9 }),
            empty: await m.opRead(root, { path: 'empty.txt' }), big: (await m.opRead(root, { path: 'big.txt' })).length,
            latin: await tryOp(() => m.opRead(root, { path: 'latin1.txt' })), nul: await tryOp(() => m.opRead(root, { path: 'nul.bin' })),
            dir: await tryOp(() => m.opRead(root, { path: 'sub' })), none: await tryOp(() => m.opRead(root, { path: '' })) });
    """, {"tree": tree})
    assert got["all"] == "l0\nl1\r\nl2\nl3" and got["mid"] == "l1\r\nl2\n" and got["tail"] == "l3"
    assert got["past"] == "(줄 10 부터 읽을 것이 없다 — 「a.txt」 은 4줄이다)" and got["empty"].startswith("(빈 파일")
    assert got["big"] == len(big), "읽기에 크기 상한이 없다(LW-13)"
    assert "UTF-8" in got["latin"] and got["latin"].startswith("ERR:글이 아닌 파일") and "NUL" in got["nul"]
    assert got["dir"].startswith("ERR:") and got["none"].startswith("ERR:파일 경로가 비었다")


def test_오피스_PDF_는_hwax_md_곁_파일을_읽고_없으면_도우미를_안내하며_DRM_을_말한다():
    got = _run("""
      input['deck.pptx'] = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 1, 2]);
      input['deck.hwax.md'] = '---\\nschema: hwax-doc/1\\n---\\n슬라이드 1';
      input['plain.docx'] = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 1, 2]);
      input['locked.pptx'] = new TextEncoder().encode('<## NASCA DRM FILE');
      input['old.doc'] = new Uint8Array([0xd0, 0xcf, 0x11, 0xe0, 0, 0]);
      input['page.html'] = '<p>html 은 글이다</p>';
      const root = dirH('proj', input);
      out({ side: await m.opRead(root, { path: 'deck.pptx' }), none: await tryOp(() => m.opRead(root, { path: 'plain.docx' })),
            drm: await tryOp(() => m.opRead(root, { path: 'locked.pptx' })), ole: await tryOp(() => m.opRead(root, { path: 'old.doc' })),
            html: await m.opRead(root, { path: 'page.html' }) });
    """, {})
    assert got["side"].startswith("(「deck.pptx」 대신 같은 폴더의 「deck.hwax.md」") and got["side"].endswith("슬라이드 1")
    assert got["none"] == "ERR:브라우저가 못 읽는 형식 — 문서 추출 도우미로 「plain.hwax.md」 를 만들면 읽는다(「plain.docx」)"
    assert got["drm"].startswith("ERR:DRM") and got["ole"].startswith("ERR:DRM")
    assert got["html"] == "<p>html 은 글이다</p>"


def test_찾기는_대소문자를_무시하고_틀을_따르며_건수_파일_크기_상한이_없다():
    tree = {"src": {"a.py": "Alpha\nbeta ALPHA\n", "b.txt": "alpha", "big.log": ("x" * 100 + "\n") * 30_000 + "alpha end\n"},
            "docs": {"n.md": "no"}, ".git": {"c": "alpha"}, "node_modules": {"m.js": "alpha"},
            "many.txt": "alpha\n" * 450}
    got = _run("""
      input['src']['bin.dat'] = new Uint8Array([0x61, 0x6c, 0x70, 0x68, 0x61, 0x00]);
      const root = dirH('proj', input);
      out({ py: await m.opSearch(root, { query: 'alpha', glob: '*.py' }), path: await m.opSearch(root, { query: 'ALPHA', glob: 'src/b*' }),
            all: await m.opSearch(root, { query: 'alpha' }), miss: await m.opSearch(root, { query: 'zzz' }),
            empty: await tryOp(() => m.opSearch(root, { query: '  ' })) });
    """, tree)
    assert got["py"] == "src/a.py:1: Alpha\nsrc/a.py:2: beta ALPHA\n— 찾은 줄 2 · 훑은 파일 1", got["py"]
    assert got["path"].startswith("src/b.txt:1: alpha")
    lines = got["all"].split("\n")
    assert sum(1 for x in lines if x.startswith("many.txt:")) == 450, "건수 상한이 없다(LW-13)"
    assert "src/big.log:30001: alpha end" in lines, "3 MB 넘는 파일도 훑는다(파일 크기 상한 없음)"
    assert not any(x.startswith((".git/", "node_modules/")) for x in lines), "건너뛸 폴더"
    assert lines[-1].startswith("— 찾은 줄 ") and "글이 아닌 파일 1 건너뜀" in lines[-1] and "src/bin.dat" not in got["all"]
    assert got["miss"].startswith("(「zzz」 를 찾지 못했다") and got["empty"].startswith("ERR:찾을 글")


# ── 쓰기 쪽 · 사건 왕복 ──────────────────────────────────────────────────────────────────────────────────────────

def test_쓰기는_스위치와_허락_카드를_거쳐야_쓰고_거절은_오류다():
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick();
      await m.openFolder();
      const base = { op: 'write', timeout_s: 300 };
      const r = {};
      await m.runLocalCall({ ...base, id: 'w0', args: { path: 'out/new.md', content: 'x' } }, 'bot1');
      r.off = posts.at(-1);
      await m.setWrite(true);
      const p1 = m.runLocalCall({ ...base, id: 'w1', args: { path: 'out/new.md', content: '줄\\n'.repeat(50) } }, 'bot1');
      await tick();
      r.card = m.folderSnap().approvals.map((a) => ({ id: a.id, kind: a.kind, path: a.path, isNew: a.isNew, more: a.previewMore,
                                                       lines: a.preview.split('\\n').length, chars: a.chars, msgId: a.msgId }));
      await m.approveLocal('w1'); await p1;
      r.ok = posts.at(-1); r.file = asText(input.out['new.md']).length;
      const p2 = m.runLocalCall({ ...base, id: 'w2', args: { path: 'out/new.md', content: 'y' } }, 'bot1');
      await tick();
      r.over = m.folderSnap().approvals[0].isNew;
      m.settleApproval('w2', false, '사람이 거절했다'); await p2;
      r.no = posts.at(-1); r.kept = asText(input.out['new.md']).length;
      const p3 = m.runLocalCall({ ...base, id: 'w3', args: { path: 'z.md', content: 'z' } }, 'bot2');
      await tick(); m.dropApprovals('bot2'); await p3;
      r.dropped = posts.at(-1); r.left = m.folderSnap().approvals.length; r.wire = m.localFolderWire();
      await m.runLocalCall({ ...base, id: 'w4', args: { path: 'out', content: 'q' } }, 'bot1');
      r.isdir = posts.at(-1);
      out(r);
    """, {"keep.txt": "k"})
    assert got["off"]["ok"] is False and got["off"]["error"].startswith("「쓰기 허용」이 꺼져 있다"), got["off"]
    assert got["card"] == [{"id": "w1", "kind": "write", "path": "out/new.md", "isNew": True, "more": True, "lines": 40, "chars": 100,
                            "msgId": "bot1"}]
    assert got["ok"] == {"id": "w1", "ok": True, "text": "썼다 — 「out/new.md」 · 새 파일 · 100자", "error": ""} and got["file"] == 100
    assert got["over"] is False, "같은 이름이 있으면 덮어씀"
    assert got["no"]["ok"] is False and "사람이 거절했다" in got["no"]["error"] and got["kept"] == 100
    assert got["dropped"]["ok"] is False and got["left"] == 0
    assert got["wire"] == {"name": "proj", "write": True}
    assert got["isdir"]["ok"] is False and "폴더다" in got["isdir"]["error"]


def test_모델의_받기는_같은_출처만_스위치_카드를_거쳐_쓴다():
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick(); await m.openFolder();
      const r = {};
      await m.runLocalCall({ id: 'd0', op: 'download', args: { url: '/files/r', path: '' } }, 'b');
      r.off = posts.at(-1).error;
      await m.setWrite(true);
      await m.runLocalCall({ id: 'd1', op: 'download', args: { url: 'https://evil.example/x', path: 'x' } }, 'b');
      r.cross = posts.at(-1).error;
      const before = fetched.length;
      const p = m.runLocalCall({ id: 'd2', op: 'download', args: { url: '/files/r', path: 'got/' } }, 'b');
      await tick();
      const a = m.folderSnap().approvals[0];
      r.card = { path: a.path, ctype: a.ctype ?? null, bytes: a.bytes ?? null, source: a.source, preview: a.preview ?? null, isNew: a.isNew };
      r.fetchedBefore = fetched.length - before;
      await m.approveLocal('d2'); await p;
      r.ok = posts.at(-1).text; r.file = asText(input.got['r']);
      const q = m.runLocalCall({ id: 'd4', op: 'download', args: { url: '/files/r', path: 'no.txt' } }, 'b');
      await tick(); m.settleApproval('d4', false, '사람이 거절했다'); await q;
      r.refused = fetched.slice(before).length;
      const p3 = m.runLocalCall({ id: 'd3', op: 'download', args: { url: '/missing', path: 'm.bin' } }, 'b');
      await tick(); await m.approveLocal('d3'); await p3;
      r.miss = posts.at(-1).error;
      out(r);
    """, {})
    assert got["off"].startswith("「쓰기 허용」이 꺼져 있다") and got["cross"].startswith("포털과 같은 출처의 경로")
    # 허락 전에는 부르지 않는다 — 먼저 받으면 거절해도 그 사람 세션의 GET 이 이미 나갔다(12-04 반대 검토). 카드는 크기 · 내용을 모르고 이름은 주소 끝에서
    assert got["card"] == {"path": "got/r", "ctype": None, "bytes": None, "source": "/files/r", "preview": None, "isNew": True}
    assert got["fetchedBefore"] == 0 and got["refused"] == 1, "허용한 d2 하나만 불렀다 — 거절한 d4 는 부르지 않았다"
    assert got["ok"].startswith("받았다 — 「got/r」") and "새 파일" in got["ok"] and got["file"] == "첫 줄\n둘째 줄\n"
    assert got["miss"].startswith("받지 못했다 — HTTP 404")


def test_올리기는_입력창의_올리기_흐름에_싣고_쓰기_허용과_상관없다():
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick(); await m.openFolder();
      const r = {};
      await m.runLocalCall({ id: 'u0', op: 'upload', args: { path: 'cad/a.step' } }, 'b');
      r.nosink = posts.at(-1).error;
      const got = [];
      const off = m.registerUploadSink(async (file, dest) => { got.push([file.name, file.size, dest]);
        return { filename: file.name, size: file.size, destinations: [{ id: 'stepforge', label: 'StepForge' }, { id: 'aidatahub', label: 'AI 데이터 허브' }] }; });
      const p1 = m.runLocalCall({ id: 'u1', op: 'upload', args: { path: 'cad/a.step', destination: 'stepforge' } }, 'b');
      await tick();
      r.card = m.folderSnap().approvals.map((a) => [a.kind, a.path, a.bytes]);
      r.sentBefore = got.length;
      await m.approveLocal('u1'); await p1;
      r.pre = posts.at(-1);
      const p2 = m.runLocalCall({ id: 'u2', op: 'upload', args: { path: 'cad/a.step', destination: 'reportarchive' } }, 'b');
      await tick(); await m.approveLocal('u2'); await p2;
      r.notallowed = posts.at(-1).text;
      const p3 = m.runLocalCall({ id: 'u3', op: 'upload', args: { path: 'secrets.env' } }, 'b');
      await tick(); m.settleApproval('u3', false, '사람이 거절했다'); await p3;
      r.refused = posts.at(-1); r.sentAfterRefuse = got.length;
      off();
      r.sink = got; r.write = m.folderSnap().write;
      out(r);
    """, {"cad": {"a.step": "ISO-10303-21;"}, "secrets.env": "DB_PASSWORD=x"})
    assert got["nosink"].startswith("올리기 카드를 띄울 입력창이 없다")
    # 사람이 허락한 뒤에 올린다 — 카드가 전송 뒤에 떠 모델이 고른 비밀 파일이 사람 모르게 포털 디스크에 올라갔다(12-04 반대 검토)
    assert got["card"] == [["upload", "cad/a.step", 13]] and got["sentBefore"] == 0
    assert got["refused"]["ok"] is False and "올리기를 허락하지 않았다" in got["refused"]["error"] and got["sentAfterRefuse"] == 2
    assert got["write"] is False and got["pre"]["ok"] is True, "쓰기 허용이 꺼져 있어도 올린다(사람이 카드에서 고른다)"
    assert got["sink"][0] == ["a.step", 13, "stepforge"]
    t = got["pre"]["text"]
    assert "스테이징했다 — 「cad/a.step」" in t and "stepforge(StepForge)" in t and "미리 골라 두었다" in t and "사람이" in t
    assert "열려 있지 않아 고르지 않았다" in got["notallowed"]


def test_나란한_두_쓰기가_모두_새_파일이면_둘째는_덮어쓰지_않는다():
    """카드 둘이 모두 「새 파일」 이었고 둘째가 첫째를 말없이 덮으며 모델에게도 「새 파일」 이라 알렸다(12-04 반대 검토)."""
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick(); await m.openFolder(); await m.setWrite(true);
      const base = { op: 'write', timeout_s: 300 };
      const a = m.runLocalCall({ ...base, id: 'p1', args: { path: 'same.md', content: 'FIRST' } }, 'b');
      const b = m.runLocalCall({ ...base, id: 'p2', args: { path: 'same.md', content: 'SECOND' } }, 'b');
      await tick();
      const cards = m.folderSnap().approvals.map((x) => x.isNew);
      await m.approveLocal('p1'); await a;
      const r1 = posts.at(-1);
      await m.approveLocal('p2'); await b;
      out({ cards, r1, r2: posts.at(-1), file: asText(input['same.md']) });
    """, {})
    assert got["cards"] == [True, True]
    assert got["r1"]["ok"] is True and "새 파일" in got["r1"]["text"]
    assert got["r2"]["ok"] is False and "같은 이름의 파일이 생겼다" in got["r2"]["error"] and got["file"] == "FIRST"


def test_찾기_틀은_되짚기로_멈추지_않는다():
    """정규식으로 옮기면 `*a*a*a*a*a*a*a*b` 꼴이 이름 하나에 몇 분 — 탭과 카드 단추가 함께 멈췄다(12-04 반대 검토)."""
    got = _run("""
      const t0 = Date.now();
      const evil = m.globMatch('*a'.repeat(12) + 'b', 'a'.repeat(80));
      out({ ms: Date.now() - t0, evil, cases: [
        m.globMatch('*.py', 'Main.PY'), m.globMatch('src/b*', 'src/b.txt'), m.globMatch('a?c', 'abc'), m.globMatch('a?c', 'ac'),
        m.globMatch('*', ''), m.globMatch('**x', 'yx'), m.globMatch('x*', 'y'), m.globMatch('보고*.txt', '보고서.txt')] });
    """)
    assert got["evil"] is False and got["ms"] < 500, got
    assert got["cases"] == [True, True, True, False, True, True, False, True]


def test_멈춤_오류_끊김에도_그_답의_카드를_거둔다():
    ctx = (_SRC / "state/ChatContext.tsx").read_text(encoding="utf-8")
    for why in ("사람이 멈춰 카드를 닫았다", "답이 오류로 끝나 카드를 닫았다", "답이 끊겨 카드를 닫았다"):
        assert f"dropApprovals(botId, '{why}')" in ctx, why
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick(); await m.openFolder(); await m.setWrite(true);
      const p = m.runLocalCall({ id: 'k1', op: 'write', timeout_s: 300, args: { path: 'k.md', content: 'x' } }, 'bot9');
      await tick();
      m.dropApprovals('bot9', '사람이 멈춰 카드를 닫았다'); await p;
      out({ left: m.folderSnap().approvals.length, post: posts.at(-1), file: 'k.md' in input });
    """, {})
    assert got["left"] == 0 and got["post"]["ok"] is False and "멈춰" in got["post"]["error"] and got["file"] is False


def test_쓰기_허용을_꺼도_올리기_카드는_그대로다():
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick(); await m.openFolder(); await m.setWrite(true);
      m.registerUploadSink(async (file) => ({ filename: file.name, size: file.size, destinations: [] }));
      const w = m.runLocalCall({ id: 'w', op: 'write', timeout_s: 300, args: { path: 'n.md', content: 'x' } }, 'b');
      const u = m.runLocalCall({ id: 'u', op: 'upload', timeout_s: 300, args: { path: 'a.txt' } }, 'b');
      await tick();
      await m.setWrite(false); await w;
      const left = m.folderSnap().approvals.map((a) => a.kind);
      await m.approveLocal('u'); await u;
      out({ left, last: posts.at(-1) });
    """, {"a.txt": "hello"})
    assert got["left"] == ["upload"] and got["last"]["ok"] is True


def test_사람이_누른_받기는_같은_이름에_번호를_붙여_연_폴더에():
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      m.initLocalFolder(); await tick(); await m.openFolder();
      const save = (name) => m.saveIntoFolder(async () => ({ name, blob: new Blob(['b']) }));
      const r = { a: await save('보고서.docx'), b: await save('보고서.docx'), c: await save('보고서.docx'), d: await save('a/b:c.txt'),
                  e: await save('noext') };
      r.names = Object.keys(input).sort(); r.notice = m.folderSnap().notice.text;
      m.closeFolder();
      r.closed = await save('x.txt');
      out(r);
    """, {"보고서.docx": "old", "noext": "1"})
    assert all(got[k] is True for k in "abcde") and got["closed"] is False, "폴더가 없으면 종전대로 받는다(false)"
    assert got["names"] == sorted(["보고서.docx", "보고서 (1).docx", "보고서 (2).docx", "보고서 (3).docx", "a_b_c.txt", "noext", "noext (1)"])
    assert got["notice"] == "「proj/noext (1)」 에 저장했습니다"


def test_받은_파일_이름과_쓸_수_없는_글자():
    got = _run("""out([m.filenameFrom(null, '/x/y.pdf', 'given.pdf'), m.filenameFrom("attachment; filename*=UTF-8''%EB%B3%B4.pptx", '/x'),
      m.filenameFrom('attachment; filename="r.pdf"', '/x'), m.filenameFrom(null, '/agent/deck/jobs/1/files/%EB%B3%B4.pdf?v=1'),
      m.safeName('a/b\\\\c:d*?.txt. '), m.safeName(''), m.safeName('invoice\u202etxt.bat')]);""")
    assert got == ["given.pdf", "보.pptx", "r.pdf", "보.pdf", "a_b_c_d_.txt", "받은 파일", "invoice_txt.bat"], got


def test_오류_글은_결과_창구_상한_안으로():
    """포털 결과 창구는 오류 글을 2,000자에서 막는다(넘으면 답 전체가 422) — 실행기가 그 안으로 줄여 보낸다."""
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      await m.openFolder();
      await m.runLocalCall({ id: 'e1', op: 'read', args: { path: 'x'.repeat(5000) } }, 'b');
      await m.runLocalCall({ id: 'e2', op: 'rm', args: {} }, 'b');
      out(posts.map((p) => [p.ok, Array.from(p.error).length, p.error.slice(0, 12)]));
    """, {})
    assert got[0][0] is False and got[0][1] == 2000
    assert got[1][:2] == [False, len("모르는 폴더 동작이다 — 「rm」")]


def test_읽는_동안_폴더를_닫으면_읽은_글을_보내지_않는다():
    got = _run("""
      globalThis.showDirectoryPicker = async () => dirH('proj', input);
      await m.openFolder();
      const p = m.runLocalCall({ id: 'r1', op: 'read', args: { path: 'secret.txt' } }, 'b');
      m.closeFolder();
      await p;
      await m.runLocalCall({ id: 'r2', op: 'list', args: {} }, 'b');
      out(posts);
    """, {"secret.txt": "비밀"})
    assert got[0]["ok"] is False and got[0]["text"] == "" and "닫거나 바꿨다" in got[0]["error"]
    assert got[1]["ok"] is False and got[1]["error"].startswith("열린 폴더가 없다")


# ── 화면 배선(소스) ────────────────────────────────────────────────────────────────────────────────────────────

def test_화면이_사건과_칸과_카드를_잇는다():
    api = (_SRC / "api/chat.api.ts").read_text(encoding="utf-8")
    assert "case 'local_call':" in api and "h.onLocalCall?.(" in api
    assert "local_folder: { name: localFolder.name, write: localFolder.write }" in api
    ctx = (_SRC / "state/ChatContext.tsx").read_text(encoding="utf-8")
    assert "onLocalCall: (e) =>" in ctx and "runLocalCall(e, botId)" in ctx and "dropApprovals(botId" in ctx and "localFolderWire()" in ctx
    store = (_SRC / "state/chatStore.ts").read_text(encoding="utf-8")
    assert "localFolder" not in store, "chatStore 는 시험이 그 파일만 옮겨 돌린다 — 새 모듈을 들이지 않는다(docs/chat-embeds)"
    ml = (_SRC / "components/chat/MessageList.tsx").read_text(encoding="utf-8")
    assert "<LocalWriteCards msgId={msg.id} />" in ml and "onClickCapture={interceptFolderDownload}" in ml
    comp = (_SRC / "components/chat/Composer.tsx").read_text(encoding="utf-8")
    assert "registerUploadSink(" in comp and "<LocalFolderPill />" in comp and "onUpload={dropFiles}" in comp
    ex = (_SRC / "components/chat/exportChat.ts").read_text(encoding="utf-8")
    assert re.search(r"export function downloadBlob\([^)]*\): void \{\s*if \(folderOpen\(\)\)", ex), "폴더가 열려 있으면 폴더로"
    for keep in ("components/chat/DocExtractHint.tsx", "pages/TokenPage.tsx"):
        assert "localFolder" not in (_SRC / keep).read_text(encoding="utf-8"), f"{keep} 의 내려받기(PC 도우미 · 설치)는 종전대로"
    bar = (_SRC / "components/chat/LocalFolderBar.tsx").read_text(encoding="utf-8")
    assert "폴더에서 읽은 글도 Claude(사외)로 갑니다" in bar and "폴더 파일 올리기" in bar and "최근 폴더 다시 열기" in bar
    lf = (_SRC / "components/chat/localFolder.ts").read_text(encoding="utf-8")
    assert "'Chrome · Edge 에서만 됩니다'" in lf
