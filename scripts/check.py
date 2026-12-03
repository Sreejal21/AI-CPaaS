import asyncio, logging, sys, time, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.call import session as sess
from src.call.session import CallSession
from src.config import settings
from src.telephony.audiosocket import (AudioSocketServer, KIND_AUDIO, KIND_HANGUP, KIND_UUID,
                                       pack_frame, read_frame)

SENTENCE = "Hi, my name is Rahul. I want a three BHK apartment in Noida. My budget is two crore."


async def run(svc, cfg=settings, sentence=SENTENCE, wait_mom=True):
    async def handler(r, w, d):
        await CallSession(r, w, d, svc, cfg).run()
    srv = await asyncio.start_server(AudioSocketServer(handler, "127.0.0.1", 0, 0)._make_cb("inbound"), "127.0.0.1", 0)
    r, w = await asyncio.open_connection("127.0.0.1", srv.sockets[0].getsockname()[1])
    w.write(pack_frame(KIND_UUID, uuid.uuid4().bytes))
    st = {"bytes": 0, "last": 0.0}

    async def reader():
        try:
            while True:
                kind, p = await read_frame(r)
                if kind == KIND_AUDIO:
                    st["bytes"] += len(p); st["last"] = time.time()
        except Exception:
            pass
    rt = asyncio.create_task(reader())

    async def send(pcm):
        for i in range(0, len(pcm), 320):
            w.write(pack_frame(KIND_AUDIO, pcm[i:i + 320].ljust(320, b"\0"))); await w.drain(); await asyncio.sleep(0.02)
    silence = b"\0" * 3200

    print("\n--- step 1: waiting for the greeting to finish")
    t0 = time.time()
    while time.time() - t0 < 40 and (st["bytes"] == 0 or time.time() - st["last"] < 0.8):
        await send(silence)
    print(f"    greeting audio: {st['bytes'] / 16000:.1f}s")
    print(f"--- step 2: the app 'speaks': {sentence!r}")
    await send(await asyncio.to_thread(svc.tts.synthesize, sentence))
    print("--- step 3: waiting for the reply (up to 40 s)")
    before, t1 = st["bytes"], time.time()
    while time.time() - t1 < 40:
        await send(silence)
        if st["bytes"] > before + 8000 and time.time() - st["last"] > 1.0:
            break
    replied = st["bytes"] - before > 8000
    w.write(pack_frame(KIND_HANGUP)); await w.drain()
    await asyncio.sleep(0.5)
    if wait_mom and sess._bg:
        print("--- step 4: generating Minutes of Meeting")
        try:
            await asyncio.wait_for(asyncio.gather(*list(sess._bg), return_exceptions=True), 90)
        except asyncio.TimeoutError:
            print("    (MoM took too long)")
    rt.cancel(); srv.close()
    return {"reply_bytes": st["bytes"] - before, "replied": replied}


def main():
    logging.basicConfig(level=logging.INFO)
    from src.services import build_services
    print("Loading models...")
    svc = build_services(settings)
    out = asyncio.run(run(svc))
    print("\n=========== RESULT ===========")
    if out["replied"]:
        print(f"PASS: the agent replied with {out['reply_bytes'] / 16000:.1f}s of speech.")
    else:
        print("FAIL: no reply. Read the lines above.")


if __name__ == "__main__":
    main()