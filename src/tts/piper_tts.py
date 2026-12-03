"""Text-to-speech with Piper (runs locally, fast on CPU)."""
from __future__ import annotations

from pathlib import Path

from src.audio.utils import resample


class PiperTTS:
    def __init__(self, model_path: Path, out_rate: int = 8000):
        from piper import PiperVoice
        model_path = Path(model_path)
        if not model_path.exists():
            raise FileNotFoundError(
                f"Piper voice not found at {model_path}. Run: python scripts/download_models.py")
        self.voice = PiperVoice.load(str(model_path), config_path=str(model_path) + ".json")
        self.in_rate = self.voice.config.sample_rate
        self.out_rate = out_rate
        self._cache: dict[str, bytes] = {}

    def synthesize(self, text: str) -> bytes:
        """Return 16-bit mono PCM at the telephony rate."""
        if text in self._cache:
            return self._cache[text]
        if hasattr(self.voice, "synthesize_stream_raw"):      # piper-tts 1.2.x
            raw = b"".join(self.voice.synthesize_stream_raw(text))
        else:                                                 # piper-tts >= 1.3
            raw = b"".join(c.audio_int16_bytes for c in self.voice.synthesize(text))
        pcm = resample(raw, self.in_rate, self.out_rate)
        if len(text) < 200:
            self._cache[text] = pcm
        return pcm
