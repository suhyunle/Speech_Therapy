import { Card, cx } from '@/components/ui';
import type { PhoneticResult } from '@/types/api';

const CELL: Record<string, { label: string; cell: string; text: string }> = {
  same: { label: '통과', cell: 'bg-pass text-white shadow-pass', text: 'text-pass-text' },
  different: { label: '다름', cell: 'bg-coral text-ink shadow-coral', text: 'text-coral-ink' },
  uncertain: { label: '확실 X', cell: 'bg-tint text-muted border-2 border-dashed border-line2', text: 'text-muted' },
};
const GLIDE: Record<string, string> = { j: 'ㅣ~', w: 'ㅜ~', ɰ: 'ㅡ~' };
const show = (j: string | null | undefined) => (j ? GLIDE[j] ?? j : '—');

/**
 * 새 음소 엔진이 들은 소리. primary 면 이 표가 판정의 기준이고, shadow 면 참고용(판정은 기존 방식).
 * 모델끼리 갈리거나 확신이 낮으면 맞다·틀리다 대신 '확실 X'.
 */
export function PhoneticPanel({ p }: { p: PhoneticResult }) {
  if (!p.slots || !p.respondedModels?.length) return null;
  const primary = p.mode === 'primary';
  const shown = p.slots.slice(0, 18);
  const unc = p.summary?.uncertain ?? 0;
  return (
    <Card className="mx-5 mt-3 flex flex-col gap-2.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13px] font-bold">{primary ? '어떻게 들었나요 · 소리 모델' : '소리 모델이 들은 것 (시험 중 · 참고용)'}</span>
        {!primary && <span className="text-[11px] text-muted">위: 표준 발음 · 아래: 들린 소리</span>}
      </div>
      {!primary && (
        <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${Math.min(shown.length, 6)}, minmax(0, 1fr))` }}>
        {shown.map((s, i) => {
          const t = CELL[s.verdict];
          return (
            <div key={i} className="flex flex-col items-center gap-1" aria-label={`표준 발음 ${show(s.jamo)}, ${t.label}${s.heardAs ? `, ${show(s.heardAs)}처럼 들림` : ''}`}>
              <span className="flex h-9 w-full items-center justify-center rounded-xl bg-bg font-jua text-[20px]">{show(s.jamo)}</span>
              <span className={cx('flex h-9 w-full items-center justify-center rounded-xl font-jua text-[20px]', t.cell)}>
                {s.verdict === 'same' ? show(s.jamo) : s.verdict === 'different' ? show(s.heardAs) : `${show(s.jamo)}?`}
              </span>
              <span className={cx('text-[11px] font-bold', t.text)}>{t.label}</span>
            </div>
          );
        })}
      </div>
      )}
      <div className="flex flex-col gap-1 rounded-xl bg-tint px-3 py-2 text-xs leading-relaxed text-sub">
        <span>
          <b>응답한 모델 · </b>
          {p.respondedModels.join(' · ')}
          {p.agreement === 'single_model' && ' (하나뿐이라 서로 맞춰 보지 못했어요)'}
        </span>
        {Object.entries(p.heardByModel ?? {}).map(([m, h]) => (
          <span key={m}>
            {m}: <b className="font-jua text-sm text-ink">{h.hangul || '—'}</b> <span className="font-mono text-[11px]">{h.raw}</span>
          </span>
        ))}
        {unc > 0 && <span>확실하지 않은 소리 {unc}개 — 모델끼리 다르게 들었거나 확신이 낮았어요. 맞다·틀리다를 정하지 않았어요.</span>}
        {!primary && <span>이 표는 아직 판정에 쓰지 않아요.</span>}
      </div>
    </Card>
  );
}
