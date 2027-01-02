// 현재 사용자의 포털 세션으로 StepForge 사본과 작업, 세계좌표 STEP 반출을 처리한다.
import { launchSystem } from '../../api/launch.api';
import { errorDetail } from '../../api/client';
import { sha256 } from './checkParts';

export type Product = { id: string; name: string; parts: number; running: number };
type Part = {
  path: string;
  kind: string;
  name: string;
  transform?: number[];
  world_transform: number[];
  shape_def_id: string;
};
export type Tree = {
  project: string;
  unit_system: string;
  files: { relpath: string; sha256: string }[];
  nodes: Part[];
  shape_defs: Record<string, { instance_count: number; solid_count?: number; bbox?: number[] }>;
};
export type Variant = {
  project_id: string;
  source_project: string;
  name: string;
  imported?: boolean;
  ops?: number;
  roundtrip?: { ok: boolean };
  job_id?: string | null;
  view_ready?: boolean;
  carryover_jobs?: { queued: boolean }[];
};
type Exported = {
  project_id: string;
  path: string;
  units: string;
  frame: string;
  unit_note?: string;
  parse_pending?: boolean;
  check: { same: boolean };
  origin: {
    placement: number[];
    vc_members?: string[];
    vc_selection?: boolean;
    vc_member_counts?: number[];
  };
  artifact: { rest_path: string; sha256: string };
};

export function ensure(valid: unknown, message: string): asserts valid {
  if (!valid) throw new Error(message);
}

export async function signIn(id: 'stepforge' | 'ccvcdev', signal: AbortSignal) {
  const expected =
    id === 'stepforge'
      ? '/heax-hub/api/v1/auth/portal-callback'
      : '/ccvcdev/api/auth/portal-callback';
  const payload = await launchSystem(id);
  ensure(
    payload.mode === 'auto_post' && payload.action === expected,
    '포털의 앱 로그인 경로를 확인하세요.',
  );
  const response = await fetch(expected, {
    method: 'POST',
    body: new URLSearchParams(payload.fields),
    redirect: 'manual',
    signal,
  });
  ensure(response.ok || response.type === 'opaqueredirect', '앱 로그인에 실패했습니다.');
}

export async function componentToken(signal: AbortSignal): Promise<string> {
  await signIn('ccvcdev', signal);
  const response = await fetch('/ccvcdev/api/auth/refresh', {
    method: 'POST',
    signal,
    redirect: 'error',
  });
  ensure(response.ok, '개인 ComponentCore 연결과 접근 권한을 확인하세요.');
  const { access_token } = await response.json();
  ensure(access_token, 'ComponentCore 인증에 실패했습니다.');
  return access_token;
}

export function safeId(id: string) {
  ensure(
    typeof id === 'string' && /^[a-z0-9_-]+$/i.test(id),
    '과제 또는 작업 번호를 확인할 수 없습니다.',
  );
  return id;
}

export function instances(tree: Tree) {
  const parts = tree.nodes.filter((n) => n.kind === 'instance' && n.shape_def_id);
  ensure(
    tree.unit_system === 'mm' &&
      parts.length > 0 &&
      tree.files.length > 0 &&
      tree.files.every((f) => f.relpath && /^[a-f0-9]{64}$/.test(f.sha256)) &&
      parts.every(
        (p) => p.path.startsWith('/' + tree.project + '/') && p.world_transform?.length === 16,
      ) &&
      new Set(parts.map((n) => n.path)).size === parts.length,
    '세트의 mm 단위, 파일 지문과 부품 경로를 확인하세요.',
  );
  return parts;
}

export const modelUrl = (pid: string) => '/apps/step_forge/view/' + safeId(pid);

// 교체 과제의 노드 순서는 원형과 다를 수 있으므로 기준판이 매긴 부품 번호로 찾는다.
export function replacementPaths(tree: Tree, count?: number, counts?: number[]) {
  const parts = instances(tree);
  if (count === undefined) {
    ensure(parts.length === 1, '교체 VC가 한 부품이어야 합니다.');
    return [parts[0].path];
  }
  const paths = new Map(parts.map((p) => [p.path.split('/').pop(), p]));
  ensure(
    count === parts.length && paths.size === count,
    '교체용 VC 부품이 누락됐거나 이름이 중복됐습니다.',
  );
  return parts.map((_, i) => {
    const path = paths.get('vc_' + String(i).padStart(4, '0'));
    ensure(path, '교체용 VC의 부품 번호가 기준판과 다릅니다.');
    if (counts)
      ensure(
        tree.shape_defs[path.shape_def_id]?.solid_count === counts[i],
        '교체용 부품별 솔리드 수가 기준판과 다릅니다.',
      );
    return path.path;
  });
}

