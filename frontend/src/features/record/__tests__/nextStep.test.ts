import { describe as d, expect, it } from 'vitest';
import { brief, describe, pickFocus, slotAt } from '../nextStep';
import type { AnalysisResult } from '@/types/api';

const slot = (jamo: string, pos: string, syl: number, verdict: 'same' | 'different' | 'uncertain', byModel: Record<string, string | null>) => ({ jamo, pos, syl, verdict, reason: null, heardAs: null, byModel });
const primary = (slots: ReturnType<typeof slot>[], models = ['zipa-cr-small', 'allosaurus-np']) =>
  ({ phonetic: { schemaVersion: 'phonetic/1', mode: 'primary', respondedModels: models, slots } }) as unknown as AnalysisResult;

d('다음에 할 일', () => {
  it('가방: 두 모델이 첫소리를 ㄷ·ㅌ으로 다르게 들음 → 가만 말해 보기 + 가·다·타 시범', () => {
    const r = primary([
      slot('ㄱ', 'onset', 0, 'uncertain', { a: 'ㄷ', b: 'ㅌ' }),
      slot('ㅏ', 'nucleus', 0, 'same', { a: 'ㅏ', b: 'ㅏ' }),
      slot('ㅂ', 'onset', 1, 'same', { a: 'ㅂ', b: 'ㅂ' }),
      slot('ㅏ', 'nucleus', 1, 'same', { a: 'ㅏ', b: 'ㅏ' }),
      slot('ㅇ', 'coda', 1, 'same', { a: 'ㅇ', b: 'ㅇ' }),
    ]);
    const f = pickFocus('가방', r)!;
    expect(f.syllable).toBe('가');
    expect(f.demo).toEqual(['가', '다', '타']);
    expect(f.demoVowel).toBe('a');
    expect(describe(f.slot)).toBe('발음 모델들이 첫소리를 ㄷ과 ㅌ으로 서로 다르게 들었어요. 이번 녹음으로는 판단하기 어려워요');
    expect(brief(f.slot)).toBe('ㄷ / ㅌ (서로 다르게 들음)');
  });

  it('둘 다 같은 다른 소리 → 그 소리와 시범 비교', () => {
    const f = pickFocus('가방', primary([slot('ㄱ', 'onset', 0, 'different', { a: 'ㅋ', b: 'ㅋ' })]))!;
    expect(f.demo).toEqual(['가', '카']);
    expect(describe(f.slot)).toBe('발음 모델 2개가 첫소리를 ㄱ이 아니라 ㅋ에 가깝게 들었어요');
  });

  it('모두 같게 들으면 고칠 곳 없음', () => {
    expect(pickFocus('가방', primary([slot('ㄱ', 'onset', 0, 'same', { a: 'ㄱ', b: 'ㄱ' })]))).toBeNull();
  });

  it('받침은 글자 통째로 연습, 시범은 그 소리 하나만 (비교 시범 없음)', () => {
    const f = pickFocus('가방', primary([slot('ㄱ', 'onset', 0, 'same', { a: 'ㄱ' }), slot('ㅏ', 'nucleus', 0, 'same', { a: 'ㅏ' }), slot('ㅂ', 'onset', 1, 'same', { a: 'ㅂ' }), slot('ㅏ', 'nucleus', 1, 'same', { a: 'ㅏ' }), slot('ㅇ', 'coda', 1, 'different', { a: null, b: null })]))!;
    expect(f.syllable).toBe('방');
    expect(f.demo).toEqual([]);
    expect(f.learnSymbol).toBe('ㅇ');
    expect(describe(f.slot)).toBe('발음 모델 2개가 받침 ㅇ 소리를 찾지 못했어요');
  });

  it('시범에 없는 모음(ㅕ)이면 아로 보여 준다고 표시', () => {
    const f = pickFocus('겨울', primary([slot('ㄱ', 'onset', 0, 'different', { a: 'ㄷ', b: 'ㄷ' })]))!;
    expect(f.demoVowel).toBeNull();
    expect(f.demo).toEqual(['가', '다']);
  });

  it('원인(혀·호흡)을 말하지 않는다', () => {
    const texts = [
      describe(pickFocus('가방', primary([slot('ㄱ', 'onset', 0, 'uncertain', { a: 'ㄷ', b: 'ㅌ' })]))!.slot),
      describe(pickFocus('가방', primary([slot('ㄱ', 'onset', 0, 'different', { a: 'ㅋ', b: 'ㅋ' })]))!.slot),
      describe(pickFocus('가방', primary([slot('ㄱ', 'onset', 0, 'uncertain', { a: 'ㄱ', b: 'ㄱ' })]))!.slot),
    ].join(' ');
    expect(texts).not.toMatch(/혀|입술|호흡|바람|힘|때문/);
  });

  it('음소 엔진이 주가 아니면 기존 비교 결과를 쓴다', () => {
    const r = { phonemes: { ops: [{ target: { symbol: 'ㅅ', pos: 'onset', syl: 0 }, got: { symbol: 'ㄷ', pos: 'onset', syl: 0 }, type: 'sub' }] } } as unknown as AnalysisResult;
    const f = pickFocus('사과', r)!;
    expect(f.demo).toEqual(['사', '다']);
    expect(describe(f.slot)).toBe('받아쓰기가 첫소리를 ㅅ이 아니라 ㄷ에 가깝게 들었어요');
    expect(slotAt(r, 0, 'onset')?.verdict).toBe('different');
  });
});
