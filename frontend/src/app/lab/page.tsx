'use client';
import { useQuery } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { AppShell, BackHeader, Button, Card, Chip, ErrorState, Loading } from '@/components/ui';
import { useRecorder } from '@/hooks/useRecorder';
import { api, errorText } from '@/services/api';

/**
 * 발음 엔진 실험실 — 새 음소 엔진(analyzer/phonetic)을 직접 써 보는 화면.
 * 모델이 낸 원본과, 정규화·한글 추정, (목표를 적으면) 목표 대비 비교를 모델별로 나란히 보여준다.
 * 녹음은 저장하지 않는다. 점수·신뢰도 숫자를 꾸며내지 않고 모델 값을 그대로 보여준다.
 */

type ModelDesc = { id: string; available: boolean; reason?: string; license?: string | null; status?: string; outputUnit?: string; notes?: string[]; fullIpa?: boolean };
type Phone = { i: number; raw: string; ipa: string | null; jamo: string | null; kind: string; pos: string | null; start: number | null; model_score: number | null; status: string; reasons: string[]; candidates: { symbol: string; p: number }[] };
type FirstConsonant = { jamo: string | null; raw: string | null; status: string; score: number | null; candidates: { symbol: string; p: number }[] } | null;
type ModelResult = {
  model: { id: string; version?: string; license?: string | null; notes?: string[] };
  firstConsonant?: FirstConsonant;
  error?: string;
  raw?: { text: string; elapsed_sec: number; inventory_mode: string };
  normalized?: { phones: Phone[]; hangulEstimate: { text: string; approximate: boolean }; derivedFromSpelling: boolean };
};
type Op = { type: string; target: { jamo: string; pos: string } | null; actual: { jamo: string | null; raw: string } | null; category: string | null; uncertain: boolean; uncertainReasons: string[] };
type Compare = { target: { text: string; pronunciation: string }; ops: Op[]; summary: Record<string, number | string> };
type Recognize = { recognitionId?: string; respondedModels?: string[]; failedModels?: { id: string; error: string }[]; status: string; audio: { durationSec: number; originalSampleRate: number; quality: { issue: string | null; snrDb: number | null; highBandEnergyRatio: number | null } }; results: ModelResult[]; modelAgreement: { comparedModels: string[]; disagreementRate: number } | null };
type Consensus = { models: string[]; slots: { target: { jamo: string }; verdict: 'same' | 'different' | 'uncertain'; reason: string | null; heardAs: string | null; actualByModel: Record<string, string | null> }[]; summary: Record<string, number> };
type Analyze = { recognize: Recognize; compare: Record<string, Compare>; recognitionUnchanged?: boolean; consensus?: Consensus | null; practiceRecommendations: { symbol: string; agreeingModels: string[]; categories: string[] }[] | null };

const OP_LABEL: Record<string, string> = { match: '같음', allowed: '괜찮음', sub: '바뀜', del: '빠짐', ins: '더해짐' };
const ISSUE: Record<string, string> = { clipped: '소리가 너무 커서 깨졌어요', too_quiet: '소리가 너무 작아요', noisy: '주변 소리가 커요', too_short: '말소리가 너무 짧아요' };

