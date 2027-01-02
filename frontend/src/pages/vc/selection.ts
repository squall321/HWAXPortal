// 조립 마디와 무관하게 원래 부품의 이름과 세계 좌표 범위로 VC 조합을 제안한다.
import { namedWick, namedPost, namedVc, vcChoices, type Choice, type VcLink } from './checkParts';
import type { Tree } from './step';

const leaf = (path: string) => path.split('/').pop()!;
const lower = (path: string) => /bottom|lower|cup|하판|아래/i.test(leaf(path));
const wall = (path: string) =>
  namedVc(path) ||
  /^(?:(?:bottom|top|lower|upper)[ _-]?)?(?:plate|cup|lid|wall)(?:$|[^a-z])|^(?:top|bottom|상판|하판)$/i.test(
    leaf(path),
  );

// 서버가 정하는 유니코드 코드 포인트 순서를 사용한다. 로케일별 정렬은 실체 순서를 바꿀 수 있다.
function pathOrder(a: string, b: string) {
  const x = Array.from(a),
    y = Array.from(b);
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    if (x[i] !== y[i]) return x[i].codePointAt(0)! - y[i].codePointAt(0)!;
  }
  return x.length - y.length;
}

export function selectedChoice(project: string, paths: string[], choices: Choice[]): Choice {
  const prefix = '/' + project + '/';
  const selection = paths.map((p) => p.slice(prefix.length)).sort(pathOrder);
  const known = choices.find(
    (c) =>
      c.selection &&
      c.selection.length === selection.length &&
      c.selection.every((p, i) => selection[i] === p),
  );
  if (known) return known;
  const ordered = selection.map((p) => prefix + p);
  return {
    path:
      ordered.find((p) => wall(p) && lower(p)) ??
      ordered.find(namedVc) ??
      ordered.find(wall) ??
      ordered[0],
    count: paths.length,
    selection,
  };
}

export function outsideVc(paths: string[], link?: VcLink) {
  if (!link) return paths;
  if (link.origin.vc_selection) {
    const selected = new Set(
      link.origin.vc_members?.map((p) => '/' + link.origin.project_name + '/' + p),
    );
    return paths.filter((p) => !selected.has(p));
  }
  return paths.filter((p) => p !== link.path && !p.startsWith(link.path + '/'));
}

export function productChoices(tree: Tree, links: VcLink[], nodes: Tree['nodes']) {
  const parts = nodes.map((p) => p.path);
  const groups = tree.nodes
    .filter((n) => !n.shape_def_id && (n.kind === 'assembly' || n.kind === 'instance'))
    .map((n) => n.path);
  const choices = vcChoices(
    parts,
    links.filter((v) => !v.origin.vc_selection),
    groups,
    new Set(
      nodes
        .filter((n) => (tree.shape_defs[n.shape_def_id]?.solid_count ?? 1) > 1)
        .map((n) => n.path),
    ),
  );
  const prefix = '/' + tree.project + '/';
  const found: Choice[] = [];
  const used = new Set<string>();
  for (const link of links) {
    if (!link.origin.vc_selection || !link.origin.vc_members) continue;
    const selection = link.origin.vc_members;
    found.push({ path: link.path, count: selection.length, link, selection });
    selection.forEach((p) => used.add(prefix + p));
  }

  // 로컬 상자의 중심과 반폭을 조립 좌표로 옮긴다. 최종 판정은 ThermalForge의 실체 대조에서 한다.
  const bounds = new Map<string, number[][]>();
  for (const n of nodes) {
    const box = tree.shape_defs[n.shape_def_id]?.bbox;
    if (!box || box.length !== 6) continue;
    const m = n.world_transform;
    bounds.set(
      n.path,
      [0, 4, 8].map((row) => {
        let center = m[row + 3],
          radius = 0;
        for (let i = 0; i < 3; i++) {
          center += (m[row + i] * (box[i + 3] + box[i])) / 2;
          radius += (Math.abs(m[row + i]) * (box[i + 3] - box[i])) / 2;
        }
        return [center, radius];
      }),
    );
  }
  const candidates = parts.filter((p) => !used.has(p) && (namedWick(p) || namedPost(p) || wall(p)));
  for (const w of candidates.filter(namedWick)) {
    const a = bounds.get(w);
    const near = candidates.filter((p) => {
      const b = bounds.get(p);
      // 얇은 벽과 윅 사이의 공동까지 포함한다. 먼 쪽의 다른 VC는 함께 고르지 않는다.
      return !a || !b || a.every(([c, r], i) => Math.abs(c - b[i][0]) <= r + b[i][1] + 1);
    });
    if (
      !near.some(wall) ||
      !near.some(namedPost) ||
      near.length === parts.length ||
      near.some((p) => used.has(p))
    )
      continue;
    const group = choices.find(
      (c) => c.count === near.length && near.every((p) => p.startsWith(c.path + '/')),
    );
    if (group || near.length < 2) continue;
    // 이름이 없는 실체도 전용 마디 또는 기존 연결판에 속하면 원래 구성을 우선한다.
    if (
      choices.some(
        (c) =>
          (c.link || (c.count && namedVc(c.path))) &&
          near.some((p) => (p === c.path && c.link) || p.startsWith(c.path + '/')),
      )
    )
      continue;
    found.push(selectedChoice(tree.project, near, []));
    near.forEach((p) => used.add(p));
  }
  const rest = choices.filter(
    (c) =>
      c.link ||
      !(used.has(c.path) || (c.count && [...used].some((p) => p.startsWith(c.path + '/')))),
  );
  return [...found, ...rest];
}
