// 웹 챗 대화 대상 고르기 — 내 리스크 과제 목록 · 고른 과제의 사실(포털이 그 사람 자격으로 리스크 앱을 부른다, docs/request-1125 WD-10)
import { apiFetch, errorDetail } from './client';
import type { ChatTargetWire } from '../types/chat';

export interface RiskProjectRow {
  id: string;
  code?: string | null;
  name?: string | null;
  stage?: string | null;
  my_role?: string | null;
}

async function get<T>(path: string, what: string): Promise<T> {
  const res = await apiFetch(`/agent/target${path}`);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(errorDetail((body as { detail?: unknown }).detail, `${what} 실패 (${res.status})`));
  }
  return (await res.json()) as T;
}

export function listRiskProjects(): Promise<{ rows: RiskProjectRow[]; count: number; truncated: boolean }> {
  return get('/projects', '리스크 과제 목록 불러오기');
}

/** 고른 과제의 대상 값 — 과제 · 전작 · ECAD 보드 판 · MCAD · 해석 모델 · 비교 스냅숏(넷은 사람이 적는다). */
export function resolveTarget(projectId: string): Promise<{ target: ChatTargetWire }> {
  return get(`/resolve?project_id=${encodeURIComponent(projectId)}`, '과제 값 채우기');
}
