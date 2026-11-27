"""엔진의 결정적 부분(정규화·한글 표기·정렬·오류 분류) 시험.

음향 모델과 무관하게, '모델이 이 소리를 냈다면' 화면·비교 결과가 요구서대로 나오는지 본다.
요구서 예시: 사과→타과, 사랑해→다랑해, 수박→후박, 선생님→선댕님, 산→사, 사→스하
"""
from __future__ import annotations

import pytest

from phonetic.align import align, summarize
from phonetic.normalize import normalize
from phonetic.normalize.ipa_map import ipa_to_jamo
from phonetic.recognizers.base import make_raw
from phonetic.schemas import Candidate, ModelInfo, RawToken
from phonetic.target import generate

IPA_INFO = ModelInfo("fake-ipa", "test", None, "test", "ipa", "ctc_greedy", False, 0.02)
JAMO_INFO = ModelInfo("fake-jamo", "test", None, "test", "jamo", "ctc_greedy", False, 0.02)


def raw_ipa(symbols: str, score: float = 0.9, margin: float = 0.6):
    toks = [RawToken(s, i * 0.05, i * 0.05 + 0.04, score, margin, (Candidate(s, score),)) for i, s in enumerate(symbols.split())]
    return make_raw(IPA_INFO, toks, "full_ipa")


def raw_jamo(symbols: str):
    toks = [RawToken(s, None, None, 0.9, 0.6, ()) for s in symbols.split()]
    return make_raw(JAMO_INFO, toks, "model_default")


@pytest.mark.parametrize("ipa,hangul", [
    ("tʰ a k w a", "타과"),
    ("t a ɾ a ŋ h ɛ", "다랑해"),
    ("h u p a k̚", "후박"),
    ("s ʌ n t ɛ ŋ n i m", "선댕님"),
    ("s a", "사"),
    ("s ɯ h a", "스하"),
    ("k͈ a p a ŋ", "까방"),
    ("tɕʰ a d a", "차다"),
    ("s͈ a d a", "싸다"),
])
def test_requirement_examples_render_as_heard(ipa, hangul):
    n = normalize(raw_ipa(ipa))
    assert n["hangulEstimate"]["text"] == hangul


def test_raw_is_preserved_exactly():
    raw = raw_ipa("tʰ a k w a")
    n = normalize(raw)
    assert raw.text == "tʰ a k w a"
    assert [p["raw"] for p in n["phones"]] == ["tʰ", "a", "k", "w", "a"]


def test_unmappable_sound_kept_not_forced():
    """[ʃ] 는 한글 자모로 옮기지 않는다 → unmappable, IPA 원본 보존, 가까운 소리는 이유에만"""
    n = normalize(raw_ipa("ʃ a"))
    p = n["phones"][0]
    assert p["jamo"] is None and p["status"] == "unmappable" and p["ipa"] == "ʃ"
    assert "unmappable:near_ㅅ" in p["reasons"]
    assert n["hangulEstimate"]["approximate"] is True


def test_lone_consonant_not_turned_into_syllable():
    """길게 낸 'ㅅ—' 만 있으면 '스' 같은 글자를 만들지 않는다"""
    n = normalize(raw_ipa("s"))
    assert n["hangulEstimate"]["text"] == "ㅅ"


def test_zipa_style_separate_diacritics_merged():
    raw = make_raw(IPA_INFO, [RawToken(s, None, None, 0.9, 0.6, ()) for s in ["t", "ʰ", "a"]], "full_ipa")
    n = normalize(raw)
    assert [p["jamo"] for p in n["phones"]] == ["ㅌ", "ㅏ"]
    assert n["phones"][0]["raw"] == "tʰ"


def test_low_confidence_marked_uncertain():
    n = normalize(raw_ipa("s a", score=0.3, margin=0.05))
    assert all(p["status"] == "uncertain" for p in n["phones"])
    assert "low_posterior" in n["phones"][0]["reasons"]


def test_jamo_model_positions():
    """첫가끝 자모는 모델이 준 위치(종성)를 그대로 쓴다"""
    n = normalize(raw_jamo("ᄉ ᅡ ᆫ"))
    assert [p["pos"] for p in n["phones"]] == ["onset", "nucleus", "coda"]
    assert n["hangulEstimate"]["text"] == "산"


