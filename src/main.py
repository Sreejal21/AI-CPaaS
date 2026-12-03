"""Entry point:  python -m src.main"""
from __future__ import annotations

import asyncio
import logging

from src import ui
from src.call.session import CallSession
from src.config import settings
from src.services import build_services
from src.telephony.audiosocket import AudioSocketServer


async def amain() -> None:
    logging.basicConfig(level=logging.WARNING)
    ui.event("BOOT", "loading models (Whisper, Piper, Gemini client)...")
    svc = build_services(settings)

    async def handler(reader, writer, direction):
        await CallSession(reader, writer, direction, svc, settings).run()

    server = AudioSocketServer(handler, settings.host, settings.inbound_port, settings.outbound_port)
    await server.start()
    ui.event("READY", f"AudioSocket listening: inbound :{settings.inbound_port} | outbound :{settings.outbound_port}")
    ui.event("READY", "Waiting for calls... (Ctrl+C to stop)")
    await server.serve_forever()


def main() -> None:
    try:
        asyncio.run(amain())
    except KeyboardInterrupt:
        ui.event("BYE", "server stopped")


if __name__ == "__main__":
    main()
