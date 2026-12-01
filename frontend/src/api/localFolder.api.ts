// 웹 챗 「내 PC 폴더」 창구 — 상태(/agent/local/status) · 폴더 도구의 답(/agent/local/result) · 같은 출처 받기(docs/local-workspace §2.2)
import { apiFetch } from './client';

export interface LocalStatus {
  enabled: boolean;
  /** 꺼진 까닭 — off(박스 스위치) · permission(feat:local-folder 없음). */
  reason: 'off' | 'permission' | null;
}

let statusOnce: Promise<LocalStatus | null> | null = null;

/** 화면이 폴더 입구를 그릴지 — 한 탭에 한 번만 묻는다. 못 받으면 null(그리지 않는다). */
export function fetchLocalStatus(): Promise<LocalStatus | null> {
  if (!statusOnce) {
    statusOnce = apiFetch('/agent/local/status')
      .then((r) => (r.ok ? (r.json() as Promise<LocalStatus>) : null))
      .catch(() => null);
  }
  return statusOnce;
}

export interface LocalResult {
  id: string;
  ok: boolean;
  text: string;
  error: string;
}

/** 폴더 도구의 답을 에이전트 서버로(포털이 그 사람의 이메일을 붙인다). 세션 + CSRF — apiFetch 가 CSRF 머리와 15분 세션 재발급을 맡는다.
 *  돌려주는 것은 상태 코드(200 받음 · 404 기한 지남 · 409 이미 답함) — 화면은 더 할 일이 없어 알리기만 한다. */
export async function postLocalResult(res: LocalResult): Promise<number> {
  const r = await apiFetch('/agent/local/result', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(res),
  });
  return r.status;
}

/** 포털과 같은 출처의 경로를 그 사람의 세션으로 받는다(받기 — 모델의 download · 사람이 누른 내려받기). 경로 검사는 부르는 쪽이 한다. */
export function fetchSameOrigin(path: string): Promise<Response> {
  return apiFetch(path);
}
