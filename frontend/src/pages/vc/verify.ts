// 원본 지문을 고정하고 별도 설계안 하나에서만 교체·재조립과 브라우저 응답 검증을 진행한다.
import {
  assertOrigin,
  contact,
  edit,
  findLinks,
  saveBaseline,
  type Contact,
  type Edited,
  type VcLink,
} from './checkParts';
import {
  componentToken,
  ensure,
  instances,
  modelUrl,
  safeId,
  step,
  type Product,
  type Tree,
  type Variant,
} from './step';

export const stages = [
  '기준판 연결과 원본 대조',
  '사본과 기준 3D 생성',
  '기준 형상·접촉 검사',
  'VC 상세 편집',
  '사본 재조립',
  '자동 갱신·STEP 대조',
  '접촉·간섭·원본 확인',
];
export type Options = {
  product: Product;
  link: VcLink;
  housing: string;
  length: number;
  thickness: number;
};
type Render = { stamp: number; sha256: string[] };
type Check = Render & {
  parts: number;
  difference_mm3: number;
  solid_count?: number;
  member_count?: number;
  solids_difference_mm3?: number;
  interferences: { path: string; volume_mm3: number }[];
};
type Measurement = Omit<Edited, 'envelope' | 'solids' | 'assembly'> &
  Contact &
  Pick<
    Check,
    'parts' | 'solids_difference_mm3' | 'difference_mm3' | 'interferences' | 'stamp' | 'sha256'
  > & {
    files: number;
  };
export type Report = {
  stage: number;
  baseline?: { id: string; version: number; created: boolean; proposed: boolean };
  copy?: string;
  name?: string;
  part?: string;
  before?: Measurement;
  after?: Measurement;
  original?: boolean;
  automatic?: boolean;
  members?: string[];
  member_counts?: number[];
  selection?: boolean;
  replacements?: number;
  operation?: string;
  reason?: string;
  passed?: boolean;
};
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const local = (p: string) => p.slice(p.indexOf('/', 1));

type Layout = Pick<VcLink['origin'], 'vc_selection' | 'vc_member_counts'>;

// 동일 정의를 공유하는 기둥은 한 번만 교체한다. 선택한 VC 밖에서 쓰이는 정의는 건드리지 않는다.
export function vcTargets(tree: Tree, slot: string, members?: string[], layout: Layout = {}) {
  const parts = instances(tree);
  const root = layout.vc_selection ? '/' + tree.project : slot;
  const paths = members ? members.map((name) => root + '/' + name) : [slot];
  const selected = new Set(paths);
  const targets =
    members && !layout.vc_selection
      ? parts.filter((p) => p.path.startsWith(slot + '/'))
      : parts.filter((p) => selected.has(p.path));
  const byPath = new Map(targets.map((p) => [p.path, p]));
  const counts = layout.vc_member_counts;
  ensure(
    !layout.vc_selection || (members && selected.has(slot)),
    '대표 부품이 VC 선택에 없습니다.',
  );
  if (counts)
    ensure(
      counts.length === members?.length &&
        counts.every((n) => Number.isInteger(n) && n >= 1) &&
        counts.reduce((a, b) => a + b, 0) >= 3,
      'VC 부품별 솔리드 수가 올바르지 않습니다.',
    );
  ensure(
    (!members || members.length >= (counts ? 2 : 3)) &&
      byPath.size === paths.length &&
      selected.size === paths.length &&
      paths.every((p) => byPath.has(p)),
    'VC와 기준판의 하위 부품 경로가 다릅니다.',
  );
  const defs = new Map<string, number[]>();
  paths.forEach((path, i) => {
    const id = byPath.get(path)!.shape_def_id;
    if (members && (counts || tree.shape_defs[id]?.solid_count != null))
      ensure(
        tree.shape_defs[id]?.solid_count === (counts?.[i] ?? 1),
        '조립 트리에서 부품별 솔리드 수가 달라졌습니다.',
      );
    if (!defs.has(id)) defs.set(id, []);
    defs.get(id)!.push(i);
  });
  ensure(
    [...defs].every(([id, indices]) => tree.shape_defs[id]?.instance_count === indices.length) &&
      parts.every((p) => !defs.has(p.shape_def_id) || byPath.has(p.path)),
    'VC 외부와 공유된 부품 정의가 있어 교체를 중단했습니다.',
  );
  return [...defs.values()];
}

