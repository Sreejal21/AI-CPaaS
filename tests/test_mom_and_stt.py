import asyncio, tempfile, unittest, wave
from pathlib import Path
import numpy as np
from src.mom.generator import generate_mom, load_wav, transcribe_call
from src.stt.transcriber import _is_junk
from src.agents.profile import Profile, update_profile


class FakeSTT:
    def transcribe_segments(self, pcm, rate=8000):
        n = np.frombuffer(pcm, np.int16)
        loud = float(np.abs(n).max())
        return [(0.5, 1.0, "caller line")] if loud > 5000 else [(2.0, 3.0, "agent line")]

class FakeLLM:
    async def generate(self, prompt, system=None, max_tokens=2048):
        assert "caller line" in prompt and "agent line" in prompt and "{" not in prompt.split("TRANSCRIPT:")[0]
        return "MINUTES OF MEETING - OK"


def make_wav(path):
    c = (np.ones(16000) * 9000).astype(np.int16); a = (np.ones(16000) * 3000).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(8000)
        wf.writeframes(np.column_stack([c, a]).tobytes())


class TestMoM(unittest.IsolatedAsyncioTestCase):
    async def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "call.wav"; make_wav(wav)
            audio, rate = load_wav(wav); self.assertEqual((audio.shape[1], rate), (2, 8000))
            text = transcribe_call(FakeSTT(), wav)
            self.assertLess(text.index("Customer"), text.index("Agent"))     # time-ordered, labelled
            out = await generate_mom(FakeLLM(), FakeSTT(), wav, Path(d) / "out",
                                     {"call_id": "t1", "direction": "inbound", "duration_s": 3})
            self.assertTrue(out and "MINUTES OF MEETING" in out.read_text())


class TestMisc(unittest.TestCase):
    def test_junk_filter(self):
        for t in ["", "you", "Thank you.", "Thanks for watching", "um", "Real estate phone call in India"]:
            self.assertTrue(_is_junk(t), t)
        self.assertFalse(_is_junk("I want a villa in Noida"))

    def test_profile_edge_cases(self):
        p = update_profile(Profile(), "")                      # empty text must not crash
        p = update_profile(p, "Hello, I'm Priya. Looking for a villa in Gurugram, two crore budget")
        self.assertEqual((p.name, p.interest_city, p.ptype, p.budget_cr), ("Priya", "Gurgaon", "villa", 2.0))
        p = update_profile(p, "I live in Greater Noida")
        self.assertEqual(p.home_city, "Greater Noida")
        self.assertIsNone(update_profile(Profile(), "I'm interested in a flat").name)


if __name__ == "__main__":
    unittest.main()
