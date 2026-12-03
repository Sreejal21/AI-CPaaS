"""Make the AI call a SIP extension (your softphone). Needs Asterisk running on this machine.
   python scripts/outbound_call.py 6001"""
import subprocess, sys
ext = sys.argv[1] if len(sys.argv) > 1 else "6001"
subprocess.run(["asterisk", "-rx", f"channel originate PJSIP/{ext} extension 1001@from-internal"], check=True)
