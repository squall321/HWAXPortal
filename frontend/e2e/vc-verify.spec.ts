// 설계안 뷰어의 자동 갱신 신호와 원본에 대한 쓰기 차단을 모의 포털에서 확인한다.
import { test, expect } from '@playwright/test';
import { build } from 'vite';
import { findLinks, sha256 } from '../src/pages/vc/checkParts';
import type { Report } from '../src/pages/vc/verify';

let vc: typeof import('../src/pages/vc/verify');
const originalFetch = globalThis.fetch;
const portal = new URL('https://portal.example/');
const pid = 'p1';
const path = '/시제품/VC';
const housing = '/시제품/FRAME';
const old = ['b'.repeat(64), 'a'.repeat(64)];
const fresh = ['c'.repeat(64), old[1]];
const frame = { contentWindow: {}, src: '' } as HTMLIFrameElement;

test.beforeAll(async () => {
  // import.meta.env를 실제 포털과 같은 Vite로 해석하고 결과는 메모리에서만 읽는다.
  const bundle = await build({
    configFile: false,
    envFile: false,
    define: { 'import.meta.env.VITE_API_BASE': "''" },
    logLevel: 'silent',
    build: { write: false, lib: { entry: 'src/pages/vc/verify.ts', formats: ['es'] } },
  });
  const entry = Array.isArray(bundle) ? bundle[0] : bundle;
  if (!('output' in entry)) throw new Error('포털 검증 모듈을 만들 수 없습니다.');
  vc = await import(
    'data:text/javascript;charset=utf-8,' + encodeURIComponent(entry.output[0].code)
  );
});

test.beforeEach(() => {
  Object.assign(globalThis, {
    window: new EventTarget(),
    location: portal,
    document: { cookie: '' },
  });
});
test.afterEach(() => {
  for (const key of ['window', 'document', 'location', 'FileReader'])
    Reflect.deleteProperty(globalThis, key);
  globalThis.fetch = originalFetch;
});

function send(type: string, stamp: number, hashes: string[], fault = '') {
  const data = { type, stamp, sha256: hashes, projectId: fault === 'project' ? 'p2' : pid };
  window.dispatchEvent(
    Object.assign(new Event('message'), {
      data,
      source: fault === 'frame' ? {} : frame.contentWindow,
      origin: fault === 'origin' ? 'https://other.example' : portal.origin,
    }),
  );
}
const render = 'sf:vc-rendered';
const change = 'sf:variant-view';

test('기준 화면 → 자동 갱신 → 같은 판의 새 GLB 순서만 인정한다', async () => {
  const controller = new AbortController();
  const wait = vc.observe(frame, pid, path, controller.signal);
  const params = new URL(frame.src, portal).searchParams;
  expect([params.get('part'), params.get('vc_check'), params.get('embed')]).toEqual([
    path,
    '1',
    'tab',
  ]);
  send(render, 10, old);
  expect(await wait(false)).toEqual({ stamp: 10, sha256: [...old].sort() });
  send(change, 11, []);
  send(render, 11, fresh);
  expect(await wait(true)).toEqual({ stamp: 11, sha256: [...fresh].sort() });
  controller.abort();
});

for (const fault of [
  'origin',
  'frame',
  'project',
  '신호 없음',
  '기준 화면 전 신호',
  '동일 판',
  '역순',
  '이전 판',
  '판 불일치',
  '이전 지문',
  '잘못된 지문',
]) {
  test('자동 갱신 거절 · ' + fault, async () => {
    const controller = new AbortController();
    const wait = vc.observe(frame, pid, path, controller.signal);
    if (fault === '기준 화면 전 신호') send(change, 11, []);
    send(render, 10, old);
    if (fault === '역순') send(render, 11, fresh);
    const stamp = fault === '이전 판' ? 9 : fault === '동일 판' ? 10 : 11;
    if (!['신호 없음', '기준 화면 전 신호'].includes(fault)) send(change, stamp, [], fault);
    if (fault !== '역순') {
      const hashes =
        fault === '이전 지문' ? [...old].reverse() : fault === '잘못된 지문' ? ['abc'] : fresh;
      send(render, fault === '판 불일치' ? 12 : stamp, hashes);
    }
    if (['origin', 'frame', 'project'].includes(fault)) {
      send(change, 11, []);
      send(render, 11, fresh, fault);
    }
    // 유효한 응답이었다면 wait가 즉시 성공하므로 중단으로 실패를 위장할 수 없다.
    const pending = wait(true);
    controller.abort(new Error('확인 중단'));
    await expect(pending).rejects.toThrow('확인 중단');
  });
}

