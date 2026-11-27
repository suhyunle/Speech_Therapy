"""엔진 진입점: recognize(목표 없음) / compare / analyze. API·워커·bench 가 같이 쓴다."""
from __future__ import annotations

from . import SCHEMA_VERSION, recognizers
from .align import align, summarize
from .normalize import normalize
from .preprocess import check
from .recognizers.base import Unavailable
from .schemas import AudioClip

FRICATIVES = set("ㅅㅆㅈㅊㅎ")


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
        out["results"].append({"model": raw.as_dict()["model"], "raw": {k: v for k, v in raw.as_dict().items() if k != "model"},
                               "normalized": normalize(raw)})
    out["modelAgreement"] = agreement(out["results"])
    out["status"] = "ok"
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
    out["practiceRecommendations"] = recommend(out["compare"])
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
            "summary": {v: sum(1 for x in slots if x["verdict"] == v) for v in ("same", "different", "uncertain")}}


def recommend(compares: dict) -> list[dict] | None:
    """이번 녹음에서 음소 모델들이 공통으로 '확실하게' 다르다고 본 목표 소리만 추천. 누적 기록 기반 추천은 워커에서."""
    phone = {k: v for k, v in compares.items() if k != "zipformer-ko"}
    if not phone:
        return None
    counts: dict[str, dict] = {}
    for mid, c in phone.items():
        for o in c["ops"]:
            if o["type"] in ("sub", "del") and not o["uncertain"] and o["target"]:
                k = o["target"]["jamo"]
                e = counts.setdefault(k, {"symbol": k, "models": set(), "categories": set()})
                e["models"].add(mid)
                if o["category"]:
                    e["categories"].add(o["category"])
    need = max(1, len(phone) // 2 + (len(phone) % 2))
    recs = [{"symbol": v["symbol"], "agreeingModels": sorted(v["models"]), "categories": sorted(v["categories"]),
             "reason": "this_attempt_only"} for v in counts.values() if len(v["models"]) >= need]
    return recs
