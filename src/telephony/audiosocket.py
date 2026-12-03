"""Asterisk AudioSocket protocol + TCP server.

Frame = 1 byte kind | 2 bytes big-endian length | payload.
Audio payload is signed-linear 16-bit, 8 kHz, mono.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

KIND_HANGUP = 0x00
KIND_UUID = 0x01
KIND_DTMF = 0x03
KIND_AUDIO = 0x10
KIND_ERROR = 0xFF

log = logging.getLogger(__name__)


async def read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    header = await reader.readexactly(3)
    length = int.from_bytes(header[1:3], "big")
    payload = await reader.readexactly(length) if length else b""
    return header[0], payload


def pack_frame(kind: int, payload: bytes = b"") -> bytes:
    return bytes([kind]) + len(payload).to_bytes(2, "big") + payload


Handler = Callable[[asyncio.StreamReader, asyncio.StreamWriter, str], Awaitable[None]]


class AudioSocketServer:
    """Listens on two ports: inbound calls (4040) and outbound calls (4041)."""

    def __init__(self, handler: Handler, host: str, inbound_port: int, outbound_port: int):
        self.handler, self.host = handler, host
        self.ports = {"inbound": inbound_port, "outbound": outbound_port}
        self._servers: list[asyncio.base_events.Server] = []

    async def start(self) -> None:
        for direction, port in self.ports.items():
            server = await asyncio.start_server(self._make_cb(direction), self.host, port)
            self._servers.append(server)

    def _make_cb(self, direction: str):
        async def cb(reader, writer):
            try:
                await self.handler(reader, writer, direction)
            except Exception:  # never let one call kill the server
                log.exception("call handler crashed")
            finally:
                try:
                    writer.close()
                except Exception:
                    pass
        return cb

    async def serve_forever(self) -> None:
        await asyncio.gather(*(s.serve_forever() for s in self._servers))

    async def close(self) -> None:
        for s in self._servers:
            s.close()
            await s.wait_closed()
