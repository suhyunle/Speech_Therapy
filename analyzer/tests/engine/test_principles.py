"""개발 원칙을 코드로 강제하는 시험 (PLAN §8.5)."""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

import numpy as np
import pytest

from phonetic.recognizers import adapters
from phonetic.recognizers.base import Adapter

PKG = Path(__file__).resolve().parents[2] / "phonetic"
FORBIDDEN_WORDS = {"target", "word", "text", "expected", "answer", "prompt"}


def test_recognize_signature_has_no_target():
    params = set(inspect.signature(Adapter.recognize).parameters)
    assert params == {"self", "clip", "inventory_mode", "top_k"}
    for cls in [c for c in vars(adapters).values() if inspect.isclass(c) and issubclass(c, Adapter) and c is not Adapter]:
        p = set(inspect.signature(cls._run).parameters)
        assert not (p & FORBIDDEN_WORDS), cls


@pytest.mark.parametrize("sub", ["recognizers", "normalize"])
def test_recognition_layer_does_not_import_target_or_dictionary(sub):
    """인식·정규화 층은 목표 발음 생성기·표준발음 엔진(목표 쪽)·LLM 을 가져오지 않는다"""
    bad = {"phonetic.target", "target", "openai", "anthropic"}
    for f in (PKG / sub).rglob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = (node.module or "")
                assert not any(mod == b or mod.endswith("." + b) or mod == "target" for b in bad), (f, mod)
                assert not (node.level and mod == "target"), (f, mod)
            if isinstance(node, ast.Import):
                for n in node.names:
                    assert n.name not in bad, (f, n.name)


def test_pronounce_only_used_for_spelling_split_in_baseline():
    """표준발음 함수(standard_pronunciation)는 인식 층에서 쓰지 않는다 (철자 → 표준발음 변환 금지)"""
    for f in (PKG / "recognizers").rglob("*.py"):
        assert "standard_pronunciation" not in f.read_text(encoding="utf-8"), f


def test_api_rejects_target_on_recognize():
    from fastapi.testclient import TestClient

    from phonetic_api.main import app

    c = TestClient(app)
    wav = _wav_bytes(np.zeros(16000, np.float32))
    r = c.post("/api/phoneme/recognize", files={"audio": ("a.wav", wav, "audio/wav")}, data={"targetText": "사과"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "TARGET_NOT_ALLOWED"


def test_silence_gives_no_result():
    """무음은 음질 검사에서 멈춘다 → 음소를 지어내지 않는다"""
    from phonetic import engine
    from phonetic.schemas import AudioClip

    out = engine.recognize(AudioClip(np.zeros(32000, np.float32), 16000, 16000, 1, "wav"), models=["allosaurus-np"])
    assert out["status"] == "audio_issue" and out["results"] == []


def _wav_bytes(x):
    import io

    import soundfile as sf

    b = io.BytesIO()
    sf.write(b, x, 16000, format="WAV")
    return b.getvalue()


def test_api_limits_and_lab_page_headers():
    """입력 제한: 너무 긴 녹음·긴 목표는 거절. 실험실 페이지는 틀 안에 못 넣고 외부 자원을 못 부른다."""
    from fastapi.testclient import TestClient

    from phonetic_api.main import MAX_SECONDS, app

    c = TestClient(app)
    long_wav = _wav_bytes(np.zeros(int(16000 * (MAX_SECONDS + 1)), np.float32))
    r = c.post("/api/phoneme/recognize", files={"audio": ("a.wav", long_wav, "audio/wav")})
    assert r.status_code == 413 and r.json()["detail"]["code"] == "AUDIO_TOO_LONG"
    r = c.post("/api/phoneme/recognize", files={"audio": ("a.txt", b"not audio at all", "text/plain")})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "UNREADABLE_AUDIO" and "/" not in r.json()["detail"]["message"]
    r = c.post("/api/phoneme/compare-recognition", json={"recognitionId": "x", "targetText": "가" * 41})
    assert r.status_code == 422
    r = c.post("/api/phoneme/compare", json={"phones": [{}] * 401, "targetText": "가방"})
    assert r.status_code == 422
    h = c.get("/").headers
    assert h["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in h["content-security-policy"] and h["x-content-type-options"] == "nosniff"


def test_lab_binds_localhost_by_default():
    src = (PKG / "lab.py").read_text(encoding="utf-8")
    assert 'host = "0.0.0.0" if a.lan else "127.0.0.1"' in src
