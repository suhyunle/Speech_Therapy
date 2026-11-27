/**
 * 지금 단계에서 보여 줄 기능 (feat/malang-unified).
 * 핵심 한 바퀴(진단 → 소리 배우기 → 녹음 → 결과 → 기록)를 먼저 다듬으려고, 나머지는 들어가는 길만 숨겼다.
 * 화면과 코드는 그대로 있다 — 주소를 직접 열면 동작하고, 여기 값을 true 로 바꾸거나
 * NEXT_PUBLIC_FEATURES=all 로 빌드하면 다시 보인다.
 */
const ALL = process.env.NEXT_PUBLIC_FEATURES === 'all';

export const FEATURES = {
  /** 내 글로 연습 (원고·발표) */
  script: ALL || false,
  /** 발성 · 억양 · 길이 모음 화면 (하루 1분 발성 준비는 계속 보인다) */
  voiceHub: ALL || false,
  /** 일주일 체크 */
  weekly: ALL || false,
  /** 내 목소리에 맞추기 */
  voiceModel: ALL || false,
  /** 연구 모드 · 기록 내보내기 */
  research: ALL || false,
  /** 사람 귀 확인 — 사람이 들은 대로 적어 주는 자료가 엔진 검증에 필요해서 유지 */
  listeners: true,
  /** 발음 엔진 실험실 */
  lab: true,
} as const;

const HIDDEN_PREFIX: [keyof typeof FEATURES, string][] = [
  ['script', '/script'],
  ['voiceHub', '/voice'],
  ['listeners', '/share'],
];
/** 메뉴에 이 주소를 보여 줄지 */
export const navVisible = (href: string) => !HIDDEN_PREFIX.some(([k, p]) => href === p && !FEATURES[k]);
