"""Heavy shared components, created once at startup."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.agents.knowledge import KnowledgeBase
from src.config import Settings


@dataclass
class Services:
    stt: Any
    tts: Any
    llm: Any
    kb: KnowledgeBase


def build_services(cfg: Settings) -> Services:
    from src.llm.gemini_client import GeminiLLM
    from src.stt.transcriber import Transcriber
    from src.tts.piper_tts import PiperTTS
    stt = Transcriber(cfg.whisper_model, cfg.whisper_language, cfg.whisper_device, cfg.whisper_compute)
    stt.warmup()
    return Services(stt=stt, tts=PiperTTS(cfg.piper_model, cfg.sample_rate),
                    llm=GeminiLLM(cfg.gemini_api_key, cfg.gemini_model), kb=KnowledgeBase(cfg.kb_path))