def test_compat_jamo_positions_inferred():
    n = normalize(raw_jamo("ㅅ ㅏ ㄴ ㅏ"))
    assert n["hangulEstimate"]["text"] == "사나"


def _ops(target: str, ipa: str):
    n = normalize(raw_ipa(ipa))
    tg = generate(target)
    return align(tg["slots"], n["phones"]), tg


def test_compare_fricative_stopping():
    ops, _ = _ops("사과", "tʰ a k w a")
    sub = [o for o in ops if o["type"] == "sub"]
    assert len(sub) == 1 and sub[0]["target"]["jamo"] == "ㅅ" and sub[0]["actual"]["jamo"] == "ㅌ"
    assert sub[0]["errorFeatures"] == {"manner": "fricative→stop", "phonation": "lenis→aspirated"}
    assert sub[0]["category"] == "manner:fricative→stop"


def test_compare_glottal_replacement():
    ops, _ = _ops("수박", "h u p a k̚")
    sub = [o for o in ops if o["type"] == "sub"]
    assert [(o["target"]["jamo"], o["actual"]["jamo"]) for o in sub] == [("ㅅ", "ㅎ")]


def test_compare_coda_deletion():
    ops, _ = _ops("산", "s a")
    assert [o["type"] for o in ops] == ["match", "match", "del"]
    assert ops[-1]["category"] == "coda_deletion"


def test_compare_insertion():
    ops, _ = _ops("사", "s ɯ h a")
    types = [o["type"] for o in ops]
    assert types.count("ins") == 2 and types.count("match") == 2


def test_normal_alternation_is_not_error():
    """표준발음 규칙 결과(국물→[궁물])는 오류가 아니다"""
    ops, tg = _ops("국물", "k u ŋ m u l")
    assert tg["pronunciation"] == "궁물"
    assert all(o["type"] in ("match", "allowed") for o in ops)


def test_ae_e_merger_allowed():
    ops, _ = _ops("개", "k e")
    assert [o["type"] for o in ops] == ["match", "allowed"]


def test_intervocalic_h_weakening_allowed():
    ops, _ = _ops("사랑해", "s a ɾ a ŋ ɛ")
    assert "del" not in [o["type"] for o in ops]


def test_tense_vs_lenis_distinguished():
    ops, _ = _ops("가방", "k͈ a p a ŋ")
    sub = [o for o in ops if o["type"] == "sub"]
    assert sub[0]["errorFeatures"] == {"phonation": "lenis→tense"}


def test_uncertain_flag_survives_alignment():
    n = normalize(raw_ipa("tʰ a k w a", score=0.3, margin=0.05))
    ops = align(generate("사과")["slots"], n["phones"])
    assert all(o["uncertain"] for o in ops if o["actual"])
    s = summarize(ops, 5)
    assert s["uncertain"] == 5


@pytest.mark.parametrize("ipa,jamo", [("kʰ", "ㅋ"), ("k͈", "ㄲ"), ("kˀ", "ㄲ"), ("g", "ㄱ"), ("dʑ", "ㅈ"), ("tɕʰ", "ㅊ"), ("ɾ", "ㄹ"), ("ŋ", "ㅇ"), ("ɯ", "ㅡ"), ("ʌ", "ㅓ")])
def test_ipa_map(ipa, jamo):
    assert ipa_to_jamo(ipa).jamo == jamo


def test_consensus_agree_disagree():
    from phonetic.engine import compare, consensus

    a = normalize(raw_ipa("tʰ a k w a"))["phones"]  # ㅅ→ㅌ
    b = normalize(raw_ipa("tʰ a k w a"))["phones"]
    c = normalize(raw_ipa("s a k w a"))["phones"]  # 맞음
    both = consensus({"m1": compare(a, "사과"), "m2": compare(b, "사과")})
    assert both["slots"][0]["verdict"] == "different" and both["slots"][0]["heardAs"] == "ㅌ"
    split = consensus({"m1": compare(a, "사과"), "m2": compare(c, "사과")})
    assert split["slots"][0]["verdict"] == "uncertain" and split["slots"][0]["reason"] == "model_disagree"
    assert split["summary"]["same"] == 4
