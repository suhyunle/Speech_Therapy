"""목표 발음 (비교 단계에서만 쓴다).

표준발음법 엔진(기존 pronounce.py) → 음소 슬롯. 슬롯마다 허용 변이를 둔다.
허용 변이는 표준 발음에서도 정상으로 보는 것만 넣는다:
- ㅐ/ㅔ 합류
- ㅢ: [ㅢ]·[ㅣ](첫음절 아닐 때)
- ㅚ·ㅟ: 단모음 또는 이중모음 [we]·[wi]
- 모음·공명음(ㄴㄹㅁㅇ) 뒤 ㅎ 약화(빠져도 됨) — 사랑해[사랑애], 전화[저놔]
- 받침 ㅇ([ŋ]) 은 받침만
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .normalize.inventory import DIPHTHONGS


@dataclass
class Slot:
    jamo: str
    kind: str  # consonant | vowel | glide
    pos: str  # onset | nucleus | coda
    syl: int
    alts: set[str] = field(default_factory=set)  # 이것도 맞음(allowed)
    optional: bool = False  # 빠져도 정상
    note: str | None = None

    def as_dict(self) -> dict:
        return {"jamo": self.jamo, "kind": self.kind, "pos": self.pos, "syl": self.syl, "alts": sorted(self.alts),
                "optional": self.optional, "note": self.note}


def generate(text: str, pronunciation: str | None = None) -> dict:
    from malang_analyzer.pronounce import phonemes, standard_pronunciation, to_syllables

    pron = pronunciation or standard_pronunciation(text)
    slots: list[Slot] = []
    syls = to_syllables(pron)
    for p in phonemes(pron):
        if p.pos == "onset":
            s = Slot(p.symbol, "consonant", "onset", p.syl)
            if p.symbol == "ㅎ" and p.syl > 0 and syls[p.syl - 1].coda in ("", "ㄴ", "ㄹ", "ㅁ", "ㅇ"):
                s.optional, s.note = True, "모음·공명음 뒤 ㅎ 약화 허용"
            slots.append(s)
        elif p.pos == "vowel":
            v = p.symbol
            if v in DIPHTHONGS:
                g, base = DIPHTHONGS[v]
                gl = Slot(g, "glide", "onset", p.syl)
                nu = Slot(base, "vowel", "nucleus", p.syl)
                if v == "ㅢ":
                    gl.optional, gl.note = True, "ㅢ → [ㅣ] 허용"
                    if p.syl > 0:
                        nu.alts |= {"ㅔ"}
                if base in ("ㅐ", "ㅔ"):
                    nu.alts |= {"ㅐ", "ㅔ"} - {base}
                slots += [gl, nu]
            else:
                nu = Slot(v, "vowel", "nucleus", p.syl)
                if v in ("ㅐ", "ㅔ"):
                    nu.alts |= {"ㅐ", "ㅔ"} - {v}
                if v == "ㅚ":
                    nu.alts |= {"ㅔ"}
                    nu.note = "ㅚ → [we] 허용"
                if v == "ㅟ":
                    nu.alts |= {"ㅣ"}
                    nu.note = "ㅟ → [wi] 허용"
                slots.append(nu)
                if v in ("ㅚ", "ㅟ"):
                    # 이중모음 실현이면 앞에 [w] 가 올 수 있다 → 정렬에서 넣어도 비용 0
                    nu.note += " (앞 w 허용)"
        else:
            slots.append(Slot(p.symbol, "consonant", "coda", p.syl))
    return {"text": text, "pronunciation": pron, "slots": slots}
