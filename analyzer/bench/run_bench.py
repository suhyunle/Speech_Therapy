"""같은 녹음 세트를 모든 모델에 넣고 '실제 발음 정답' 과 비교한다.

python -m bench.run_bench MANIFEST_DIR --models allosaurus,allosaurus-np,zipformer-ko --snr clean,20,10 --out report.json

manifest.json: [{file, target, spoken, type, truthIpa | truthJamo}]
  - truthJamo: 사람 전사(자모 문자열, 예 "ㅌㅏㄱㅘ") — 있으면 이것을 정답으로 쓴다
  - truthIpa: 합성음의 eSpeak 음소열 (합성 세트)
지표 (PLAN §8.3)
  - PER: 정답 음소열 대비 편집거리 / 정답 길이 (정밀: 평·격·경 구분, 거친: 합침)
  - 오류 감지: 목표 대비 '정답이 다른 슬롯' 을 모델도 다르다고 했는가 (hit) / 정답이 같은 슬롯을 다르다고 했는가 (오검출)
  - 진단 정확도: 다르다고 한 슬롯에서 실제 소리까지 맞혔는가
  - 단어 편향: 목표와 다르게 말했는데 출력이 목표 단어 그대로인 비율
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from phonetic import recognizers  # noqa: E402
from phonetic.align import align  # noqa: E402
from phonetic.normalize import normalize  # noqa: E402
from phonetic.normalize.ipa_map import ipa_to_jamo  # noqa: E402
from phonetic.normalize.inventory import DIPHTHONGS, kind_of  # noqa: E402
from phonetic.preprocess import load  # noqa: E402
from phonetic.target import generate  # noqa: E402

COARSE = {"ㅋ": "ㄱ", "ㄲ": "ㄱ", "ㅌ": "ㄷ", "ㄸ": "ㄷ", "ㅍ": "ㅂ", "ㅃ": "ㅂ", "ㅊ": "ㅈ", "ㅉ": "ㅈ", "ㅆ": "ㅅ", "ㅐ": "ㅔ"}
STOPLIKE = {"t", "k", "p", "q", "tʃ", "tɕ", "c"}


def espeak_truth(tokens: list[str]) -> list[dict]:
    """eSpeak 기호 → 정답 음소. 'X-' = 경음, 'kh'/'ph' 또는 'X h' = 격음, q = ㄱ."""
    out: list[dict] = []
    i = 0
    while i < len(tokens):
        t = tokens[i].replace("ˈ", "").replace("ˌ", "")
        if not t:
            i += 1
            continue
        if t.endswith("-"):
            t = t[:-1] + "͈"
        elif t in ("kh", "ph", "th"):
            t = t[0] + "ʰ"
        elif t in STOPLIKE and i + 1 < len(tokens) and tokens[i + 1] == "h":
            t = t + "ʰ"
            i += 1
        m = ipa_to_jamo(t)
        out.append({"jamo": m.jamo, "kind": m.kind if m.jamo else "other", "ipa": t})
        i += 1
    return out


def jamo_truth(s: str) -> list[dict]:
    out = []
    for ch in s:
        if ch in DIPHTHONGS:
            g, v = DIPHTHONGS[ch]
            out += [{"jamo": g, "kind": "glide"}, {"jamo": v, "kind": "vowel"}]
        elif ch.strip():
            out.append({"jamo": ch, "kind": kind_of(ch)})
    return out


def ed(a: list, b: list) -> int:
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
            prev = cur
    return d[-1]


def ed_tail(ref: list, hyp: list, start: int) -> tuple[int, int]:
    """ref[start:] 구간에 걸린 편집만 센다 (정답 앞부분=문장 틀 제외). 반환 (오류 수, 구간 길이)"""
    n, m = len(ref), len(hyp)
    D = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        D[i][0] = i
    for j in range(m + 1):
        D[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = min(D[i - 1][j] + 1, D[i][j - 1] + 1, D[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]))
    i, j, err = n, m, 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            err += (ref[i - 1] != hyp[j - 1]) and i - 1 >= start
            i, j = i - 1, j - 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1:
            err += i - 1 >= start
            i -= 1
        else:
            err += i >= start  # 단어 구간 안·바로 앞에 끼어든 것
            j -= 1
    return err, max(1, n - start)


def seq(ph: list[dict], coarse=False) -> list[str]:
    s = [p["jamo"] or ("?" + (p.get("ipa") or "")) for p in ph]
    return [COARSE.get(x, x) for x in s] if coarse else s


def add_noise(x: np.ndarray, snr: float, rng) -> np.ndarray:
    sp = x[np.abs(x) > 0.01]
    p = np.mean(sp ** 2) if len(sp) else np.mean(x ** 2)
    n = rng.standard_normal(len(x)).astype(np.float32)
    return (x + n * np.sqrt(p / 10 ** (snr / 10) / np.mean(n ** 2))).astype(np.float32)


def slot_flags(ops: list[dict]) -> dict[int, dict]:
    """슬롯 번호 → {flag: sub/del 이면 True, uncertain, actual}"""
    out, k = {}, 0
    for o in ops:
        if o["target"] is None:
            continue
        out[k] = {"type": o["type"], "flag": o["type"] in ("sub", "del"), "uncertain": o["uncertain"],
                  "actual": (o["actual"] or {}).get("jamo")}
        k += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--models", default=",".join(recognizers.default_ids()))
    ap.add_argument("--snr", default="clean,20,10")
    ap.add_argument("--out", default="bench_report.json")
    a = ap.parse_args()
    d = Path(a.dir)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    models = [m for m in a.models.split(",") if m]
    snrs = a.snr.split(",")
    rng = np.random.default_rng(0)
    rows = []
    for item in man:
        clip0 = load((d / item["file"]).read_bytes(), item["file"])
        truth = jamo_truth(item["truthJamo"]) if item.get("truthJamo") else espeak_truth(item["truthIpa"])
        carrier = item.get("carrier") or ""
        n_car = sum(1 for ch in carrier if "가" <= ch <= "힣")
        tg = generate(f"{carrier} {item['target']}".strip())
        car_len = len(espeak_truth(item["carrierIpa"])) if item.get("carrierIpa") else 0
        exp = slot_flags(align(tg["slots"], truth))
        exp_ins = sum(1 for o in align(tg["slots"], truth) if o["type"] == "ins")
        for snr in snrs:
            from phonetic.schemas import AudioClip

            x = clip0.samples if snr == "clean" else add_noise(clip0.samples, float(snr), rng)
            clip = AudioClip(x, 16000, clip0.original_sample_rate, 1, clip0.original_format)
            for mid in models:
                try:
                    ad = recognizers.get(mid)
                except Exception as e:  # noqa: BLE001
                    print("skip", mid, e)
                    continue
                t0 = time.perf_counter()
                raw = ad.recognize(clip)
                dt = time.perf_counter() - t0
                norm = normalize(raw)
                ph = norm["phones"]
                ops = align(tg["slots"], ph)
                got = slot_flags(ops)
                rows.append({
                    "file": item["file"], "type": item["type"], "target": item["target"], "spoken": item["spoken"], "speed": item.get("speed"),
                    "snr": snr, "model": mid, "rawText": raw.text, "hangul": norm["hangulEstimate"]["text"],
                    "truth": "".join(seq(truth)), "out": "".join(seq(ph)),
                    "perFine": (lambda e: e[0] / e[1])(ed_tail(seq(truth), seq(ph), car_len)),
                    "perCoarse": (lambda e: e[0] / e[1])(ed_tail(seq(truth, True), seq(ph, True), car_len)),
                    "slots": [{"slot": k, "target": tg["slots"][k].jamo, "pos": tg["slots"][k].pos, "expected": exp[k]["flag"], "expectedActual": exp[k]["actual"],
                               "flag": got[k]["flag"], "uncertain": got[k]["uncertain"], "actual": got[k]["actual"]} for k in exp if tg["slots"][k].syl >= n_car],
                    "expIns": exp_ins, "gotIns": sum(1 for o in ops if o["type"] == "ins"), "sec": dt, "dur": clip.duration,
                })
        print(item["file"], flush=True)
    Path(a.out).with_suffix(".rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    Path(a.out).write_text(json.dumps(summarize(rows), ensure_ascii=False, indent=1), encoding="utf-8")
    print_summary(summarize(rows))


def summarize(rows: list[dict]) -> dict:
    out: dict = {}
    by = defaultdict(list)
    for r in rows:
        by[(r["model"], r["snr"])].append(r)
    for (m, snr), rs in sorted(by.items()):
        s: dict = {"n": len(rs)}
        s["perFine"] = round(float(np.mean([r["perFine"] for r in rs])), 3)
        s["perCoarse"] = round(float(np.mean([r["perCoarse"] for r in rs])), 3)
        s["rtf"] = round(sum(r["sec"] for r in rs) / sum(r["dur"] for r in rs), 3)
        slots = [sl for r in rs for sl in r["slots"]]
        pos = [sl for sl in slots if sl["expected"]]
        neg = [sl for sl in slots if not sl["expected"]]
        s["errorSlots"] = len(pos)
        s["hitRate"] = round(sum(sl["flag"] and not sl["uncertain"] for sl in pos) / max(1, len(pos)), 3)
        s["hitInclUncertain"] = round(sum(sl["flag"] or sl["uncertain"] for sl in pos) / max(1, len(pos)), 3)
        s["diagnosisAccuracy"] = round(sum(sl["flag"] and sl["actual"] == sl["expectedActual"] for sl in pos) / max(1, len(pos)), 3)
        s["falseAlarmRate"] = round(sum(sl["flag"] and not sl["uncertain"] for sl in neg) / max(1, len(neg)), 3)
        s["uncertainRate"] = round(sum(sl["uncertain"] for sl in slots) / max(1, len(slots)), 3)
        ins = [r for r in rs if r["expIns"] > 0]
        s["insertionDetect"] = round(sum(r["gotIns"] > 0 for r in ins) / max(1, len(ins)), 3) if ins else None
        normal = [r for r in rs if r["type"] in ("normal", "normal_alternation", "phonation_ref")]
        s["normalItemsAllCorrect"] = round(sum(not any(sl["flag"] for sl in r["slots"]) for r in normal) / max(1, len(normal)), 3)
        err = [r for r in rs if r["spoken"] != r["target"] and r["type"] not in ("normal_alternation",)]
        s["lexicalBias"] = round(sum(_said_target(r) for r in err) / max(1, len(err)), 3)
        per_type = defaultdict(list)
        for r in rs:
            per_type[r["type"]].append(r)
        s["byType"] = {}
        for t, trs in per_type.items():
            ps = [sl for r in trs for sl in r["slots"] if sl["expected"]]
            ns = [sl for r in trs for sl in r["slots"] if not sl["expected"]]
            s["byType"][t] = {"n": len(trs), "hit": round(sum(sl["flag"] and not sl["uncertain"] for sl in ps) / len(ps), 3) if ps else None,
                              "diag": round(sum(sl["flag"] and sl["actual"] == sl["expectedActual"] for sl in ps) / len(ps), 3) if ps else None,
                              "fa": round(sum(sl["flag"] and not sl["uncertain"] for sl in ns) / max(1, len(ns)), 3),
                              "perFine": round(float(np.mean([r["perFine"] for r in trs])), 3)}
        # 첫소리 자음 혼동표 (정답 → 출력)
        conf = Counter()
        for sl in slots:
            if sl["pos"] == "onset" and (sl["expectedActual"] or "") in set("ㄱㅋㄲㄷㅌㄸㅂㅍㅃㅈㅊㅉㅅㅆㅎ"):
                conf[(sl["expectedActual"], sl["actual"] or "-")] += 1
        s["onsetConfusion"] = {f"{k[0]}→{k[1]}": v for k, v in sorted(conf.items(), key=lambda kv: -kv[1])}
        out[f"{m}@{snr}"] = s
    return out


def _said_target(r: dict) -> bool:
    """목표와 다르게 말했는데 출력 끝 단어가 목표 단어 철자 그대로인가 (받아쓰기 모델) / 한글 추정이 목표로 끝나는가"""
    txt = r["rawText"].replace(" ", "").strip(".?!,")
    return txt.endswith(r["target"]) or r["hangul"].endswith(r["target"])


def print_summary(s: dict) -> None:
    keys = ["n", "perFine", "perCoarse", "hitRate", "hitInclUncertain", "diagnosisAccuracy", "falseAlarmRate", "uncertainRate", "insertionDetect", "normalItemsAllCorrect", "lexicalBias", "rtf"]
    print("model@snr".ljust(24) + "".join(k[:10].rjust(11) for k in keys))
    for k, v in s.items():
        print(k.ljust(24) + "".join(str(v.get(x)).rjust(11) for x in keys))


if __name__ == "__main__":
    main()
