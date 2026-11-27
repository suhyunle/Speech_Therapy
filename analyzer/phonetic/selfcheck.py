"""모델마다 '실제 가중치로 추론되는지' 확인한다.

python -m phonetic.selfcheck [음성.wav]

모델별로: 불러왔는지 · 가중치 파일과 크기 · 추론 시간 · 출력(원본) 을 출력한다.
가짜/빈 모델로 통과하지 않도록, 가중치 파일이 실제로 있는지와 크기를 같이 보여 준다.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path


def _weights(ad) -> tuple[str, float] | None:
    for attr in ("model_path",):
        p = getattr(ad, attr, None)
        if p and Path(p).exists():
            return p, Path(p).stat().st_size / 1e6
    src = getattr(ad, "src", None)
    if src:
        try:
            from huggingface_hub import try_to_load_from_cache

            for name in ("model.safetensors", "pytorch_model.bin"):
                f = try_to_load_from_cache(src, name)
                if isinstance(f, str) and Path(f).exists():
                    return f, Path(f).stat().st_size / 1e6
        except Exception:  # noqa: BLE001
            pass
        if Path(src).exists():
            fs = list(Path(src).glob("*.safetensors")) + list(Path(src).glob("*.bin"))
            if fs:
                return str(fs[0]), fs[0].stat().st_size / 1e6
    d = os.environ.get("PHONE_MODEL_DIR")
    if ad.id.startswith("allosaurus-np") and d:
        f = Path(d) / "allosaurus_uni2005.npz"
        return str(f), f.stat().st_size / 1e6
    d = os.environ.get("ASR_MODEL_DIR")
    if ad.id == "zipformer-ko" and d:
        f = Path(d) / "encoder-epoch-99-avg-1.int8.onnx"
        if f.exists():
            return str(f), f.stat().st_size / 1e6
    return None


def main(argv: list[str]) -> int:
    from phonetic import recognizers
    from phonetic.normalize import normalize
    from phonetic.preprocess import load

    wav = argv[0] if argv else None
    if wav is None:
        d = os.environ.get("ASR_MODEL_DIR", "")
        cand = Path(d) / "test_wavs" / "0.wav"
        wav = str(cand) if cand.exists() else None
    if wav is None:
        print("음성 파일을 주세요: python -m phonetic.selfcheck 내녹음.wav")
        return 2
    clip = load(Path(wav).read_bytes(), wav)
    print(f"음성: {wav} ({clip.duration:.2f}초, 원본 {clip.original_sample_rate}Hz)\n")
    ok_any = False
    for mid in recognizers.enabled_ids():
        try:
            ad = recognizers.get(mid)
        except Exception as e:  # noqa: BLE001
            print(f"✗ {mid:16s} 불러오지 못함 — {e}")
            continue
        w = _weights(ad)
        t = time.perf_counter()
        try:
            raw = ad.recognize(clip)
        except Exception as e:  # noqa: BLE001
            print(f"✗ {mid:16s} 추론 실패 — {type(e).__name__}: {e}")
            continue
        dt = time.perf_counter() - t
        n = normalize(raw)
        real = w is not None and w[1] > 1.0 and len(raw.tokens) > 0
        ok_any |= real
        mark = "✓" if real else "?"
        wtxt = f"{Path(w[0]).name} {w[1]:.0f}MB" if w else "가중치 파일 확인 못함"
        print(f"{mark} {mid:16s} {dt:5.2f}s · {wtxt} · 토큰 {len(raw.tokens)}개")
        print(f"    원본: {raw.text[:90]}")
        print(f"    한글 추정: {n['hangulEstimate']['text'][:60]}")
    print("\n✓ = 실제 가중치 파일(1MB 이상)로 추론해 토큰이 나옴 · ? = 추론은 됐지만 가중치 파일을 확인하지 못함")
    return 0 if ok_any else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
