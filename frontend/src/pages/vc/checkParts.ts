// ThermalForge의 설계판 출처를 확인하고 ComponentCore 외피와 HousingForge 접촉 결과를 검증한다.
type Origin = {
  project_name: string;
  placement: number[];
  revision: Record<string, unknown>;
  check_later: { rest: { body: { at: string; part: string; taken_as?: string } } };
};
type Attachment = { id: string; origin?: Origin; at?: { x: number; y: number; z: number } };
type Design = {
  thickness: number;
  outline: { kind: string; w?: number; points?: number[][] };
  wick?: { side: string };
  files?: Attachment[];
};
type RecordRow = { id: string; version: number; type: string; gone: boolean; body: Design };

export type VcLink = {
  key: string;
  version: number;
  path: string;
  length: number;
  thickness: number;
  origin: Origin;
  sha256: string;
  design: { body: Design; offset_mm: number[] };
};
export type Edited = { envelope: string; posts: number; vapor: number; wick: number };
export type Contact = {
  status: 'contact' | 'interference' | 'clearance';
  min_gap_mm: number;
  contact_area_mm2: number;
  interference_volume_mm3: number;
};

async function request<T>(
  app: string,
  path: string,
  signal: AbortSignal,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.method === 'POST') {
    const csrf = document.cookie.match(/(?:^|;)\s*hwax_csrf=([^;]+)/)?.[1];
    if (csrf) headers.set('X-CSRF-Token', decodeURIComponent(csrf));
  }
  const response = await fetch(path, {
    ...init,
    signal,
    headers,
    mode: 'same-origin',
    credentials: 'same-origin',
    redirect: 'error',
    cache: 'no-store',
  }).catch(() => {
    signal.throwIfAborted();
    throw new Error(app + '에 연결할 수 없습니다.');
  });
  if (!response.ok)
    throw new Error(app + ' 요청 실패 (' + response.status + '). 권한과 입력을 확인하세요.');
  const data = await response.json().catch(() => {
    signal.throwIfAborted();
    throw new Error(app + ' 응답을 읽을 수 없습니다.');
  });
  if (!data || typeof data !== 'object') throw new Error(app + ' 응답이 비어 있습니다.');
  return data;
}

function lengthOf(outline: Design['outline']): number {
  if (outline?.kind === 'rect') return outline.w ?? NaN;
  if (!['poly', 'path'].includes(outline?.kind) || !Array.isArray(outline.points)) return NaN;
  const x = outline.points.map((point) => point[0]);
  return Math.max(...x) - Math.min(...x);
}

export async function findLinks(
  pid: string,
  project: string,
  signal: AbortSignal,
): Promise<VcLink[]> {
  // 목록의 version이 현재 기준 판이다. POR이 지정된 부품은 latest와 다를 수 있다.
  const rows = await request<RecordRow[]>(
    'ThermalForge',
    '/thermalforge/api/records?type=vc',
    signal,
  );
  if (!Array.isArray(rows)) throw new Error('ThermalForge 설계판 목록이 올바르지 않습니다.');
  const links: VcLink[] = [];
  for (const row of rows) {
    if (row.type !== 'vc' || row.gone || !Array.isArray(row.body?.files)) continue;
    const files = row.body.files.filter((f) => f.origin);
    if (files.length !== 1) continue;
    const { id, origin, at } = files[0];
    const slot = origin?.check_later?.rest?.body;
    if (
      !origin ||
      origin.project_name !== project ||
      slot?.at !== pid ||
      !slot.part?.startsWith('/')
    )
      continue;
    const offset = [at?.x, at?.y, at?.z];
    const length = lengthOf(row.body.outline);
    const { thickness } = row.body;
    if (
      !/^VC-\d+$/.test(row.id) ||
      !Number.isInteger(row.version) ||
      row.version < 1 ||
      !/^[a-f0-9]{64}$/.test(id) ||
      !origin.revision ||
      !Array.isArray(origin.placement) ||
      origin.placement.length !== 16 ||
      !origin.placement.every(Number.isFinite) ||
      !at ||
      !offset.every(Number.isFinite) ||
      ![length, thickness].every((n) => Number.isFinite(n) && n > 0)
    )
      continue;
    // ThermalForge 설계 JSON 다운로드와 같은 물리량만 전달한다. 파일 배치점은 CAD 정의 원점과 다를 수 있다.
    const body = { ...row.body };
    for (const field of ['files', 'tests', 'memo', 'extra', 'vendor', 'partNo', 'stage'])
      Reflect.deleteProperty(body, field);
    links.push({
      key: row.id,
      version: row.version,
      path: slot.part,
      length,
      thickness,
      origin,
      sha256: id,
      design: { body, offset_mm: [at.x, at.y, at.z] },
    });
  }
  return links;
}

// REST의 객체 키 순서는 비교에서 제외한다. 판, 배치, 파일 식별값과 배열 순서는 보존한다.
function canonical(value: unknown) {
  return JSON.stringify(value, (_, v) =>
    v && typeof v === 'object' && !Array.isArray(v)
      ? Object.fromEntries(
          Object.keys(v)
            .sort()
            .map((key) => [key, v[key]]),
        )
      : v,
  );
}

