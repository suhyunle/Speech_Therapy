"""모델 원본 → 정규화 음소. 모델별 기호 체계만 다르게 처리하고, 고치는 로직은 없다."""
from __future__ import annotations

from ..schemas import NormPhone, RawRecognition
from .inventory import DIPHTHONGS, kind_of
from .ipa_map import JAMO_IPA, ipa_to_jamo, jamo_token
from .syllabify import assign_positions, render

# 불확실 판정 기본값 (PLAN §6.2.1 — 보정 데이터로 다시 정한다)
import os

TAU_POSTERIOR = float(os.environ.get("PHONETIC_TAU_POSTERIOR", "0.5"))
TAU_MARGIN = float(os.environ.get("PHONETIC_TAU_MARGIN", "0.2"))
MIN_DUR = 0.03

MODIFIER_TOKENS = set("ʰʲʷˠˤ̴̃ː̥̩̪̺̠̟̞̝̯̚ˀʼ͈˞")  # ZIPA 처럼 구별 기호를 따로 내는 모델


def _merge_modifiers(tokens):
    """ZIPA 같이 'k','ʰ' 를 따로 내는 출력 → 'kʰ' 로 붙인다. 원본은 raw 에 남는다."""
    merged = []
    for t in tokens:
        if merged and t.symbol and all(ch in MODIFIER_TOKENS for ch in t.symbol):
            prev = merged[-1]
            merged[-1] = (prev[0] + t.symbol, prev[1] + [t])
        else:
            merged.append((t.symbol, [t]))
    return merged


def normalize(raw: RawRecognition) -> dict:
    unit = raw.model.output_unit
    phones: list[NormPhone] = []
    units: list[tuple[str | None, str, str | None]] = []
    groups = _merge_modifiers(raw.tokens) if unit == "ipa" else [(t.symbol, [t]) for t in raw.tokens]
    for sym, toks in groups:
        first, last = toks[0], toks[-1]
        score = first.score
        margin = first.margin
        cands = [{"symbol": c.symbol, "p": round(c.p, 4)} for c in first.candidates]
        if unit == "ipa":
            m = ipa_to_jamo(sym)
            seq = [(m.jamo, m.kind if m.jamo else "other", None, sym, m.approx, m.hint)]
        elif unit in ("jamo", "spelling"):
            j, given_pos, cluster = jamo_token(sym)
            if j is None:
                seq = [(None, "other", None, sym, False, None)]
            elif j in DIPHTHONGS:
                g, v = DIPHTHONGS[j]
                seq = [(g, "glide", given_pos and "onset", sym, False, None), (v, "vowel", given_pos, sym, False, None)]
            else:
                seq = [(j, kind_of(j) if not cluster else "consonant", given_pos, sym, cluster, None)]
        else:
            seq = [(None, "other", None, sym, False, None)]
        for jamo, kind, given_pos, rawsym, approx, hint in seq:
            reasons: list[str] = []
            if jamo is None:
                status = "unmappable"
                reasons.append("unmappable" + (f":near_{hint}" if hint else ""))
            else:
                status = "confident"
                if score is not None and score < TAU_POSTERIOR:
                    reasons.append("low_posterior")
                if margin is not None and margin < TAU_MARGIN:
                    reasons.append("low_margin")
                if first.start is not None and last.end is not None and (last.end - first.start) < MIN_DUR and unit != "spelling":
                    pass  # CTC 는 프레임 하나짜리가 정상이라 길이로 판정하지 않는다
                if reasons:
                    status = "uncertain"
            ipa = sym if unit == "ipa" else JAMO_IPA.get(jamo or "", None)
            phones.append(NormPhone(
                i=len(phones), raw=rawsym, ipa=ipa, jamo=jamo, kind=kind, pos=given_pos,
                start=first.start, end=last.end, model_score=score, margin=margin, calibrated_confidence=None,
                candidates=cands, status=status, reasons=reasons, approx=approx,
            ))
            units.append((jamo, kind, given_pos))
    pos = assign_positions(units)
    for p, q in zip(phones, pos):
        p.pos = q
    hangul = render(units)
    if unit == "spelling":  # 받아쓰기 모델은 모델이 쓴 글자를 그대로 보여 준다 (자모를 다시 합치지 않음)
        hangul = {"text": raw.text.replace(" ", ""), "approximate": False, "unrenderable": []}
    return {
        "phones": [p.as_dict() for p in phones],
        "hangulEstimate": hangul,
        "unmappable": [p.i for p in phones if p.status == "unmappable"],
        "derivedFromSpelling": unit == "spelling",
        "nullReasons": {"calibratedConfidence": "not_calibrated"},
    }
