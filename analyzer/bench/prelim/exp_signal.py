import sys, json, numpy as np, soundfile as sf, warnings, tempfile, os, subprocess
warnings.filterwarnings("ignore")
sys.path.insert(0,"/home/claude/suhyunle/speech_therapy/analyzer")
res={}
# 1) 브라우저 boxcar 다운샘플 주파수 응답 (48k→16k, ratio 3)
ratio=3; fs=48000
for f in (1000,2000,4000,5000,6000,7000,7500):
    w=2*np.pi*f/fs; H=abs(np.sum(np.exp(-1j*w*np.arange(ratio)))/ratio)
    res.setdefault("boxcar_48k_to_16k_dB",{})[f]=round(20*np.log10(H),2)
# 앨리어싱: 9~16kHz 성분이 접혀 들어오는 양 (16k Nyquist=8k)
for f in (9000,10000,12000):
    w=2*np.pi*f/fs; H=abs(np.sum(np.exp(-1j*w*np.arange(ratio)))/ratio)
    res.setdefault("boxcar_alias_passthrough_dB",{})[f]=round(20*np.log10(H),2)
# 44.1k → 16k (비정수 비율)
ratio2=44100/16000; fs2=44100
for f in (4000,6000,7500):
    n=int(np.ceil(ratio2)); w=2*np.pi*f/fs2; H=abs(np.sum(np.exp(-1j*w*np.arange(n)))/n)
    res.setdefault("boxcar_44k_to_16k_dB_approx",{})[f]=round(20*np.log10(H),2)
# 2) 실제 한국어 음성에서 ㅅ류(고역 중심) 프레임의 4kHz 이상 에너지 비율
W="/home/claude/ext/sherpa-onnx-zipformer-korean-2024-06-24/test_wavs"
fr=[]
for i in range(4):
    x,sr=sf.read(f"{W}/{i}.wav",dtype="float64")
    L=400;H=160
    for s in range(0,len(x)-L,H):
        seg=x[s:s+L]*np.hanning(L); P=np.abs(np.fft.rfft(seg))**2; f=np.fft.rfftfreq(L,1/sr)
        tot=P.sum()
        if tot<1e-6: continue
        cen=(P*f).sum()/tot
        if cen>3500 and 10*np.log10(tot)> -20: fr.append(P[f>=3800].sum()/tot)
res["sibilant_like_frames"]=len(fr)
res["sibilant_energy_above_3_8kHz_median"]=round(float(np.median(fr)),3) if fr else None
# 3) 기존 numpy 포팅 vs 원본 allosaurus (kor)
from allosaurus.app import read_recognizer
allo=read_recognizer("uni2005")
import shutil, glob
mdir="/usr/local/lib/python3.13/site-packages/allosaurus/pretrained/uni2005"
tmp="/home/claude/bench/uni2005copy"; shutil.rmtree(tmp,ignore_errors=True); shutil.copytree(mdir,tmp)
subprocess.run([sys.executable,"/home/claude/suhyunle/speech_therapy/analyzer/scripts/convert_allosaurus.py",tmp],check=True,capture_output=True)
os.environ["PHONE_MODEL_DIR"]=tmp
from malang_analyzer import phones as ph
m=ph.PhoneModel(tmp)
reg=[]
for i in range(4):
    x,_=sf.read(f"{W}/{i}.wav",dtype="float32")
    orig=allo.recognize(f"{W}/{i}.wav","kor").split()
    port=[p for p,_ in m.greedy(m.korean_logprobs(x))]
    reg.append({"wav":i,"orig_len":len(orig),"port_len":len(port),"identical":orig==port,"orig":" ".join(orig[:12]),"port":" ".join(port[:12])})
res["numpy_port_regression"]=reg
json.dump(res,open("signal.json","w"),ensure_ascii=False,indent=1); print(json.dumps(res,ensure_ascii=False,indent=1))
