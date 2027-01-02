// 합성 설계판과 모의 포털 응답으로 제품 출처, 변경 치수, 외피와 하우징 지문을 검증한다.
import { test, expect } from '@playwright/test';
import { selectedChoice, productChoices, outsideVc } from '../src/pages/vc/selection';
import {
  assertOrigin,
  contact,
  edit,
  findLinks,
  previewBaseline,
  saveBaseline,
  sha256,
  vcChoices,
} from '../src/pages/vc/checkParts';

const signal = new AbortController().signal;
const origin = {
  project_name: '제품A',
  revision: { decided: true, rev_seq: 1 },
  placement: [1, 0, 0, 20, 0, 1, 0, 10, 0, 0, 1, 1, 0, 0, 0, 1],
  check_later: { rest: { body: { at: 'p1', part: '/제품A/모듈/VC', taken_as: 'fixture' } } },
};
const file = { id: 'a'.repeat(64), origin, at: { x: 19, y: 8, z: 1 } };
const body = {
  files: [file],
  memo: '내부용',
  vendor: '내부용',
  thickness: 0.5,
  wick: { side: '양쪽', src: '내부용' },
  outline: {
    kind: 'poly',
    points: [
      [-1, 0],
      [9, 0],
      [9, 2],
      [-1, 2],
    ],
  },
};
const row = { id: 'VC-0001', type: 'vc', version: 2, latest: 4, por: 2, gone: 0, body };
const envelope = btoa('ISO-10303-21;\nVC');
const housing = btoa('ISO-10303-21;\nFRAME');
const originalFetch = globalThis.fetch;
const cookie = { cookie: '' };

test.beforeEach(() => {
  cookie.cookie = 'session=demo; hwax_csrf=example%20value';
  Object.defineProperty(globalThis, 'document', { configurable: true, value: cookie });
  globalThis.fetch = async () => Response.json([row]);
});
test.afterEach(() => {
  Reflect.deleteProperty(globalThis, 'document');
  globalThis.fetch = originalFetch;
});

test('연결된 기준 판만 선택하고 원본 파일과 개정·배치를 대조한다', async () => {
  const wrongFile = (f: unknown) => ({ ...row, body: { ...body, files: [f] } });
  globalThis.fetch = async (path, init) => {
    expect(path).toBe('/thermalforge/api/records?type=vc');
    expect(init?.credentials).toBe('same-origin');
    expect(new Headers(init?.headers).has('Authorization')).toBeFalsy();
    return Response.json([
      row,
      { ...row, gone: 1 },
      { ...row, body: { ...body, files: [file, file] } },
      wrongFile({ ...file, at: undefined }),
      wrongFile({ ...file, origin: { ...origin, placement: [1] } }),
      wrongFile({ ...file, origin: { ...origin, project_name: '제품B' } }),
      wrongFile({
        ...file,
        origin: {
          ...origin,
          check_later: { rest: { body: { at: 'p2', part: '/제품A/모듈/VC' } } },
        },
      }),
    ]);
  };
  const links = await findLinks('p1', '제품A', signal);
  expect(links).toHaveLength(1);
  const [link] = links;
  expect(link).toMatchObject({
    key: row.id,
    version: 2,
    path: '/제품A/모듈/VC',
    length: 10,
    thickness: 0.5,
    design: { offset_mm: [19, 8, 1] },
  });
  expect(() =>
    assertOrigin(link, Object.fromEntries(Object.entries(origin).reverse()), file.id),
  ).not.toThrow();
  expect(() => assertOrigin(link, origin, 'b'.repeat(64))).toThrow('지문');
  expect(() => assertOrigin(link, { ...origin, revision: { rev_seq: 2 } }, file.id)).toThrow(
    '출처',
  );
  expect(() =>
    assertOrigin(link, { ...origin, placement: origin.placement.slice().reverse() }, file.id),
  ).toThrow('배치');
});

