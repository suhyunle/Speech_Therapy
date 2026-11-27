"""실제 가중치 없이 Adapter 연결 부분만 시험한다 (가짜 모델: 무작위 가중치).
정확도와는 무관 — 입력 형식·출력 해석·기호 매핑이 맞는지 본다. torch 가 없으면 건너뛴다."""
from __future__ import annotations

import json

import numpy as np
import pytest

from phonetic.schemas import AudioClip

torch = pytest.importorskip("torch")


def _clip(sec=1.0):
    rng = np.random.default_rng(0)
    return AudioClip((rng.standard_normal(int(16000 * sec)) * 0.05).astype(np.float32), 16000, 16000, 1, "wav")


def test_zipa_adapter_with_fake_onnx(tmp_path):
    pytest.importorskip("onnx")
    from phonetic.recognizers.adapters import ZipaOnnx

    class Fake(torch.nn.Module):
        def forward(self, x, x_lens):
            # (1, T, 80) → (1, T//4, 127): 4프레임마다 하나, 'a'(4) 와 blank(0) 가 번갈아 크게
            t = x.shape[1] // 4
            z = torch.zeros(1, t, 127) + x[:, : t * 4 : 4, :1] * 0
            idx = torch.arange(t) % 2
            z[0, :, 0] = (idx == 0).float() * 10
            z[0, :, 4] = (idx == 1).float() * 10
            return torch.log_softmax(z, -1), x_lens // 4

    p = tmp_path / "zipa.onnx"
    torch.onnx.export(Fake(), (torch.zeros(1, 100, 80), torch.tensor([100])), str(p), input_names=["x", "x_lens"],
                      output_names=["log_probs", "lens"], dynamic_axes={"x": {1: "T"}, "log_probs": {1: "t"}}, dynamo=False)
    ad = ZipaOnnx(str(p))
    raw = ad.recognize(_clip())
    assert raw.model.id == "zipa-cr-small" and raw.model.license == "CC BY 4.0"
    assert raw.tokens and {t.symbol for t in raw.tokens} == {"a"}
    assert raw.tokens[0].score is not None and raw.tokens[0].candidates[0].symbol == "a"


def test_wav2vec2_adapter_with_tiny_random_model(tmp_path):
    pytest.importorskip("transformers")
    from transformers import Wav2Vec2Config, Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC

    from phonetic.normalize import normalize
    from phonetic.recognizers.adapters import Wav2Vec2Ctc

    # slplab 과 같은 형식의 vocab: 첫가끝·호환 자모 섞임 + <pad> <unk> |
    toks = list("ᄀᄉᄐ") + list("ᅡᅩ") + list("ᆫ") + list("ㄱㅅㅏ") + ["<pad>", "<unk>", "|"]
    vocab = {t: i for i, t in enumerate(toks)}
    (tmp_path / "vocab.json").write_text(json.dumps(vocab, ensure_ascii=False), encoding="utf-8")
    cfg = Wav2Vec2Config(vocab_size=len(toks), hidden_size=32, num_hidden_layers=1, num_attention_heads=2, intermediate_size=37,
                         conv_dim=(32, 32), conv_stride=(5, 4), conv_kernel=(10, 8), num_conv_pos_embeddings=16,
                         num_conv_pos_embedding_groups=2, pad_token_id=vocab["<pad>"])
    torch.manual_seed(0)
    Wav2Vec2ForCTC(cfg).save_pretrained(tmp_path)
    Wav2Vec2FeatureExtractor(feature_size=1, sampling_rate=16000).save_pretrained(tmp_path)
    ad = Wav2Vec2Ctc(str(tmp_path), "slplab-ko", "jamo", None)
    raw = ad.recognize(_clip())
    assert all(t.symbol in toks and t.symbol not in ("<pad>", "<unk>", "|") for t in raw.tokens)
    n = normalize(raw)  # 자모 모델 경로가 끝까지 도는지
    assert "hangulEstimate" in n
