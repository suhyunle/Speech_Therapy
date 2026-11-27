/**
 * 발음 결과 → 다음에 할 일 하나.
 *
 * 녹음 결과에서 '목표와 같다고 확인되지 않은 첫 소리'를 골라, 그 글자만 다시 말해 보기(주 행동)와
 * 실제로 제공하는 발음 시범(보조)으로 잇는다.
 * 여기서는 모델이 어떻게 '들었는지'만 다룬다 — 혀 위치나 원인은 녹음만으로 알 수 없어서 말하지 않는다.
 */
import { hasArticulation } from '../articulation/sounds';
import type { AnalysisResult } from '@/types/api';

const ONSETS = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
const NUCLEI = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ';
const GLIDES = new Set(['j', 'w', 'ɰ']);
/** 시범 화면에서 '뒤에 오는 모음'으로 고를 수 있는 것 */
export const DEMO_VOWELS: Record<string, string> = { ㅏ: 'a', ㅣ: 'i', ㅜ: 'u', ㅗ: 'o', ㅡ: 'eu' };

const isHangul = (ch: string) => ch >= '가' && ch <= '힣';
export const syllablesOf = (text: string) => [...text].filter(isHangul);
export function decompose(syl: string) {
  const c = syl.charCodeAt(0) - 0xac00;
  return { onset: ONSETS[Math.floor(c / 588)], vowel: NUCLEI[Math.floor((c % 588) / 28)], coda: c % 28 };
}
export const compose = (onset: string, vowel: string) => String.fromCharCode(0xac00 + (ONSETS.indexOf(onset) * 21 + NUCLEI.indexOf(vowel)) * 28);

export type Pos = 'onset' | 'vowel' | 'coda';
export type Verdict = 'same' | 'different' | 'uncertain';
export interface SlotView {
  jamo: string;
  pos: Pos;
  syl: number;
  verdict: Verdict;
  /** 모델들이 이 자리에서 들은 소리 (목표와 같은 것 포함, 중복 제거). null = 소리를 못 찾음 */
  heard: (string | null)[];
  /** 응답한 발음 모델 수 (받아쓰기 기준선 제외). 0 = 받아쓰기 결과만 있음 */
  models: number;
}

/** 결과에서 목표 소리별 판정을 한 가지 모양으로 꺼낸다. 음소 엔진이 주(primary)면 그 결과, 아니면 기존 비교 결과. */
export function slotsOf(r: AnalysisResult | null | undefined): SlotView[] {
  const ph = r?.phonetic;
  if (ph?.mode === 'primary' && ph.slots?.length) {
    return ph.slots.map((s) => ({
      jamo: s.jamo,
      pos: s.pos === 'coda' ? 'coda' : s.pos === 'onset' && !GLIDES.has(s.jamo) ? 'onset' : 'vowel',
      syl: s.syl,
      verdict: s.verdict,
      heard: [...new Set(Object.values(s.byModel ?? {}))],
      models: ph.respondedModels.length,
    }));
  }
  return (r?.phonemes?.ops ?? [])
    .filter((o) => o.target)
    .map((o) => ({
      jamo: o.target!.symbol,
      pos: (o.target!.pos === 'coda' ? 'coda' : o.target!.pos === 'onset' ? 'onset' : 'vowel') as Pos,
      syl: o.target!.syl,
      verdict: (o.type === 'same' || o.type === 'allowed' ? 'same' : o.type === 'unsure' ? 'uncertain' : 'different') as Verdict,
      heard: o.type === 'same' || o.type === 'allowed' ? [o.target!.symbol] : o.type === 'unsure' ? [] : [o.got?.symbol ?? null],
      models: 0,
    }));
}

export interface Focus {
  slot: SlotView;
  /** 그 소리가 든 목표 글자 (예: 가방의 '가') */
  syllable: string;
  /** 목표와 다르게 들린 소리들 (목표 제외, null 제외) */
  others: string[];
  /** 시범 비교에 넣을 글자들 — 실제 시범이 있는 것만. 첫 번째가 목표 */
  demo: string[];
  /** 시범에서 고를 모음 id (없으면 '아'로 보여 줌) */
  demoVowel: string | null;
  /** 한 소리만 시범 볼 때 (모음·받침) */
  learnSymbol: string | null;
}