for (const fault of [
  '구버전',
  '실체 검사 미지원',
  '공유 정의',
  '같은 정의 두 자리',
  '원본을 사본으로 회신',
]) {
  test('설계 변경 전 차단 · ' + fault, async () => {
    const signal = new AbortController().signal;
    const placement = [1, 0, 0, 12, 0, 1, 0, 8, 0, 0, 1, 2, 0, 0, 0, 1];
    const origin = {
      project_name: '시제품',
      revision: { rev_seq: 1 },
      placement,
      check_later: { rest: { body: { at: pid, part: path } } },
    };
    const data = 'ISO-10303-21;\nVC';
    const digest = await sha256(new TextEncoder().encode(data).buffer);
    const file = { id: digest, origin, at: { x: 12, y: 8, z: 2 } };
    const design = { thickness: 0.5, outline: { kind: 'rect', w: 12 }, files: [file] };
    const rows = [{ id: 'VC-0001', version: 1, type: 'vc', body: design }];
    globalThis.fetch = async () => Response.json(rows);
    const [link] = await findLinks(pid, '시제품', signal);
    if (fault === '실체 검사 미지원')
      link.design.body.cadLayers = { mode: 'walls', rim: 'bottom', wick: [{}], post: [{}] };
    const product = { id: pid, name: '시제품', parts: 2, running: 0 };
    const project = '/apps/step_forge/api/projects/' + pid;
    const rest_path = '/api/projects/' + pid + '/artifacts/part_step/outer.step';
    const calls: string[] = [];
    let name = '';
    const callback = '/ccvcdev/api/auth/portal-callback';
    Object.assign(globalThis, {
      FileReader: class {
        result = 'data:application/step;base64,' + btoa(data);
        onload?: () => void;
        readAsDataURL() {
          this.onload?.();
        }
      },
    });
    globalThis.fetch = async (url, init) => {
      const u = String(url);
      calls.push((init?.method ?? 'GET') + ' ' + u);
      if (u === project) return Response.json(fault === '구버전' ? {} : { vc_view_check: true });
      if (u === project + '/tree')
        return Response.json({
          project: product.name,
          unit_system: 'mm',
          files: [{ relpath: 'set.step', sha256: digest }],
          nodes: [path, housing].map((p, i) => ({
            path: p,
            kind: 'instance',
            world_transform: placement,
            shape_def_id: i && fault !== '같은 정의 두 자리' ? 'frame' : 'vc',
          })),
          shape_defs: {
            vc: { instance_count: fault === '공유 정의' ? 2 : 1 },
            frame: { instance_count: 1 },
          },
        });
      if (u === '/thermalforge/api/records?type=vc') return Response.json(rows);
      if (u === project + '/export-part-step')
        return Response.json({
          project_id: pid,
          path,
          frame: 'world',
          units: 'mm',
          check: { same: true },
          origin,
          artifact: { rest_path, sha256: digest },
        });
      if (u === '/apps/step_forge' + rest_path) return new Response(data);
      if (u === '/systems/ccvcdev/launch')
        return Response.json({ mode: 'auto_post', action: callback, fields: {} });
      if (u === callback) return new Response();
      if (u === '/ccvcdev/api/auth/refresh') return Response.json({ access_token: 'demo' });
      if (u === '/ccvcdev/api/works/vc-detail')
        return Response.json({
          design: link.design,
          detail: {
            envelope: btoa(data),
            thickness_mm: 0.5,
            vapor: { thickness_mm: 0.2 },
            bodies: ['top_plate', 'bottom_plate', 'posts', 'wick_top', 'wick_bottom'].map(
              (name) => ({ name, solid_count: 1, volume_mm3: 1 }),
            ),
          },
        });
      if (u === project + '/export-step') {
        name = JSON.parse(String(init?.body)).variant.name;
        return Response.json({ job_id: 'j1' });
      }
      if (u === '/apps/step_forge/api/jobs/j1?full=true')
        return Response.json({
          project_id: pid,
          status: 'done',
          result: { variant: { name, project_id: pid, source_project: pid, imported: true } },
        });
      throw new Error('예상하지 못한 호출 ' + u);
    };
    const reports: Report[] = [];
    await vc.verify({ product, link, housing, length: 13, thickness: 0.5 }, frame, signal, (r) =>
      reports.push(r),
    );
    const last = reports.at(-1);
    expect(last?.passed).toBeFalsy();
    expect(last?.copy).toBeUndefined();
    if (fault === '원본을 사본으로 회신') {
      expect(last?.reason).toContain('설계안의 출처');
      expect(calls.filter((c) => c.startsWith('POST /apps/step_forge/'))).toEqual([
        'POST ' + project + '/export-part-step',
        'POST ' + project + '/export-step',
      ]);
    } else if (fault === '실체 검사 미지원') {
      expect(last?.reason).toContain('실체별');
      expect(calls).toEqual(['GET ' + project]);
    } else {
      expect(last?.reason).toContain(fault === '구버전' ? '실행판' : '공유');
      expect(calls).toEqual(
        fault === '구버전' ? ['GET ' + project] : ['GET ' + project, 'GET ' + project + '/tree'],
      );
    }
  });
}

