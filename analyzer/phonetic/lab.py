"""PC 에서 실험실 하나만 띄우기 (Docker·DB·로그인 없음).

    python -m phonetic.lab            # 모델 받기 + http://localhost:8001 (PC 브라우저 마이크 OK)
    python -m phonetic.lab --https    # + https://<PC IP>:8443 (휴대폰용, 자체 서명 인증서 → 경고 화면에서 '계속')
    python -m phonetic.lab --no-zipa  # ZIPA 받지 않기
    python -m phonetic.lab --slplab   # slplab·espeak Wav2Vec2 도 (pip install torch transformers 필요)

받는 모델 (처음 한 번, ../models 아래):
  - Zipformer 한국어 (GitHub, 기준선)        - Allosaurus uni2005 (GitHub, GPL-3.0)
  - ZIPA-CR small ONNX (Hugging Face, CC BY 4.0)
녹음은 저장하지 않는다(메모리에만, 최근 64개 인식 결과).
"""
from __future__ import annotations

import argparse
import ipaddress
import os
import socket
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = Path(os.environ.get("MODELS_DIR", ROOT / "models"))
ZIPFORMER = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-zipformer-korean-2024-06-24.tar.bz2"
ALLOSAURUS = "https://github.com/xinjli/allosaurus/releases/download/v1.0/uni2005.tar.gz"


def _download_tar(url: str, dest: Path, mode: str) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    tmp = dest / ("_dl" + (".tar.bz2" if mode == "r:bz2" else ".tar.gz"))
    print(f"  받는 중: {url}")
    urllib.request.urlretrieve(url, tmp)
    with tarfile.open(tmp, mode) as t:
        t.extractall(dest, filter="data")
    tmp.unlink()


def ensure_models(zipa: bool, hf: bool) -> None:
    MODELS.mkdir(parents=True, exist_ok=True)
    zf = MODELS / "sherpa-onnx-zipformer-korean-2024-06-24"
    if not (zf / "tokens.txt").exists():
        print("[1/3] Zipformer 한국어 (기준선)")
        _download_tar(ZIPFORMER, MODELS, "r:bz2")
    os.environ.setdefault("ASR_MODEL_DIR", str(zf))
    al = MODELS / "allosaurus" / "uni2005"
    if not (al / "allosaurus_uni2005.npz").exists():
        print("[2/3] Allosaurus uni2005")
        if not (al / "model.pt").exists():
            _download_tar(ALLOSAURUS, MODELS / "allosaurus", "r:gz")
        subprocess.run([sys.executable, str(ROOT / "analyzer" / "scripts" / "convert_allosaurus.py"), str(al)], check=True)
    os.environ.setdefault("PHONE_MODEL_DIR", str(al))
    os.environ.setdefault("MODELS_DIR", str(MODELS))
    if zipa:
        print("[3/3] ZIPA-CR small (Hugging Face)")
        try:
            from phonetic.fetch import fetch_zipa

            print("  →", fetch_zipa())
        except BaseException as e:  # noqa: BLE001 — SystemExit 포함: 실패해도 다른 모델로 시작
            print(f"  ZIPA 를 받지 못함 ({e}) — 다른 모델로 시작합니다")
    if hf:
        from phonetic.fetch import fetch_hf

        for repo in ("slplab/wav2vec2-XLSR-300m_KoreanPhonene_spoken_by_foreigners", "facebook/wav2vec2-xlsr-53-espeak-cv-ft"):
            try:
                print("  받는 중:", repo)
                fetch_hf(repo)
            except Exception as e:  # noqa: BLE001
                print(f"  {repo} 를 받지 못함: {e}")
    else:
        os.environ.setdefault("PHONETIC_MODELS", "zipa-cr-small,allosaurus-np,zipformer-ko")


def lan_ip() -> str | None:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def self_signed(dirp: Path, ip: str | None) -> tuple[str, str]:
    """휴대폰 마이크용 https 인증서(자체 서명). 브라우저 경고에서 '계속'을 눌러야 한다."""
    import datetime

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    dirp.mkdir(parents=True, exist_ok=True)
    key_p, crt_p = dirp / "lab.key", dirp / "lab.crt"
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "malang-lab")])
    alt = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    if ip:
        alt.append(x509.IPAddress(ipaddress.ip_address(ip)))
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=30)).add_extension(x509.SubjectAlternativeName(alt), critical=False)
            .sign(key, hashes.SHA256()))
    key_p.touch(mode=0o600, exist_ok=True)
    key_p.chmod(0o600)  # 개인 키는 나만 읽게
    key_p.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    crt_p.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return str(key_p), str(crt_p)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--https", action="store_true", help="휴대폰용 https (자체 서명)")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--no-zipa", action="store_true")
    ap.add_argument("--slplab", action="store_true", help="slplab·espeak Wav2Vec2 도 (torch·transformers 필요)")
    ap.add_argument("--lan", action="store_true", help="같은 네트워크의 다른 기기에서도 접속 허용 (로그인이 없으니 믿을 수 있는 와이파이에서만)")
    ap.add_argument("--check", action="store_true", help="모델 자체 점검만 하고 끝내기")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT / "analyzer"))
    ensure_models(not a.no_zipa, a.slplab)
    if a.check:
        from phonetic.selfcheck import main as check

        sys.exit(check([]))
    import uvicorn

    ip = lan_ip()
    if a.https:
        port = a.port or 8443
        key, crt = self_signed(MODELS / "lab-cert", ip)
        print(f"\n  PC:     https://localhost:{port}\n  휴대폰: https://{ip}:{port}  (같은 와이파이, 경고 화면에서 '고급 → 계속')")
        print("  주의: 이 주소는 로그인이 없어요. 같은 와이파이의 누구나 열 수 있으니 집·개인 핫스팟에서만 쓰고, 끝나면 Ctrl+C 로 꺼 주세요.\n")
        uvicorn.run("phonetic_api.main:app", host="0.0.0.0", port=port, ssl_keyfile=key, ssl_certfile=crt)
    else:
        port = a.port or 8001
        host = "0.0.0.0" if a.lan else "127.0.0.1"  # 기본은 이 PC 에서만 열린다
        print(f"\n  PC 브라우저에서 열기: http://localhost:{port}\n  (휴대폰은 --https 로 다시 실행)\n")
        uvicorn.run("phonetic_api.main:app", host=host, port=port)


if __name__ == "__main__":
    main()
