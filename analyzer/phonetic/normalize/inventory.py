"""내부 음소 목록과 조음 자질표 (PLAN 부록 A).

한국어 자음은 '한글 자모(위치 없이)'를 기본 단위로 쓰고, 자질(위치·방법·발성·비음)을 붙인다.
정렬 비용과 오류 분류가 이 표 하나를 쓴다. 이 파일은 결정적 표일 뿐이고 사전·언어모델이 없다.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Feat:
    kind: str  # consonant / vowel
    place: str | None = None  # bilabial alveolar palatal velar glottal
    manner: str | None = None  # stop fricative affricate nasal liquid
    phonation: str | None = None  # lenis aspirated tense (해당 없으면 None)
    height: str | None = None  # 모음: high mid low
    back: str | None = None  # front central back
    round: bool | None = None


CONSONANTS: dict[str, Feat] = {
    "ㄱ": Feat("consonant", "velar", "stop", "lenis"),
    "ㅋ": Feat("consonant", "velar", "stop", "aspirated"),
    "ㄲ": Feat("consonant", "velar", "stop", "tense"),
    "ㄷ": Feat("consonant", "alveolar", "stop", "lenis"),
    "ㅌ": Feat("consonant", "alveolar", "stop", "aspirated"),
    "ㄸ": Feat("consonant", "alveolar", "stop", "tense"),
    "ㅂ": Feat("consonant", "bilabial", "stop", "lenis"),
    "ㅍ": Feat("consonant", "bilabial", "stop", "aspirated"),
    "ㅃ": Feat("consonant", "bilabial", "stop", "tense"),
    "ㅈ": Feat("consonant", "palatal", "affricate", "lenis"),
    "ㅊ": Feat("consonant", "palatal", "affricate", "aspirated"),
    "ㅉ": Feat("consonant", "palatal", "affricate", "tense"),
    "ㅅ": Feat("consonant", "alveolar", "fricative", "lenis"),
    "ㅆ": Feat("consonant", "alveolar", "fricative", "tense"),
    "ㅎ": Feat("consonant", "glottal", "fricative", None),
    "ㅁ": Feat("consonant", "bilabial", "nasal"),
    "ㄴ": Feat("consonant", "alveolar", "nasal"),
    "ㅇ": Feat("consonant", "velar", "nasal"),  # 받침 [ŋ] 만
    "ㄹ": Feat("consonant", "alveolar", "liquid"),
}

# 단모음. ㅐ/ㅔ 는 표준 발음에서도 대부분 합류 → 같은 자질, 정렬에서 'allowed'
VOWELS: dict[str, Feat] = {
    "ㅏ": Feat("vowel", height="low", back="central", round=False),
    "ㅓ": Feat("vowel", height="mid", back="back", round=False),
    "ㅗ": Feat("vowel", height="mid", back="back", round=True),
    "ㅜ": Feat("vowel", height="high", back="back", round=True),
    "ㅡ": Feat("vowel", height="high", back="central", round=False),
    "ㅣ": Feat("vowel", height="high", back="front", round=False),
    "ㅔ": Feat("vowel", height="mid", back="front", round=False),
    "ㅐ": Feat("vowel", height="mid", back="front", round=False),
    "ㅚ": Feat("vowel", height="mid", back="front", round=True),
    "ㅟ": Feat("vowel", height="high", back="front", round=True),
}

# 이중모음 = 반모음 + 단모음 (정렬은 쪼갠 단위로, 표시는 합친 글자로)
DIPHTHONGS: dict[str, tuple[str, str]] = {
    "ㅑ": ("j", "ㅏ"), "ㅕ": ("j", "ㅓ"), "ㅛ": ("j", "ㅗ"), "ㅠ": ("j", "ㅜ"), "ㅖ": ("j", "ㅔ"), "ㅒ": ("j", "ㅐ"),
    "ㅘ": ("w", "ㅏ"), "ㅝ": ("w", "ㅓ"), "ㅙ": ("w", "ㅐ"), "ㅞ": ("w", "ㅔ"), "ㅢ": ("ɰ", "ㅣ"),
}
GLIDES = {"j", "w", "ɰ"}

CODA_OK = set("ㄱㄴㄷㄹㅁㅂㅇ")  # 실제로 소리 나는 7종성

PLACE_ORDER = ["bilabial", "alveolar", "palatal", "velar", "glottal"]


def features(sym: str) -> Feat | None:
    return CONSONANTS.get(sym) or VOWELS.get(sym)


def kind_of(sym: str) -> str:
    if sym in CONSONANTS:
        return "consonant"
    if sym in VOWELS:
        return "vowel"
    if sym in GLIDES:
        return "glide"
    return "other"


def distance(a: str, b: str) -> float:
    """조음 자질 거리 0~1. 같으면 0, 자음↔모음 1. 정렬 비용과 '얼마나 다른 소리인가' 표시에 쓴다."""
    if a == b:
        return 0.0
    fa, fb = features(a), features(b)
    if a in GLIDES or b in GLIDES:
        return 0.5 if (a in GLIDES and b in GLIDES) else 0.8
    if fa is None or fb is None or fa.kind != fb.kind:
        return 1.0
    if fa.kind == "consonant":
        d = 0.0
        if fa.place != fb.place:
            d += 0.15 * min(3, abs(PLACE_ORDER.index(fa.place) - PLACE_ORDER.index(fb.place)))  # type: ignore[arg-type]
        if fa.manner != fb.manner:
            d += 0.35
        if fa.phonation != fb.phonation:
            d += 0.2
        return round(min(1.0, max(d, 0.2)), 3)
    d = 0.0
    if fa.height != fb.height:
        d += 0.25
    if fa.back != fb.back:
        d += 0.25
    if fa.round != fb.round:
        d += 0.2
    return round(min(1.0, max(d, 0.15)), 3)


def diff_features(target: str, actual: str) -> dict[str, str] | None:
    """대치 한 건을 자질별로 설명. {'manner': 'fricative→stop', ...}"""
    ft, fa = features(target), features(actual)
    if ft is None or fa is None or ft.kind != fa.kind:
        return None
    out: dict[str, str] = {}
    keys = ("place", "manner", "phonation") if ft.kind == "consonant" else ("height", "back", "round")
    for k in keys:
        x, y = getattr(ft, k), getattr(fa, k)
        if x != y:
            out[k] = f"{x}→{y}"
    return out