test('기준안과 변경안의 배치와 윅을 확인하고 개인 정보와 첨부는 전송하지 않는다', async () => {
  const [link] = await findLinks('p1', '제품A', signal);
  let fault = '';
  globalThis.fetch = async (path, init) => {
    expect(path).toBe('/ccvcdev/api/works/vc-detail');
    const headers = new Headers(init?.headers);
    expect(headers.get('Authorization')).toBe('Bearer demo');
    expect(headers.get('X-CSRF-Token')).toBe('example value');
    const form = init?.body as FormData;
    const json = String(form.get('design'));
    expect(json).not.toContain('내부용');
    expect(json).not.toContain('files');
    const design = JSON.parse(json);
    expect(design.offset_mm).toEqual([19, 8, 1]);
    expect(design.body.thickness).toBe(0.5);
    if (form.has('length_mm')) {
      expect(form.get('length_mm')).toBe('12');
      expect(form.get('thickness_mm')).toBe('0.6');
      design.body.outline.points[1][0] = design.body.outline.points[2][0] = 11;
      design.body.thickness = 0.6;
    } else expect(form.has('thickness_mm')).toBeFalsy();
    if (fault === 'offset') design.offset_mm[1] += 1;
    const bodies = ['bottom_plate', 'posts', 'top_plate', 'wick_bottom', 'wick_top']
      .filter((n) => n !== fault)
      .map((name) => ({ name, solid_count: name === 'posts' ? 20 : 1, volume_mm3: 1 }));
    return Response.json({
      design,
      detail: {
        envelope,
        thickness_mm: design.body.thickness,
        vapor: { thickness_mm: 0.2 },
        bodies,
      },
    });
  };
  for (const [length, thickness] of [
    [10, 0.5],
    [12, 0.6],
  ]) {
    expect(await edit(link, length, thickness, 'demo', signal)).toEqual({
      envelope,
      posts: 20,
      wick: 2,
      vapor: 0.2,
    });
  }
  fault = 'wick_top';
  await expect(edit(link, 12, 0.6, 'demo', signal)).rejects.toThrow('윅');
  fault = 'offset';
  await expect(edit(link, 12, 0.6, 'demo', signal)).rejects.toThrow('배치');
});

test('하우징 검사 양쪽의 STEP 원본 지문과 간섭 수치를 확인한다', async () => {
  // 위 합성 STEP 원문에 대해 sha256sum으로 독립 산출한 값이다.
  const vcHash = 'fe139162a886d1343c27b88d9d4cfd03e1b89786b4a16574bfc45366ffef93f2';
  const frameHash = 'fa5a38b3b4e341ddfc34a44d306396009d0d92623992040732cddc275ddd8df5';
  expect(await sha256(new TextEncoder().encode(atob(envelope)).buffer)).toBe(vcHash);
  const expected = {
    status: 'contact',
    min_gap_mm: 0,
    contact_area_mm2: 5,
    interference_volume_mm3: 0,
  };
  const response = { ...expected, vc_sha256: vcHash, housing_sha256: frameHash };
  globalThis.fetch = async (url, init) => {
    expect(url).toBe('/housingforge/housing/api/vc-contact');
    const headers = new Headers(init?.headers);
    expect(headers.has('Authorization')).toBeFalsy();
    expect(headers.get('X-CSRF-Token')).toBe(cookie.cookie ? 'example value' : null);
    expect(init?.redirect).toBe('error');
    expect(JSON.parse(String(init?.body))).toEqual({
      vc_step_base64: envelope,
      housing_step_base64: housing,
    });
    return Response.json(response);
  };
  expect(await contact(envelope, housing, signal)).toEqual(expected);
  cookie.cookie = '';
  expect(await contact(envelope, housing, signal)).toEqual(expected);
  for (const key of ['vc_sha256', 'housing_sha256'] as const) {
    const hash = response[key];
    response[key] = 'b'.repeat(64);
    await expect(contact(envelope, housing, signal)).rejects.toThrow('지문');
    response[key] = hash;
  }
  response.interference_volume_mm3 = 1;
  await expect(contact(envelope, housing, signal)).rejects.toThrow('간섭');
  response.status = 'interference';
  expect((await contact(envelope, housing, signal)).status).toBe('interference');
});

test('권한 실패나 취소 시 다음 앱으로 넘어가지 않는다', async () => {
  globalThis.fetch = async () => new Response('제한된 정보', { status: 403 });
  await expect(findLinks('p1', '제품A', signal)).rejects.toThrow(/ThermalForge.*403/);
  const controller = new AbortController();
  controller.abort();
  globalThis.fetch = async () => {
    throw new Error('network');
  };
  await expect(findLinks('p1', '제품A', controller.signal)).rejects.toThrow(/aborted/i);
});

