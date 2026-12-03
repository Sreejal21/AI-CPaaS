"""Isolated test: mic -> VAD -> Whisper. No server, no Gemini.   python scripts/test_listen.py"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np, sounddevice as sd
from src.audio.utils import resample
from src.audio.vad import VAD
from src.config import settings as cfg

dev = sd.default.device[0]; info = sd.query_devices(dev); rate = int(info["default_samplerate"])
print(f"Using mic: {info['name']}  ({rate} Hz)")
print("Loading Whisper (first time downloads ~150 MB, please wait)...")
from src.stt.transcriber import Transcriber
stt = Transcriber(cfg.whisper_model, cfg.whisper_language, cfg.whisper_device, cfg.whisper_compute)
input("\nPress Enter, then SPEAK a full sentence for 5 seconds: ")
d = sd.rec(int(rate * 5), samplerate=rate, channels=1, dtype="int16"); sd.wait()
pcm = resample(d.tobytes(), rate, 8000)
x = np.frombuffer(pcm, np.int16).astype(np.float32)
lv = [float(np.sqrt(np.mean(x[i:i+160] ** 2))) for i in range(0, len(x) - 160, 160)]
print(f"\n1) MIC LEVEL: median {np.median(lv):.0f}, loudest {max(lv):.0f}   (speech should reach 300+)")
vad = VAD(8000, cfg.vad_aggressiveness)
n = sum(vad.is_speech(pcm[i:i + 320]) for i in range(0, len(pcm) - 320, 320))
print(f"2) VAD: {n} of {len(pcm)//320} frames detected as speech   (want 30+)")
t = time.time(); text = stt.transcribe(pcm, 8000)
print(f"3) WHISPER ({time.time()-t:.1f}s): {text!r}   raw: {stt.last_raw!r}")
if max(lv) < 150: print("\n=> MIC TOO QUIET / WRONG MIC. Raise Windows input volume or pick another mic (Settings > Sound > Input).")
elif n < 15: print("\n=> VAD not detecting speech. Set VAD_AGGRESSIVENESS=1 and MIN_SPEECH_RMS=60 in .env")
elif not text: print("\n=> Whisper returned nothing. Try WHISPER_MODEL=small.en in .env")
else: print("\n=> LISTENING WORKS. Problem is elsewhere (paste server console output).")
