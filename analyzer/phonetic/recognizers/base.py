"""모델 Adapter 공통.

recognize() 는 오디오만 받는다. 목표 단어 인자는 없고, 앞으로도 넣지 않는다
(tests/phonetic/test_principles.py 가 시그니처를 검사한다).
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

import numpy as np

from ..schemas import AudioClip, Candidate, ModelInfo, RawRecognition, RawToken


class Unavailable(RuntimeError):
    """모델 파일·패키지가 없어서 쓸 수 없음. 이유는 메시지."""


class Adapter(ABC):
    id: str = "base"
    supports_full_ipa = False

    @abstractmethod
    def info(self) -> ModelInfo: ...

    @abstractmethod
    def _run(self, clip: AudioClip, inventory_mode: str, top_k: int) -> RawRecognition: ...

    def recognize(self, clip: AudioClip, inventory_mode: str = "default", top_k: int = 5) -> RawRecognition:
        t = time.perf_counter()
        r = self._run(clip, inventory_mode, top_k)
        return RawRecognition(r.model, r.tokens, r.text, r.inventory_mode, round(time.perf_counter() - t, 4), r.null_reasons)


def ctc_greedy(logp: np.ndarray, units: list[str], frame_sec: float, top_k: int, blank: int = 0, offset_sec: float = 0.0) -> list[RawToken]:
    """(T, V) log 확률 → CTC greedy 토큰. 토큰마다 구간 평균 사후확률·top1-top2 차이·top-K 후보.
    같은 기호가 공백 없이 이어지면 하나로 합쳐지는 것은 CTC 의 성질이다(길게 끈 모음은 한 번만 나온다)."""
    if logp.size == 0:
        return []
    p = np.exp(logp - logp.max(axis=1, keepdims=True))
    p /= p.sum(axis=1, keepdims=True)
    best = p.argmax(axis=1)
    tokens: list[RawToken] = []
    t, T = 0, len(best)
    while t < T:
        a = int(best[t])
        if a == blank:
            t += 1
            continue
        s = t
        while t < T and best[t] == a:
            t += 1
        seg = p[s:t]
        mean = seg.mean(axis=0)
        order = np.argsort(-mean)
        top1 = float(mean[order[0]])
        # 후보는 blank 를 빼고 고른다 (blank 는 '소리 없음')
        cands = [Candidate(units[i], float(mean[i])) for i in order if i != blank][:top_k]
        second = next((float(mean[i]) for i in order[1:] if i != blank), 0.0)
        tokens.append(RawToken(
            symbol=units[a], start=round(offset_sec + s * frame_sec, 3), end=round(offset_sec + t * frame_sec, 3),
            score=round(top1, 4), margin=round(top1 - second, 4), candidates=tuple(cands),
        ))
    return tokens


def make_raw(info: ModelInfo, tokens: list[RawToken], mode: str, null_reasons: dict | None = None) -> RawRecognition:
    return RawRecognition(info, tuple(tokens), " ".join(t.symbol for t in tokens), mode, 0.0, null_reasons or {})
