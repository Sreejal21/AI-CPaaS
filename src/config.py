"""Central configuration (read from environment / .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # dotenv is optional
    def load_dotenv(*_a, **_k):
        return False

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _e(name: str, default: str) -> str:
    return os.getenv(name, default)


def _path(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


@dataclass(frozen=True)
class Settings:
    # Gemini
    gemini_api_key: str = _e("GEMINI_API_KEY", "")
    gemini_model: str = _e("GEMINI_MODEL", "gemini-2.5-flash")
    # Business
    company_name: str = _e("COMPANY_NAME", "Skyline Estates")
    agent_name: str = _e("AGENT_NAME", "Aria")
    luxury_agent_name: str = _e("LUXURY_AGENT_NAME", "Vikram")
    luxury_budget_cr: float = float(_e("LUXURY_BUDGET_CR", "5"))
    # Network (Asterisk AudioSocket)
    host: str = _e("HOST", "0.0.0.0")
    inbound_port: int = int(_e("INBOUND_PORT", "4040"))
    outbound_port: int = int(_e("OUTBOUND_PORT", "4041"))
    # Audio
    sample_rate: int = 8000
    frame_ms: int = 20
    # STT
    whisper_model: str = _e("WHISPER_MODEL", "base.en")
    whisper_language: str | None = (_e("WHISPER_LANGUAGE", "en") if _e("WHISPER_LANGUAGE", "en") != "auto" else None)
    whisper_device: str = _e("WHISPER_DEVICE", "cpu")
    whisper_compute: str = _e("WHISPER_COMPUTE", "int8")
    # TTS
    piper_model: Path = _path(_e("PIPER_MODEL", "models/en_US-lessac-medium.onnx"))
    # Turn taking
    vad_aggressiveness: int = int(_e("VAD_AGGRESSIVENESS", "2"))
    silence_ms: int = int(_e("SILENCE_MS", "550"))
    min_utterance_ms: int = int(_e("MIN_UTTERANCE_MS", "350"))
    barge_in_ms: int = int(_e("BARGE_IN_MS", "360"))
    playback_lead_ms: int = 60
    min_speech_rms: float = float(_e("MIN_SPEECH_RMS", "120"))   # raise if noise still triggers
    start_frames: int = int(_e("START_FRAMES", "4"))             # 5 x 20ms = 100ms of speech to start
    # Output
    live_tokens: bool = _e("LIVE_TOKENS", "1") == "1"
    recordings_dir: Path = _path("recordings")
    mom_dir: Path = _path("mom_output")
    kb_path: Path = _path("data/properties.json")


settings = Settings()