export default function LabPage() {
  const models = useQuery({ queryKey: ['phoneme-models'], queryFn: () => api<{ models: ModelDesc[]; defaults: string[] }>('/phoneme/models') });
  const rec = useRecorder(8000);
  const [target, setTarget] = useState('');
  const [picked, setPicked] = useState<string[] | null>(null);
  const [fullIpa, setFullIpa] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [out, setOut] = useState<Analyze | null>(null);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  if (models.isLoading) return <Loading text="모델을 불러오는 중이에요 (처음엔 1분쯤 걸려요)" />;
  if (models.error) return <ErrorState message={errorText(models.error)} onRetry={() => models.refetch()} />;
  const list = models.data?.models ?? [];
  const chosen = picked ?? models.data?.defaults ?? [];

  const send = async (blob: Blob, name: string) => {
    setBusy(true);
    setErr(null);
    setOut(null);
    setBlobUrl((old) => {
      if (old) URL.revokeObjectURL(old); // 이전 녹음은 메모리에서 지운다
      return URL.createObjectURL(blob);
    });
    const fd = new FormData();
    fd.append('audio', blob, name);
    if (chosen.length) fd.append('models', chosen.join(','));
    try {
      // 인식은 언제나 목표 없이 먼저 한다. 목표가 적혀 있으면 그 인식 결과에 비교만 덧붙인다.
      if (fullIpa && !target.trim()) fd.append('inventoryMode', 'full_ipa');
      const r = await api<Recognize>('/phoneme/recognize', { method: 'POST', body: fd });
      const base: Analyze = { recognize: r, compare: {}, practiceRecommendations: null };
      setOut(base);
      if (target.trim() && r.status === 'ok') await attach(base, target.trim());
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  /** 같은 녹음을 다시 인식하지 않고 목표만 붙여 비교 */
  const attach = async (base: Analyze, t: string) => {
    if (!base.recognize.recognitionId) return;
    try {
      const c = await api<Omit<Analyze, 'recognize'>>('/phoneme/compare-recognition', { method: 'POST', json: { recognitionId: base.recognize.recognitionId, targetText: t } });
      setOut({ ...c, recognize: base.recognize });
    } catch (e) {
      setErr(errorText(e));
    }
  };

  const toggle = async () => {
    if (rec.state === 'recording') {
      const r = await rec.stop();
      if (r) await send(r.wav, 'lab.wav');
      return;
    }
    await rec.start();
  };
  const recording = rec.state === 'recording';
  const r = out?.recognize;

  return (
    <AppShell tabs={false}>
      <BackHeader title="발음 엔진 실험실" right={<Chip tone="muted">실험</Chip>} />
      <div className="flex flex-col gap-3 px-5 pb-16 pt-2">
        <p className="text-sm leading-relaxed text-muted">
          말하면 모델마다 <b>들린 소리 그대로</b> 보여줘요. 목표 단어는 비워 둬도 돼요 — 인식에는 쓰지 않고, 적으면 인식이 끝난 뒤 비교에만 써요.
        </p>

        <Card className="flex flex-col gap-3">
          <label className="flex flex-col gap-1 text-sm font-bold">
            목표 단어 (선택)
            <input value={target} onChange={(e) => setTarget(e.target.value)} maxLength={40} placeholder="예: 사과" className="rounded-xl border border-line px-3 py-2 text-base font-normal" />
          </label>
          <div className="flex flex-col gap-1">
            <span className="text-sm font-bold">모델</span>
            {list.map((m) => (
              <label key={m.id} className={`flex items-start gap-2 text-sm ${m.available ? '' : 'opacity-50'}`}>
                <input
                  type="checkbox"
                  disabled={!m.available}
                  checked={chosen.includes(m.id)}
                  onChange={(e) => setPicked(e.target.checked ? [...chosen, m.id] : chosen.filter((x) => x !== m.id))}
                  className="mt-1"
                />
                <span>
                  <b>{m.id}</b> <span className="text-muted">· {m.outputUnit} · {m.license ?? '라이선스 미표기'} · {m.status}</span>
                  {!m.available && <span className="block text-xs text-coral-ink" title={m.reason}>쓸 수 없음: {(m.reason ?? '').split(/[:(]/)[0].slice(0, 60)}</span>}
                </span>
              </label>
            ))}
          </div>
          {!target.trim() && (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={fullIpa} onChange={(e) => setFullIpa(e.target.checked)} /> 전체 IPA 모드 (지원 모델만, 한글로 못 적는 소리까지)
            </label>
          )}
          <div className="flex flex-col gap-2">
            <Button onClick={toggle} disabled={busy || !chosen.length} className="w-full whitespace-nowrap">
              {recording ? `멈추고 보내기 (${(rec.elapsed / 1000).toFixed(1)}초)` : busy ? '분석 중…' : '녹음하기'}
            </Button>
            <Button variant="ghost" disabled={busy || recording || !chosen.length} onClick={() => fileRef.current?.click()} className="w-full whitespace-nowrap">
              녹음 파일 올리기 (wav · m4a · webm)
            </Button>
            <input
              ref={fileRef}
              type="file"
              accept="audio/*,.wav,.m4a,.webm,.mp3,.ogg"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void send(f, f.name);
                e.target.value = '';
              }}
            />
          </div>
          {recording && <div aria-hidden className="h-2 overflow-hidden rounded bg-line"><div className="h-full bg-brand transition-all" style={{ width: `${Math.round(rec.level * 100)}%` }} /></div>}
        </Card>

        {err && <Card role="alert" className="bg-coral-soft text-sm shadow-none">{err}</Card>}
        {blobUrl && !busy && <audio src={blobUrl} controls className="w-full" aria-label="방금 녹음 다시 듣기" />}

        {r && r.status !== 'ok' && (
          <Card className="bg-coral-soft text-sm shadow-none">
            녹음 상태 때문에 분석하지 않았어요: <b>{ISSUE[r.audio.quality.issue ?? ''] ?? r.audio.quality.issue}</b>. 결과를 지어내지 않으려고 멈췄어요.
          </Card>
        )}

        {r && r.status === 'ok' && (
          <>
            <div className="text-xs text-muted">
              {r.audio.durationSec}초 · 원본 {r.audio.originalSampleRate}Hz · SNR {r.audio.quality.snrDb ?? '—'}dB · 4–8kHz 비율 {r.audio.quality.highBandEnergyRatio ?? '—'}
              {r.modelAgreement && <> · 모델 간 불일치 {Math.round(r.modelAgreement.disagreementRate * 100)}%</>}
            </div>
            <Card className="flex flex-col gap-2 text-sm">
              <div>
                이번 녹음에 응답한 모델: <b>{(r.respondedModels ?? []).join(' · ') || '없음'}</b>
                {!!r.failedModels?.length && <span className="block text-xs text-coral-ink">실패해서 뺀 모델: {r.failedModels.map((f) => f.id).join(', ')}</span>}
              </div>
              <table className="w-full text-left">
                <thead><tr className="text-xs text-muted"><th>모델</th><th>첫소리</th><th>원본 기호 · 후보</th></tr></thead>
                <tbody>
                  {r.results.filter((m) => m.normalized).map((m) => (
                    <tr key={m.model.id} className="border-t border-line align-top">
                      <td className="py-1 font-bold">{m.model.id}</td>
                      <td className="py-1 font-jua text-2xl">{m.firstConsonant?.jamo ?? (m.firstConsonant?.raw ? '·' : '(없음)')}</td>
                      <td className="py-1 font-mono text-xs">{m.firstConsonant?.raw ?? '—'}{m.firstConsonant?.score != null && ` p=${m.firstConsonant.score}`}<br />{(m.firstConsonant?.candidates ?? []).map((c) => `${c.symbol} ${c.p}`).join(' · ')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="flex gap-2">
                <Button variant="ghost" className="w-full whitespace-nowrap" disabled={busy || !target.trim()} onClick={() => out && void attach(out, target.trim())}>
                  이 녹음에 목표 “{target.trim() || '…'}” 붙여 비교 (다시 인식 안 함)
                </Button>
              </div>
              {out?.recognitionUnchanged != null && <span className="text-xs text-muted">처음 인식 결과 그대로 비교함: {out.recognitionUnchanged ? '예' : '아니오'}</span>}
            </Card>
            {out?.consensus && (
              <Card className="flex flex-col gap-2">
                <b className="text-sm">모델 일치 ({out.consensus.models.join(' · ')})</b>
                <p className="text-xs text-muted">정답 여부가 아니라 <b>모델끼리 같은 답을 냈는지</b>예요. 모두 같다고 하면 초록, 모두 다르다고 하면 빨강, 갈리면 ‘확실하지 않음’. 모델들이 같이 틀리면 이것도 틀려요.</p>
                <div className="flex flex-wrap gap-1">
                  {out.consensus.slots.map((c, i) => (
                    <span
                      key={i}
                      title={Object.entries(c.actualByModel).map(([k, v]) => `${k}: ${v ?? '∅'}`).join('\n')}
                      className={`rounded-lg px-2 py-1 text-sm ${c.verdict === 'same' ? 'bg-pass-soft text-pass' : c.verdict === 'different' ? 'bg-coral-soft text-coral-ink' : 'bg-amber-50 text-amber-700'}`}
                    >
                      {c.target.jamo}
                      {c.verdict === 'different' && <> → {c.heardAs ?? '?'}</>}
                      {c.verdict === 'uncertain' && ' ?'}
                    </span>
                  ))}
                </div>
                <span className="text-xs text-muted">같음 {out.consensus.summary.same} · 다름 {out.consensus.summary.different} · 확실하지 않음 {out.consensus.summary.uncertain}</span>
              </Card>
            )}
            {r.results.map((m) => (
              <ModelCard key={m.model.id} m={m} cmp={out?.compare[m.model.id]} />
            ))}
            {out?.practiceRecommendations && out.practiceRecommendations.length > 0 && (
              <Card className="text-sm">
                <b>이번 녹음에서 모든 모델이 ‘달라요’라고 본 소리</b>
                <div className="mt-2 flex flex-wrap gap-2">
                  {out.practiceRecommendations.map((p) => (
                    <Chip key={p.symbol} tone="coral">{p.symbol} · {p.agreeingModels.length}개 모델 모두</Chip>
                  ))}
                </div>
                <p className="mt-2 text-xs text-muted">한 번 녹음만 보고 정한 것이라 참고용이에요.</p>
              </Card>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}

function ModelCard({ m, cmp }: { m: ModelResult; cmp?: Compare }) {
  const [open, setOpen] = useState<number | null>(null);
  if (m.error) return <Card className="text-sm opacity-60"><b>{m.model.id}</b> — {m.error}</Card>;
  const n = m.normalized!;
  return (
    <Card className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <b>{m.model.id}</b>
        <span className="text-xs text-muted">{m.raw?.elapsed_sec}s · {m.raw?.inventory_mode}</span>
      </div>
      <div className="font-jua text-[32px] leading-none">{n.hangulEstimate.text || '—'}</div>
      {n.hangulEstimate.approximate && <span className="text-xs text-muted">한글로 다 옮기지 못한 소리가 있어요 (· 또는 자모로 표시)</span>}
      {n.derivedFromSpelling && <span className="text-xs text-coral-ink">받아쓰기 모델 — 철자를 자모로 쪼갠 것이고 실제 음소가 아니에요 (비교 기준선)</span>}
      <div className="break-all rounded-lg bg-line/40 px-2 py-1 font-mono text-xs">원본: {m.raw?.text || '(없음)'}</div>
      <div className="flex flex-wrap gap-1">
        {n.phones.map((p) => (
          <button
            key={p.i}
            onClick={() => setOpen(open === p.i ? null : p.i)}
            className={`rounded-lg border px-2 py-1 text-sm ${p.status === 'confident' ? 'border-line' : p.status === 'uncertain' ? 'border-amber-400 bg-amber-50' : 'border-dashed border-muted bg-line/30'}`}
            title={p.reasons.join(', ')}
            type="button"
            aria-expanded={open === p.i}
            aria-label={`${p.jamo ?? p.ipa ?? '소리'}${p.status === 'uncertain' ? ', 확실하지 않음' : p.status === 'unmappable' ? ', 한글로 옮길 수 없음' : ''} — 자세히 보기`}
          >
            {p.jamo ?? p.ipa}
            <span className="ml-1 text-[10px] text-muted">{p.ipa}</span>
          </button>
        ))}
      </div>
      {open != null && (() => {
        const p = n.phones[open];
        return (
          <div className="rounded-lg bg-line/30 p-2 text-xs">
            모델 기호 <b>{p.raw}</b> · 위치 {p.pos ?? '모름'} · 시작 {p.start ?? '—'}초 · 모델 확률(보정 전) {p.model_score ?? '없음'}
            {p.reasons.length > 0 && <> · 이유: {p.reasons.join(', ')}</>}
            {p.candidates.length > 0 && <div className="mt-1">후보: {p.candidates.map((c) => `${c.symbol} ${c.p}`).join(' · ')}</div>}
          </div>
        );
      })()}
      {cmp && (
        <div className="mt-1 border-t border-line pt-2">
          <div className="text-xs text-muted">
            목표 {cmp.target.text} → 표준 발음 [{cmp.target.pronunciation}] · 바뀜 {cmp.summary.sub} · 빠짐 {cmp.summary.del} · 더해짐 {cmp.summary.ins} · 확실하지 않음 {cmp.summary.uncertain}
          </div>
          <div className="mt-1 flex flex-wrap gap-1">
            {cmp.ops.map((o, i) => (
              <span
                key={i}
                title={[o.category, ...o.uncertainReasons].filter(Boolean).join(', ')}
                className={`rounded-lg px-2 py-1 text-xs ${o.uncertain ? 'bg-amber-50 text-amber-700' : o.type === 'match' || o.type === 'allowed' ? 'bg-pass-soft text-pass' : 'bg-coral-soft text-coral-ink'}`}
              >
                {o.target?.jamo ?? '∅'}→{o.actual ? (o.actual.jamo ?? o.actual.raw) : '∅'} {o.uncertain ? '확실하지 않음' : OP_LABEL[o.type]}
              </span>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
