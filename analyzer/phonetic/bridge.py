"""기존 학습 흐름(워커 pipeline.analyze)에 음소 엔진을 붙이는 다리.

PHONETIC_ENGINE
  off     — 쓰지 않음 (기존 그대로)
  shadow  — 계산해서 result["phonetic"] 에 남기기만 함. 판정·'들린 대로'는 기존 그대로
  primary — 음소 엔진이 주: '들린 대로' 글자와 통과 여부를 음소 모델(합의)로 정함
  auto    — (기본) 검증 대상 음소 모델(PHONETIC_PRIMARY_MODELS, 기본 zipa-cr-small·slplab-ko)이
            이번 녹음에 응답했으면 primary, 아니면 shadow.
            Allosaurus 만 있을 때는 정상 발음도 많이 틀리게 들어서(bench) 주로 쓰지 않는다.

인식은 목표 없이 먼저 하고(engine.recognize), 그 결과에 목표를 붙여 비교한다.
"""
from __future__ import annotations

import os

import numpy as np

from . import SCHEMA_VERSION, engine, recognizers
from .schemas import AudioClip

PRIMARY_MODELS = [m.strip() for m in os.environ.get("PHONETIC_PRIMARY_MODELS", "zipa-cr-small,slplab-ko").split(",") if m.strip()]
BASELINE = "zipformer-ko"


def mode() -> str:
    m = os.environ.get("PHONETIC_ENGINE", "auto").lower()
    return m if m in ("off", "shadow", "primary", "auto") else "auto"


def run(x: np.ndarray, target_text: str, target_pron: str | None, target_sounds: list[str]) -> dict | None:
    """반환: result["phonetic"] 에 넣을 dict (엔진을 못 쓰면 None). 예외를 밖으로 내지 않는다."""
    md = mode()
    if md == "off":
        return None
    try:
        ids = [m for m in recognizers.default_ids() if m != BASELINE]  # 기준선(받아쓰기)은 기존 경로가 이미 돌린다
        if not ids:
            return {"schemaVersion": SCHEMA_VERSION, "mode": "unavailable", "respondedModels": [], "reason": "no_phone_model"}
        rec = engine.recognize(AudioClip(np.asarray(x, np.float32), 16000, 16000, 1, None), ids)
        if rec["status"] != "ok" or not rec["respondedModels"]:
            return {"schemaVersion": SCHEMA_VERSION, "mode": "unavailable", "respondedModels": [], "failedModels": rec.get("failedModels", []),
                    "reason": rec["status"] if rec["status"] != "ok" else "no_model_responded"}
        responded = rec["respondedModels"]
        lead = next((m for m in PRIMARY_MODELS if m in responded), None)
        eff = md if md != "auto" else ("primary" if lead else "shadow")
        lead = lead or responded[0]
        compares = {r["model"]["id"]: engine.compare(r["normalized"]["phones"], target_text, target_pron, acoustic=rec["audio"]["quality"])
                    for r in rec["results"] if "normalized" in r}
        cons = engine.consensus(compares)
        slots = cons["slots"] if cons else _single(compares[lead])
        by = {r["model"]["id"]: r for r in rec["results"] if "normalized" in r}
        out = {
            "schemaVersion": SCHEMA_VERSION, "mode": eff, "leadModel": lead, "respondedModels": responded, "failedModels": rec["failedModels"],
            "heardByModel": {m: {"hangul": r["normalized"]["hangulEstimate"]["text"], "approximate": r["normalized"]["hangulEstimate"]["approximate"],
                                 "raw": r["raw"]["text"]} for m, r in by.items()},
            "heard": by[lead]["normalized"]["hangulEstimate"]["text"] or None,
            "slots": [{"jamo": s["target"]["jamo"], "pos": s["target"]["pos"], "syl": s["target"]["syl"], "verdict": s["verdict"],
                       "reason": s["reason"], "heardAs": s["heardAs"], "byModel": s["actualByModel"]} for s in slots],
            "agreement": "consensus" if cons else "single_model",
            "summary": {v: sum(1 for s in slots if s["verdict"] == v) for v in ("same", "different", "uncertain")},
            "note": "모델끼리 일치하는지와 실제 정답은 다르다 — 검증 전 모델",
        }
        out["passed"] = _passed(out["slots"], target_sounds)
        return out
    except Exception as e:  # noqa: BLE001 — 음소 엔진 때문에 기존 분석이 죽으면 안 된다
        return {"schemaVersion": SCHEMA_VERSION, "mode": "error", "respondedModels": [], "reason": f"{type(e).__name__}: {e}"}


def _single(c: dict) -> list[dict]:
    """모델이 하나일 때: 그 모델의 판단을 그대로 (합의 없음)"""
    out = []
    for o in c["ops"]:
        if o["target"] is None:
            continue
        a = (o["actual"] or {}).get("jamo") if o["type"] != "del" else None
        v = "uncertain" if o["uncertain"] else ("different" if o["type"] in ("sub", "del") else "same")
        out.append({"target": o["target"], "verdict": v, "reason": "model_uncertain" if o["uncertain"] else None,
                    "heardAs": a if v == "different" else None, "actualByModel": {"_": a}})
    return out


def _passed(slots: list[dict], target_sounds: list[str]) -> bool | None:
    """연습 대상 소리(없으면 전체)가 모두 same → True, 하나라도 different → False, 그 밖(확실하지 않음) → None"""
    from .normalize.inventory import DIPHTHONGS

    want = set()
    for s in target_sounds or []:
        want |= set(DIPHTHONGS[s]) if s in DIPHTHONGS else {s}
    pick = [s for s in slots if not want or s["jamo"] in want]
    if not pick:
        return None
    if any(s["verdict"] == "different" for s in pick):
        return False
    return True if all(s["verdict"] == "same" for s in pick) else None
