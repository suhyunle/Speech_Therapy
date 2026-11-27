import sys, json, numpy as np, soundfile as sf, tempfile, os, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0,"/home/claude/suhyunle/speech_therapy/analyzer")
from allosaurus.app import read_recognizer
import sherpa_onnx
from malang_analyzer.pronounce import standard_pronunciation, phonemes
W="/home/claude/ext/sherpa-onnx-zipformer-korean-2024-06-24"
REF=dict(l.split(" ",1) for l in open(W+"/test_wavs/trans.txt").read().strip().splitlines())
allo=read_recognizer("uni2005"); d=W+"/"
asr=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d+"encoder-epoch-99-avg-1.int8.onnx",decoder=d+"decoder-epoch-99-avg-1.int8.onnx",joiner=d+"joiner-epoch-99-avg-1.int8.onnx",tokens=d+"tokens.txt",num_threads=2,decoding_method="greedy_search")
def zf(x):
    s=asr.create_stream(); s.accept_waveform(16000,x.astype(np.float32)); asr.decode_stream(s); return s.result.text
def al(x,lang="kor"):
    f=tempfile.mktemp(suffix=".wav"); sf.write(f,x,16000); r=allo.recognize(f,lang); os.remove(f); return r
def ed(a,b):
    dp=list(range(len(b)+1))
    for i in range(1,len(a)+1):
        prev,dp[0]=dp[0],i
        for j in range(1,len(b)+1):
            cur=dp[j]; dp[j]=min(dp[j]+1,dp[j-1]+1,prev+(a[i-1]!=b[j-1])); prev=cur
    return dp[-1]
# 표준발음 자모 → 거친 IPA (공통 축약 목록) — 근사 비교용
ON={"ㄱ":"k","ㄲ":"k","ㅋ":"k","ㄷ":"t","ㄸ":"t","ㅌ":"t","ㅂ":"p","ㅃ":"p","ㅍ":"p","ㅈ":"c","ㅉ":"c","ㅊ":"c","ㅅ":"s","ㅆ":"s","ㅎ":"h","ㄴ":"n","ㅁ":"m","ㄹ":"l","ㅇ":"ŋ"}
VO={"ㅏ":["a"],"ㅓ":["ʌ"],"ㅗ":["o"],"ㅜ":["u"],"ㅡ":["ɯ"],"ㅣ":["i"],"ㅔ":["e"],"ㅐ":["e"],"ㅑ":["j","a"],"ㅕ":["j","ʌ"],"ㅛ":["j","o"],"ㅠ":["j","u"],"ㅖ":["j","e"],"ㅒ":["j","e"],"ㅘ":["w","a"],"ㅝ":["w","ʌ"],"ㅙ":["w","e"],"ㅞ":["w","e"],"ㅚ":["w","e"],"ㅟ":["w","i"],"ㅢ":["ɯ","i"]}
def ref_coarse(text):
    out=[]
    for p in phonemes(standard_pronunciation(text)):
        if p.pos=="vowel": out+=VO[p.symbol]
        elif p.symbol in ON: out.append(ON[p.symbol])
    return out
IPA={"k":"k","kʰ":"k","kˀ":"k","g":"k","t":"t","tʰ":"t","tˀ":"t","t̪":"t","t̪ʰ":"t","t̪ˀ":"t","t̠":"t","d":"t","p":"p","pʰ":"p","pˀ":"p","b":"p","s":"s","sʰ":"s","sˀ":"s","s̪":"s","s̪ˀ":"s","ɕ":"s","ɕʰ":"c","ʃ":"s","ʃʰ":"c","ʃˀ":"c","h":"h","n":"n","n̪":"n","m":"m","l":"l","lː":"l","ɾ":"l","ŋ":"ŋ","a":"a","aː":"a","ɐ":"a","ʌ":"ʌ","əː":"ʌ","ɤ":"ʌ","ɤː":"ʌ","ɤ̞":"ʌ","o":"o","oː":"o","u":"u","uː":"u","ɯ":"ɯ","ɯː":"ɯ","ɨ":"ɯ","ɘː":"ɯ","i":"i","iː":"i","ɪ":"i","e":"e","eː":"e","e̞":"e","ɛ":"e","ɛː":"e","ɛ̝":"e","æ":"e","æː":"e","ø":"e","y":"i","j":"j","w":"w","ʔ":None}
def allo_coarse(s): return [IPA.get(t,"?") for t in s.split() if IPA.get(t,"?") is not None]
def zf_coarse(t): 
    t="".join(ch for ch in t if "가"<=ch<="힣")
    return ref_coarse(t)
res={"normal_speech_proxy":[],"noise":[],"fabrication":{}}
rng=np.random.default_rng(0)
for i in range(4):
    x,_=sf.read(f"{W}/test_wavs/{i}.wav",dtype="float32")
    ref=ref_coarse(REF[f"{i}.wav"])
    a=allo_coarse(al(x)); z=zf_coarse(zf(x))
    res["normal_speech_proxy"].append({"wav":i,"refLen":len(ref),"allo_per":round(ed(ref,a)/len(ref),3),"zf_per":round(ed(ref,z)/len(ref),3)})
    ca, cz = al(x).split(), zf(x)
    for snr in (20,10,5):
        n=rng.standard_normal(len(x)).astype(np.float32); p=np.mean(x**2)
        y=x+n*np.sqrt(p/10**(snr/10)/np.mean(n**2))
        ya=al(y).split(); yz=zf(y)
        res["noise"].append({"wav":i,"snr":snr,"allo_change":round(ed(ca,ya)/len(ca),3),"zf_char_change":round(ed(list(cz),list(yz))/len(cz),3),"zf_text":yz})
sr=16000; t=np.arange(sr*2)/sr
tests={"silence":np.zeros(sr*2,np.float32),"white_noise_-30dB":(rng.standard_normal(sr*2)*0.03).astype(np.float32),"hum_120Hz":(0.1*np.sin(2*np.pi*120*t)).astype(np.float32),"hiss_band_4-8k":None}
from numpy.fft import rfft, irfft
wn=rng.standard_normal(sr*2); F=rfft(wn); f=np.fft.rfftfreq(len(wn),1/sr); F[(f<4000)]=0; tests["hiss_band_4-8k"]=(irfft(F)/np.abs(irfft(F)).max()*0.2).astype(np.float32)
for k,v in tests.items():
    res["fabrication"][k]={"allo_kor":al(v),"allo_full":al(v,"ipa"),"zipformer":zf(v)}
json.dump(res,open("more.json","w"),ensure_ascii=False,indent=1); print(json.dumps(res,ensure_ascii=False,indent=1))
