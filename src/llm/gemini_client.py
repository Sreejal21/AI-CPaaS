"""Gemini wrapper: streaming for live replies, one-shot for post-call summaries."""
from __future__ import annotations

from typing import AsyncIterator


def _merge(history: list[dict]) -> list[dict]:
    """Gemini wants alternating roles; merge consecutive same-role messages."""
    out: list[dict] = []
    for m in history:
        if out and out[-1]["role"] == m["role"]:
            out[-1] = {"role": m["role"], "text": out[-1]["text"] + " " + m["text"]}
        else:
            out.append(dict(m))
    return out


class GeminiLLM:
    def __init__(self, api_key: str, model: str):
        from google import genai
        from google.genai import types
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is missing. Put it in .env (see .env.example).")
        self._types = types
        self.client = genai.Client(api_key=api_key)
        self.model = model

    def _config(self, system: str | None, max_tokens: int, temperature: float):
        t = self._types
        kwargs = dict(system_instruction=system, temperature=temperature, max_output_tokens=max_tokens)
        if "2.5" in self.model:  # no hidden 'thinking' delay for voice replies
            kwargs["thinking_config"] = t.ThinkingConfig(thinking_budget=0)
        return t.GenerateContentConfig(**kwargs)

    async def stream(self, system: str, history: list[dict]) -> AsyncIterator[str]:
        """Yield text tokens as they are generated. history = [{'role': 'user'|'model', 'text': str}]."""
        t = self._types
        contents = [t.Content(role=m["role"], parts=[t.Part(text=m["text"])]) for m in _merge(history)]
        stream = await self.client.aio.models.generate_content_stream(
            model=self.model, contents=contents, config=self._config(system, 220, 0.6))
        async for chunk in stream:
            if chunk.text:
                yield chunk.text

    async def generate(self, prompt: str, system: str | None = None, max_tokens: int = 2048) -> str:
        resp = await self.client.aio.models.generate_content(
            model=self.model, contents=prompt, config=self._config(system, max_tokens, 0.2))
        return (resp.text or "").strip()
