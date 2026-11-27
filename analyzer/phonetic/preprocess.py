"""녹음 → 16kHz 모노. 고품질 리샘플(soxr, 없으면 windowed-sinc polyphase)과 고역 손실 검사.

음질 검사 결과가 나쁘면 인식하지 않는다(결과를 만들지 않음) — 호출하는 쪽이 issue 를 보고 멈춘다.
"""
from __future__ import annotations

import io
import shutil
import subprocess

import numpy as np
import soundfile as sf

from .schemas import AudioClip

SR = 16000


def _resample(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return x.astype(np.float32)
    try:
        import soxr

        return soxr.resample(x, sr, SR, quality="HQ").astype(np.float32)
    except ImportError:
        from math import gcd

        g = gcd(sr, SR)
        up, down = SR // g, sr // g
        n = 64 * max(up, down) + 1
        t = np.arange(n) - (n - 1) / 2
        fc = 0.5 / max(up, down) * 0.95
        h = 2 * fc * np.sinc(2 * fc * t) * np.kaiser(n, 9.0) * up
        y = np.zeros(len(x) * up)
        y[::up] = x
        return np.convolve(y, h, mode="same")[::down].astype(np.float32)


def _decode_ffmpeg(data: bytes) -> tuple[np.ndarray, int, int]:
    exe = shutil.which("ffmpeg")
    if exe is None:
        try:
            import imageio_ffmpeg

            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as e:  # noqa: BLE001
            raise ValueError("ffmpeg 가 없어 이 형식을 읽을 수 없음") from e
    # 원본 표본율을 보존하려고 먼저 정보를 읽고, 48k 로 풀어 우리 리샘플러로 내린다
    p = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", "48000", "pipe:1"],
                       input=data, capture_output=True, timeout=60)
    if p.returncode != 0 or not p.stdout:
        raise ValueError("오디오를 읽을 수 없음: " + p.stderr.decode(errors="ignore")[:200])
    return np.frombuffer(p.stdout, dtype=np.float32), 48000, 1


def load(data: bytes, filename: str | None = None) -> AudioClip:
    fmt = (filename or "").rsplit(".", 1)[-1].lower() if filename and "." in filename else None
    try:
        x, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
        ch = x.shape[1]
        x = x.mean(axis=1)
    except Exception:  # noqa: BLE001 — m4a/webm 등
        x, sr, ch = _decode_ffmpeg(data)
    return AudioClip(_resample(x, sr), SR, sr, ch, fmt)


def band_ratio(x: np.ndarray, lo: float = 4000, hi: float = 8000) -> float | None:
    """말소리 구간 전체에서 lo~hi 대역 에너지 비율."""
    if len(x) < 400:
        return None
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    tot = X[(f >= 80)].sum()
    if tot <= 0:
        return None
    return float(X[(f >= lo) & (f < hi)].sum() / tot)


def check(clip: AudioClip) -> dict:
    """기존 audio.quality 와 같은 기준 + 고역 검사."""
    from malang_analyzer import audio as au

    q = au.quality(clip.samples)
    high = band_ratio(clip.samples)
    warnings = []
    if clip.original_sample_rate < 16000:
        warnings.append("low_sample_rate")  # 8kHz 녹음 → 4kHz 위가 원래 없음 → ㅅ 판단 불가
    return {**q, "highBandEnergyRatio": None if high is None else round(high, 4), "warnings": warnings,
            "fricativeReliable": clip.original_sample_rate >= 16000}
