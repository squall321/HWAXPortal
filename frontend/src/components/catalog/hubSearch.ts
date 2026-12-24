// 앱 검색에 HEAX 허브 앱을 함께 — 게이트웨이 앱 목록(/auth/access/apps)에서 허브 앱만 골라 검색어로 거른다(수정 제안서 F4)
import type { HubApp } from '../../api/access.api';

export interface HubHit extends HubApp {
  /** 허브 앱 id(매니페스트 id) — 허브 화면 /heax-hub/apps/<id> 로 연다. */
  slug: string;
}

/** 허브 앱 — 게이트웨이 키 heax-<허브 앱 id>. 쓸 수 있는 것만(allowed), 지금 게이트웨이에 있는 것만(absent 아님),
 *  이미 포털 타일로 있는 앱은 타일 쪽에 맡긴다 — tiles(타일 id · 이름)와 허브 앱의 id · 이름을 기호와 끝의 MCP 를 떼고 견준다
 *  (step_forge ↔ stepforge, 이름이 'DynaForge MCP' 인 kooremapper_mcp ↔ DynaForge). 검색어는 이름 · 설명 · id 에서 찾는다. */
export function hubMatches(apps: HubApp[], tiles: Set<string>, q: string): HubHit[] {
  const needle = q.trim().toLowerCase();
  if (!needle) return [];
  const bare = (t: string) => t.toLowerCase().replace(/[^a-z0-9가-힣]/g, '').replace(/mcp$/, '');
  const known = new Set([...tiles].map(bare));
  return apps
    .filter((a) => a.app.startsWith('heax-') && a.allowed && !a.absent)
    .map((a) => ({ ...a, slug: a.app.slice('heax-'.length) }))
    .filter((a) => !known.has(bare(a.slug)) && !known.has(bare(a.label)))
    .filter((a) => [a.label, a.description, a.slug].some((t) => (t ?? '').toLowerCase().includes(needle)));
}