test('기존 기준판이 없는 VC 자리는 생성 후보에 두고 부착물과 알 수 없는 이름은 직접 고른다', async () => {
  const [known] = await findLinks('p1', '제품A', signal);
  const another = '/제품A/모듈/Vapour Chamber.step';
  const other = ['/제품A/부품/VC_PAD', '/제품A/부품/VC-TAPE', '/제품A/SERVICE', '/제품A/부품/0001'];
  const found = vcChoices([known.path, ...other, another], [known]);
  expect(found.filter((v) => !v.manual)).toEqual([
    { path: known.path, link: known },
    { path: another },
  ]);
  expect(found.filter((v) => v.manual).map((v) => v.path)).toEqual(other);
  for (const name of ['VC', 'VC_1', 'VAPORCHAMBER', '베이퍼 챔버']) {
    expect(vcChoices(['/제품A/' + name], [known])).toEqual([{ path: '/제품A/' + name }]);
  }
});

test('미리보기와 실제 저장 요청을 구분하고 저장된 POR을 다시 읽어 대조한다', async () => {
  const path = origin.check_later.rest.body.part;
  const source = { ...body, files: [{ ...file, note: 'StepForge VC 자동 기준판' }] };
  const calls: string[] = [];
  let changed = false;
  globalThis.fetch = async (url, init) => {
    if (url === '/thermalforge/api/records?type=vc') {
      calls.push('목록');
      return Response.json([{ ...row, body: changed ? { ...source, thickness: 0.72 } : source }]);
    }
    expect(url).toBe('/thermalforge/api/stepforge/vc-baseline');
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('example value');
    const ask = JSON.parse(String(init?.body));
    expect(ask).toEqual({ project: 'p1', part: path, sha256: file.id, origin, save: ask.save });
    calls.push(ask.save ? '저장' : '미리보기');
    return Response.json(
      ask.save
        ? { id: row.id, version: row.version, created: !changed }
        : { body: source, created: false, difference_mm3: 0 },
    );
  };
  const preview = await previewBaseline('p1', '제품A', path, origin, file.id, signal);
  expect(calls).toEqual(['미리보기']);
  expect(preview).toMatchObject({
    key: '',
    version: 0,
    proposed: true,
    length: 10,
    thickness: 0.5,
  });
  expect(await saveBaseline('p1', preview, signal)).toMatchObject({
    created: true,
    link: { key: row.id, version: row.version, proposed: true },
  });
  expect(calls).toEqual(['미리보기', '저장', '목록']);
  changed = true;
  await expect(saveBaseline('p1', preview, signal)).rejects.toThrow('미리보기');
});

test('추출할 수 없는 단차, 외피 불일치, 배치나 지문이 다른 판은 사본 생성으로 넘기지 않는다', async () => {
  const preview = () =>
    previewBaseline('p1', '제품A', origin.check_later.rest.body.part, origin, file.id, signal);
  globalThis.fetch = async () =>
    Response.json({ detail: '단차를 복원할 수 없습니다.' }, { status: 422 });
  await expect(preview()).rejects.toThrow('단차');
  for (const data of [
    { difference_mm3: 0.001 },
    { difference_mm3: null },
    { created: true },
    { body: { ...body, files: [{ ...file, id: 'c'.repeat(64) }] } },
    {
      body: { ...body, files: [{ ...file, origin: { ...origin, placement: Array(16).fill(1) } }] },
    },
  ]) {
    globalThis.fetch = async () =>
      Response.json({ created: false, body, difference_mm3: 0, ...data });
    await expect(preview()).rejects.toThrow();
  }
});

test('조립 마디 아래의 윅·기둥이나 벽 하나를 VC 전체로 사용하지 않는다', async () => {
  const parts = ['WICK_BOTTOM', 'POST_1', 'VC_LID', 'BOTTOM_CUP'].map((v) => '/제품/VC/' + v);
  expect(vcChoices([...parts, '/제품/FRAME'], [], ['/제품/VC'])).toEqual([
    { path: '/제품/VC', count: 4 },
    { path: '/제품/FRAME', manual: true },
  ]);
});