/** 목표와 같다고 확인되지 않은 첫 소리. 없으면 null. */
export function pickFocus(targetPronunciation: string, r: AnalysisResult | null | undefined): Focus | null {
  const syls = syllablesOf(targetPronunciation);
  const slot = slotsOf(r).find((s) => s.verdict !== 'same');
  if (!slot || !syls[slot.syl]) return null;
  const syllable = syls[slot.syl];
  const others = [...new Set(slot.heard.filter((h): h is string => !!h && h !== slot.jamo && !GLIDES.has(h)))];
  let demo: string[] = [];
  let demoVowel: string | null = null;
  if (slot.pos === 'onset' && hasArticulation(slot.jamo)) {
    const { vowel } = decompose(syllable);
    demoVowel = DEMO_VOWELS[vowel] ?? null;
    const v = demoVowel ? vowel : 'ㅏ';
    const cons = [slot.jamo, ...others.filter((o) => ONSETS.includes(o) && o !== 'ㅇ' && hasArticulation(o))];
    if (cons.length >= 2) demo = cons.map((c) => compose(c, v));
  }
  const learnSymbol = demo.length ? null : hasArticulation(slot.jamo) ? slot.jamo : null;
  return { slot, syllable, others, demo, demoVowel, learnSymbol };
}

/** 같은 자리(글자 번호·위치)의 판정 */
export const slotAt = (r: AnalysisResult | null | undefined, syl: number, pos: Pos) => slotsOf(r).find((s) => s.syl === syl && s.pos === pos) ?? null;

const who = (n: number) => (n >= 2 ? `발음 모델 ${n}개가` : n === 1 ? '발음 모델이' : '받아쓰기가');
const POS_NAME: Record<Pos, string> = { onset: '첫소리', vowel: '모음', coda: '받침' };
// 조사: 자음 이름(기역·디귿…)은 받침으로 끝나고, 모음 이름(아·어…)은 받침이 없다
const isCons = (j: string) => ONSETS.includes(j);
const ro = (j: string) => `${j}${isCons(j) ? '으로' : '로'}`;
const iga = (j: string) => `${j}${isCons(j) ? '이' : '가'}`;
const eun = (j: string) => `${j}${isCons(j) ? '은' : '는'}`;
const list = (xs: string[]) => xs.map((x, i) => (i < xs.length - 1 ? `${x}${isCons(x) ? '과' : '와'}` : x)).join(' ');
const posObj = (p: Pos) => `${POS_NAME[p]}${p === 'onset' ? '를' : '을'}`;
const posSub = (p: Pos) => `${POS_NAME[p]}${p === 'onset' ? '가' : '이'}`;

/** 이 자리에서 무엇을 알 수 있었는지 한 문장. 들린 대로만 말한다. */
export function describe(s: SlotView): string {
  const heard = s.heard.filter((h): h is string => !!h && !GLIDES.has(h));
  if (s.verdict === 'same') return `${who(s.models)} ${posObj(s.pos)} 목표와 같은 ${ro(s.jamo)}${s.models >= 2 ? ' 모두' : ''} 들었어요`;
  if (s.verdict === 'different') {
    if (!heard.length) return `${who(s.models)} ${POS_NAME[s.pos]} ${s.jamo} 소리를 찾지 못했어요`;
    return `${who(s.models)} ${posObj(s.pos)} ${iga(s.jamo)} 아니라 ${list(heard)}에 가깝게 들었어요`;
  }
  const diff = heard.filter((h) => h !== s.jamo);
  if (s.models >= 2 && heard.length >= 2) return `발음 모델들이 ${posObj(s.pos)} ${heard.slice(0, -1).map((x) => `${x}${isCons(x) ? '과' : '와'} `).join('')}${ro(heard[heard.length - 1])} 서로 다르게 들었어요. 이번 녹음으로는 판단하기 어려워요`;
  if (diff.length) return `${posSub(s.pos)} ${list(diff)}처럼 들렸을 수 있지만 확실하지 않아요. 이번 녹음으로는 판단하기 어려워요`;
  return `${POS_NAME[s.pos]} ${eun(s.jamo)} 이번 녹음으로는 판단하기 어려워요`;
}

/** 표에 쓸 짧은 표기: "ㄷ / ㅌ (서로 다르게 들음)" */
export function brief(s: SlotView | null): string {
  if (!s) return '결과 없음';
  const heard = s.heard.filter((h): h is string => !!h && !GLIDES.has(h));
  if (s.verdict === 'same') return `${s.jamo} (목표와 같게 들음)`;
  if (s.verdict === 'different') return heard.length ? `${heard.join(' / ')} (다르게 들음)` : '소리를 찾지 못함';
  return heard.length >= 2 ? `${heard.join(' / ')} (서로 다르게 들음)` : heard.length ? `${heard.join(' / ')}? (확실하지 않음)` : '확실하지 않음';
}