export function step(signal: AbortSignal) {
  const root = '/apps/step_forge';
  async function request<T>(path: string, body?: object): Promise<T> {
    const init: RequestInit = { signal, redirect: 'error', cache: 'no-store' };
    if (body) {
      init.method = 'POST';
      if (body instanceof FormData) init.body = body;
      else {
        init.headers = { 'Content-Type': 'application/json' };
        init.body = JSON.stringify(body);
      }
    }
    const response = await fetch(root + '/api/' + path, init);
    ensure(
      response.headers.get('Content-Type')?.includes('application/json'),
      'StepForge 응답을 읽을 수 없습니다. 로그인과 서버 연결을 확인하세요.',
    );
    const result = await response.json();
    if (!response.ok)
      throw new Error(
        errorDetail(result.detail, 'StepForge 요청 실패 (' + response.status + ').').slice(0, 250),
      );
    return result;
  }
  async function project<T>(pid: string, path = '', body?: object) {
    return request<T>('projects/' + safeId(pid) + (path ? '/' + path : ''), body);
  }
  async function waitJob(id: string, pid: string) {
    const end = Date.now() + 30 * 60_000;
    while (Date.now() < end) {
      const job = await request<{
        project_id: string;
        status: string;
        result?: { variant?: Variant };
        error?: string;
      }>('jobs/' + safeId(id) + '?full=true');
      ensure(job.project_id === pid, '다른 과제의 작업 응답입니다.');
      if (job.status === 'done') return job.result;
      ensure(
        ['pending', 'running'].includes(job.status),
        'StepForge 작업 중단. ' + String(job.error || job.status).slice(0, 160),
      );
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }
    throw new Error('StepForge 작업 대기 시간을 넘었습니다. 사본의 작업 내역을 확인하세요.');
  }
  async function job(pid: string, path: string, body: object) {
    const started = await project<{ job_id: string }>(pid, path, body);
    return waitJob(started.job_id, pid);
  }
  async function part(pid: string, path: string, selection?: string[]) {
    const meta = await project<Exported>(pid, 'export-part-step', {
      part: path,
      frame: 'world',
      vc_paths: selection,
    });
    ensure(
      selection
        ? meta.origin?.vc_selection === true &&
            JSON.stringify(meta.origin.vc_members) === JSON.stringify(selection)
        : !meta.origin?.vc_selection,
      '선택한 VC 부품과 반출한 경로가 다릅니다.',
    );
    ensure(
      meta.project_id === pid &&
        meta.path === path &&
        meta.units === 'mm' &&
        meta.frame === 'world' &&
        meta.check?.same &&
        !meta.parse_pending &&
        !meta.unit_note,
      '세계좌표 STEP 왕복 검사에 실패했습니다.',
    );
    const { rest_path, sha256: digest } = meta.artifact;
    const prefix = '/api/projects/' + pid + '/artifacts/part_step/';
    ensure(
      rest_path.startsWith(prefix) &&
        new URL(root + rest_path, location.href).pathname.startsWith(root + prefix),
      '부품 파일 경로가 올바르지 않습니다.',
    );
    const res = await fetch(root + rest_path, { signal, redirect: 'error', cache: 'no-store' });
    ensure(res.ok, '부품 STEP을 받을 수 없습니다.');
    const bytes = await res.arrayBuffer();
    ensure((await sha256(bytes)) === digest, '부품 STEP 파일 지문이 다릅니다.');
    const reader = new FileReader();
    const data = await new Promise<string>((resolve, reject) => {
      reader.onload = () => resolve(String(reader.result).split(',')[1]);
      reader.onerror = () => reject(new Error('STEP 파일을 읽을 수 없습니다.'));
      reader.readAsDataURL(new Blob([bytes]));
    });
    return { meta, data };
  }
  async function intake(
    name: string,
    data: string,
    reserved: string[],
    count?: number,
    counts?: number[],
  ) {
    const form = new FormData();
    form.set(
      'file',
      new Blob([Uint8Array.from(atob(data), (c) => c.charCodeAt(0))], {
        type: 'application/step',
      }),
      'vc.step',
    );
    form.set('name', name);
    form.set('run', 'parse');
    const result = await request<{ project_id: string; job_id: string; name: string }>(
      'projects/intake',
      form,
    );
    const id = safeId(result.project_id);
    ensure(
      !reserved.includes(id) && result.name === name,
      '교체 부품용 새 과제를 확인하지 못했습니다.',
    );
    await waitJob(result.job_id, id);
    const tree = await project<Tree>(id, 'tree');
    ensure(tree.project === name, '교체 부품 과제가 다릅니다.');
    return { id, paths: replacementPaths(tree, count, counts) };
  }
  return { request, project, job, part, intake };
}
