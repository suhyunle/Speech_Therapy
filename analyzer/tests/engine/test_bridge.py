"""학습 흐름 연결: 모드(off/shadow/primary/auto)와 통과 판정."""
from __future__ import annotations

import numpy as np
import pytest

from phonetic import bridge, engine, recognizers
from tests.engine.test_session_flow import _Fixed  # noqa: F401  (가짜 모델)


@pytest.fixture
def models(monkeypatch):
    recognizers.enabled_ids()

    def setup(seqs: dict[str, str]):
        for mid, seq in seqs.items():
            monkeypatch.setitem(recognizers._FACTORIES, mid, ((lambda m=mid, q=seq: _Fixed(m, q)), {"license": None, "status": "t", "outputUnit": "ipa"}))
            recognizers._loaded.pop(mid, None)
            recognizers._errors.pop(mid, None)
        monkeypatch.setattr(recognizers, "default_ids", lambda: list(seqs) + ["zipformer-ko"])
        monkeypatch.setattr(engine, "check", lambda clip: {"ok": True, "issue": None, "fricativeReliable": True})

    yield setup
    for k in ("zipa-cr-small", "allosaurus-np"):
        recognizers._loaded.pop(k, None)


X = np.zeros(16000, np.float32)


def test_off(monkeypatch):
    monkeypatch.setenv("PHONETIC_ENGINE", "off")
    assert bridge.run(X, "사과", None, ["ㅅ"]) is None


def test_auto_is_shadow_without_verified_model(models, monkeypatch):
    monkeypatch.setenv("PHONETIC_ENGINE", "auto")
    models({"allosaurus-np": "tʰ a k w a"})
    r = bridge.run(X, "사과", None, ["ㅅ"])
    assert r["mode"] == "shadow" and r["agreement"] == "single_model" and r["heard"] == "타과"


def test_auto_is_primary_with_zipa_and_consensus(models, monkeypatch):
    monkeypatch.setenv("PHONETIC_ENGINE", "auto")
    models({"zipa-cr-small": "tʰ a k w a", "allosaurus-np": "tʰ a k w a"})
    r = bridge.run(X, "사과", None, ["ㅅ"])
    assert r["mode"] == "primary" and r["leadModel"] == "zipa-cr-small" and r["heard"] == "타과"
    assert r["slots"][0]["verdict"] == "different" and r["slots"][0]["heardAs"] == "ㅌ" and r["passed"] is False


def test_models_split_is_uncertain_not_pass(models, monkeypatch):
    monkeypatch.setenv("PHONETIC_ENGINE", "primary")
    models({"zipa-cr-small": "s a k w a", "allosaurus-np": "tʰ a k w a"})
    r = bridge.run(X, "사과", None, ["ㅅ"])
    assert r["slots"][0]["verdict"] == "uncertain" and r["passed"] is None


def test_pipeline_primary_overrides_heard_and_keeps_legacy(models, monkeypatch):
    from malang_analyzer import pipeline

    monkeypatch.setenv("PHONETIC_ENGINE", "primary")
    models({"zipa-cr-small": "tʰ a k w a", "allosaurus-np": "tʰ a k w a"})
    res = {"quality": {"issue": None}, "heard": "사과", "passed": True, "model": "zf", "limits": ["word_level_asr"]}
    pipeline._attach_phonetic(res, X, "사과", "사과", ["ㅅ"], None)
    assert res["heard"] == "타과" and res["passed"] is False and res["legacy"]["heard"] == "사과"
    ops = res["phonemes"]["ops"]  # 기존 화면 형식: ㅅ ㅏ ㄱ ㅘ (이중모음은 한 칸)
    assert [o["target"]["symbol"] for o in ops] == ["ㅅ", "ㅏ", "ㄱ", "ㅘ"]
    assert [o["type"] for o in ops] == ["sub", "same", "same", "same"] and ops[0]["got"]["symbol"] == "ㅌ"
    assert res["soundVerdicts"] == {"ㅅ": False} and res["feedback"]["headline"]
    assert "phone_models_unverified" in res["limits"] and res["model"].startswith("phonetic:")


def test_pipeline_shadow_changes_nothing(models, monkeypatch):
    from malang_analyzer import pipeline

    monkeypatch.setenv("PHONETIC_ENGINE", "shadow")
    models({"allosaurus-np": "tʰ a k w a"})
    res = {"quality": {"issue": None}, "heard": "사과", "passed": True, "model": "zf", "limits": []}
    pipeline._attach_phonetic(res, X, "사과", "사과", ["ㅅ"], None)
    assert res["heard"] == "사과" and res["passed"] is True and res["phonetic"]["heard"] == "타과" and "legacy" not in res
