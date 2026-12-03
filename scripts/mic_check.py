"""Measure your mic level so thresholds can be set correctly.   python scripts/mic_check.py"""
import numpy as np, sounddevice as sd
def level(sec, msg):
    input(f"\n{msg} Press Enter, then ({sec}s)..."); d = sd.rec(int(8000 * sec), 8000, 1, dtype="int16"); sd.wait()
    x = d[:, 0].astype(np.float32); fr = [np.sqrt(np.mean(x[i:i+160]**2)) for i in range(0, len(x)-160, 160)]
    return float(np.median(fr)), float(np.percentile(fr, 95))
print(sd.query_devices(kind="input"))
q = level(3, "Stay SILENT."); s = level(4, "Now SPEAK normally (say anything).")
print(f"\nsilence level ~{q[0]:.0f} | speech peak ~{s[1]:.0f}")
if s[1] < 150: print("Mic is very quiet: use  python scripts/mic_call.py --gain 4  and/or raise Windows/macOS input volume.")
print(f"Suggested .env:  MIN_SPEECH_RMS={int(max(60, min(s[1]*0.3, 400)))}")
