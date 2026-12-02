// 심의 결정문 본문에서 의장 해설 절을 떼는 순수 함수 — 해설은 DelibView 의 접힌 카드로 따로 그린다(docs/delib-breadth W3)
import type { DelibCommentary } from '../../types/chat';

/** 엔진이 결정문 끝에 붙이는 절의 머리(HWAXAgentServer delib_commentary.section — 구분선 뒤 '■ 의장 해설 — <모델> · 배경지식 포함(…)'). */
const HEAD = '\n\n---\n\n■ 의장 해설 — ';

/** 화면에 그릴 결정문 본문 — 의장 해설 절(머리부터 해설 글 끝까지)을 뺀다. 해설은 배경지식이 섞인 설명이라 결정 근거와 한 덩이로 펼쳐 보이지 않게
 *  접힌 카드로만 그린다. 절 뒤에 붙은 글(보고서 저장 안내 등)은 남긴다. 절을 못 찾으면 그대로다(옛 결정문 · 다른 단의 해설). 결정문 원문
 *  (d.decision — 복사 · 내보내기 · 이어하기)은 바꾸지 않는다. */
export function withoutCommentary(decision: string, c?: DelibCommentary): string {
  if (!c?.text) return decision;
  const i = decision.lastIndexOf(HEAD);
  const j = i < 0 ? -1 : decision.indexOf(c.text, i);
  return j < 0 ? decision : decision.slice(0, i) + decision.slice(j + c.text.length);
}