const members = ['BOTTOM', 'SUPPORT/P1', 'SUPPORT/P2', 'TOP', 'WICK'];
function assembly(project: string) {
  const point = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const paths = ['VC', 'VC/SUPPORT', ...members.map((n) => 'VC/' + n), 'FRAME'];
  const ids = ['', '', 'cup', 'post', 'post', 'lid', 'wick', 'frame'];
  return {
    project,
    unit_system: 'mm',
    files: [{ relpath: 'sample.step', sha256: 'a'.repeat(64) }],
    nodes: paths.map((n, i) => ({
      path: '/' + project + '/' + n,
      name: n,
      kind: 'instance',
      shape_def_id: ids[i],
      transform: [...point],
      world_transform: [...point],
    })),
    shape_defs: Object.fromEntries(
      ids.map((id) => [id, { instance_count: id === 'post' ? 2 : 1 }]),
    ),
  };
}

test('VC에 속한 반복 기둥은 한 번만 교체하고 외부와 공유하는 정의는 거절한다', () => {
  const original = assembly('시제품'),
    copy = assembly('copy');
  const plan = vc.compareTree(original, copy, path, false, members);
  expect(plan).toEqual({ slot: '/copy/VC', groups: [[0], [1, 2], [3], [4]] });
  copy.nodes.at(-1)!.shape_def_id = 'post';
  expect(() => vc.compareTree(original, copy, path, false, members)).toThrow('공유');
});

test('하위 부품과 중간 마디의 상대 배치·절대 배치 및 누락을 검사한다', () => {
  const original = assembly('시제품');
  for (const fault of ['옮김', '중간 마디', '누락', '정의 분리']) {
    const copy = assembly('copy');
    if (fault === '옮김') copy.nodes[4].world_transform[3] = 3;
    if (fault === '중간 마디') copy.nodes[1].transform[3] = -2;
    if (fault === '누락') copy.nodes.pop();
    if (fault === '정의 분리') {
      copy.nodes[4].shape_def_id = 'post2';
      copy.shape_defs.post.instance_count = 1;
      copy.shape_defs.post2 = { instance_count: 1 };
    }
    expect(() => vc.compareTree(original, copy, path, false, members)).toThrow(/배치|공유/);
  }
  expect(() =>
    vc.compareTree(original, assembly('copy'), path, false, [...members.slice(0, -1), 'TOP']),
  ).toThrow('경로');
});

test('전체 미리보기 통과 후에만 사본에 기록하며 무변경 연산은 제외한다', async () => {
  const tree = assembly('copy'),
    groups = vc.vcTargets(tree, '/copy/VC', members);
  const incoming = { id: 'replacement', paths: members.map((_, i) => 'vc_' + i) };
  for (const refuse of [true, false]) {
    const log: string[] = [];
    let seq = 0;
    const api = {
      project: async (
        id: string,
        route: string,
        op: { dry_run: boolean; part: string; args: { from_part: string } },
      ) => {
        const i = members.findIndex((p) => op.part === '/copy/VC/' + p);
        expect(route).toBe('shape-op');
        expect(op.args.from_part).toBe('vc_' + i);
        log.push((op.dry_run ? 'preview' : 'record') + i);
        const failure = i === 1 ? 'no_op' : refuse && i === 4 ? 'invalid' : '';
        return {
          project_id: id,
          part: { path: op.part },
          dry_run: op.dry_run,
          seq: op.dry_run ? undefined : ++seq,
          result: failure ? 'failed' : op.dry_run ? 'preview' : 'recorded',
          failure: { code: failure },
        };
      },
    } as unknown as Parameters<typeof vc.replaceVc>[0];
    const trial = vc.replaceVc(api, 'copy', '/copy/VC', incoming, groups, members);
    if (refuse) await expect(trial).rejects.toThrow('VC 교체 실패');
    else await expect(trial).resolves.toBe(3);
    expect(log).toEqual([
      'preview0',
      'preview1',
      'preview3',
      'preview4',
      ...(refuse ? [] : ['record0', 'record3', 'record4']),
    ]);
  }
});

test('선택형은 중간 마디의 다른 부품을 제외하고 사본 경로와 솔리드 수를 검증한다', () => {
  const source = assembly('원본'),
    copy = assembly('사본');
  const names = ['VC/BOTTOM', 'VC/SUPPORT/P1', 'VC/SUPPORT/P2', 'VC/WICK'];
  const layout = { vc_selection: true, vc_member_counts: [1, 2, 2, 1] };
  for (const t of [source, copy]) {
    for (const [id, def] of Object.entries(t.shape_defs))
      Object.assign(def, { solid_count: id === 'post' ? 2 : 1 });
  }
  const check = () => vc.compareTree(source, copy, '/원본/VC/BOTTOM', false, names, layout);
  expect(check()).toEqual({ slot: '/사본/VC/BOTTOM', groups: [[0], [1, 2], [3]] });
  Object.assign(copy.shape_defs.post, { solid_count: 1 });
  expect(check).toThrow('솔리드');
  expect(() => vc.vcTargets(source, '/원본/FRAME', names, layout)).toThrow('대표');
  expect(() =>
    vc.vcTargets(source, '/원본/VC/BOTTOM', names.slice(0, 2), {
      vc_selection: true,
      vc_member_counts: [1, 2],
    }),
  ).toThrow('공유');
});
