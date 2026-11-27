"""음소열 → 위치(초/중/종) 추정과 표시용 한글.

결정적 규칙만 쓴다(사전 없음). 한글로 합칠 수 없는 부분은 자모·IPA 그대로 둔다.
- 모음 앞 자음 → 초성, 모음 뒤에서 다음 모음 앞에 자음이 둘이면 앞은 받침
- 받침이 될 수 없는 소리(ㅋ·ㄲ·ㅅ 등 7종성 밖)는 받침으로 만들지 않고 따로 둔다
- 모음 없이 남은 자음은 글자로 만들지 않고 자모로 둔다 (예: 길게 낸 'ㅅ—' → 'ㅅ')
"""
from __future__ import annotations

from .inventory import CODA_OK, DIPHTHONGS

BASE = 0xAC00
ONSETS = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
NUCLEI = list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
CODAS = [""] + list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
GLIDE_VOWEL = {v: k for k, v in DIPHTHONGS.items()}  # ("j","ㅏ") → "ㅑ"


def _compose(on: str, nu: str, co: str) -> str:
    return chr(BASE + (ONSETS.index(on) * 21 + NUCLEI.index(nu)) * 28 + CODAS.index(co))


def assign_positions(units: list[tuple[str | None, str, str | None]]) -> list[str | None]:
    """units: (jamo, kind, 모델이 준 위치 또는 None). 반환: 각 unit 의 위치.
    모델이 위치를 줬으면 그대로 쓴다."""
    n = len(units)
    pos: list[str | None] = [u[2] for u in units]
    vowel_idx = [i for i, u in enumerate(units) if u[1] == "vowel"]
    for i, (j, kind, given) in enumerate(units):
        if given is not None:
            continue
        if kind == "vowel":
            pos[i] = "nucleus"
        elif kind == "glide":
            pos[i] = "onset"  # 반모음은 모음에 붙는 초성 쪽 요소로 본다
        elif kind == "consonant" and j is not None:
            nxt = units[i + 1] if i + 1 < n else None
            prv = units[i - 1] if i > 0 else None
            nxt_is_v = nxt is not None and nxt[1] in ("vowel", "glide")
            prv_is_v = prv is not None and prv[1] == "vowel"
            if nxt_is_v:
                pos[i] = "onset"
            elif prv_is_v and j in CODA_OK:
                pos[i] = "coda"
            else:
                pos[i] = None  # 홀로 남은 자음 (모음 없음 / 받침 불가)
        else:
            pos[i] = None
    _ = vowel_idx
    return pos


def render(units: list[tuple[str | None, str, str | None]]) -> dict:
    """표시용 한글 추정. {'text', 'approximate', 'unrenderable': [index...]}"""
    pos = assign_positions(units)
    out: list[str] = []
    unrenderable: list[int] = []
    i, n = 0, len(units)
    approx = False
    while i < n:
        j, kind, _ = units[i]
        if j is None:
            unrenderable.append(i)
            out.append("·")
            approx = True
            i += 1
            continue
        onset = "ㅇ"
        k = i
        if kind == "consonant" and pos[i] == "onset" and j in ONSETS and j != "ㅇ":
            onset = j
            k = i + 1
        elif kind == "consonant":
            # 글자가 될 수 없는 자음 → 자모로
            out.append(j)
            approx = True
            i += 1
            continue
        glide = None
        if k < n and units[k][1] == "glide":
            glide = units[k][0]
            k += 1
        if k >= n or units[k][1] != "vowel" or units[k][0] is None:
            # 모음 없이 끝남 → 자모 그대로
            out.append(j if kind != "glide" else (glide or ""))
            approx = True
            i = k if k > i else i + 1
            continue
        v = units[k][0]
        if glide:
            v2 = GLIDE_VOWEL.get((glide, v))
            if v2 is None:
                approx = True
            else:
                v = v2
        if v not in NUCLEI:
            out.append(v)
            approx = True
            i = k + 1
            continue
        coda = ""
        if k + 1 < n and pos[k + 1] == "coda" and units[k + 1][0] in CODA_OK:
            coda = units[k + 1][0]  # type: ignore[assignment]
            k += 1
        out.append(_compose(onset, v, coda))
        i = k + 1
    return {"text": "".join(out), "approximate": approx, "unrenderable": unrenderable}
