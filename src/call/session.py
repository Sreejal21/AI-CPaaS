"""One phone call: VAD -> STT -> (route) -> Gemini stream -> Piper -> paced playback, with barge-in."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
import wave
from collections import deque

import numpy as np

from src import ui
from src.agents.profile import Profile, update_profile
from src.agents.prompts import build_system_prompt, greeting
from src.agents.router import pick_agent
from src.audio.vad import VAD
from src.config import Settings, settings as default_settings
from src.llm.sentences import split_sentences, split_static
from src.services import Services
from src.telephony.audiosocket import (KIND_AUDIO, KIND_ERROR, KIND_HANGUP, KIND_UUID,
                                       pack_frame, read_frame)

log = logging.getLogger(__name__)
FALLBACK = "Sorry, I didn't catch that. Could you please say that once more?"
_bg: set[asyncio.Task] = set()   # keep references to background tasks (MoM)


class CallSession:
    def __init__(self, reader, writer, direction: str, svc: Services, cfg: Settings = default_settings):
        self.r, self.w, self.direction, self.svc, self.cfg = reader, writer, direction, svc, cfg
        self.call_id = str(uuid.uuid4())
        self.rate = cfg.sample_rate
        self.frame_bytes = self.rate * cfg.frame_ms // 1000 * 2
        self.vad = VAD(self.rate, cfg.vad_aggressiveness)
        self._rms_gate = cfg.min_speech_rms
        self.profile = Profile()
        self.agent_key = "generic"
        self.handoff_pending = False
        self.history: list[dict] = []
        self.started = time.time()
        # audio state
        self._buf = bytearray()
        self._preroll: deque[bytes] = deque(maxlen=8)
        self._utt: list[bytes] = []
        self._in_speech = False
        self._speech_run = self._speech_frames = self._silence = 0
        # recording (caller on left channel, agent on right channel)
        self.caller_pcm, self.agent_pcm = bytearray(), bytearray()
        # turn state
        self.turn_task: asyncio.Task | None = None
        self.agent_speaking = False
        self._next_t = 0.0
        self._stat_n = 0

    @property
    def agent_name(self) -> str:
        return self.cfg.luxury_agent_name if self.agent_key == "luxury" else self.cfg.agent_name

    # ------------------------------------------------------------------ main loop
    async def run(self) -> None:
        try:
            kind, payload = await read_frame(self.r)
            if kind == KIND_UUID and len(payload) == 16:
                self.call_id = str(uuid.UUID(bytes=payload))
            ui.event("CALL", f"{self.direction} call connected (id {self.call_id[:8]})")
            text = greeting(self.direction, self.cfg.company_name, self.cfg.agent_name)
            self.history = [{"role": "user", "text": "(call connected)"}, {"role": "model", "text": text}]
            self._start_turn(self._speak_static(text))
            while True:
                kind, payload = await read_frame(self.r)
                if kind == KIND_AUDIO:
                    self._on_audio(payload)
                elif kind == KIND_HANGUP:
                    break
                elif kind == KIND_ERROR:
                    ui.warn(f"AudioSocket error frame: {payload!r}")
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception:
            log.exception("session crashed")
        finally:
            await self._cleanup()

    # ------------------------------------------------------------------ audio in / VAD / barge-in
    def _on_audio(self, payload: bytes) -> None:
        if not self.caller_pcm:
            ui.event("AUDIO", "first audio from caller received - microphone stream is flowing")
        self.caller_pcm += payload
        self._stat_n += 1
        if self._stat_n % 150 == 0:                         # ~ every 3 s
            x = np.frombuffer(bytes(self.caller_pcm[-9600:]), dtype=np.int16).astype(np.float32)
            ui.event("AUDIO", f"caller level (last 0.6s): {float(np.sqrt(np.mean(x * x))) if x.size else 0:.0f}"
                              f" | in-speech={self._in_speech}")
        self._buf += payload
        fb = self.frame_bytes
        while len(self._buf) >= fb:
            frame = bytes(self._buf[:fb])
            del self._buf[:fb]
            self._on_frame(frame)

    def _on_frame(self, frame: bytes) -> None:
        ms, cfg = self.cfg.frame_ms, self.cfg
        speech = self.vad.is_speech(frame)
        self._preroll.append(frame)
        if not self._in_speech:
            self._speech_run = self._speech_run + 1 if speech else 0
            if self._speech_run >= self.cfg.start_frames:   # sustained speech => utterance starts
                self._in_speech = True
                self._utt = list(self._preroll)
                self._speech_frames, self._silence = self._speech_run, 0
            return
        self._utt.append(frame)
        if speech:
            self._speech_frames += 1
            self._silence = 0
        else:
            self._silence += 1
        if self.agent_speaking and self._speech_frames * ms >= cfg.barge_in_ms:
            self._interrupt()
        if self._silence * ms >= cfg.silence_ms:
            self._finish_utterance()

    def _interrupt(self) -> None:
        ui.event("BARGE-IN", "caller interrupted -> stopping agent audio immediately")
        self.agent_speaking = False
        if self.turn_task and not self.turn_task.done():
            self.turn_task.cancel()

    def _finish_utterance(self) -> None:
        frames, speech_ms = self._utt, self._speech_frames * self.cfg.frame_ms
        self._utt, self._in_speech, self._speech_run, self._speech_frames, self._silence = [], False, 0, 0, 0
        if speech_ms < self.cfg.min_utterance_ms:
            return                                          # cough / click
        x = np.frombuffer(b"".join(frames), dtype=np.int16).astype(np.float32)
        loudest = max((float(np.sqrt(np.mean(np.square(x[i:i + 160])))) for i in range(0, len(x) - 160, 160)),
                      default=0.0)
        if loudest < self._rms_gate:
            ui.event("VAD", f"ignored: too quiet (level {loudest:.0f} < MIN_SPEECH_RMS {self._rms_gate:.0f}). Speak louder or lower MIN_SPEECH_RMS")
            return
        if self.agent_speaking:
            return                                          # short back-channel ("hmm", "ok")
        self._start_turn(self._handle_turn(b"".join(frames)))

    def _start_turn(self, coro) -> None:
        if self.turn_task and not self.turn_task.done():
            self.turn_task.cancel()
        self.turn_task = asyncio.create_task(self._guard(coro))

    async def _guard(self, coro) -> None:
        try:
            await coro
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("turn failed")
            ui.error("turn failed (call continues)")

    # ------------------------------------------------------------------ one conversational turn
    async def _handle_turn(self, audio: bytes) -> None:
        t0 = time.perf_counter()
        text = await asyncio.to_thread(self.svc.stt.transcribe, audio, self.rate)
        t_stt = time.perf_counter() - t0
        if len(text) < 2:
            ui.event("STT", f"(ignored) heard: {getattr(self.svc.stt, 'last_raw', '')!r}")
            return
        ui.caller(text)
        update_profile(self.profile, text)
        new_agent = pick_agent(self.profile, self.agent_key, self.cfg.luxury_budget_cr)
        if new_agent != self.agent_key:
            self.agent_key, self.handoff_pending = new_agent, True
            ui.router(f"generic -> {new_agent} specialist ({self.cfg.luxury_agent_name}); context handed over")
        ui.event("PROFILE", self.profile.describe())
        self.history.append({"role": "user", "text": text})
        await self._respond(t0, t_stt)

    async def _respond(self, t0: float, t_stt: float) -> None:
        projects, note = self.svc.kb.search(self.profile)
        system = build_system_prompt(
            agent_key=self.agent_key, agent_name=self.agent_name, company=self.cfg.company_name,
            direction=self.direction, profile=self.profile, projects_text=self.svc.kb.format(projects),
            general=" ".join(self.svc.kb.general.values()), note=note, handoff=self.handoff_pending)
        self.handoff_pending = False
        sent_q: asyncio.Queue = asyncio.Queue()
        audio_q: asyncio.Queue = asyncio.Queue()
        lat = {"llm": 0.0, "tts": 0.0}
        spoken: list[str] = []

        async def tokens():
            if self.cfg.live_tokens:
                ui.llm_start(self.agent_name)
            try:
                async for tok in self.svc.llm.stream(system, self.history):
                    if self.cfg.live_tokens:
                        ui.token(tok)
                    yield tok
            finally:
                if self.cfg.live_tokens:
                    ui.llm_end()

        async def produce():
            made = False
            try:
                async for s in split_sentences(tokens()):
                    if not made:
                        lat["llm"] = time.perf_counter() - t0 - t_stt
                    made = True
                    sent_q.put_nowait(s)
            except asyncio.CancelledError:
                raise
            except Exception as e:                           # LLM/network failure: never crash the call
                ui.warn(f"LLM error: {e!r}")
                if not made:
                    sent_q.put_nowait(FALLBACK)
            finally:
                sent_q.put_nowait(None)

        async def synth():
            try:
                first = True
                while (s := await sent_q.get()) is not None:
                    ts = time.perf_counter()
                    pcm = await asyncio.to_thread(self.svc.tts.synthesize, s)
                    if first:
                        lat["tts"], first = time.perf_counter() - ts, False
                    audio_q.put_nowait((s, pcm))
            except asyncio.CancelledError:
                raise
            except Exception as e:
                ui.warn(f"TTS error: {e!r}")
            finally:
                audio_q.put_nowait(None)

        tasks = [asyncio.create_task(produce()), asyncio.create_task(synth())]
        first_audio, cancelled = True, False
        try:
            while (item := await audio_q.get()) is not None:
                sentence, pcm = item
                if first_audio:
                    first_audio = False
                    self.agent_speaking = True
                    ui.latency(t_stt, lat["llm"], lat["tts"], time.perf_counter() - t0, self.cfg.silence_ms)
                await self._play(pcm)
                spoken.append(sentence)
        except asyncio.CancelledError:
            cancelled = True
            raise
        finally:
            self.agent_speaking = False
            for t in tasks:
                t.cancel()
            said = " ".join(spoken)
            if cancelled:
                said = (said + " " if said else "") + "[interrupted by caller]"
            self.history.append({"role": "model", "text": said or "(no reply)"})

    async def _speak_static(self, text: str) -> None:
        self.agent_speaking = True
        try:
            ui.agent(self.agent_name, text)
            for s in split_static(text):
                await self._play(await asyncio.to_thread(self.svc.tts.synthesize, s))
        finally:
            self.agent_speaking = False

    # ------------------------------------------------------------------ audio out (real-time paced)
    async def _play(self, pcm: bytes) -> None:
        """Send 20 ms frames paced to real time so a barge-in can stop playback within ~one frame."""
        fb, loop = self.frame_bytes, asyncio.get_running_loop()
        frame_s, lead = self.cfg.frame_ms / 1000, self.cfg.playback_lead_ms / 1000
        if self._next_t < loop.time():
            self._next_t = loop.time()
        for i in range(0, len(pcm), fb):
            chunk = pcm[i:i + fb].ljust(fb, b"\x00")
            delay = self._next_t - loop.time() - lead
            if delay > 0:
                await asyncio.sleep(delay)
            self.w.write(pack_frame(KIND_AUDIO, chunk))
            await self.w.drain()
            self._next_t += frame_s
            if len(self.agent_pcm) < len(self.caller_pcm):  # keep agent track time-aligned with caller track
                self.agent_pcm += b"\x00" * (len(self.caller_pcm) - len(self.agent_pcm))
            self.agent_pcm += chunk

    # ------------------------------------------------------------------ hang-up: save audio + MoM
    async def _cleanup(self) -> None:
        if self.turn_task and not self.turn_task.done():
            self.turn_task.cancel()
        try:
            self.w.close()
        except Exception:
            pass
        ui.event("CALL", f"call ended ({time.time() - self.started:.0f}s)")
        path = self._save_recording()
        if path and len(self.caller_pcm) > self.rate * 2 * 2:        # skip calls shorter than 2 s
            from src.mom.generator import generate_mom
            meta = {"call_id": self.call_id, "direction": self.direction, "company": self.cfg.company_name,
                    "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started)),
                    "duration_s": int(time.time() - self.started)}
            task = asyncio.create_task(generate_mom(self.svc.llm, self.svc.stt, path, self.cfg.mom_dir, meta,
                                                    self.rate))
            _bg.add(task)
            task.add_done_callback(_bg.discard)

    def _save_recording(self):
        if not self.caller_pcm:
            return None
        n = max(len(self.caller_pcm), len(self.agent_pcm))
        c = np.frombuffer(bytes(self.caller_pcm).ljust(n, b"\0"), dtype=np.int16)
        a = np.frombuffer(bytes(self.agent_pcm).ljust(n, b"\0"), dtype=np.int16)
        self.cfg.recordings_dir.mkdir(parents=True, exist_ok=True)
        path = self.cfg.recordings_dir / f"{self.call_id}.wav"
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(self.rate)
            wf.writeframes(np.column_stack([c, a]).tobytes())
        ui.event("REC", f"saved {path.name}")
        return path
