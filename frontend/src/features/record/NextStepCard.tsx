import Link from 'next/link';
import { Button, Card } from '@/components/ui';
import type { Attempt } from '@/types/api';
import { type Focus, describe } from './nextStep';

/** 같은 출처 안의 주소만 돌려보낸다 (열린 리다이렉트 방지) */
export const safePath = (p: string | null | undefined) => (p && p.startsWith('/') && !p.startsWith('//') ? p : null);

/** 그 글자만 말해 보는 연습 화면 주소. cmp=원래 녹음, syl·pos=비교할 자리 */
export function syllablePracticeHref(at: Attempt, f: Focus, from?: string | null) {
  const q = new URLSearchParams({ text: f.syllable, cmp: at.id, syl: String(f.slot.syl), pos: f.slot.pos });
  if ('ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎㅏㅓㅗㅜㅡㅣㅔㅐ'.includes(f.slot.jamo)) q.set('sound', f.slot.jamo);
  if (safePath(from)) q.set('from', from!);
  return `/practice/custom?${q.toString()}`;
}

/**
 * 결과 화면의 '다음에 할 일': 큰 버튼 하나(그 글자만 말해 보기) + 보조 링크(실제로 있는 시범만).
 * 문구는 모델이 어떻게 들었는지만 말한다.
 */
export function NextStepCard({ at, focus, from }: { at: Attempt; focus: Focus; from?: string | null }) {
  const practice = syllablePracticeHref(at, focus, from);
  const demoHref = focus.demo.length
    ? `/demo?${new URLSearchParams({ syls: focus.demo.join(','), say: focus.syllable, next: practice }).toString()}`
    : focus.learnSymbol
      ? `/learn/${encodeURIComponent(focus.learnSymbol)}`
      : null;
  const demoLabel = focus.demo.length ? `‘${focus.demo.join('·')}’ 발음 시범 비교` : focus.learnSymbol ? `‘${focus.learnSymbol}’ 발음 시범 보기` : null;
  return (
    <Card aria-label="다음에 할 일" className="mx-5 mt-3 flex flex-col gap-3 border-2 border-brand-border">
      <div className="flex flex-col gap-1">
        <span className="text-[13px] font-bold text-brand-dark">이번 녹음에서 알 수 있는 것</span>
        <span className="text-[15px] leading-relaxed">
          ‘{at.targetText}’의 <b>‘{focus.syllable}’</b> — {describe(focus.slot)}.
        </span>
      </div>
      <Button href={practice}>‘{focus.syllable}’만 말해 보기</Button>
      {demoHref && demoLabel && (
        <Link href={demoHref} className="flex min-h-[44px] items-center justify-center text-sm font-bold text-brand-dark underline underline-offset-4">
          {demoLabel}
        </Link>
      )}
    </Card>
  );
}
