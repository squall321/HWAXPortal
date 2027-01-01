// ThermalForge의 설계판 출처를 확인하고 ComponentCore 외피와 HousingForge 접촉 결과를 검증한다.
type Origin = {
  project_name: string;
  placement: number[];
  vc_members?: string[];
  vc_selection?: boolean;
  vc_member_counts?: number[];
  revision: Record<string, unknown>;
  check_later: { rest: { body: { at: string; part: string; taken_as?: string } } };
};
type Attachment = {
  id: string;
  note?: string;
  origin?: Origin;
  at?: { x: number; y: number; z: number };
};
type Design = {
  thickness: number;
  outline: { kind: string; w?: number; points?: number[][] };
  wick?: { side: string };
  files?: Attachment[];
  cadAxes?: number[];
  cadLayers?: {
    mode: 'walls' | 'envelope';
    rim: string;
    wick: unknown[];
    post: unknown[];
    memberOrder?: number[];
    memberCounts?: number[];
  };
};
type RecordRow = { id: string; version: number; type: string; gone: boolean; body: Design };

export type VcLink = {
  key: string;
  proposed: boolean;
  version: number;
  path: string;
  length: number;
  thickness: number;
  origin: Origin;
  sha256: string;
  design: { body: Design; offset_mm: number[] };
};
export type Edited = {
  envelope: string;
  solids?: string;
  assembly?: string;
  solidCount?: number;
  placement?: number[];
  posts: number;
  vapor: number;
  wick: number;
};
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
  if (!response.ok) {
    if (path === baselineUrl) {
      const error = await response.json().catch(() => null);
      const reason = typeof error?.detail === 'string' ? error.detail.slice(0, 320) : '';
      if (response.status === 404)
        throw new Error('ThermalForge 기준판 자동 생성 기능과 실행판을 확인하세요.');
      if (reason) throw new Error('ThermalForge · ' + reason);
    }
    throw new Error(app + ' 요청 실패 (' + response.status + '). 권한과 입력을 확인하세요.');
  }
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
    if (
      row.type !== 'vc' ||
      row.gone ||
      !/^VC-\d+$/.test(row.id) ||
      !Number.isInteger(row.version) ||
      row.version < 1
    )
      continue;
    const link = readLink(pid, project, row.body, row);
    if (link) links.push(link);
  }
  return links;
}

export type Choice = {
  path: string;
  link?: VcLink;
  manual?: boolean;
  count?: number;
  selection?: string[];
};

export function namedVc(path: string) {
  const leaf = path
    .split('/')
    .pop()!
    .replace(/\.st(e)?p$/i, '');
  return (
    /(?:^|[^a-z])(?:vc|vapou?r[ _-]*chamber)(?:$|[^a-z])|베이퍼[ _-]*챔버/i.test(leaf) &&
    !/(tape|film|pad|adhesive|gasket|bracket|label|wick|pillar|post|테이프|필름|패드|윅|기둥)/i.test(
      leaf,
    )
  );
}

export const namedWick = (path: string) =>
  /(?:^|[^a-z])wicks?(?:$|[^a-z])|윅/i.test(path.split('/').pop()!);
export const namedPost = (path: string) =>
  /(?:^|[^a-z])(?:post|pillar)s?(?:$|[^a-z])|기둥/i.test(path.split('/').pop()!);

