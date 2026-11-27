"""TTS 로 시험 음성 만들기 — ttsenv(sherpa-onnx 1.13) 로 실행.
python synth.py OUT_DIR TTS_MODEL_DIR
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf, sherpa_onnx
sys.path.insert(0, str(Path(__file__).parent))
from corpus import CARRIER, ITEMS

out, T = Path(sys.argv[1]), sys.argv[2].rstrip("/") + "/"
out.mkdir(parents=True, exist_ok=True)
tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
    vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=T + "ko_KO-kss_low.onnx", tokens=T + "tokens.txt", data_dir=T + "espeak-ng-data"), num_threads=2)))

def espeak_phones(text):
    p = subprocess.run(["espeak-ng", "--path=" + T, "-v", "ko", "-q", "--ipa", "--sep= "], input=text, capture_output=True, text=True)
    return p.stdout.replace("ˈ", "").replace("ˌ", "").split()

manifest = []
for n, (target, spoken, kind) in enumerate(ITEMS):
    for speed in (1.0, 0.85):
        a = tts.generate(f"{CARRIER} {spoken}.", sid=0, speed=speed)
        x = np.asarray(a.samples, np.float32)
        x = x / max(1e-6, np.abs(x).max()) * 0.5
        pad = np.zeros(int(0.3 * a.sample_rate), np.float32)
        name = f"{n:03d}_{kind}_{spoken}_{speed}.wav"
        sf.write(out / name, np.concatenate([pad, x, pad]), a.sample_rate)
        manifest.append({"file": name, "target": target, "spoken": spoken, "type": kind, "speed": speed,
                         "carrier": CARRIER, "carrierIpa": espeak_phones(CARRIER), "truthIpa": espeak_phones(f"{CARRIER} {spoken}"), "sampleRate": a.sample_rate})
json.dump(manifest, open(out / "manifest.json", "w"), ensure_ascii=False, indent=1)
print(len(manifest), "files")
