import { HttpError } from './api';

/**
 * 목소리 녹음 동의가 없어서 서버가 녹음을 거절했을 때(VOICE_CONSENT_REQUIRED),
 * 그 자리에서 동의를 물어보고 같은 녹음을 다시 올린다. 동의하지 않으면 원래 오류를 그대로 낸다.
 * 묻는 화면은 <VoiceConsentHost/> 가 띄운다.
 */
type Ask = () => Promise<boolean>;
let host: Ask | null = null;
let pending: Promise<boolean> | null = null;

export const setVoiceConsentHost = (fn: Ask | null) => void (host = fn);

/** 동시에 여러 녹음이 걸려도 한 번만 묻는다 */
const ask = () => (pending ??= (host ? host() : Promise.resolve(false)).finally(() => (pending = null)));

export async function withVoiceConsent<T>(send: () => Promise<T>): Promise<T> {
  try {
    return await send();
  } catch (e) {
    if (!(e instanceof HttpError) || e.code !== 'VOICE_CONSENT_REQUIRED') throw e;
    if (!(await ask())) throw e;
    return send();
  }
}