export function compareTree(
  original: Tree,
  tree: Tree,
  vc: string,
  changed: boolean,
  members?: string[],
  layout: Layout = {},
) {
  const nodes = (t: Tree) => t.nodes.filter((n) => n.kind === 'instance' || n.kind === 'assembly');
  const slots = new Map(nodes(tree).map((n) => [local(n.path), n]));
  const base = nodes(original);
  ensure(
    base.length === slots.size &&
      slots.size === nodes(tree).length &&
      base.every((n) => {
        const other = slots.get(local(n.path));
        return (
          other?.kind === n.kind &&
          !!other.shape_def_id === !!n.shape_def_id &&
          same(other.transform, n.transform) &&
          same(other.world_transform, n.world_transform)
        );
      }),
    '조립 경로나 부품의 상대·절대 배치가 변경됐습니다.',
  );
  const target = slots.get(local(vc));
  ensure(
    target && !!target.shape_def_id === (!members || !!layout.vc_selection),
    'VC 부품 또는 조립 마디를 찾을 수 없습니다.',
  );
  const groups = vcTargets(tree, target.path, members, layout);
  if (original !== tree)
    ensure(
      same(groups, vcTargets(original, vc, members, layout)),
      'VC 부품 정의의 공유 관계가 변경됐습니다.',
    );
  const files = (model: Tree) => model.files.map((f) => [f.relpath, f.sha256]).sort();
  ensure(
    same(files(original), files(tree)) !== changed,
    changed ? '재조립 후 STEP이 바뀌지 않았습니다.' : '원본과 기준 파일 지문이 다릅니다.',
  );
  return { slot: target.path, groups };
}

type Reply = {
  project_id: string;
  dry_run: boolean;
  part: { path: string };
  result: string;
  failure?: { code: string; why?: string };
  seq?: number;
  replaced?: unknown;
};

// 한 부품이라도 미리보기에 실패하면 사본에 교체 연산을 기록하지 않는다.
export async function replaceVc(
  api: ReturnType<typeof step>,
  copy: string,
  slot: string,
  incoming: { id: string; paths: string[] },
  groups: number[][],
  members?: string[],
  show?: (operation: string) => void,
) {
  const planned: number[] = [];
  async function replace(index: number, dry_run: boolean) {
    const part = members ? slot + '/' + members[index] : slot;
    const reply = await api.project<Reply>(copy, 'shape-op', {
      name: members ? 'VC_check_' + index : 'VC_check',
      kind: 'replace_part',
      part,
      dry_run,
      args: {
        scope: 'definition',
        from_project: incoming.id,
        from_part: incoming.paths[index],
        frame: 'world',
        placement_mm: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
      },
    });
    ensure(
      reply.project_id === copy && reply.dry_run === dry_run && reply.part?.path === part,
      '사본과 VC 교체 부품 경로가 다릅니다.',
    );
    if (dry_run && members && reply.result === 'failed' && reply.failure?.code === 'no_op')
      return false;
    ensure(
      reply.result === (dry_run ? 'preview' : 'recorded'),
      'VC 교체 실패 · ' + part + ' · ' + (reply.failure?.why ?? reply.result),
    );
    return reply;
  }
  for (const [seq, [index]] of groups.entries()) {
    if (members) show?.(`교체 미리보기 ${seq + 1}/${groups.length} · ${members[index]}`);
    if (await replace(index, true)) planned.push(index);
  }
  ensure(planned.length, '변경된 VC 부품이 없습니다.');
  for (const [seq, index] of planned.entries()) {
    if (members) show?.(`사본에 기록 ${seq + 1}/${planned.length} · ${members[index]}`);
    const reply = await replace(index, false);
    ensure(
      reply && !reply.replaced && reply.seq === seq + 1,
      '사본에 예상하지 않은 교체 연산이 있습니다.',
    );
  }
  return planned.length;
}