export function assertOrigin(link: VcLink, origin: unknown, sha256: string): void {
  if (link.sha256 !== sha256 || canonical(link.origin) !== canonical(origin)) {
    throw new Error('ThermalForge 설계판과 StepForge 원본의 출처, 배치 또는 파일 지문이 다릅니다.');
  }
}

type Detail = {
  design: VcLink['design'];
  detail: {
    thickness_mm: number;
    envelope: string;
    vapor: { thickness_mm: number };
    bodies: { name: string; solid_count: number; volume_mm3: number }[];
  };
};

export async function edit(
  link: VcLink,
  length: number,
  thickness: number,
  token: string,
  signal: AbortSignal,
): Promise<Edited> {
  if (!token || ![length, thickness].every((n) => Number.isFinite(n) && n > 0)) {
    throw new Error('ComponentCore 로그인과 변경 치수를 확인하세요.');
  }
  const form = new FormData();
  form.set(
    'design',
    JSON.stringify(link.design, (key, value) => (key === 'src' ? undefined : value)),
  );
  if (length !== link.length) form.set('length_mm', String(length));
  if (thickness !== link.thickness) form.set('thickness_mm', String(thickness));
  const { design, detail } = await request<Detail>(
    'ComponentCore',
    '/ccvcdev/api/works/vc-detail',
    signal,
    {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + token },
      body: form,
    },
  );
  const layers = detail?.bodies;
  const vapor = detail?.vapor?.thickness_mm;
  if (
    !Array.isArray(layers) ||
    !detail.envelope ||
    !Number.isFinite(vapor) ||
    vapor <= 0 ||
    detail.thickness_mm !== thickness ||
    design?.body?.thickness !== thickness ||
    !(Math.abs(lengthOf(design.body.outline) - length) <= 1e-6) ||
    canonical(design.offset_mm) !== canonical(link.design.offset_mm) ||
    layers.some(
      (l) =>
        !Number.isInteger(l?.solid_count) ||
        l.solid_count < 1 ||
        !Number.isFinite(l.volume_mm3) ||
        l.volume_mm3 <= 0,
    )
  )
    throw new Error('ComponentCore 외피 치수, 배치 또는 증기 공간을 확인할 수 없습니다.');
  const required = ['bottom_plate', 'top_plate', 'posts'];
  if (link.design.body.wick?.side !== '위') required.push('wick_bottom');
  if (link.design.body.wick?.side !== '아래') required.push('wick_top');
  const posts = layers.find((l) => l.name === 'posts');
  if (
    !posts ||
    layers.length !== required.length ||
    !required.every((name) => layers.some((l) => l.name === name))
  ) {
    throw new Error('ComponentCore의 벽, 윅 또는 기둥이 설계판과 다릅니다.');
  }
  stepBytes(detail.envelope, 'ComponentCore');
  return { envelope: detail.envelope, posts: posts.solid_count, vapor, wick: required.length - 3 };
}

export async function sha256(bytes: ArrayBuffer): Promise<string> {
  if (!globalThis.crypto?.subtle)
    throw new Error('STEP 지문 확인에는 HTTPS 또는 로컬 포털이 필요합니다.');
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

function stepBytes(encoded: string, app = 'HousingForge') {
  let raw: string;
  try {
    raw = atob(encoded);
  } catch {
    throw new Error(app + ' STEP 인코딩이 올바르지 않습니다.');
  }
  if (!raw.startsWith('ISO-10303-21;') || raw.length > 32 * 1024 * 1024) {
    throw new Error(app + ' 검사에는 각각 32 MiB 이하의 STEP이 필요합니다.');
  }
  const bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  return bytes.buffer;
}

export async function contact(vc: string, housing: string, signal: AbortSignal): Promise<Contact> {
  const [left, right] = await Promise.all([sha256(stepBytes(vc)), sha256(stepBytes(housing))]);
  const result = await request<Contact & { vc_sha256: string; housing_sha256: string }>(
    'HousingForge',
    '/housingforge/housing/api/vc-contact',
    signal,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ vc_step_base64: vc, housing_step_base64: housing }),
    },
  );
  if (result?.vc_sha256 !== left || result.housing_sha256 !== right) {
    throw new Error('HousingForge 검사에 사용된 STEP 지문이 다릅니다.');
  }
  const { status, min_gap_mm, contact_area_mm2, interference_volume_mm3 } = result;
  if (
    !['clearance', 'contact', 'interference'].includes(status) ||
    ![min_gap_mm, contact_area_mm2, interference_volume_mm3].every(
      (n) => Number.isFinite(n) && n >= 0,
    ) ||
    (status !== 'interference' && interference_volume_mm3 > 0)
  ) {
    throw new Error('HousingForge 판정과 간섭 수치가 올바르지 않습니다.');
  }
  return { status, min_gap_mm, contact_area_mm2, interference_volume_mm3 };
}
