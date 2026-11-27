"""목표 슬롯 ↔ 실제 음소 정렬 (조음 자질 거리 비용).

type: match | allowed | sub | del | ins
uncertain: 실제 음소가 uncertain/unmappable 이거나, 모델 간 판단이 다르거나, 음향 측정과 어긋날 때 True.
uncertain 이라도 type 은 지우지 않는다 → 화면은 '확실하지 않음' 으로 보여 주고, 통계는 따로 센다.
"""
from __future__ import annotations

from .normalize.inventory import diff_features, distance
from .target import Slot

INS_COST = 1.0
DEL_COST = 1.0
SUB_SCALE = 1.4  # 자질 거리 1 → 대치 1.4 (삭제+첨가 2 보다 작게)


def _match_cost(slot: Slot, a: dict) -> tuple[float, str]:
    j = a.get("jamo")
    if j is None:  # 매핑 안 되는 소리: 대치로 본다 (근거 기호는 raw 에 남음)
        return SUB_SCALE * 0.9, "sub"
    if j == slot.jamo:
        return 0.0, "match"
    if j in slot.alts:
        return 0.0, "allowed"
    if slot.kind == "glide" or a.get("kind") == "glide":
        return SUB_SCALE * distance(slot.jamo, j), "sub"
    return SUB_SCALE * distance(slot.jamo, j), "sub"


def align(slots: list[Slot], actual: list[dict]) -> list[dict]:
    n, m = len(slots), len(actual)
    INF = float("inf")
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    B: list[list[tuple[int, int, str] | None]] = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            if D[i][j] == INF:
                continue
            if i < n and j < m:
                c, t = _match_cost(slots[i], actual[j])
                if D[i][j] + c < D[i + 1][j + 1]:
                    D[i + 1][j + 1], B[i + 1][j + 1] = D[i][j] + c, (i, j, t)
            if i < n:
                c = 0.0 if slots[i].optional else DEL_COST
                if D[i][j] + c < D[i + 1][j]:
                    D[i + 1][j], B[i + 1][j] = D[i][j] + c, (i, j, "allowed_del" if slots[i].optional else "del")
            if j < m:
                c = INS_COST
                # 이중모음 실현(ㅚ→[we]) 의 w 는 첨가가 아니다
                if actual[j].get("jamo") == "w" and i < n and slots[i].jamo in ("ㅚ", "ㅟ"):
                    c = 0.0
                if D[i][j] + c < D[i][j + 1]:
                    D[i][j + 1], B[i][j + 1] = D[i][j] + c, (i, j, "ins")
    ops: list[dict] = []
    i, j = n, m
    while i or j:
        pi, pj, t = B[i][j]  # type: ignore[misc]
        if t in ("match", "allowed", "sub"):
            ops.append(_op(t, slots[pi], actual[pj]))
        elif t in ("del", "allowed_del"):
            ops.append(_op("allowed" if t == "allowed_del" else "del", slots[pi], None))
        else:
            ops.append(_op("ins", None, actual[pj]))
        i, j = pi, pj
    ops.reverse()
    return ops


def _op(t: str, slot: Slot | None, a: dict | None) -> dict:
    reasons = list(a.get("reasons", [])) if a else []
    uncertain = bool(a and a.get("status") in ("uncertain", "unmappable"))
    err = None
    if t == "sub" and slot and a and a.get("jamo"):
        err = diff_features(slot.jamo, a["jamo"])
    category = None
    if t == "del" and slot:
        category = "coda_deletion" if slot.pos == "coda" else ("vowel_deletion" if slot.kind == "vowel" else "onset_deletion")
    elif t == "ins" and a:
        category = "vowel_insertion" if a.get("kind") == "vowel" else "consonant_insertion"
    elif t == "sub" and err:
        if "manner" in err:
            category = "manner:" + err["manner"]
        elif "phonation" in err:
            category = "phonation:" + err["phonation"]
        elif "place" in err:
            category = "place:" + err["place"]
        else:
            category = "vowel:" + ",".join(f"{k}={v}" for k, v in err.items())
    elif t == "sub":
        category = "unmappable_sound"
    return {
        "type": t,
        "target": slot.as_dict() if slot else None,
        "actual": ({k: a.get(k) for k in ("i", "raw", "ipa", "jamo", "kind", "start", "end", "model_score", "status")} if a else None),
        "errorFeatures": err,
        "category": category,
        "uncertain": uncertain,
        "uncertainReasons": reasons if uncertain else [],
    }


def summarize(ops: list[dict], n_target: int) -> dict:
    c = {k: sum(1 for o in ops if o["type"] == k) for k in ("match", "allowed", "sub", "del", "ins")}
    unc = sum(1 for o in ops if o["uncertain"])
    dev = (c["sub"] + c["del"] + c["ins"]) / max(1, n_target)
    return {**c, "uncertain": unc, "targetDeviationRate": round(dev, 3),
            "note": "목표 발음과 다른 정도이지 정확도가 아님 (정답 전사 대비 PER 은 bench 에서 잰다)"}
