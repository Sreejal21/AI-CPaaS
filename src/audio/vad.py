"""Voice-activity detection. Uses WebRTC VAD; falls back to an energy gate if not installed."""
from __future__ import annotations

import numpy as np


class VAD:
    def __init__(self, rate: int = 8000, aggressiveness: int = 2, energy_threshold: float = 500.0,
                 energy_floor: float = 100.0):
        self.rate = rate
        self.energy_threshold = energy_threshold   # used only when webrtcvad is unavailable
        self.energy_floor = energy_floor           # webrtc 'speech' must also be at least this loud
        try:
            import webrtcvad  # type: ignore
            self._vad = webrtcvad.Vad(aggressiveness)
        except Exception:  # not installed / unsupported
            self._vad = None

    def is_speech(self, frame: bytes) -> bool:
        """`frame` must be exactly 10/20/30 ms of 16-bit mono PCM."""
        x = np.frombuffer(frame, dtype=np.int16).astype(np.float32)
        rms = float(np.sqrt(np.mean(x * x))) if x.size else 0.0
        if self._vad is not None:
            try:
                return rms > self.energy_floor and self._vad.is_speech(frame, self.rate)
            except Exception:
                pass
        return rms > self.energy_threshold
