import asyncio, json, os, re, subprocess, threading, http.server, socketserver
import requests, pytchat, edge_tts, websockets

CHANNEL_HANDLE = os.environ.get("YT_CHANNEL_HANDLE", "@YourChannelHandle")
VOICE = "hi-IN-MadhurNeural"  # Female voice ke liye: hi-IN-SwaraNeural
CLIENTS = set()
COMMENT_QUEUE = asyncio.Queue()

def start_http():
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", 8000), handler) as httpd:
        httpd.serve_forever()

def get_live_video_id(handle):
    url = f"https://www.youtube.com/{handle}/live"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
        return match.group(1) if match else None
    except Exception:
        return None

async def ws_handler(websocket):
    CLIENTS.add(websocket)
    try:
        await websocket.wait_closed()
    finally:
        CLIENTS.discard(websocket)

async def broadcast(user, msg):
    payload = json.dumps({"user": user, "msg": msg})
    for ws in list(CLIENTS):
        try:
            await ws.send(payload)
        except Exception:
            CLIENTS.discard(ws)

async def tts_worker():
    while True:
        user, msg = await COMMENT_QUEUE.get()
        clean_name = re.sub(r"[^a-zA-Z0-9\s]", "", user).strip()[:25] or "Dost"
        speech = f"{clean_name} ji, comment karne ke liye bahut bahut dhanyawad!"
        await broadcast(user, msg[:80])
        try:
            communicate = edge_tts.Communicate(speech, VOICE)
            await communicate.save("/tmp/thanks.mp3")
            subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "/tmp/thanks.mp3"], timeout=12)
        except Exception as e:
            print("TTS error:", e)
        await asyncio.sleep(1.5)

async def chat_reader():
    video_id = None
    for _ in range(30):  # Wait up to 5 mins for YouTube stream to go live
        video_id = get_live_video_id(CHANNEL_HANDLE)
        if video_id:
            print("Found Live Video ID:", video_id)
            break
        await asyncio.sleep(10)

    if not video_id:
        print("Live Video ID not found. Dice will still run without comments.")
        return

    chat = pytchat.create(video_id=video_id)
    while chat.is_alive():
        for c in chat.get().sync_items():
            if COMMENT_QUEUE.qsize() < 15:
                await COMMENT_QUEUE.put((c.author.name, c.message))
        await asyncio.sleep(1)

async def main():
    threading.Thread(target=start_http, daemon=True).start()
    async with websockets.serve(ws_handler, "localhost", 8765):
        await asyncio.gather(tts_worker(), chat_reader())

if __name__ == "__main__":
    asyncio.run(main())
