"""Download the Piper voice (~60 MB) into models/.   python scripts/download_models.py"""
import urllib.request
from pathlib import Path

BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/"
FILES = ["en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx.json"]
dest = Path(__file__).resolve().parent.parent / "models"
dest.mkdir(exist_ok=True)
for f in FILES:
    target = dest / f
    if target.exists():
        print("already have", f); continue
    print("downloading", f, "...")
    urllib.request.urlretrieve(BASE + f + "?download=true", target)
print("done ->", dest)
