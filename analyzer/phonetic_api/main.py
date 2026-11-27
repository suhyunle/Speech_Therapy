"""음소 엔진 내부 API (FastAPI). 바깥에는 열지 않고 NestJS 가 /api/phoneme/* 로 프록시한다.

uvicorn phonetic_api.main:app --host 0.0.0.0 --port 8001
"""
from __future__ import annotations

import time

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from phonetic import SCHEMA_VERSION, engine, recognizers
from phonetic.preprocess import load

app = FastAPI(title="malang phonetic engine", version=SCHEMA_VERSION)
MAX_BYTES = 10 * 1024 * 1024
TARGET_FIELDS = {"target", "targetText", "text", "word", "targetPronunciation"}
_last: dict[str, float] = {}


async def _read_audio(audio: UploadFile):
    data = await audio.read()
    if not data:
        raise HTTPException(400, {"code": "EMPTY_AUDIO"})
    if len(data) > MAX_BYTES:
        raise HTTPException(413, {"code": "AUDIO_TOO_LARGE"})
    try:
        return load(data, audio.filename)
    except ValueError as e:
        raise HTTPException(400, {"code": "UNREADABLE_AUDIO", "message": str(e)}) from e


def _models(models: str | None) -> list[str] | None:
    if not models:
        return None
    ids = [m.strip() for m in models.split(",") if m.strip()]
    known = set(recognizers.enabled_ids())
    bad = [m for m in ids if m not in known]
    if bad:
        raise HTTPException(400, {"code": "UNKNOWN_MODEL", "models": bad})
    return ids


@app.post("/api/phoneme/recognize")
async def recognize(request: Request, audio: UploadFile = File(...), models: str | None = Form(None),
                    inventoryMode: str = Form("default"), topK: int = Form(5)):
    form = await request.form()
    if TARGET_FIELDS & set(form.keys()):
        # 목표 단어 없이 실행해야 한다 (PLAN 원칙): 받지 않는다
        raise HTTPException(400, {"code": "TARGET_NOT_ALLOWED", "message": "recognize 는 목표 단어를 받지 않습니다. /api/pronunciation/analyze 를 쓰세요."})
    if inventoryMode not in ("default", "korean", "full_ipa"):
        raise HTTPException(400, {"code": "BAD_INVENTORY_MODE"})
    clip = await _read_audio(audio)
    t = time.perf_counter()
    out = engine.recognize(clip, _models(models), inventoryMode, max(1, min(10, topK)))
    _last["recognize"] = time.perf_counter() - t
    return out


class CompareRecognitionBody(BaseModel):
    recognitionId: str
    targetText: str


@app.post("/api/phoneme/compare-recognition")
def compare_recognition(body: CompareRecognitionBody):
    """같은 녹음을 다시 인식하지 않고 목표 단어만 붙여 비교 (최근 64개 인식 결과만 기억)"""
    if not body.targetText.strip():
        raise HTTPException(400, {"code": "EMPTY_TARGET"})
    out = engine.compare_recognition(body.recognitionId, body.targetText.strip())
    if out is None:
        raise HTTPException(404, {"code": "RECOGNITION_EXPIRED", "message": "다시 녹음해 주세요 (서버가 최근 인식 결과만 기억함)"})
    return out


class CompareBody(BaseModel):
    phones: list[dict]
    targetText: str
    targetPronunciation: str | None = None


@app.post("/api/phoneme/compare")
def compare(body: CompareBody):
    if not body.targetText.strip():
        raise HTTPException(400, {"code": "EMPTY_TARGET"})
    return engine.compare(body.phones, body.targetText.strip(), body.targetPronunciation)


@app.post("/api/pronunciation/analyze")
async def analyze(audio: UploadFile = File(...), targetText: str = Form(...), models: str | None = Form(None), topK: int = Form(5)):
    if not targetText.strip():
        raise HTTPException(400, {"code": "EMPTY_TARGET"})
    clip = await _read_audio(audio)
    t = time.perf_counter()
    out = engine.analyze(clip, targetText.strip(), _models(models), max(1, min(10, topK)))
    _last["analyze"] = time.perf_counter() - t
    return out


LAB_HTML = Path(__file__).parent / "static" / "lab.html"


@app.get("/", response_class=HTMLResponse)
@app.get("/lab", response_class=HTMLResponse)
def lab_page():
    """단독 실험실 (python -m phonetic.lab). 로그인 없음 — 내 PC·내부망에서만 쓴다."""
    return HTMLResponse(LAB_HTML.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


@app.get("/api/models")
def models():
    return {"models": recognizers.describe(), "defaults": recognizers.default_ids()}


@app.get("/api/health")
def health():
    ms = recognizers.describe()
    return {"ok": any(m["available"] for m in ms), "schemaVersion": SCHEMA_VERSION,
            "models": {m["id"]: m["available"] for m in ms}, "lastLatencySec": {k: round(v, 3) for k, v in _last.items()}}