// 화면의 최초 준비와 실제 자동 갱신 이벤트를 분리한다. 새로고침만으로는 통과하지 않는다.
export function observe(frame: HTMLIFrameElement, pid: string, part: string, signal: AbortSignal) {
  let announced = 0;
  let initial: Render | undefined;
  let update: Render | undefined;
  const onMessage = (e: MessageEvent) => {
    const d = e.data;
    if (
      e.origin !== location.origin ||
      e.source !== frame.contentWindow ||
      d?.projectId !== pid ||
      !Number.isFinite(d.stamp) ||
      d.stamp <= 0
    )
      return;
    if (d.type === 'sf:variant-view' && initial && d.stamp > initial.stamp) announced = d.stamp;
    if (
      d.type !== 'sf:vc-rendered' ||
      !Array.isArray(d.sha256) ||
      !d.sha256.length ||
      !d.sha256.every((h: unknown) => typeof h === 'string' && /^[a-f0-9]{64}$/.test(h))
    )
      return;
    const record = { stamp: d.stamp, sha256: [...d.sha256].sort() };
    if (!initial) initial = record;
    else if (announced === record.stamp && !same(initial.sha256, record.sha256)) update = record;
  };
  window.addEventListener('message', onMessage, { signal });
  frame.src = modelUrl(pid) + '?' + new URLSearchParams({ part, vc_check: '1', embed: 'tab' });
  return async (after: boolean) => {
    const end = Date.now() + 600_000;
    while (Date.now() < end) {
      signal.throwIfAborted();
      const ready = after ? update : initial;
      if (ready) return ready;
      await new Promise((r) => setTimeout(r, 250));
    }
    throw new Error(
      after
        ? '3D 자동 갱신 신호나 새 파일을 확인하지 못했습니다.'
        : '기준 3D 표시를 확인하지 못했습니다. StepForge 실행판과 탭 표시 상태를 확인하세요.',
    );
  };
}

function measurement(detail: Edited, check: Check, contactResult: Contact): Measurement {
  const { posts, wick, vapor } = detail;
  const { parts, stamp, interferences, difference_mm3 } = check;
  return {
    solidCount: check.solid_count,
    solids_difference_mm3: check.solids_difference_mm3,
    placement: detail.placement,
    posts,
    wick,
    vapor,
    parts,
    stamp,
    interferences,
    difference_mm3,
    sha256: check.sha256,
    files: check.sha256.length,
    ...contactResult,
  };
}

