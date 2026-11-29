'use client';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { Button, Sheet } from '@/components/ui';
import { errorText } from '@/services/api';
import { meApi } from '@/services/endpoints';
import { setVoiceConsentHost } from '@/services/voiceConsent';

/** 녹음 동의를 건너뛴 채 녹음했을 때 그 자리에서 동의를 받는 창. 동의하면 방금 녹음을 그대로 분석한다. */
export function VoiceConsentHost() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const answer = useRef<((ok: boolean) => void) | null>(null);

  useEffect(() => {
    setVoiceConsentHost(
      () =>
        new Promise<boolean>((resolve) => {
          answer.current = resolve;
          setErr(null);
          setOpen(true);
        }),
    );
    return () => setVoiceConsentHost(null);
  }, []);

  const close = (ok: boolean) => {
    setOpen(false);
    answer.current?.(ok);
    answer.current = null;
  };
  const agree = async () => {
    setBusy(true);
    setErr(null);
    try {
      await meApi.consent('VOICE_RECORDING', true);
      close(true);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open={open} onClose={() => close(false)} label="목소리 녹음 동의">
      <h2 className="font-jua text-[22px]">목소리 녹음에 동의해 주세요</h2>
      <p className="text-sm leading-relaxed text-sub">발음을 살펴보려면 방금 녹음한 목소리를 서버에 보관하고 분석해야 해요. 동의하면 방금 녹음을 바로 살펴봐요.</p>
      <p className="rounded-2xl bg-bg p-3.5 text-xs leading-relaxed text-sub">
        녹음 원본은 암호화해서 보관하고, 정해진 기간(기본 90일)이 지나면 자동으로 지워요. 분석 결과 글자와 측정값만 남아요.{' '}
        <Link href="/privacy" className="underline">
          개인정보 처리방침
        </Link>
      </p>
      {err && (
        <p role="alert" className="text-sm font-bold text-coral-ink">
          {err}
        </p>
      )}
      <Button onClick={agree} disabled={busy}>
        동의하고 살펴보기
      </Button>
      <Button variant="ghost" onClick={() => close(false)} disabled={busy}>
        동의하지 않아요 (이 녹음은 저장하지 않아요)
      </Button>
    </Sheet>
  );
}