test('원래 방향과 구멍·기둥 단면을 유지한 복수 실체 STEP만 재조립한다', async () => {
  const cadAxes = [1, 0, 0, 0, 0, -1, 0, 1, 0];
  const cadLayers = { mode: 'walls', rim: 'bottom', wick: [{}, {}], post: [{ x: 1 }, { x: 3 }] };
  globalThis.fetch = async () =>
    Response.json([
      {
        ...row,
        body: {
          ...body,
          cadAxes,
          cadLayers,
          files: [{ ...file, note: 'StepForge VC 자동 기준판' }],
        },
      },
    ]);
  const [link] = await findLinks('p1', '제품A', signal);
  expect(link.proposed).toBe(false);
  const solids = btoa('ISO-10303-21;\nMULTI');
  const placement = [1, 0, 0, 19, 0, 0, -1, 8, 0, 1, 0, 1, 0, 0, 0, 1];
  for (const fault of ['', '방향', '단면', '실체', '누락']) {
    globalThis.fetch = async (_, init) => {
      const design = JSON.parse(String((init?.body as FormData).get('design')));
      if (fault === '단면') design.body.cadLayers.post[0].x += 1;
      return Response.json({
        design,
        detail: {
          envelope,
          placement: fault === '방향' ? origin.placement : placement,
          thickness_mm: 0.5,
          vapor: { thickness_mm: 0.25 },
          solid_step: fault === '누락' ? undefined : solids,
          solid_count: fault === '실체' ? 5 : 6,
          bodies: ['bottom_plate', 'top_plate', 'wick_top', 'wick_bottom', 'posts'].map((name) => ({
            name,
            solid_count: name === 'posts' ? 2 : 1,
            volume_mm3: 1,
          })),
        },
      });
    };
    const result = edit(link, 10, 0.5, 'demo', signal);
    if (!fault)
      await expect(result).resolves.toMatchObject({
        envelope,
        solids,
        placement,
        solidCount: 6,
        posts: 2,
      });
    else await expect(result).rejects.toThrow(/단면|방향|솔리드/);
  }
});

test('품번만 있는 조립 마디도 윅과 중첩된 기둥을 한 번만 묶고 같은 경로의 기준판을 우선한다', async () => {
  const slot = '/제품/모듈/1001';
  const leaves = ['CUP', 'TOP', 'WICK', 'SUPPORT/POST_1', 'SUPPORT/POST_2', 'SUPPORT/POST_3'].map(
    (p) => slot + '/' + p,
  );
  const parts = [...leaves, '/제품/모듈/PCB', '/제품/FRAME'];
  const groups = ['/제품/모듈', slot, slot + '/SUPPORT'];
  expect(vcChoices(parts, [], groups).filter((v) => !v.manual)).toEqual([{ path: slot, count: 6 }]);
  const [link] = await findLinks('p1', '제품A', signal);
  link.path = slot;
  const choices = vcChoices(parts, [link], groups);
  expect(choices[0]).toEqual({ path: slot, count: 6, link });
  expect(choices.some((c) => c.path.startsWith(slot + '/'))).toBe(false);
});

test('독립 부품 순서와 조립 STEP이 모두 있어야 한다', async () => {
  const [link] = await findLinks('p1', '제품A', signal);
  link.origin.vc_members = ['BOTTOM', 'POST', 'TOP', 'WICK1', 'WICK2'];
  const assembly = btoa('ISO-10303-21;\nASSEMBLY');
  for (const fault of ['', '누락', '순서']) {
    link.design.body.cadLayers = {
      mode: 'walls',
      rim: 'bottom',
      post: [{}],
      wick: [{}, {}],
      memberOrder: [0, 2, 3, 4, fault === '순서' ? 2 : 1],
    };
    globalThis.fetch = async () =>
      Response.json({
        design: link.design,
        detail: {
          envelope,
          solid_count: 5,
          solid_step: envelope,
          assembly_step: fault === '누락' ? undefined : assembly,
          placement: [1, 0, 0, 19, 0, 1, 0, 8, 0, 0, 1, 1, 0, 0, 0, 1],
          thickness_mm: 0.5,
          vapor: { thickness_mm: 0.25 },
          bodies: ['bottom_plate', 'top_plate', 'wick_bottom', 'wick_top', 'posts'].map((name) => ({
            name,
            volume_mm3: 2,
            solid_count: 1,
          })),
        },
      });
    const response = edit(link, 10, 0.5, 'demo', signal);
    if (fault) await expect(response).rejects.toThrow('대응');
    else await expect(response).resolves.toMatchObject({ assembly, solidCount: 5 });
  }
});

