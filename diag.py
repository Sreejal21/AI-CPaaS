import asyncio
import numpy as np
import sounddevice as sd
from src.config import settings as cfg
from src.audio.utils import resample
from src.stt.transcriber import Transcriber
from src.llm.gemini_client import GeminiLLM

dev = sd.default.device[0]
rate = int(sd.query_devices(dev)["default_samplerate"])
print("1) MIC:", sd.query_devices(dev)["name"])
stt = Transcriber(cfg.whisper_model, cfg.whisper_language, cfg.whisper_device, cfg.whisper_compute)
input("Press Enter, then speak one full sentence (5 seconds): ")
d = sd.rec(int(rate * 5), samplerate=rate, channels=1, dtype="int16")
sd.wait()
pcm = resample(d.tobytes(), rate, 8000)
level = int(np.abs(np.frombuffer(pcm, np.int16).astype(float)).max())
print("   loudest sound level:", level, "(speech should be 1000+)")
text = stt.transcribe(pcm, 8000)
print("2) HEARD:", repr(text), "| raw:", repr(getattr(stt, "last_raw", "")))
if not text:
    raise SystemExit("STOP: your speech was not recognised")
print("   key found:", bool(cfg.gemini_api_key), "| model:", cfg.gemini_model)
llm = GeminiLLM(cfg.gemini_api_key, cfg.gemini_model)

async def go():
    out = ""
    async for t in llm.stream("You are a real estate agent. Reply in one short sentence.",
                              [{"role": "user", "text": text}]):
        out += t
    return out

try:
    print("3) GEMINI REPLY:", asyncio.run(go()))
except Exception as e:
    print("3) GEMINI FAILED:", repr(e))