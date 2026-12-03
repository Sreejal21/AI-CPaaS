"""Speech-to-text with faster-whisper."""
from __future__ import annotations

from src.audio.utils import to_float32

DOMAIN_PROMPT = ("Real estate phone call in India. Noida, Gurgaon, Gurugram, Greater Noida, Delhi NCR, "
                 "Lucknow, 3BHK, 4BHK, villa, plot, apartment, penthouse, crore, lakh, budget, possession.")


_HALLUCINATIONS = {"you", "thank you", "thank you.", "thanks", "thanks for watching", "thank you for watching",
                   "bye", "bye.", "okay", "ok", "uh", "um", "hmm", "mm", "the", "so", "yeah", "."}


def _is_junk(text: str) -> bool:
    t = text.strip().lower().strip(" .!?,")
    return (not t) or t in _HALLUCINATIONS or len(t) < 2 or t in DOMAIN_PROMPT.lower()


class Transcriber:
    def __init__(self, model: str, language: str | None, device: str = "cpu", compute_type: str = "int8"):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(model, device=device, compute_type=compute_type)
        self.language = language
        self.last_raw = ""

    def warmup(self) -> None:
        self.transcribe(b"\x00\x00" * 8000, 8000)

    def transcribe(self, pcm: bytes, rate: int = 8000) -> str:
        """Fast path for live turns (greedy decoding)."""
        audio = to_float32(pcm, rate)
        segments, _ = self.model.transcribe(
            audio, language=self.language, beam_size=1, vad_filter=False,
            condition_on_previous_text=False, no_speech_threshold=0.7, temperature=0.0,initial_prompt=DOMAIN_PROMPT)
        # drop segments Whisper itself is unsure about (typical of noise-induced hallucinations)
        segs = list(segments)
        self.last_raw = " ".join(s.text.strip() for s in segs).strip()   # for debugging
        parts = [s.text.strip() for s in segs
                 if s.no_speech_prob < 0.7 and s.avg_logprob > -1.6 and s.compression_ratio < 2.6]
        text = " ".join(p for p in parts if p).strip()
        return "" if _is_junk(text) else text

    def transcribe_segments(self, pcm: bytes, rate: int = 8000) -> list[tuple[float, float, str]]:
        """Accurate path for post-call MoM: returns (start_s, end_s, text)."""
        audio = to_float32(pcm, rate)
        segments, _ = self.model.transcribe(
            audio, language=self.language, beam_size=5, vad_filter=True,
            condition_on_previous_text=False, initial_prompt=DOMAIN_PROMPT)
        return [(s.start, s.end, s.text.strip()) for s in segments
                if s.text.strip() and s.no_speech_prob < 0.7]
