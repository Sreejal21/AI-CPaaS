
import importlib
import os
import socket
import sys
from pathlib import Path

# Project root
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

ok_all = True


def check(name, ok, fix=""):
    global ok_all
    ok_all &= bool(ok)

    print(
        f"[{'PASS' if ok else 'FAIL'}] {name}"
        + (f"\n         -> {fix}" if not ok and fix else "")
    )


# 1. Python version
v = sys.version_info

check(
    f"Python {v.major}.{v.minor}",
    (3, 10) <= (v.major, v.minor) <= (3, 11),
    "Use Python 3.10 or 3.11 (piper-tts 1.2.0 has no wheels for newer versions)"
)


# 2. Virtual environment
check(
    "running inside .venv",
    sys.prefix != getattr(sys, "base_prefix", sys.prefix),
    r"Run: .venv\Scripts\activate"
)


# 3. Required packages
for mod, pip in [
    ("numpy", "numpy<2"),
    ("dotenv", "python-dotenv"),
    ("faster_whisper", "faster-whisper"),
    ("piper", "piper-tts==1.2.0"),
    ("webrtcvad", "webrtcvad-wheels"),
    ("google.genai", "google-genai"),
    ("sounddevice", "sounddevice")
]:
    try:
        importlib.import_module(mod)
        check(f"import {mod}", True)

    except Exception as e:
        check(
            f"import {mod}",
            False,
            f"pip install {pip} ({type(e).__name__})"
        )


# 4. Project configuration
try:
    from src.config import settings as cfg

    check(".env file exists", (ROOT / ".env").exists(),
          "Run: copy .env.example .env then add GEMINI_API_KEY")

    key = cfg.gemini_api_key

    check(
        "GEMINI_API_KEY set",
        key and "your_key" not in key,
        "Put your actual key in .env (not .env.example)"
    )

    # 5. Piper voice model
    check(
        f"Piper voice file ({cfg.piper_model.name})",
        cfg.piper_model.exists()
        and Path(str(cfg.piper_model) + ".json").exists(),
        "Run: python scripts/download_models.py"
    )

    # 6. Property data
    check(
        "property data file",
        cfg.kb_path.exists()
    )

    # 7. Port availability
    for port in (cfg.inbound_port, cfg.outbound_port):
        s = socket.socket()

        try:
            s.bind(("127.0.0.1", port))
            free = True

        except OSError:
            free = False

        finally:
            s.close()

        check(
            f"port {port} free",
            free,
            "Another copy of the server is running. Close the other terminal."
        )

except Exception as e:
    key = None
    check(
        "Project configuration",
        False,
        f"{type(e).__name__}: {e}"
    )


# 8. Microphone and speaker
try:
    import sounddevice as sd

    d = sd.query_devices(sd.default.device[0])

    check(
        f"default microphone: {d['name']}",
        True
    )

    check(
        f"default speaker: {sd.query_devices(sd.default.device[1])['name']}",
        True
    )

except Exception as e:
    check(
        "microphone/speaker available",
        False,
        f"{e!r} (allow microphone access in Windows Privacy settings)"
    )


# 9. Gemini API test

# 9. Gemini API test
# 9. Gemini API test
if key and "your_key" not in key:
    client = None
    try:
        from google import genai

        client = genai.Client(api_key=key)

        print("\nTesting Gemini API...")

        response = client.models.generate_content(
            model=cfg.gemini_model,
            contents="Reply OK"
        )

        check(
            f"Gemini API works ({cfg.gemini_model})",
            bool(response.text),
            "Empty response received"
        )

    except Exception as e:
        check(
            f"Gemini API works ({cfg.gemini_model})",
            False,
            f"{type(e).__name__}: {e}"
        )

    finally:
        if client is not None:
            client.close()
# 10. Final result
print("\n" + "=" * 45)

if ok_all:
    print("ALL CHECKS PASSED!")
    print("Your AI CPaaS setup is ready.")

else:
    print("SOME CHECKS FAILED!")
    print("Fix the FAIL items above and run this again.")

print("=" * 45)
