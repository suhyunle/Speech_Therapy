"""실험실 흐름: 실패한 모델은 응답 목록·합의에서 빠지고, 같은 녹음에 목표를 붙여도 인식 결과는 그대로."""
from __future__ import annotations

import numpy as np
import pytest

from phonetic import engine, recognizers
from phonetic.recognizers.base import Adapter, ctc_greedy, make_raw
from phonetic.schemas import AudioClip, ModelInfo


class _Fixed(Adapter):
    """항상 같은 IPA 를 내는 가짜 모델 (확률은 높게)"""

    def __init__(self, mid, seq):
        self.id, self.seq = mid, seq.split()

    def info(self):
        return ModelInfo(self.id, "test", None, "test", "ipa", "ctc_greedy", False, 0.02)

    def _run(self, clip, mode, top_k):
        units = ["<blk>"] + sorted(set(self.seq))
        T = len(self.seq) * 2
        lp = np.full((T, len(units)), -20.0)
        for i, s in enumerate(self.seq):
            lp[2 * i, units.index(s)] = 0
            lp[2 * i + 1, 0] = 0
        return make_raw(self.info(), ctc_greedy(lp, units, 0.02, top_k), "full_ipa")


class _Broken(Adapter):
    id = "broken"

    def info(self):
        return ModelInfo(self.id, "test", None, "test", "ipa", "ctc_greedy", False, 0.02)

    def _run(self, clip, mode, top_k):
        raise RuntimeError("boom")


@pytest.fixture
def fake_models(monkeypatch):
    recognizers.enabled_ids()  # 등록
    monkeypatch.setitem(recognizers._FACTORIES, "fake-a", (lambda: _Fixed("fake-a", "k͈ a p a ŋ"), {"license": None, "status": "test", "outputUnit": "ipa"}))
    monkeypatch.setitem(recognizers._FACTORIES, "fake-b", (lambda: _Fixed("fake-b", "k a p a ŋ"), {"license": None, "status": "test", "outputUnit": "ipa"}))
    monkeypatch.setitem(recognizers._FACTORIES, "broken", (lambda: _Broken(), {"license": None, "status": "test", "outputUnit": "ipa"}))
    for k in ("fake-a", "fake-b", "broken"):
        recognizers._loaded.pop(k, None)
        recognizers._errors.pop(k, None)
    monkeypatch.setattr(engine, "check", lambda clip: {"ok": True, "issue": None, "fricativeReliable": True})


def _clip():
    return AudioClip(np.zeros(16000, np.float32), 16000, 16000, 1, "wav")


def test_failed_model_excluded_and_first_consonant(fake_models):
    r = engine.recognize(_clip(), ["fake-a", "fake-b", "broken"])
    assert r["respondedModels"] == ["fake-a", "fake-b"]
    assert r["failedModels"][0]["id"] == "broken" and "inference_failed" in r["failedModels"][0]["error"]
    fc = {x["model"]["id"]: x["firstConsonant"] for x in r["results"] if "firstConsonant" in x}
    assert fc["fake-a"]["jamo"] == "ㄲ" and fc["fake-a"]["raw"] == "k͈"
    assert fc["fake-b"]["jamo"] == "ㄱ"


def test_target_added_later_keeps_recognition(fake_models):
    r = engine.recognize(_clip(), ["fake-a", "fake-b", "broken"])
    before = [x.get("raw") for x in r["results"]]
    c = engine.compare_recognition(r["recognitionId"], "가방")
    assert c["recognitionUnchanged"] is True and c["recognitionDigest"] == r["recognitionDigest"]
    assert [x.get("raw") for x in r["results"]] == before
    assert set(c["compare"]) == {"fake-a", "fake-b"}  # 실패 모델은 비교·합의에 없음
    first = c["consensus"]["slots"][0]
    assert first["verdict"] == "uncertain" and first["reason"] == "model_disagree"  # ㄲ vs ㄱ 갈림
    assert engine.compare_recognition("nope", "가방") is None
