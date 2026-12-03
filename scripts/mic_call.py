"""Talk to the agent through your laptop mic/speaker (no Asterisk needed). USE HEADPHONES (no echo cancellation).
   Terminal 1: python -m src.main      Terminal 2: python scripts/mic_call.py [--outbound] [--gain 3]
   python scripts/mic_call.py --list           -> show audio devices
   python scripts/mic_call.py --device 2       -> choose mic by number"""
import argparse, queue, socket, struct, sys, threading, time, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import sounddevice as sd
from src.audio.utils import resample

ap = argparse.ArgumentParser()
ap.add_argument("--outbound", action="store_true"); ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--gain", type=float, default=1.0, help="boost a quiet mic, e.g. 3")
ap.add_argument("--device", type=int, default=None, help="input device number (see --list)")
ap.add_argument("--out-device", type=int, default=None, help="output device number")
ap.add_argument("--list", action="store_true")
a = ap.parse_args()
if a.list:
    print(sd.query_devices()); sys.exit()

in_dev = a.device if a.device is not None else sd.default.device[0]
out_dev = a.out_device if a.out_device is not None else sd.default.device[1]
print("MIC    :", sd.query_devices(in_dev)["name"]); print("SPEAKER:", sd.query_devices(out_dev)["name"])

def pick_rate(dev, kind):
    try:
        (sd.check_input_settings if kind == "in" else sd.check_output_settings)(device=dev, samplerate=8000, channels=1, dtype="int16")
        return 8000
    except Exception:
        r = int(sd.query_devices(dev)["default_samplerate"]); print(f"(device doesn't support 8 kHz, using {r} Hz + resampling)"); return r
IN_RATE, OUT_RATE = pick_rate(in_dev, "in"), pick_rate(out_dev, "out")

sock = socket.create_connection((a.host, 4041 if a.outbound else 4040))
send = lambda kind, p=b"": sock.sendall(bytes([kind]) + struct.pack(">H", len(p)) + p)
send(0x01, uuid.uuid4().bytes)
play_q: "queue.Queue[bytes]" = queue.Queue(); level = [0.0]

def recv_loop():
    f = sock.makefile("rb")
    while True:
        h = f.read(3)
        if len(h) < 3: print("\nserver closed the connection"); break
        p = f.read(struct.unpack(">H", h[1:])[0])
        if h[0] == 0x10: play_q.put(resample(p, 8000, OUT_RATE))
threading.Thread(target=recv_loop, daemon=True).start()

def mic_cb(indata, frames, t, status):
    x = np.frombuffer(bytes(indata), np.int16).astype(np.float32) * a.gain
    x = np.clip(x, -32768, 32767).astype(np.int16)
    level[0] = float(np.sqrt(np.mean(x.astype(np.float32) ** 2)))
    pcm = resample(x.tobytes(), IN_RATE, 8000) if IN_RATE != 8000 else x.tobytes()
    try: send(0x10, pcm)
    except OSError: pass

leftover = [b""]
def spk_cb(outdata, frames, t, status):
    need, buf = frames * 2, leftover[0]
    while len(buf) < need:
        try: buf += play_q.get_nowait()
        except queue.Empty: break
    outdata[:] = buf[:need].ljust(need, b"\x00"); leftover[0] = buf[need:]

def meter():
    while True:
        bar = "#" * min(40, int(level[0] / 60))
        print(f"\rmic level {level[0]:6.0f} |{bar:<40}|", end="", flush=True); time.sleep(0.25)
threading.Thread(target=meter, daemon=True).start()

with sd.RawInputStream(samplerate=IN_RATE, channels=1, dtype="int16", blocksize=int(IN_RATE * 0.02), device=in_dev, callback=mic_cb), \
     sd.RawOutputStream(samplerate=OUT_RATE, channels=1, dtype="int16", blocksize=int(OUT_RATE * 0.02), device=out_dev, callback=spk_cb):
    print("\nConnected. Watch the mic level bar move when you speak (speech should reach 300+).")
    print("Press Enter to hang up (Minutes of Meeting is generated).")
    input(); send(0x00)
