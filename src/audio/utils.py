"""Small PCM helpers (16-bit mono little-endian)."""
from __future__ import annotations

import numpy as np


def resample(pcm: bytes, src: int, dst: int) -> bytes:
    """Resample int16 PCM from `src` Hz to `dst` Hz (light anti-alias for downsampling)."""
    if src == dst or not pcm:
        return pcm
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    if dst < src:
        k = max(1, int(round(src / dst)))
        if k > 1:
            x = np.convolve(x, np.ones(k, dtype=np.float32) / k, mode="same")
    n = max(1, int(len(x) * dst / src))
    idx = np.linspace(0, len(x) - 1, n)
    y = np.interp(idx, np.arange(len(x)), x)
    return np.clip(y, -32768, 32767).astype(np.int16).tobytes()


def to_float32(pcm: bytes, src: int, dst: int = 16000) -> np.ndarray:
    """int16 PCM bytes -> float32 [-1, 1] at `dst` Hz (what Whisper expects)."""
    pcm = resample(pcm, src, dst)
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
