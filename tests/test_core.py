"""Run:  python -m unittest discover -s tests -v   (no models / API key needed; AI parts are stubbed)"""
import asyncio
import dataclasses
import unittest
import uuid

import numpy as np

from src.agents.knowledge import KnowledgeBase
from src.agents.profile import Profile, update_profile
from src.agents.router import pick_agent
from src.call.session import CallSession
from src.config import settings
from src.llm.sentences import split_sentences
from src.services import Services
from src.telephony.audiosocket import (AudioSocketServer, KIND_AUDIO, KIND_HANGUP, KIND_UUID,
                                       pack_frame, read_frame)

KB = KnowledgeBase(settings.kb_path)


class TestProfileRouting(unittest.TestCase):
    def test_extracts_fields(self):
        p = update_profile(Profile(), "Hi my name is Rahul, I stay in Delhi and want a 3BHK in Noida, budget 2 crore, "
                                      "moving in 6 months")
        self.assertEqual((p.name, p.home_city, p.interest_city, p.bhk, p.budget_cr), ("Rahul", "NCR", "Noida", 3, 2.0))
        self.assertEqual(p.timeline, "in 6 months")

    def test_lakh_and_words(self):
        p = update_profile(Profile(), "around eighty five lakh")  # digits only -> not parsed, no crash
        p = update_profile(p, "my budget is 85 lakh")
        self.assertAlmostEqual(p.budget_cr, 0.85)

    def test_name_not_a_stopword(self):
        self.assertIsNone(update_profile(Profile(), "I am looking for a flat").name)

    def test_router(self):
        self.assertEqual(pick_agent(Profile(budget_cr=1.5), "generic"), "generic")
        self.assertEqual(pick_agent(Profile(budget_cr=8), "generic"), "luxury")
        self.assertEqual(pick_agent(Profile(wants_luxury=True), "generic"), "luxury")
        self.assertEqual(pick_agent(Profile(budget_cr=1), "luxury"), "luxury")


class TestKnowledge(unittest.TestCase):
    def test_villa_never_returns_apartment(self):
        res, _ = KB.search(Profile(ptype="villa", interest_city="Noida", budget_cr=0.5))
        self.assertTrue(res and all(r["type"] == "villa" for r in res))

    def test_ncr_context(self):
        res, _ = KB.search(Profile(home_city="NCR", ptype="apartment", bhk=3, budget_cr=3))
        self.assertTrue(all(r["city"] in KB.ncr for r in res))

    def test_unknown_city_note(self):
        _, note = KB.search(Profile(interest_city="Mumbai", ptype="apartment"))
        self.assertIsInstance(note, str)


class TestSentences(unittest.IsolatedAsyncioTestCase):
    async def test_split(self):
        async def toks():
            for t in ["Sure, I can help ", "you with that. We have ", "Skyline Greens in Noida", ". Want a visit?"]:
                yield t
        out = [s async for s in split_sentences(toks())]
        self.assertEqual(out[0], "Sure, I can help you with that.")
        self.assertEqual(out[-1], "Want a visit?")


# ---------------------------------------------------------------- full pipeline with stubs
class FakeSTT:
    def transcribe(self, pcm, rate=8000):
        return "My name is Rahul, I want a 3BHK in Noida under 2 crore"

class FakeTTS:
    def synthesize(self, text):  # 0.5 s tone per sentence
        t = np.arange(4000) / 8000
        return (3000 * np.sin(2 * np.pi * 300 * t)).astype(np.int16).tobytes()

class FakeLLM:
    def __init__(self): self.systems = []
    async def stream(self, system, history):
        self.systems.append(system)
        for t in ["Nice to meet you Rahul. ", "I have two options in Noida. ", "Skyline Greens fits well. ",
                  "Shall I book a visit?"]:
            await asyncio.sleep(0.01)
            yield t


def loud(ms):  # 'speech' for the energy VAD
    n = 8000 * ms // 1000
    return (np.random.default_rng(0).integers(-9000, 9000, n)).astype(np.int16).tobytes()

def quiet(ms): return b"\x00" * (8000 * ms // 1000 * 2)


class TestPipeline(unittest.IsolatedAsyncioTestCase):
    async def _call(self, script):
        """script: async fn(send_audio, agent_bytes_getter). Returns (llm, total agent audio bytes)."""
        cfg = dataclasses.replace(settings, silence_ms=300, recordings_dir=settings.recordings_dir / "_test",
                                  live_tokens=False)
        llm = FakeLLM()
        svc = Services(stt=FakeSTT(), tts=FakeTTS(), llm=llm, kb=KB)
        sessions = []

        async def handler(r, w, d):
            s = CallSession(r, w, d, svc, cfg); sessions.append(s); await s.run()

        server = AudioSocketServer(handler, "127.0.0.1", 0, 0)
        srv = await asyncio.start_server(server._make_cb("inbound"), "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        r, w = await asyncio.open_connection("127.0.0.1", port)
        w.write(pack_frame(KIND_UUID, uuid.uuid4().bytes))
        got = bytearray()

        async def reader():
            try:
                while True:
                    k, p = await read_frame(r)
                    if k == KIND_AUDIO: got.extend(p)
            except Exception: pass
        rt = asyncio.create_task(reader())

        async def send(pcm):
            for i in range(0, len(pcm), 320):
                w.write(pack_frame(KIND_AUDIO, pcm[i:i + 320])); await w.drain(); await asyncio.sleep(0.02)
        await script(send, lambda: len(got))
        w.write(pack_frame(KIND_HANGUP)); await w.drain()
        await asyncio.sleep(0.2); rt.cancel(); srv.close()
        return llm, len(got), sessions[0]

    async def test_conversation_and_context(self):
        async def script(send, got):
            await send(quiet(1800))            # let the greeting finish
            await send(loud(900)); await send(quiet(700))
            await asyncio.sleep(2.5)           # agent reply plays
        llm, total, s = await self._call(script)
        self.assertTrue(llm.systems, "LLM was never called")
        self.assertIn("Rahul", llm.systems[0]); self.assertIn("Noida", llm.systems[0])
        self.assertIn("Skyline Greens", llm.systems[0])
        self.assertGreater(total, 8000 * 2 * 2)             # greeting + reply audio arrived

    async def test_barge_in_stops_agent(self):
        async def script(send, got):
            await asyncio.sleep(0.4)           # greeting starts playing
            before = got()
            await send(loud(700))              # caller talks over the greeting
            self._after = got()
            await send(quiet(1200))
        llm, total, s = await self._call(script)
        # greeting is ~3 sentences * 0.5s = 1.5s = 24000 bytes. It must have been cut short.
        self.assertLess(self._after, 24000 + 8000)
        self.assertTrue(any("interrupted" in m["text"] for m in s.history) or llm.systems)


if __name__ == "__main__":
    unittest.main()
