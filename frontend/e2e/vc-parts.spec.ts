// 합성 설계판과 모의 포털 응답으로 제품 출처, 변경 치수, 외피와 하우징 지문을 검증한다.
import { test, expect } from '@playwright/test';
import { assertOrigin, contact, edit, findLinks, sha256 } from '../src/pages/vc/checkParts';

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
