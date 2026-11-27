'use client';
import { useEffect, useRef } from 'react';
// 그리기 코드는 사용자가 만든 프로토타입에서 그대로 옮긴 것 (core.js 머리말 참고)
import { hasSound, mount } from './core';

/** ㅐ 는 표준 발음에서 ㅔ 와 거의 같아 ㅔ 그림을 쓴다 */
const ALIAS: Record<string, string> = { ㅐ: 'ㅔ', ㅒ: 'ㅖ' };
const pick = (symbol: string) => (hasSound(symbol) ? symbol : hasSound(ALIAS[symbol] ?? '') ? ALIAS[symbol] : null);

export const hasArticulation = (symbol: string) => pick(symbol) != null;

/**
 * 움직이는 옆 단면도(혀·턱·입술·바람·목 떨림) + 거울로 본 입모양 + 단계 칩.
 * 교육용 모형이다 — 내 혀 위치를 잰 것이 아니다.
 */
export function Articulation({ symbol, vowels = true }: { symbol: string; vowels?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const ch = pick(symbol);
    if (!ref.current || !ch) return;
    return mount(ref.current, ch, { vowels });
  }, [symbol, vowels]);
  if (!pick(symbol)) return null;
  return <div ref={ref} aria-label={`${symbol} 소리의 입안 옆모습과 입모양 애니메이션`} />;
}
