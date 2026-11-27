"""엔진 안에서 주고받는 자료형. API 응답은 각 객체의 as_dict() 를 그대로 쓴다."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True)
class AudioClip:
    """16kHz 모노 float32. 원본 정보는 기록만 하고 바꾸지 않는다."""

    samples: np.ndarray
    sample_rate: int
    original_sample_rate: int
    original_channels: int
    original_format: str | None

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sample_rate


@dataclass(frozen=True)
class Candidate:
    symbol: str
    p: float


@dataclass(frozen=True)
class RawToken:
    """모델이 낸 토큰 하나. symbol 은 모델 기호 그대로(정규화 전)."""

    symbol: str
    start: float | None  # 초. CTC 첫 프레임 위치(근사)
    end: float | None
    score: float | None  # 구간 평균 top-1 사후확률 (보정 전)
    margin: float | None  # 구간 평균 (top1 - top2)
    candidates: tuple[Candidate, ...] = ()


@dataclass(frozen=True)
class ModelInfo:
    id: str
    version: str
    license: str | None
    inventory: str
    output_unit: str  # "ipa" | "jamo" | "spelling"
    decoding: str
    external_lm: bool
    frame_sec: float | None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class RawRecognition:
    """모델 원본 출력. 만든 뒤 바꾸지 않는다(frozen)."""

    model: ModelInfo
    tokens: tuple[RawToken, ...]
    text: str  # 모델이 낸 그대로 이어 붙인 것 (공백 구분)
    inventory_mode: str
    elapsed_sec: float
    null_reasons: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["tokens"] = [
            {**asdict(t), "candidates": [asdict(c) for c in t.candidates]} for t in self.tokens
        ]
        return d


@dataclass
class NormPhone:
    """정규화된 음소. ipa/raw 는 항상 남고, jamo 는 매핑되면 채운다."""

    i: int
    raw: str  # 모델 기호(들) 그대로
    ipa: str | None
    jamo: str | None
    kind: str  # "consonant" | "vowel" | "glide" | "other"
    pos: str | None  # "onset" | "nucleus" | "coda" | None(알 수 없음)
    start: float | None
    end: float | None
    model_score: float | None
    margin: float | None
    calibrated_confidence: float | None
    candidates: list[dict]
    status: str  # "confident" | "uncertain" | "unmappable"
    reasons: list[str] = field(default_factory=list)
    approx: bool = False  # 한국어 음소로 옮길 때 가까운 것으로 옮겼음

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
