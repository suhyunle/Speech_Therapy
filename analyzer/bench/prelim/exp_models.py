import time, json, sys, os, numpy as np, soundfile as sf, resource
from allosaurus.app import read_recognizer
import sherpa_onnx
W="/home/claude/ext/sherpa-onnx-zipformer-korean-2024-06-24"
wavs=[f"{W}/test_wavs/{i}.wav" for i in range(4)]
out={}
t=time.time(); allo=read_recognizer("uni2005"); out["allo_load_s"]=time.time()-t
d=W+"/"
asr=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d+"encoder-epoch-99-avg-1.int8.onnx",decoder=d+"decoder-epoch-99-avg-1.int8.onnx",joiner=d+"joiner-epoch-99-avg-1.int8.onnx",tokens=d+"tokens.txt",num_threads=2,decoding_method="greedy_search")
def zf(x):
    s=asr.create_stream(); s.accept_waveform(16000,x); asr.decode_stream(s); return s.result.text
rows=[]
for w in wavs:
    x,sr=sf.read(w,dtype="float32"); dur=len(x)/sr
    r={"wav":os.path.basename(w),"dur":round(dur,2),"sr":sr}
    t=time.time(); r["zipformer"]=zf(x); r["zf_rtf"]=round((time.time()-t)/dur,3)
    t=time.time(); r["allo_kor"]=allo.recognize(w,"kor"); r["allo_kor_rtf"]=round((time.time()-t)/dur,3)
    r["allo_full"]=allo.recognize(w)
    r["allo_ts"]=allo.recognize(w,"kor",timestamp=True).splitlines()[:6]
    r["allo_top3"]=allo.recognize(w,"kor",topk=3).split(" | ")[:4]
    rows.append(r)
out["rows"]=rows
out["maxrss_mb"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
json.dump(out,open("models.json","w"),ensure_ascii=False,indent=1)
print(json.dumps(out,ensure_ascii=False,indent=1))
