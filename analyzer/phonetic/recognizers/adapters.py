"""모델별 Adapter.

| id | 출력 | 실행 | 비고 |
|---|---|---|---|
| allosaurus-np   | IPA | numpy (기존 malang_analyzer.phones) | GPL-3.0. 8kHz. 원본의 allophone 층 대신 범용 음소 층을 잘라 씀 → 원본과 다를 수 있음 |
| allosaurus      | IPA | allosaurus 패키지(torch) | 설치돼 있을 때만 |
| zipa-cr-small   | IPA | onnxruntime + kaldi-native-fbank | CC BY 4.0. 가중치는 HF 에서 받음(ZIPA_MODEL) |
| slplab-ko       | 자모 | transformers(torch) | 라이선스 미표기 → 실험 전용 |
| w2v2-espeak     | IPA | transformers(torch) | Apache-2.0. eSpeak 라벨 |
| zipformer-ko    | 철자 | sherpa-onnx | 기준선(받아쓰기). 음소 모델이 아님 |
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from ..schemas import AudioClip, ModelInfo, RawRecognition, RawToken
from .base import Adapter, Unavailable, ctc_greedy, make_raw

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _logsoftmax(z: np.ndarray) -> np.ndarray:
    z = z.astype(np.float64)
    z = z - z.max(axis=1, keepdims=True)
    return z - np.log(np.exp(z).sum(axis=1, keepdims=True))


# ---------------- Allosaurus (numpy 포팅, 기존 코드 재사용) ----------------
class AllosaurusNumpy(Adapter):
    id = "allosaurus-np"
    supports_full_ipa = True

    def __init__(self, model_dir: str | None = None):
        from malang_analyzer import phones  # 기존 코드 재사용 (목표 단어와 무관한 부분만 씀)

        d = model_dir or os.environ.get("PHONE_MODEL_DIR", phones.MODEL_DIR)
        if not (Path(d) / "allosaurus_uni2005.npz").exists():
            raise Unavailable(f"Allosaurus npz 가 없음: {d} (scripts/convert_allosaurus.py 로 만든다)")
        self.m = phones.PhoneModel(d)
        self._features = phones.features

    def info(self) -> ModelInfo:
        return ModelInfo(self.id, "uni2005/numpy-port", "GPL-3.0", "uni2005 (kor=kore1280 subset)", "ipa", "ctc_greedy", False, 0.03,
                         ("8kHz 입력: 3.8kHz 위(ㅅ 바람 소리)는 보지 못함", "원본 allophone 층 대신 범용 음소 층 사용 → 원본 Allosaurus 와 출력이 다를 수 있음"))

    def _run(self, clip: AudioClip, mode: str, top_k: int) -> RawRecognition:
        z = self.m.logits(self._features(clip.samples))
        if mode == "full_ipa":
            units, lp, applied = self.m.units, _logsoftmax(z), "full_ipa"
        else:
            units, lp, applied = self.m.kor_units, _logsoftmax(z[:, self.m.kor_ids]), "korean"
        return make_raw(self.info(), ctc_greedy(lp, units, 0.03, top_k), applied)


# ---------------- Allosaurus 원본 패키지 (torch) ----------------
class AllosaurusOriginal(Adapter):
    id = "allosaurus"
    supports_full_ipa = True

    def __init__(self):
        try:
            from allosaurus.app import read_recognizer
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"allosaurus 패키지 없음: {e}") from e
        try:
            self.r = read_recognizer("uni2005")
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"uni2005 모델 없음: {e}") from e

    def info(self) -> ModelInfo:
        return ModelInfo(self.id, "uni2005/original", "GPL-3.0", "uni2005 + allophone(kor)", "ipa", "ctc_greedy", False, 0.03,
                         ("8kHz 입력", "timestamp 는 출력 프레임 위치(근사)이고 길이가 아님"))

    def _run(self, clip: AudioClip, mode: str, top_k: int) -> RawRecognition:
        import tempfile

        import soundfile as sf

        lang = "ipa" if mode == "full_ipa" else "kor"
        with tempfile.NamedTemporaryFile(suffix=".wav") as f:
            sf.write(f.name, clip.samples, clip.sample_rate)
            out = self.r.recognize(f.name, lang, topk=max(1, top_k), timestamp=True)
        toks: list[RawToken] = []
        from ..schemas import Candidate

        import re

        pat = re.compile(r"(\S+) \(([0-9.eE+-]+)\)")
        for line in out.strip().splitlines():
            parts = line.split(" ", 2)
            if len(parts) < 3:
                continue
            start = float(parts[0])
            found = [(m.group(1), float(m.group(2))) for m in pat.finditer(parts[2])]
            if not found:  # topk 없이 기호만 온 경우
                found = [(parts[2].strip(), float("nan"))]
            cands = [Candidate(sym, p) for sym, p in found if sym != "<blk>"][: max(1, top_k)]
            if not cands:
                continue
            top = cands[0]
            score = top.p if top.p == top.p else None
            second = cands[1].p if len(cands) > 1 else 0.0
            toks.append(RawToken(top.symbol, round(start, 3), None, score, (round(score - second, 4) if score is not None else None), tuple(cands)))
        return make_raw(self.info(), toks, "full_ipa" if lang == "ipa" else "korean", {"end": "allosaurus 는 구간 끝을 주지 않음"})


# ---------------- ZIPA-CR (ONNX) ----------------
class ZipaOnnx(Adapter):
    id = "zipa-cr-small"

    def __init__(self, model_path: str | None = None, tokens_path: str | None = None):
        from ..fetch import zipa_path

        mp = model_path or zipa_path() or ""
        if not mp or not Path(mp).exists():
            raise Unavailable("ZIPA ONNX 가 없음: ZIPA_MODEL=…/model.int8.onnx (python -m phonetic.fetch zipa 로 받는다)")
        try:
            import kaldi_native_fbank as knf
            import onnxruntime as ort
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"onnxruntime/kaldi-native-fbank 없음: {e}") from e
        self.knf = knf
        so = ort.SessionOptions()
        so.intra_op_num_threads = int(os.environ.get("ASR_THREADS", "2"))
        self.sess = ort.InferenceSession(mp, so, providers=["CPUExecutionProvider"])
        self.model_path = mp
        tp = tokens_path or str(ASSETS / "zipa_tokens.txt")
        self.units = {}
        for line in Path(tp).read_text(encoding="utf-8").splitlines():
            if line.strip():
                tok, idx = line.rsplit(" ", 1)
                self.units[int(idx)] = tok
        self.unit_list = [self.units.get(i, "") for i in range(max(self.units) + 1)]

    def info(self) -> ModelInfo:
        return ModelInfo(self.id, Path(self.model_path).name, "CC BY 4.0", "ipa_simplified/127", "ipa", "ctc_greedy", False, 0.04,
                         ("경음(된소리) 전용 기호 없음 — ʼ 로 나오는지 확인 필요",))

    def fbank(self, x: np.ndarray) -> np.ndarray:
        o = self.knf.FbankOptions()
        o.frame_opts.dither = 0
        o.frame_opts.snip_edges = False
        o.frame_opts.samp_freq = 16000
        o.mel_opts.num_bins = 80
        o.mel_opts.low_freq = 20
        o.mel_opts.high_freq = -400
        fb = self.knf.OnlineFbank(o)
        fb.accept_waveform(16000, x.astype(np.float32).tolist())
        fb.input_finished()
        return np.stack([fb.get_frame(i) for i in range(fb.num_frames_ready)]).astype(np.float32)

    def _run(self, clip: AudioClip, mode: str, top_k: int) -> RawRecognition:
        pad = np.zeros(int(0.2 * 16000), np.float32)
        feat = self.fbank(np.concatenate([pad, clip.samples, pad]))
        out = self.sess.run(None, {"x": feat[None], "x_lens": np.array([len(feat)], np.int64)})[0][0]
        frame = 0.04 if len(out) <= len(feat) // 3 else 0.01 * len(feat) / max(1, len(out))
        toks = ctc_greedy(_logsoftmax(out), self.unit_list, frame, top_k, blank=0, offset_sec=-0.2)
        toks = [t for t in toks if t.symbol not in ("▁", "<sos/eos>", "<unk>")]
        return make_raw(self.info(), toks, "full_ipa")


# ---------------- Wav2Vec2 CTC (transformers) ----------------
class Wav2Vec2Ctc(Adapter):
    def __init__(self, repo_or_dir: str, model_id: str, output_unit: str, license_: str | None, notes: tuple[str, ...] = ()):
        try:
            import torch  # noqa: F401
            from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"torch/transformers 없음 (Docker 빌드 인자 WITH_HF_MODELS=1): {e}") from e
        self.id = model_id
        self._unit, self._lic, self._notes = output_unit, license_, notes
        try:
            self.fe = Wav2Vec2FeatureExtractor.from_pretrained(repo_or_dir)
            self.model = Wav2Vec2ForCTC.from_pretrained(repo_or_dir).eval()
            vocab_path = Path(repo_or_dir) / "vocab.json"
            if not vocab_path.exists():
                from huggingface_hub import hf_hub_download

                vocab_path = Path(hf_hub_download(repo_or_dir, "vocab.json"))
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"{repo_or_dir} 을 불러올 수 없음: {e}") from e
        vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
        if isinstance(next(iter(vocab.values())), dict):  # 다국어 tokenizer 형식 {lang: {tok: id}}
            vocab = next(iter(vocab.values()))
        inv = {v: k for k, v in vocab.items()}
        self.units = [inv.get(i, "") for i in range(self.model.config.vocab_size)]
        self.blank = self.model.config.pad_token_id if self.model.config.pad_token_id is not None else 0
        self.special = {t for t in ("<pad>", "<s>", "</s>", "<unk>", "|", "[PAD]", "[UNK]") if t in vocab}
        self.src = repo_or_dir

    def info(self) -> ModelInfo:
        return ModelInfo(self.id, self.src, self._lic, f"vocab{len(self.units)}", self._unit, "ctc_greedy", False, 0.02, self._notes)

    def _run(self, clip: AudioClip, mode: str, top_k: int) -> RawRecognition:
        import torch

        inp = self.fe(clip.samples, sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            logits = self.model(inp.input_values).logits[0].numpy()
        toks = ctc_greedy(_logsoftmax(logits), self.units, 0.02, top_k, blank=self.blank)
        toks = [t for t in toks if t.symbol not in self.special]
        return make_raw(self.info(), toks, "model_default")


def slplab() -> Wav2Vec2Ctc:
    return Wav2Vec2Ctc(os.environ.get("SLPLAB_MODEL", "slplab/wav2vec2-XLSR-300m_KoreanPhonene_spoken_by_foreigners"),
                       "slplab-ko", "jamo", None, ("라이선스 미표기 — 실험 전용", "학습: 영어 원어민의 한국어 발화"))


def w2v2_espeak() -> Wav2Vec2Ctc:
    return Wav2Vec2Ctc(os.environ.get("ESPEAK_W2V2_MODEL", "facebook/wav2vec2-xlsr-53-espeak-cv-ft"),
                       "w2v2-espeak", "ipa", "Apache-2.0", ("eSpeak 라벨(표준 발음 쪽 편향 가능)",))


# ---------------- 기준선: Zipformer 받아쓰기 ----------------
class ZipformerBaseline(Adapter):
    id = "zipformer-ko"

    def __init__(self):
        from malang_analyzer.recognizer import get_recognizer

        r = get_recognizer()
        if r is None:
            raise Unavailable("ASR_MODEL_DIR 에 Zipformer 한국어 모델이 없음")
        self.r = r

    def info(self) -> ModelInfo:
        return ModelInfo(self.id, self.r.name, None, "bpe5000", "spelling", "transducer_greedy", False, None,
                         ("받아쓰기 모델(기준선). 내부 언어모델 때문에 실제 단어 쪽으로 기움", "출력은 철자 → 자모로 쪼갠 것일 뿐 음소가 아님"))

    def _run(self, clip: AudioClip, mode: str, top_k: int) -> RawRecognition:
        from malang_analyzer.pronounce import decompose, is_hangul

        rec = self.r.recognize(clip.samples)
        toks: list[RawToken] = []
        # 철자 그대로 자모로 쪼갠다(표준발음 규칙을 적용하지 않는다 — 원본 보존). 받침은 종성 자모로 표시해 위치를 남긴다
        from ..normalize.ipa_map import COMPAT_JONG, JONGSEONG

        for ch in rec.text:
            if is_hangul(ch):
                on, vo, co = decompose(ch)
                if on != "ㅇ":
                    toks.append(RawToken(on, None, None, None, None, ()))
                toks.append(RawToken(vo, None, None, None, None, ()))
                if co:
                    toks.append(RawToken(JONGSEONG[COMPAT_JONG.index(co)], None, None, None, None, ()))
        r = make_raw(self.info(), toks, "spelling", {"score": "받아쓰기 모델은 음소별 확률을 주지 않음", "timestamps": "음절 단위만 있음"})
        return RawRecognition(r.model, r.tokens, rec.text, r.inventory_mode, 0.0, r.null_reasons)