export function vcChoices(
  parts: string[],
  links: VcLink[],
  assemblies: string[] = [],
  multi = new Set<string>(),
): Choice[] {
  const hasMultiple = new Set<string>();
  // 중간 마디가 있는 기둥도 포함한다. 제품 전체를 VC로 선택하거나 알려진 VC의 벽 하나를 따로 고르지 않는다.
  const counts = new Map<string, number>();
  const wicks = new Set<string>();
  const posts = new Set<string>();
  function ancestors(path: string) {
    const paths = [];
    for (let i = path.lastIndexOf('/'); i > 0; i = path.lastIndexOf('/', i - 1))
      paths.push(path.slice(0, i));
    return paths;
  }
  for (const p of parts) {
    const wick = namedWick(p),
      post = namedPost(p);
    for (const path of ancestors(p)) {
      counts.set(path, (counts.get(path) ?? 0) + 1);
      if (multi.has(p)) hasMultiple.add(path);
      if (wick) wicks.add(path);
      if (post) posts.add(path);
    }
  }
  const groups = assemblies.filter(
    (p) => (counts.get(p) ?? 0) >= (hasMultiple.has(p) ? 2 : 3) && counts.get(p)! < parts.length,
  );
  const linked = new Set(links.map((v) => v.path));
  // 품번만 있는 조립 마디는 윅과 기둥을 함께 포함하는 가장 가까운 마디를 후보로 제안한다.
  const candidates = groups.filter(
    (p) => linked.has(p) || namedVc(p) || (wicks.has(p) && posts.has(p)),
  );
  const parents = new Set(candidates.flatMap(ancestors));
  const known = new Set(candidates.filter((p) => linked.has(p) || namedVc(p) || !parents.has(p)));
  const visible = [...groups, ...parts].filter((p) => !ancestors(p).some((a) => known.has(a)));
  const choices: Choice[] = [],
    other: Choice[] = [];
  for (const path of visible) {
    const choice = counts.has(path) ? { path, count: counts.get(path) } : { path };
    if (linked.has(path)) {
      for (const link of links.filter((v) => v.path === path)) choices.push({ ...choice, link });
    } else if (known.has(path) || namedVc(path)) choices.push(choice);
    else other.push({ ...choice, manual: true });
  }
  return [...choices, ...other];
}

function readLink(
  pid: string,
  project: string,
  source: Design,
  row?: RecordRow,
): VcLink | undefined {
  if (!Array.isArray(source?.files)) return;
  const files = source.files.filter((f) => f.origin);
  if (files.length !== 1) return;
  const { id, origin, at } = files[0];
  const slot = origin?.check_later?.rest?.body;
  if (!origin || origin.project_name !== project || slot?.at !== pid || !slot.part?.startsWith('/'))
    return;
  const offset = [at?.x, at?.y, at?.z];
  const length = lengthOf(source.outline);
  const { thickness } = source;
  if (
    !/^[a-f0-9]{64}$/.test(id) ||
    !origin.revision ||
    !Array.isArray(origin.placement) ||
    origin.placement.length !== 16 ||
    !origin.placement.every(Number.isFinite) ||
    !at ||
    !offset.every(Number.isFinite) ||
    ![length, thickness].every((n) => Number.isFinite(n) && n > 0)
  )
    return;
  // ThermalForge 설계 JSON 다운로드와 같은 물리량만 전달한다. 파일 배치점은 CAD 정의 원점과 다를 수 있다.
  const body = { ...source };
  for (const field of ['files', 'tests', 'memo', 'extra', 'vendor', 'partNo', 'stage'])
    Reflect.deleteProperty(body, field);
  return {
    key: row?.id ?? '',
    version: row?.version ?? 0,
    proposed: !body.cadLayers && files[0].note === 'StepForge VC 자동 기준판',
    path: slot.part,
    length,
    thickness,
    origin,
    sha256: id,
    design: { body, offset_mm: [at.x, at.y, at.z] },
  };
}

const baselineUrl = '/thermalforge/api/stepforge/vc-baseline';
function baseline<T>(
  project: string,
  part: string,
  origin: unknown,
  sha256: string,
  save: boolean,
  signal: AbortSignal,
) {
  return request<T>('ThermalForge', baselineUrl, signal, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ project, part, origin, sha256, save }),
  });
}

export async function previewBaseline(
  pid: string,
  project: string,
  path: string,
  origin: unknown,
  digest: string,
  signal: AbortSignal,
) {
  const data = await baseline<{ body: Design; created: boolean; difference_mm3: number }>(
    pid,
    path,
    origin,
    digest,
    false,
    signal,
  );
  const link = readLink(pid, project, data.body);
  if (
    !link ||
    link.path !== path ||
    data.created !== false ||
    !Number.isFinite(data.difference_mm3) ||
    data.difference_mm3 < 0 ||
    data.difference_mm3 > 1e-6
  )
    throw new Error('원본과 기준판 미리보기의 VC 외피가 일치하지 않습니다.');
  assertOrigin(link, origin, digest);
  return link;
}

