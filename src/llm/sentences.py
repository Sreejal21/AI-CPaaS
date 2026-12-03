"""Split a token stream into speakable chunks so TTS can start before the LLM finishes."""
from __future__ import annotations

import re
from typing import AsyncIterator, Iterator

_END = re.compile(r"(?<=[.!?])\s+")
_SOFT = re.compile(r"[,;:]\s+|\s[-—–]\s")
_JUNK = re.compile(r"[*_#`>~|]|[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def clean_for_tts(text: str) -> str:
    return re.sub(r"\s+", " ", _JUNK.sub("", text)).strip()


async def split_sentences(tokens: AsyncIterator[str], min_len: int = 12,
                          first_soft_len: int = 28) -> AsyncIterator[str]:
    """Yield sentences. The FIRST chunk may break at a comma for lower time-to-first-audio."""
    buf, first = "", True
    async for tok in tokens:
        buf += tok
        while True:
            m = next((m for m in _END.finditer(buf) if m.start() >= min_len), None)
            if not m and first:
                m = next((m for m in _SOFT.finditer(buf) if m.start() >= first_soft_len), None)
            if not m:
                break
            cut = m.start() + (1 if m.group()[0] in ",;:" else 0)
            piece, buf = buf[:cut], buf[m.end():]
            piece = clean_for_tts(piece)
            if piece:
                first = False
                yield piece
    tail = clean_for_tts(buf)
    if tail:
        yield tail


def split_static(text: str) -> Iterator[str]:
    for s in _END.split(text.strip()):
        s = clean_for_tts(s)
        if s:
            yield s
