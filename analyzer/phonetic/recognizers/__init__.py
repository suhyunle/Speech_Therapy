"""모델 목록. 쓸 수 없는 모델은 이유와 함께 'unavailable' 로 보여 준다(조용히 빼지 않음)."""
from __future__ import annotations

import os
import threading
import time
from typing import Callable

from .base import Adapter, Unavailable

_FACTORIES: dict[str, tuple[Callable[[], Adapter], dict]] = {}
_loaded: dict[str, Adapter] = {}
_errors: dict[str, str] = {}
_error_at: dict[str, float] = {}
_lock = threading.Lock()


def _register():
    from . import adapters as a

    _FACTORIES.update({
        "zipa-cr-small": (lambda: a.ZipaOnnx(), {"license": "CC BY 4.0", "status": "experimental", "outputUnit": "ipa"}),
        "slplab-ko": (a.slplab, {"license": None, "status": "experimental", "outputUnit": "jamo"}),
        "w2v2-espeak": (a.w2v2_espeak, {"license": "Apache-2.0", "status": "experimental", "outputUnit": "ipa"}),
        "allosaurus": (lambda: a.AllosaurusOriginal(), {"license": "GPL-3.0", "status": "experimental", "outputUnit": "ipa"}),
        "allosaurus-np": (lambda: a.AllosaurusNumpy(), {"license": "GPL-3.0", "status": "auxiliary", "outputUnit": "ipa"}),
        "zipformer-ko": (lambda: a.ZipformerBaseline(), {"license": None, "status": "baseline", "outputUnit": "spelling"}),
    })


def enabled_ids() -> list[str]:
    if not _FACTORIES:
        _register()
    env = os.environ.get("PHONETIC_MODELS")
    return [m.strip() for m in env.split(",") if m.strip()] if env else list(_FACTORIES)


def get(model_id: str) -> Adapter:
    if not _FACTORIES:
        _register()
    if model_id not in _FACTORIES:
        raise KeyError(model_id)
    with _lock:
        if model_id in _loaded:
            return _loaded[model_id]
        if model_id in _errors and time.time() - _error_at.get(model_id, 0) < 60:
            raise Unavailable(_errors[model_id])  # 1분 뒤 다시 시도 (모델을 늦게 받는 경우)
        try:
            _loaded[model_id] = _FACTORIES[model_id][0]()
            _errors.pop(model_id, None)
            return _loaded[model_id]
        except Unavailable as e:
            _errors[model_id] = str(e)
            _error_at[model_id] = time.time()
            raise


def describe() -> list[dict]:
    out = []
    for mid in enabled_ids():
        meta = dict(_FACTORIES[mid][1])
        try:
            ad = get(mid)
            inf = ad.info()
            out.append({"id": mid, "available": True, "version": inf.version, "license": inf.license, "status": meta["status"],
                        "outputUnit": inf.output_unit, "inventory": inf.inventory, "fullIpa": ad.supports_full_ipa, "notes": list(inf.notes)})
        except Unavailable as e:
            out.append({"id": mid, "available": False, "reason": str(e), **meta})
    return out


def default_ids() -> list[str]:
    env = os.environ.get("PHONETIC_DEFAULT_MODELS")
    if env:
        return [m.strip() for m in env.split(",") if m.strip()]
    avail = [d["id"] for d in describe() if d["available"]]
    # 같은 계열(allosaurus 원본·포팅)이 함께 투표하지 않게 하나만 넣는다
    pref = ["zipa-cr-small", "slplab-ko", "w2v2-espeak", "allosaurus-np"]
    phone = [m for m in pref if m in avail]
    return phone[:2] + (["zipformer-ko"] if "zipformer-ko" in avail else [])
