"""엔진 진입점: recognize(목표 없음) / compare / analyze. API·워커·bench 가 같이 쓴다."""
from __future__ import annotations

from . import SCHEMA_VERSION, recognizers
from .align import align, summarize
from .normalize import normalize
from .preprocess import check
from .recognizers.base import Unavailable
from .schemas import AudioClip

import hashlib
import json
import threading
import time
import uuid
from collections import OrderedDict

FRICATIVES = set("ㅅㅆㅈㅊㅎ")
ONSET_SET = set("ㄱㄲㅋㄷㄸㅌㅂㅃㅍㅈㅉㅊㅅㅆㅎㄴㅁㄹ")

# 같은 녹음을 다시 인식하지 않고 목표만 바꿔 비교하려고 최근 인식 결과를 잠깐 둔다 (메모리, 저장 안 함)
_CACHE: OrderedDict[str, dict] = OrderedDict()
_CACHE_MAX = 64
_lock = threading.Lock()


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def first_consonant(normalized: dict) -> dict | None:
    """정규화 음소 중 처음 나온 자음(첫소리 확인용). 원본 기호와 상태를 함께."""
    for p in normalized["phones"]:
        if p["kind"] == "consonant" or (p["jamo"] is None and p["kind"] == "other"):
            return {"jamo": p["jamo"], "raw": p["raw"], "ipa": p["ipa"], "status": p["status"], "score": p["model_score"],
                    "candidates": p["candidates"][:3], "index": p["i"]}
        if p["kind"] == "vowel":
            return {"jamo": None, "raw": None, "ipa": None, "status": "no_initial_consonant", "score": None, "candidates": [], "index": None}
    return None


def recognize(clip: AudioClip, models: list[str] | None = None, inventory_mode: str = "default", top_k: int = 5) -> dict:
    q = check(clip)
    out = {"schemaVersion": SCHEMA_VERSION, "audio": {"originalSampleRate": clip.original_sample_rate, "sampleRate": clip.sample_rate,
                                                      "durationSec": round(clip.duration, 3), "quality": q}, "results": []}
    if not q["ok"]:
        out["status"] = "audio_issue"  # 결과를 만들지 않는다
        return out
    for mid in models or recognizers.default_ids():
        try:
            raw = recognizers.get(mid).recognize(clip, inventory_mode, top_k)
        except (Unavailable, KeyError) as e:
            out["results"].append({"model": {"id": mid}, "error": f"unavailable: {e}"})
            continue
        except Exception as e:  # noqa: BLE001 — 추론 중 실패한 모델은 결과에서 빼고 이유를 남긴다
            out["results"].append({"model": {"id": mid}, "error": f"inference_failed: {type(e).__name__}"})  # 내부 경로가 섞인 메시지는 내보내지 않는다
            continue
        norm = normalize(raw)
        out["results"].append({"model": raw.as_dict()["model"], "raw": {k: v for k, v in raw.as_dict().items() if k != "model"},
                               "normalized": norm, "firstConsonant": first_consonant(norm)})
    out["respondedModels"] = [r["model"]["id"] for r in out["results"] if "normalized" in r]
    out["failedModels"] = [{"id": r["model"]["id"], "error": r["error"]} for r in out["results"] if "error" in r]
    out["modelAgreement"] = agreement(out["results"])
    out["status"] = "ok"
    out["recognitionDigest"] = _digest([r.get("raw") for r in out["results"]])
    rid = uuid.uuid4().hex  # 128비트 무작위 — 다른 사람 녹음의 id 를 추측할 수 없게
    out["recognitionId"] = rid
    with _lock:
        _CACHE[rid] = {"t": time.time(), "rec": out}
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return out


def compare_recognition(recognition_id: str, target_text: str) -> dict | None:
    """이미 인식한 녹음에 목표만 붙여 비교한다. 인식 결과는 그대로(같은 digest)여야 한다."""
    with _lock:
        hit = _CACHE.get(recognition_id)
    if hit is None:
        return None
    rec = hit["rec"]
    out = {"recognitionId": recognition_id, "recognitionDigest": _digest([r.get("raw") for r in rec["results"]]),
           "respondedModels": rec["respondedModels"], "compare": {}}
    for r in rec["results"]:
        if "normalized" in r:
            out["compare"][r["model"]["id"]] = compare(r["normalized"]["phones"], target_text, acoustic=rec["audio"]["quality"])
    out["recognitionUnchanged"] = out["recognitionDigest"] == rec["recognitionDigest"]
    out["consensus"] = consensus(out["compare"])
    out["practiceRecommendations"] = recommend(out["compare"], out["consensus"])
    return out


