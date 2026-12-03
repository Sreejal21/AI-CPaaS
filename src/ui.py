"""Console 'brain log' helpers (what the demo video shows)."""
from __future__ import annotations

import os
import time

if os.name == "nt":
    os.system("")  # enable ANSI colours on Windows terminals

_R = "\033[0m"
GRAY, CYAN, GREEN, YELLOW, RED, MAGENTA = (
    "\033[90m", "\033[96m", "\033[92m", "\033[93m", "\033[91m", "\033[95m")


def _ts() -> str:
    return time.strftime("%H:%M:%S")


def _p(tag: str, color: str, msg: str) -> None:
    print(f"{GRAY}[{_ts()}]{_R} {color}{tag:<8}{_R} {msg}", flush=True)


def event(tag: str, msg: str) -> None:
    _p(tag, GRAY, msg)


def warn(msg: str) -> None:
    _p("WARN", YELLOW, msg)


def error(msg: str) -> None:
    _p("ERROR", RED, msg)


def caller(text: str) -> None:
    _p("CALLER", CYAN, text)


def router(msg: str) -> None:
    _p("ROUTER", MAGENTA, msg)


def llm_start(name: str) -> None:
    print(f"{GRAY}[{_ts()}]{_R} {GREEN}{name.upper():<8}{_R} ", end="", flush=True)


def token(t: str) -> None:
    print(t, end="", flush=True)


def llm_end() -> None:
    print(flush=True)


def agent(name: str, text: str) -> None:
    _p(name.upper(), GREEN, text)


def latency(stt: float, llm: float, tts: float, total: float, endpoint_ms: int) -> None:
    _p("LATENCY", YELLOW,
       f"stt {stt:.2f}s | llm-first-sentence {llm:.2f}s | tts {tts:.2f}s | "
       f"processing {total:.2f}s (+{endpoint_ms}ms end-of-speech wait)")
