"""Post-call Minutes of Meeting: audio file -> speaker-labelled transcript -> structured MoM (Gemini)."""
from __future__ import annotations

import asyncio
import sys
import time
import wave
from pathlib import Path

import numpy as np

from src import ui

MOM_PROMPT = """You are a meticulous sales secretary for a real estate company. Below is the transcript of a phone call
between an AI voice agent and a customer. Write the Minutes of Meeting (MoM) as PLAIN TEXT (no markdown symbols).

Use EXACTLY this structure:

MINUTES OF MEETING - AI CALL SUMMARY
Call ID: {call_id} | Date: {started} | Direction: {direction} | Duration: {duration_s}s

1. PARTICIPANTS
2. SUMMARY (2-3 sentences)
3. KEY DISCUSSION POINTS (dash bullets)
4. CUSTOMER REQUIREMENTS IDENTIFIED
   Name:
   Current location:
   Preferred location:
   Property type:
   Configuration (BHK):
   Budget:
   Timeline / planned move:
   Other preferences:
5. PROPERTIES DISCUSSED
6. ACTION ITEMS FOR SALES TEAM (dash bullets: action, owner = Sales Team, priority)
7. LEAD QUALITY: Hot / Warm / Cold, with one-line reason

RULES: Use only facts stated in the transcript. Write "Not mentioned" for missing fields. Keep the customer's own
budget units (crore / lakh). If part of the audio was garbled, say "unclear" instead of guessing.

TRANSCRIPT:
{transcript}
"""


def load_wav(path: Path) -> tuple[np.ndarray, int]:
    """Return (samples shaped [n, channels] int16, sample_rate)."""
    with wave.open(str(path), "rb") as wf:
        ch, rate = wf.getnchannels(), wf.getframerate()
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return data.reshape(-1, ch), rate


def transcribe_call(stt, wav_path: Path, default_rate: int = 8000) -> str:
    audio, rate = load_wav(wav_path)
    labels = ["Customer", "Agent"] if audio.shape[1] == 2 else ["Speaker"]
    segs: list[tuple[float, str, str]] = []
    for i, label in enumerate(labels):
        track = np.ascontiguousarray(audio[:, i])
        if float(np.abs(track).max(initial=0)) < 200:        # silent channel
            continue
        for start, _end, text in stt.transcribe_segments(track.tobytes(), rate):
            segs.append((start, label, text))
    segs.sort(key=lambda x: x[0])
    return "\n".join(f"[{int(t // 60):02d}:{int(t % 60):02d}] {who}: {text}" for t, who, text in segs)


async def generate_mom(llm, stt, wav_path: Path, out_dir: Path, meta: dict | None = None,
                       rate: int = 8000) -> Path | None:
    meta = {"call_id": wav_path.stem, "direction": "unknown", "started": time.strftime("%Y-%m-%d %H:%M:%S"),
            "duration_s": "?", **(meta or {})}
    try:
        ui.event("MOM", "transcribing recording and generating minutes...")
        transcript = await asyncio.to_thread(transcribe_call, stt, Path(wav_path), rate)
        if not transcript.strip():
            ui.warn("MoM skipped: no speech found in recording")
            return None
        body = await llm.generate(MOM_PROMPT.format(transcript=transcript, **meta))
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"MoM_{meta['call_id']}.txt"
        out.write_text(body + "\n\n---- RAW TRANSCRIPT ----\n" + transcript + "\n", encoding="utf-8")
        ui.event("MOM", f"Minutes of Meeting saved -> {out}")
        return out
    except Exception as e:
        ui.error(f"MoM generation failed: {e!r}")
        return None


if __name__ == "__main__":      # python -m src.mom.generator path/to/call.wav
    from src.config import settings
    from src.llm.gemini_client import GeminiLLM
    from src.stt.transcriber import Transcriber
    if len(sys.argv) < 2:
        sys.exit("usage: python -m src.mom.generator <audio.wav>")
    _stt = Transcriber(settings.whisper_model, settings.whisper_language, settings.whisper_device,
                       settings.whisper_compute)
    _llm = GeminiLLM(settings.gemini_api_key, settings.gemini_model)
    print(asyncio.run(generate_mom(_llm, _stt, Path(sys.argv[1]), settings.mom_dir)))
