'use client';
import { useEffect, useRef } from 'react';
// 그리기 코드는 사용자가 만든 프로토타입에서 그대로 옮긴 것 (core.js 머리말 참고)
import { mount } from './core';
import { articulationSymbol as pick } from './sounds';

export { hasArticulation } from './sounds';

/**
 * 움직이는 옆 단면도(혀·턱·입술·바람·목 떨림) + 거울로 본 입모양 + 단계 칩.
 * 교육용 모형이다 — 내 혀 위치를 잰 것이 아니다.
 */
/** vowel: 처음에 골라 둘 '뒤에 오는 모음' (a·i·u·o·eu) */
export function Articulation({ symbol, vowels = true, vowel }: { symbol: string; vowels?: boolean; vowel?: string | null }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const ch = pick(symbol);
    if (!ref.current || !ch) return;
    return mount(ref.current, ch, { vowels, vowel: vowel ?? undefined });
  }, [symbol, vowels, vowel]);
  if (!pick(symbol)) return null;
  return <div ref={ref} aria-label={`${symbol} 소리의 입안 옆모습과 입모양 애니메이션`} />;
}
