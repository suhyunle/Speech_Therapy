"""IPA 기호 → 한국어 자모 결정적 매핑 (사전·문맥 없음).

- 맞는 자모가 없으면 jamo=None(unmappable) 으로 두고 IPA 원본을 그대로 남긴다.
- 가까운 자모로 옮긴 경우 approx=True (예: [ʃ] → 표시는 하지 않고 hint 만, [ə] → ㅓ approx).
- 평음의 유성 변이([g][d][b][dʑ])는 한국어에서 정상 변이라 평음으로 옮긴다(approx 아님).
"""
from __future__ import annotations

from dataclasses import dataclass

ASP = {"ʰ"}
TENSE = {"͈", "ˀ", "ʼ", "*", "˭"}
DROP = {"̚", "̪", "̺", "̠", "̟", "̞", "̝", "ʲ", "ʷ", "ˠ", "ˤ", "̥", "̩", "̯", "ˑ", "̃", "ː", "ˈ", "ˌ", "̴", "˞", "̤", "̰"}

STOPS = {
    "k": "ㄱ", "g": "ㄱ", "ɡ": "ㄱ", "q": "ㄱ", "ɣ": "ㄱ",
    "t": "ㄷ", "d": "ㄷ", "ɾ_": "",
    "p": "ㅂ", "b": "ㅂ", "β": "ㅂ",
    "tɕ": "ㅈ", "dʑ": "ㅈ", "ʨ": "ㅈ", "ʥ": "ㅈ", "tʃ": "ㅈ", "dʒ": "ㅈ", "c": "ㅈ", "ɟ": "ㅈ", "ts": "ㅈ", "dz": "ㅈ",
}
ASP_OF = {"ㄱ": "ㅋ", "ㄷ": "ㅌ", "ㅂ": "ㅍ", "ㅈ": "ㅊ"}
TENSE_OF = {"ㄱ": "ㄲ", "ㄷ": "ㄸ", "ㅂ": "ㅃ", "ㅈ": "ㅉ", "ㅅ": "ㅆ"}
OTHER_CONS = {
    "s": "ㅅ", "ɕ": "ㅅ", "h": "ㅎ", "ɦ": "ㅎ", "ç": "ㅎ", "x": "ㅎ",
    "m": "ㅁ", "n": "ㄴ", "ɲ": "ㄴ", "ŋ": "ㅇ", "l": "ㄹ", "ɾ": "ㄹ", "ɭ": "ㄹ", "ɺ": "ㄹ", "ɫ": "ㄹ", "r": "ㄹ",
}
# 한글로 옮길 수 없는 자음: 가장 가까운 한국어 소리를 hint 로만 준다(결과 글자에 넣지 않음)
UNMAPPABLE_HINT = {
    "ʃ": "ㅅ", "ʒ": "ㅈ", "z": "ㅅ", "θ": "ㅅ", "ð": "ㄷ", "f": "ㅍ", "v": "ㅂ", "ɸ": "ㅍ", "ʔ": None,
    "ʂ": "ㅅ", "ʐ": "ㅈ", "χ": "ㅎ", "ħ": "ㅎ", "ʁ": None, "ɹ": "ㄹ", "ɻ": "ㄹ", "ɬ": "ㅅ", "ʋ": "ㅂ", "ɰ_": None,
}
VOWELS = {
    "a": ("ㅏ", False), "ɐ": ("ㅏ", False), "ɑ": ("ㅏ", False), "ä": ("ㅏ", False),
    "ʌ": ("ㅓ", False), "ɔ": ("ㅓ", True), "ə": ("ㅓ", True), "ɤ": ("ㅓ", True), "ɜ": ("ㅓ", True), "ɞ": ("ㅓ", True),
    "o": ("ㅗ", False), "ɒ": ("ㅗ", True), "ʊ": ("ㅜ", True),
    "u": ("ㅜ", False), "ɯ": ("ㅡ", False), "ɨ": ("ㅡ", False), "ʉ": ("ㅜ", True), "ɘ": ("ㅡ", True),
    "i": ("ㅣ", False), "ɪ": ("ㅣ", True),
    "e": ("ㅔ", False), "ɛ": ("ㅐ", False), "æ": ("ㅐ", True),
    "ø": ("ㅚ", False), "œ": ("ㅚ", True), "y": ("ㅟ", False), "ʏ": ("ㅟ", True), "ɶ": ("ㅐ", True), "ɵ": ("ㅓ", True),
}
GLIDE = {"j": "j", "w": "w", "ɥ": "w", "ɰ": "ɰ"}

MULTI = sorted(["tɕ", "dʑ", "tʃ", "dʒ", "ts", "dz"], key=len, reverse=True)


