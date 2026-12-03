"""Simulate Asterisk by streaming a WAV file to the server; saves the agent's reply audio.
   python scripts/fake_call.py question.wav [--tail 10]"""
import argparse, socket, struct, time, uuid, wave, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.audio.utils import resample

ap = argparse.ArgumentParser(); ap.add_argument("wav"); ap.add_argument("--tail", type=float, default=10)
ap.add_argument("--outbound", action="store_true"); a = ap.parse_args()
with wave.open(a.wav, "rb") as wf:
    ch, rate = wf.getnchannels(), wf.getframerate(); raw = wf.readframes(wf.getnframes())
if ch == 2:
    import numpy as np; raw = np.frombuffer(raw, np.int16).reshape(-1, 2)[:, 0].tobytes()
pcm = resample(raw, rate, 8000) + b"\x00" * int(8000 * 2 * a.tail)
sock = socket.create_connection(("127.0.0.1", 4041 if a.outbound else 4040)); sock.setblocking(False)
send = lambda k, p=b"": sock.sendall(bytes([k]) + struct.pack(">H", len(p)) + p)
send(0x01, uuid.uuid4().bytes); out = bytearray(); t0 = time.time()
for i in range(0, len(pcm), 320):
    send(0x10, pcm[i:i + 320].ljust(320, b"\x00")); time.sleep(0.02)
    try:
        while (d := sock.recv(65536)): out += d
    except BlockingIOError: pass
send(0x00)
# strip protocol headers from reply
audio, i = bytearray(), 0
while i + 3 <= len(out):
    n = struct.unpack(">H", out[i + 1:i + 3])[0]
    if out[i] == 0x10: audio += out[i + 3:i + 3 + n]
    i += 3 + n
with wave.open("agent_reply.wav", "wb") as wf:
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(8000); wf.writeframes(bytes(audio))
print("saved agent_reply.wav; check recordings/ and mom_output/ for the call recording and MoM")
