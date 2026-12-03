# AI-Powered Customer Engagement Platform (CPaaS) 

**Team:** _<your team name>_  |  **Demo video:** _<embed your video here>_

A real-time AI **voice agent** (smart receptionist / sales agent) plus an automatic **Minutes of Meeting** generator
(smart secretary) for real-estate calls. Sample company: *Skyline Estates* (demo data in `data/properties.json`).

## Architecture
![architecture](docs/architecture.svg)

```
Phone/Softphone --SIP--> Asterisk --AudioSocket (TCP, 8kHz PCM)--> Python server
   per call:  VAD -> Faster-Whisper (STT) -> Router + Profile + KB -> Gemini (streaming)
              -> sentence splitter -> Piper (TTS) -> real-time paced audio back to Asterisk
   after hangup: stereo recording -> Whisper (per channel) -> Gemini -> mom_output/MoM_<id>.txt
```

## Tech stack
Asterisk (AudioSocket) · Python asyncio · WebRTC VAD · Faster-Whisper · Google Gemini (`google-genai`) · Piper TTS

## How the scoring areas are handled
| Area | Approach |
|---|---|
| Latency | Gemini streams tokens; text is cut into sentences (first chunk may break at a comma); Piper synthesizes sentence 1 while the LLM writes sentence 2; thinking disabled. A `LATENCY` line is logged every turn. |
| Interruption | VAD runs on every 20 ms frame, even while the agent speaks. ≥`BARGE_IN_MS` of caller speech cancels the turn; audio is sent paced in real time, so it stops within ~80 ms. History records `[interrupted by caller]`. |
| Conversation quality | Prompt only contains *filtered* projects (type is never relaxed: villa ≠ apartment; NCR callers get Noida/Gurgaon). Honest notes when nothing matches. |
| Multi-agent routing | `agents/router.py` hands over to a luxury specialist (different persona/name) on luxury intent, penthouse, or budget ≥ 5 crore; context (profile + history) is carried over. |
| Inbound + outbound | Port 4040 = inbound; port 4041 = outbound (agent speaks first). |
| Context awareness | `agents/profile.py` extracts name, city, type, BHK, budget, timeline live; injected into every prompt. |
| Stability | Every turn is guarded; LLM/TTS failures fall back to a polite re-ask; empty/noise audio is ignored; one crashed call never stops the server. |
| Call summary | Recording is stereo (caller L / agent R) → per-channel transcription with timestamps → merged speaker-labelled transcript → structured MoM. |

## Windows quick start (no typing)
1. Install **Python 3.11** from python.org (tick *Add python.exe to PATH*).
2. Unzip, open the folder that contains `setup.bat`, double-click **setup.bat** (installs everything, opens `.env` for your key).
3. Double-click **0_health_check.bat**, then **3_listen_test.bat**.
4. Double-click **1_server.bat**; when it says READY, double-click **2_mic.bat** and talk (headphones).

## Setup by hand (Python 3.10 or 3.11)
```bash
git clone <this repo> && cd ai-cpaas
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_models.py                        # Piper voice
cp .env.example .env                                     # then put your GEMINI_API_KEY in .env
```
Free Gemini key: https://aistudio.google.com/apikey

## Run — pick a mode
**Health check first:** `python scripts/doctor.py` — verifies Python, packages, key, models, ports, mic and Gemini.

**0. Test listening only:** `python scripts/test_listen.py` — mic → VAD → Whisper, tells you exactly what is wrong.

**1. Smoke test (no audio):** `python scripts/text_chat.py` — chat in the terminal; verifies key, prompts, routing.

**2. Voice test on your laptop (no Asterisk, use headphones):**
```bash
python -m src.main                 # terminal 1: the server
python scripts/mic_call.py         # terminal 2: talk; press Enter to hang up -> MoM is generated
```
**3. Real phone call via Asterisk (Linux / WSL2 / VM):** follow `docs/ASTERISK_SETUP.md`, then
`python -m src.main`, dial **1000** from your softphone. For an AI-initiated call: `python scripts/outbound_call.py 6001`.

Outputs: call audio → `recordings/`, Minutes of Meeting → `mom_output/`. Copy one into `samples/` for submission.
Tests (no key/models needed): `python -m unittest discover -s tests -v`

## Tuning
`.env`: `SILENCE_MS` (lower = faster replies, more cut-offs), `BARGE_IN_MS`, `WHISPER_MODEL` (`small.en` = more accurate),
`GEMINI_MODEL`. Hindi/English mix: `WHISPER_MODEL=small`, `WHISPER_LANGUAGE=auto`.

## Layout
`src/telephony` AudioSocket · `src/audio` VAD/PCM · `src/stt` · `src/tts` · `src/llm` · `src/agents` (profile, KB, router, prompts)
· `src/call` session state machine · `src/mom` summaries · `scripts/` tools · `tests/` · `asterisk/` configs