export async function saveBaseline(pid: string, preview: VcLink, signal: AbortSignal) {
  const { path, origin, sha256 } = preview;
  const saved = await baseline<{ id: string; version: number; created: boolean }>(
    pid,
    path,
    origin,
    sha256,
    true,
    signal,
  );
  const links = await findLinks(pid, origin.project_name, signal);
  const link = links.find(
    (row) => row.key === saved.id && row.version === saved.version && row.path === path,
  );
  if (
    !link ||
    typeof saved.created !== 'boolean' ||
    canonical(link.design) !== canonical(preview.design)
  )
    throw new Error('저장된 기준판과 미리보기가 다릅니다. 제품을 다시 선택하세요.');
  assertOrigin(link, origin, sha256);
  return { link, created: saved.created };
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
    solid_step?: string;
    assembly_step?: string;
    solid_count?: number;
    placement?: number[];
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
  const { cadAxes, cadLayers } = link.design.body;
  if (
    canonical(design.body.cadAxes) !== canonical(cadAxes) ||
    canonical(design.body.cadLayers) !== canonical(cadLayers)
  )
    throw new Error('ComponentCore가 원래 VC 방향 또는 내부 단면을 보존하지 않았습니다.');
  if (cadAxes || cadLayers) {
    const a = cadAxes ?? [1, 0, 0, 0, 1, 0, 0, 0, 1];
    const [x, y, z] = link.design.offset_mm;
    const expected = [a[0], a[1], a[2], x, a[3], a[4], a[5], y, a[6], a[7], a[8], z, 0, 0, 0, 1];
    if (
      a.length !== 9 ||
      !a.every(Number.isFinite) ||
      canonical(detail.placement) !== canonical(expected)
    )
      throw new Error('내보낸 VC의 기준점 또는 방향이 다릅니다.');
  }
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
  const edited: Edited = {
    envelope: detail.envelope,
    posts: posts.solid_count,
    vapor,
    wick: required.length - 3,
  };
  if (cadAxes || cadLayers) edited.placement = detail.placement;
  if (cadLayers) {
    const count =
      cadLayers.mode === 'envelope' || cadLayers.rim === 'shell'
        ? 1 + edited.posts + edited.wick
        : layers.reduce((sum, layer) => sum + layer.solid_count, 0);
    if (
      !detail.solid_step ||
      detail.solid_count !== count ||
      edited.posts !== cadLayers.post.length ||
      edited.wick !== cadLayers.wick.length
    )
      throw new Error('원본 VC의 윅과 기둥을 포함한 솔리드 수가 다릅니다.');
    stepBytes(detail.solid_step, 'ComponentCore');
    edited.solids = detail.solid_step;
    edited.solidCount = count;
  }
  const members = link.origin.vc_members;
  if (members) {
    const order = cadLayers?.memberOrder;
    const counts = link.origin.vc_member_counts;
    if (
      canonical(counts) !== canonical(cadLayers?.memberCounts) ||
      (counts &&
        (counts.length !== members.length || counts.some((n) => !Number.isInteger(n) || n < 1)))
    )
      throw new Error('기준판의 부품별 솔리드 수가 StepForge와 다릅니다.');
    const total = counts ? counts.reduce((a, b) => a + b, 0) : members.length;
    if (
      !detail.assembly_step ||
      !order ||
      order.length !== total ||
      new Set(order).size !== total ||
      order.some((i) => !Number.isInteger(i) || i < 0 || i >= total) ||
      edited.solidCount !== total
    )
      throw new Error('VC 조립 부품과 변경 실체의 대응을 확인할 수 없습니다.');
    stepBytes(detail.assembly_step, 'ComponentCore');
    edited.assembly = detail.assembly_step;
  }
  return edited;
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
