# Asterisk setup (Ubuntu 22.04/24.04, WSL2 works too)

1. `sudo apt update && sudo apt install -y asterisk`  (needs Asterisk 18+; check: `asterisk -V`)
2. Append `asterisk/pjsip.conf` to `/etc/asterisk/pjsip.conf` and `asterisk/extensions.conf` to
   `/etc/asterisk/extensions.conf`. Change the password.
3. `sudo systemctl restart asterisk`, then verify AudioSocket is loaded:
   `sudo asterisk -rx "module show like audiosocket"` — if missing: `sudo asterisk -rx "module load res_audiosocket.so"` and `app_audiosocket.so`.
4. Install a softphone (Linphone / Zoiper) on your **phone** (same Wi-Fi): username `6001`, your PC's LAN IP as domain,
   the password you set, transport UDP. (WSL2: use mirrored networking or port-forward UDP 5060 and RTP 10000-20000.)
5. Start the AI: `python -m src.main`. Dial **1000** from the softphone → inbound AI call.
6. Outbound: `python scripts/outbound_call.py 6001` → your softphone rings; when you answer, the AI speaks first.

Troubleshooting: `sudo asterisk -rvvv` shows the call; if the AI hears nothing, confirm port 4040 is open and the server prints
`call connected`. Silence after the greeting → check the Gemini key. Echo of the AI triggering false interruptions → use the
phone's earpiece/headset or raise `BARGE_IN_MS` / `VAD_AGGRESSIVENESS=3`.