test('섞여 있는 VC는 회전한 부품들의 세계 범위에서만 묶고 이전 선택을 다시 연다', async () => {
  const paths = [
    'A/POSTS',
    'B/WICK_BOTTOM',
    'VC_BOTTOM_CUP',
    'VC_TOP_LID',
    'A/BRACKET',
    'B/BATTERY',
    'FRAME',
    'C/POST_4',
  ];
  const nodes = paths.map((name, i) => ({
    path: '/제품A/' + name,
    name,
    kind: 'instance',
    shape_def_id: name,
    world_transform: [0, -1, 0, i === 7 ? 200 : 2, 1, 0, 0, 5, 0, 0, 1, 0, 0, 0, 0, 1],
  }));
  const tree = {
    project: '제품A',
    unit_system: 'mm',
    files: [],
    nodes,
    shape_defs: Object.fromEntries(
      paths.map((name) => [
        name,
        {
          instance_count: 1,
          solid_count: name === 'A/POSTS' ? 5 : 1,
          bbox: [0, 0, 0, 80, 48, 0.46],
        },
      ]),
    ),
  };
  const found = productChoices(tree, [], nodes).filter((c) => !c.manual);
  expect(found).toEqual([{ path: '/제품A/VC_BOTTOM_CUP', count: 4, selection: paths.slice(0, 4) }]);
  const [link] = await findLinks('p1', '제품A', signal);
  link.path = found[0].path;
  link.origin.vc_members = found[0].selection;
  link.origin.vc_selection = true;
  const choices = productChoices(tree, [link], nodes);
  expect(choices.filter((c) => !c.manual)).toEqual([{ ...found[0], link }]);
  expect(
    outsideVc(
      nodes.map((n) => n.path),
      link,
    ),
  ).toEqual(nodes.slice(4).map((n) => n.path));
  expect(
    selectedChoice(
      '제품A',
      nodes
        .slice(0, 4)
        .reverse()
        .map((n) => n.path),
      choices,
    ).link,
  ).toBe(link);
});

test('여러 솔리드가 들어 있는 두 부품 조립체도 기존 VC 마디 경로를 유지한다', () => {
  const parts = ['/제품/VC/BODY', '/제품/VC/WICK_POSTS', '/제품/FRAME'];
  expect(vcChoices(parts, [], ['/제품/VC'], new Set([parts[1]]))[0]).toEqual({
    path: '/제품/VC',
    count: 2,
  });
});

test('부품의 솔리드 합계가 같아도 기준판에서 경계나 순서가 바뀌면 거절한다', async () => {
  const [link] = await findLinks('p1', '제품A', signal);
  link.origin.vc_members = ['POSTS', 'WALLS_WICKS'];
  link.origin.vc_member_counts = [2, 4];
  const layers = {
    mode: 'walls' as const,
    rim: 'bottom',
    post: [{}, {}],
    wick: [{}, {}],
    memberOrder: [0, 1, 2, 3, 4, 5],
    memberCounts: [2, 4],
  };
  link.design.body.cadLayers = layers;
  globalThis.fetch = async () =>
    Response.json({
      design: link.design,
      detail: {
        envelope,
        thickness_mm: 0.5,
        placement: [1, 0, 0, 19, 0, 1, 0, 8, 0, 0, 1, 1, 0, 0, 0, 1],
        solid_count: 6,
        solid_step: envelope,
        assembly_step: envelope,
        vapor: { thickness_mm: 0.25 },
        bodies: ['bottom_plate', 'top_plate', 'wick_top', 'wick_bottom', 'posts'].map((name) => ({
          name,
          solid_count: name === 'posts' ? 2 : 1,
          volume_mm3: 1,
        })),
      },
    });
  await expect(edit(link, 10, 0.5, 'test', signal)).resolves.toMatchObject({ solidCount: 6 });
  layers.memberCounts = [3, 3];
  await expect(edit(link, 10, 0.5, 'test', signal)).rejects.toThrow('부품별');
  layers.memberCounts = [2, 4];
  layers.memberOrder[3] = 4;
  await expect(edit(link, 10, 0.5, 'test', signal)).rejects.toThrow('대응');
});
