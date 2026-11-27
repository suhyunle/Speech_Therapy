'use client';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { AppShell, BackHeader, Button, Card, Loading, cx } from '@/components/ui';
import { Articulation, hasArticulation } from '@/features/articulation/Articulation';
import { soundInfo } from '@/features/articulation/core';
import { safePath } from '@/features/record/NextStepCard';
import { DEMO_VOWELS, decompose } from '@/features/record/nextStep';

/**
 * 발음 시범 비교 — /demo?syls=가,다,타&say=가&next=<돌아갈 주소>
 * 결과 화면에서 넘어온 글자들의 '표준 발음 움직임'을 나란히(탭으로) 본다.
 * 교육용 모형이다. 사용자의 실제 혀 위치를 보여 주는 것이 아니다.
 */
function Demo() {
  const sp = useSearchParams();
  const router = useRouter();
  const syls = (sp.get('syls') ?? '').split(',').map((s) => s.trim()).filter((s) => s >= '가' && s <= '힣').slice(0, 4);
  const items = syls.map((syl) => ({ syl, ...decompose(syl) })).filter((x) => hasArticulation(x.onset));
  const say = sp.get('say');
  const next = safePath(sp.get('next'));
  const [i, setI] = useState(0);
  if (!items.length)
    return (
      <AppShell tabs={false}>
        <BackHeader title="발음 시범" />
        <p className="px-6 pt-6 text-sm text-sub">보여 줄 시범이 없어요.</p>
      </AppShell>
    );
  const cur = items[Math.min(i, items.length - 1)];
  const info = soundInfo(cur.onset);
  const vowelId = DEMO_VOWELS[cur.vowel] ?? null;
  return (
    <AppShell tabs={false}>
      <BackHeader title="발음 시범 비교" />
      <div className="flex flex-col gap-3 px-5 pb-10 pt-2">
        <p className="text-sm leading-relaxed text-sub">
          {items.map((x) => `‘${x.syl}’`).join(' · ')}의 <b>표준 발음 움직임</b>이에요. 글자를 눌러 바꿔 가며 어디가 다른지 봐요.
        </p>
        <div role="tablist" aria-label="비교할 글자" className="grid gap-2" style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
          {items.map((x, k) => (
            <button
              key={x.syl}
              type="button"
              role="tab"
              aria-selected={k === i}
              onClick={() => setI(k)}
              className={cx('flex min-h-[56px] flex-col items-center justify-center rounded-2xl font-jua text-[26px]', k === i ? 'bg-brand text-white shadow-btn' : 'bg-white text-ink shadow-chip')}
            >
              {x.syl}
              {k === 0 && <span className={cx('font-sans text-[11px] font-bold', k === i ? 'text-white' : 'text-brand-dark')}>목표</span>}
            </button>
          ))}
        </div>
        <Card className="overflow-hidden p-0">
          <Articulation key={cur.syl} symbol={cur.onset} vowel={vowelId} />
        </Card>
        {info && (
          <Card className="flex flex-col gap-1 text-sm">
            <b>
              {cur.onset} · {info.place} · {info.manner} · {info.phonation}
            </b>
            <span className="text-sub">{info.note}</span>
            {!vowelId && <span className="text-xs text-muted">이 시범은 뒤 모음을 ㅏ·ㅣ·ㅜ·ㅗ·ㅡ로만 보여 줄 수 있어서 ‘아’로 보여 드려요.</span>}
          </Card>
        )}
        <p className="text-xs leading-relaxed text-muted">표준 발음을 그린 모형이에요. 내 녹음에서 혀가 어디 있었는지는 알 수 없어요.</p>
        {say && next ? <Button onClick={() => router.push(next)}>‘{say}’만 말해 보기</Button> : <Button variant="outline" onClick={() => router.back()}>돌아가기</Button>}
      </div>
    </AppShell>
  );
}

export default function DemoPage() {
  return (
    <Suspense fallback={<Loading />}>
      <Demo />
    </Suspense>
  );
}