def agreement(results: list[dict]) -> dict | None:
    phone_models = [r for r in results if "normalized" in r and not r["normalized"]["derivedFromSpelling"]]
    if len(phone_models) < 2:
        return None
    seqs = {r["model"]["id"]: [p["jamo"] for p in r["normalized"]["phones"] if p["jamo"]] for r in phone_models}
    ids = list(seqs)
    a, b = seqs[ids[0]], seqs[ids[1]]
    # 편집 거리 기반 불일치율
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    return {"comparedModels": ids[:2], "disagreementRate": round(d[-1][-1] / max(1, len(a), len(b)), 3),
            "sequences": {k: "".join(v) for k, v in seqs.items()}}


def compare(phones: list[dict], target_text: str, target_pronunciation: str | None = None, acoustic: dict | None = None) -> dict:
    """phones: normalize() 의 phones. 목표 발음은 여기서 처음 쓴다."""
    from .target import generate

    tg = generate(target_text, target_pronunciation)
    ops = align(tg["slots"], phones)
    # 마찰음은 음향 측정과 같이 본다: 인식은 '같음' 인데 4kHz 위 에너지가 거의 없으면 확실하지 않음
    if acoustic and acoustic.get("fricativeReliable") is False:
        for o in ops:
            if o["target"] and o["target"]["jamo"] in FRICATIVES and o["type"] in ("match", "sub"):
                o["uncertain"] = True
                o["uncertainReasons"] = o["uncertainReasons"] + ["low_sample_rate_fricative"]
    return {"target": {"text": tg["text"], "pronunciation": tg["pronunciation"], "slots": [s.as_dict() for s in tg["slots"]]},
            "ops": ops, "summary": summarize(ops, len(tg["slots"])),
            "targetConditionedEvidence": None, "nullReasons": {"targetConditionedEvidence": "disabled_by_default"}}


def analyze(clip: AudioClip, target_text: str, models: list[str] | None = None, top_k: int = 5) -> dict:
    rec = recognize(clip, models, "default", top_k)
    out = {"recognize": rec, "compare": {}}
    if rec["status"] != "ok":
        return out
    for r in rec["results"]:
        if "normalized" not in r:
            continue
        out["compare"][r["model"]["id"]] = compare(r["normalized"]["phones"], target_text, acoustic=rec["audio"]["quality"])
    out["consensus"] = consensus(out["compare"])
    out["practiceRecommendations"] = recommend(out["compare"], out["consensus"])
    return out


def consensus(compares: dict) -> dict | None:
    """목표 소리(슬롯)마다 모델들의 판단을 합친다 (bench 2026-11-27: 오검출 35%→20%, 감지 69%→65%).
    - 모두 '다름'(확실) → different
    - 모두 '같음/괜찮음' → same
    - 갈림 또는 하나라도 확실하지 않음 → uncertain (model_disagree / model_uncertain)
    첨가(ins)는 슬롯이 없어서 모델별 결과에만 남긴다."""
    if len(compares) < 2:
        return None
    per: dict[str, list[dict]] = {}
    for mid, c in compares.items():
        per[mid] = [o for o in c["ops"] if o["target"] is not None]
    n = min(len(v) for v in per.values())
    slots = []
    for k in range(n):
        ops = {m: v[k] for m, v in per.items()}
        tgt = next(iter(ops.values()))["target"]
        flags = {m: o["type"] in ("sub", "del") for m, o in ops.items()}
        unc = [m for m, o in ops.items() if o["uncertain"]]
        actual = {m: ((o["actual"] or {}).get("jamo") if o["type"] != "del" else None) for m, o in ops.items()}
        if unc:
            verdict, why = "uncertain", "model_uncertain"
        elif all(flags.values()):
            verdict, why = "different", None
        elif not any(flags.values()):
            verdict, why = "same", None
        else:
            verdict, why = "uncertain", "model_disagree"
        heard = set(actual.values())
        slots.append({"target": tgt, "verdict": verdict, "reason": why, "byModel": {m: o["type"] for m, o in ops.items()},
                      "heardAs": next(iter(heard)) if verdict == "different" and len(heard) == 1 else None, "actualByModel": actual})
    return {"models": list(per), "slots": slots,
            "note": "모델끼리 일치하는지일 뿐 정답 여부가 아님 — 모델들이 같은 오답을 내면 '다름/같음'도 틀린다",
            "summary": {v: sum(1 for x in slots if x["verdict"] == v) for v in ("same", "different", "uncertain")}}


def recommend(compares: dict, cons: dict | None = None) -> list[dict] | None:
    """이번 녹음에서 '모든 모델이 확실하게 다르다'(합의 different)고 본 목표 소리만 추천.
    모델이 하나뿐이면 합의가 없으므로 추천하지 않는다(None). 누적 기록 기반 추천은 워커에서."""
    if not cons:
        return None
    out: dict[str, dict] = {}
    for sl in cons["slots"]:
        if sl["verdict"] != "different":
            continue
        k = sl["target"]["jamo"]
        e = out.setdefault(k, {"symbol": k, "agreeingModels": cons["models"], "heardAs": [], "reason": "consensus_this_attempt"})
        if sl["heardAs"]:
            e["heardAs"].append(sl["heardAs"])
    return list(out.values())
