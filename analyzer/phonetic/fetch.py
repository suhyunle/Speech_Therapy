"""모델 내려받기 (사용자 PC·서버에서). Hugging Face 에 접속할 수 있어야 한다.

python -m phonetic.fetch zipa            # ZIPA-CR small(CC BY 4.0) ONNX → $MODELS_DIR/zipa, 경로 출력
python -m phonetic.fetch slplab w2v2     # transformers 캐시에 미리 받기 (torch 필요)

받은 ONNX 경로는 $MODELS_DIR/zipa/MODEL_PATH 에 적어 두고, API 가 시작할 때 읽는다.
`ns` 모델(CC BY-NC-SA)은 받지 않는다 (상업 서비스 후보 아님, PLAN §3.5).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ZIPA_REPOS = [r.strip() for r in os.environ.get("ZIPA_REPOS", "anyspeech/zipa-small-crctc-500k,anyspeech/zipa-small-crctc-300k").split(",")]
MODELS_DIR = Path(os.environ.get("MODELS_DIR", "/models"))


def fetch_zipa() -> str:
    from huggingface_hub import snapshot_download

    last = None
    for repo in ZIPA_REPOS:
        if "-ns-" in repo:
            continue
        try:
            d = Path(snapshot_download(repo, allow_patterns=["*.onnx", "*.txt", "*.json", "README*"], local_dir=MODELS_DIR / "zipa" / repo.split("/")[-1]))
        except Exception as e:  # noqa: BLE001
            last = e
            continue
        onnx = sorted(d.rglob("*.onnx"))
        # CTC 단일 파일 우선: int8 → fp16 → fp32 (encoder-/decoder- 로 시작하는 트랜스듀서 조각은 제외)
        ctc = [p for p in onnx if not p.name.startswith(("encoder", "decoder", "joiner"))]
        for pref in (".int8.onnx", ".fp16.onnx", ".onnx"):
            hit = [p for p in ctc if p.name.endswith(pref)]
            if hit:
                path = str(hit[0])
                (MODELS_DIR / "zipa").mkdir(parents=True, exist_ok=True)
                (MODELS_DIR / "zipa" / "MODEL_PATH").write_text(path)
                return path
        last = RuntimeError(f"{repo} 에 CTC ONNX 가 없음: {[p.name for p in onnx]}")
    raise SystemExit(f"ZIPA 를 받지 못함: {last}")


def fetch_hf(repo: str) -> None:
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC

    Wav2Vec2FeatureExtractor.from_pretrained(repo)
    Wav2Vec2ForCTC.from_pretrained(repo)
    from huggingface_hub import hf_hub_download

    hf_hub_download(repo, "vocab.json")


def zipa_path() -> str | None:
    if os.environ.get("ZIPA_MODEL"):
        return os.environ["ZIPA_MODEL"]
    f = MODELS_DIR / "zipa" / "MODEL_PATH"
    return f.read_text().strip() if f.exists() else None


if __name__ == "__main__":
    for what in sys.argv[1:] or ["zipa"]:
        if what == "zipa":
            print(fetch_zipa())
        elif what == "slplab":
            fetch_hf("slplab/wav2vec2-XLSR-300m_KoreanPhonene_spoken_by_foreigners")
        elif what == "w2v2":
            fetch_hf("facebook/wav2vec2-xlsr-53-espeak-cv-ft")
