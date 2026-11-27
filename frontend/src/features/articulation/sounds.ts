// 시범이 있는 소리인지 (화면 없이도 쓸 수 있게 따로 둠)
import { hasSound } from './core';

const ALIAS: Record<string, string> = { ㅐ: 'ㅔ', ㅒ: 'ㅖ' };
export const articulationSymbol = (symbol: string) => (hasSound(symbol) ? symbol : hasSound(ALIAS[symbol] ?? '') ? ALIAS[symbol] : null);
export const hasArticulation = (symbol: string) => articulationSymbol(symbol) != null;