export async function verify(
  options: Options,
  frame: HTMLIFrameElement,
  signal: AbortSignal,
  show: (r: Report) => void,
  connected?: (saved: VcLink) => void,
) {
  const { product, housing, length, thickness } = options;
  let { link } = options;
  const pid = safeId(product.id);
  const api = step(signal);
  const report: Report = { stage: 0 };
  function progress(patch: Partial<Report>) {
    Object.assign(report, patch);
    if (!signal.aborted) show({ ...report });
  }
  const read = (id: string) => api.project<Tree>(id, 'tree');
  const checkLink = async () => {
    const latest = await findLinks(pid, product.name, signal);
    ensure(
      latest.some((row) => same(row, link)),
      '기준 설계판이 변경됐습니다. 제품을 다시 선택하세요.',
    );
  };
  try {
    progress({ stage: 0 });
    ensure(crypto.subtle, '검증은 HTTPS 또는 로컬 포털에서 실행하세요.');
    ensure(
      [length, thickness].every((x) => Number.isFinite(x) && x > 0) &&
        (length !== link.length || thickness !== link.thickness),
      '변경할 양의 치수를 입력하세요.',
    );
    const { vc_members: members, vc_member_counts: counts, vc_selection: selection } = link.origin;
    const paths = selection ? members : undefined;
    const meta = await api.project<{
      vc_view_check?: boolean;
      vc_solid_check?: boolean;
      vc_assembly_check?: boolean;
      vc_selection_check?: boolean;
    }>(pid);
    ensure(
      !(selection || counts) || meta.vc_selection_check,
      '혼합 부품 VC를 지원하는 StepForge로 업데이트하세요.',
    );
    ensure(
      !members || meta.vc_assembly_check === true,
      '조립형 VC를 지원하는 StepForge로 업데이트하세요.',
    );
    ensure(
      meta.vc_view_check === true,
      'StepForge 실행판이 VC 검증을 지원하지 않습니다. 사본을 만들기 전에 StepForge를 업데이트하세요.',
    );
    ensure(
      !link.design.body.cadLayers || meta.vc_solid_check === true,
      'StepForge를 실체별 VC 검증을 지원하는 판으로 업데이트하세요.',
    );
    const source = await read(pid);
    ensure(
      source.project === product.name &&
        !paths?.includes(housing.slice(product.name.length + 2)) &&
        housing !== link.path &&
        !housing.startsWith(link.path + '/') &&
        instances(source).some((n) => n.path === housing),
      'VC와 같은 세트의 하우징을 선택하세요.',
    );
    compareTree(source, source, link.path, false, members, link.origin);
    if (link.key) await checkLink();
    const original = await api.part(pid, link.path, paths);
    assertOrigin(link, original.meta.origin, original.meta.artifact.sha256);
    ensure(
      same(
        original.meta.origin.placement,
        source.nodes.find((p) => p.path === link.path)?.world_transform,
      ),
      '설계판과 VC 배치가 다릅니다.',
    );
    const token = await componentToken(signal);
    const base = await edit(link, link.length, link.thickness, token, signal);

    let created = false;
    if (!link.key) {
      const saved = await saveBaseline(pid, link, signal);
      signal.throwIfAborted();
      link = saved.link;
      created = saved.created;
      connected?.(link);
    }
    progress({
      stage: 1,
      members,
      member_counts: counts,
      selection,
      baseline: { id: link.key, version: link.version, created, proposed: link.proposed },
    });
    const name = 'VC_CHECK_' + crypto.randomUUID().slice(0, 12);
    const opened = (
      await api.job(pid, 'export-step', { source: 'raw', variant: { name, run: 'none' } })
    )?.variant;
    ensure(
      opened?.imported &&
        opened.name === name &&
        opened.source_project === pid &&
        safeId(opened.project_id) !== pid,
      '새 설계안의 출처를 확인할 수 없습니다.',
    );
    const copy = opened.project_id;
    progress({ copy, name });
    await api.job(copy, 'run-job', { kind: 'parse', params: { visualize: true } });
    const baseline = await read(copy);
    ensure(baseline.project === name, '제품 사본 이름이 다릅니다.');
    const { slot, groups } = compareTree(source, baseline, link.path, false, members, link.origin);
    const framePath = '/' + name + local(housing);
    if (paths) frame.dataset.vcPaths = JSON.stringify(paths.map((p) => '/' + name + '/' + p));
    else delete frame.dataset.vcPaths;
    const rendered = observe(frame, copy, slot, signal);
    const compare = async (detail: Edited, after: boolean) => {
      const view = await rendered(after);
      const checked = await api.project<Check>(copy, 'verify-variant-view', {
        part: slot,
        envelope: detail.envelope,
        solids: detail.solids,
        members,
        member_counts: counts,
        selection,
        stamp: view.stamp,
      });
      ensure(
        checked.stamp === view.stamp &&
          checked.parts === instances(source).length &&
          same([...checked.sha256].sort(), view.sha256),
        '브라우저가 받은 3D와 STEP 검사에 사용된 모델이 다릅니다.',
      );
      ensure(
        Number.isFinite(checked.difference_mm3) &&
          checked.difference_mm3 >= 0 &&
          checked.difference_mm3 <= 1e-6,
        'VC 설계 외피와 세트의 STEP 형상이 다릅니다.',
      );
      if (members)
        ensure(checked.member_count === members.length, '하위 부품별 STEP 대조가 누락됐습니다.');
      if (detail.solids) {
        const delta = checked.solids_difference_mm3;
        ensure(
          checked.solid_count === detail.solidCount &&
            typeof delta === 'number' &&
            delta >= 0 &&
            delta <= 1e-6,
          '세트와 기준 설계의 VC 실체 수 또는 윅·기둥의 형상이 다릅니다.',
        );
      }
      ensure(
        Array.isArray(checked.interferences) &&
          checked.interferences.every((x) => x.path && x.volume_mm3 > 0),
        '간섭 검사 결과가 불완전합니다.',
      );
      return checked;
    };
    progress({ stage: 2 });
    const initial = await compare(base, false);
    const frameStep = await api.part(copy, framePath);
    const before = measurement(
      base,
      initial,
      await contact(base.solids ? base.envelope : original.data, frameStep.data, signal),
    );
    progress({ before, stage: 3 });
    const next = await edit(link, length, thickness, token, signal);
    const incoming = await api.intake(
      name + '_PART',
      next.assembly ?? next.solids ?? next.envelope,
      [pid, copy],
      members?.length,
      counts,
    );
    progress({ part: incoming.id });
    const replacements = await replaceVc(
      api,
      copy,
      selection ? '/' + name : slot,
      incoming,
      groups,
      members,
      (operation) => progress({ operation }),
    );
    progress({ stage: 4, replacements, operation: undefined });
    const built: Variant | undefined = (
      await api.job(copy, 'export-step', {
        variant: { build: true, run: 'none', carryover: false },
      })
    )?.variant;
    ensure(
      built?.project_id === copy &&
        built.source_project === pid &&
        built.ops === replacements &&
        built.roundtrip?.ok &&
        built.view_ready &&
        built.job_id === null &&
        !built.carryover_jobs?.some((job) => job.queued),
      '재조립과 STEP 왕복 또는 3D 생성에 실패했습니다.',
    );
    progress({ stage: 5 });
    const changed = await read(copy);
    ensure(
      changed.project === name &&
        compareTree(source, changed, link.path, true, members, link.origin).slot === slot,
      'VC 부품 경로가 달라졌습니다.',
    );
    const check = await compare(next, true);
    progress({ automatic: true, stage: 6 });
    const returned = await api.part(copy, slot, paths);
    ensure(
      same(returned.meta.origin.placement, original.meta.origin.placement) &&
        same(returned.meta.origin.vc_members, members) &&
        same(returned.meta.origin.vc_member_counts, counts),
      '재반출한 VC의 세트 배치가 달라졌습니다.',
    );
    const housingAfter = await api.part(copy, framePath);
    const after = measurement(
      next,
      check,
      await contact(next.solids ? next.envelope : returned.data, housingAfter.data, signal),
    );
    progress({ after });
    const final = await read(pid);
    ensure(
      final.project === source.project && same(final.shape_defs, source.shape_defs),
      '원본의 형상 정의가 변경됐습니다.',
    );
    compareTree(source, final, link.path, false, members, link.origin);
    await checkLink();
    ensure(
      (await api.project<{ variant_view: number }>(copy)).variant_view === check.stamp,
      '검증 중 사본이 다시 변경됐습니다.',
    );
    const passed =
      after.interferences.length === 0 &&
      after.status === 'contact' &&
      after.contact_area_mm2 > 0 &&
      after.min_gap_mm === 0 &&
      after.interference_volume_mm3 === 0;
    progress({
      original: true,
      passed,
      stage: stages.length,
      reason: passed
        ? undefined
        : after.interferences.length || after.status === 'interference'
          ? 'VC에 간섭이 있습니다.'
          : '선택한 하우징과 면 접촉하지 않습니다.',
    });
  } catch (e) {
    progress({
      reason: e instanceof Error ? e.message : '검증에 필요한 정보를 확인하지 못했습니다.',
    });
  }
}