@dataclass(frozen=True)
class Mapped:
    jamo: str | None
    kind: str
    approx: bool
    hint: str | None = None  # unmappable 일 때 가까운 한국어 소리 (표시용)


def split_base(ipa: str) -> tuple[str, set[str]]:
    """'tɕʰ' → ('tɕ', {'ʰ'})"""
    s = ipa.strip()
    for m in MULTI:
        if s.startswith(m):
            return m, {ch for ch in s[len(m):]}
    if not s:
        return "", set()
    # 결합 문자는 앞 글자에 붙는다
    return s[0], {ch for ch in s[1:]}


def ipa_to_jamo(ipa: str) -> Mapped:
    base, mods = split_base(ipa)
    unknown_mods = mods - ASP - TENSE - DROP
    if base in VOWELS:
        j, ap = VOWELS[base]
        return Mapped(j, "vowel", ap or bool(unknown_mods))
    if base in GLIDE:
        return Mapped(GLIDE[base], "glide", False)
    if base in STOPS or base in OTHER_CONS:
        j = STOPS.get(base) or OTHER_CONS[base]
        if mods & ASP:
            if j in ASP_OF:
                j = ASP_OF[j]
            elif j == "ㅅ":  # [sʰ] 는 한국어 평음 ㅅ 의 실현으로 흔히 적는다
                pass
        if mods & TENSE and j in TENSE_OF:
            j = TENSE_OF[j]
        # 유성 마찰·기타 변이는 가까운 것으로 옮긴 표시
        approx = base in {"q", "ɣ", "β", "c", "ɟ", "ts", "dz", "ɲ", "ɭ", "ɺ", "r", "x", "ç"} or bool(unknown_mods)
        return Mapped(j, "consonant", approx)
    if base in UNMAPPABLE_HINT:
        return Mapped(None, "consonant", False, UNMAPPABLE_HINT[base])
    return Mapped(None, "other", False, None)


# ----- 한글 자모 출력 모델(slplab 등) -----
CHOSEONG = "ᄀᄁᄂᄃᄄᄅᄆᄇᄈᄉᄊᄋᄌᄍᄎᄏᄐᄑᄒ"
JUNGSEONG = "ᅡᅢᅣᅤᅥᅦᅧᅨᅩᅪᅫᅬᅭᅮᅯᅰᅱᅲᅳᅴᅵ"
JONGSEONG = "ᆨᆩᆪᆫᆬᆭᆮᆯᆰᆱᆲᆳᆴᆵᆶᆷᆸᆹᆺᆻᆼᆽᆾᆿᇀᇁᇂ"
COMPAT_CONS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
COMPAT_VOW = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
COMPAT_JONG = "ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"
JAMO_IPA = {
    "ㄱ": "k", "ㄲ": "k͈", "ㅋ": "kʰ", "ㄷ": "t", "ㄸ": "t͈", "ㅌ": "tʰ", "ㅂ": "p", "ㅃ": "p͈", "ㅍ": "pʰ",
    "ㅈ": "tɕ", "ㅉ": "t͈ɕ", "ㅊ": "tɕʰ", "ㅅ": "s", "ㅆ": "s͈", "ㅎ": "h", "ㅁ": "m", "ㄴ": "n", "ㅇ": "ŋ", "ㄹ": "l",
    "ㅏ": "a", "ㅐ": "ɛ", "ㅓ": "ʌ", "ㅔ": "e", "ㅗ": "o", "ㅜ": "u", "ㅡ": "ɯ", "ㅣ": "i", "ㅚ": "ø", "ㅟ": "y",
    "j": "j", "w": "w", "ɰ": "ɰ",
}


def jamo_token(tok: str) -> tuple[str | None, str | None, bool]:
    """자모 토큰 → (호환 자모, 위치 또는 None, 겹받침 여부).
    첫가끝 자모는 위치를 알려 주고, 호환 자모는 위치가 없다(None → 음절 규칙으로 추정)."""
    if tok in CHOSEONG:
        return COMPAT_CONS[CHOSEONG.index(tok)], "onset", False
    if tok in JUNGSEONG:
        return COMPAT_VOW[JUNGSEONG.index(tok)], "nucleus", False
    if tok in JONGSEONG:
        j = COMPAT_JONG[JONGSEONG.index(tok)]
        return j, "coda", j not in COMPAT_CONS
    if tok in COMPAT_CONS or tok in COMPAT_VOW:
        return tok, None, False
    if tok in COMPAT_JONG:  # ㄳ ㄵ ... 호환 겹받침
        return tok, "coda", True
    return None, None, False
