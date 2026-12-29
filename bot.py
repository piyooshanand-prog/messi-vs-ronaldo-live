import asyncio, json, os, re, time, signal, subprocess, threading, http.server, socketserver
import requests, pytchat, edge_tts, websockets

CHANNEL_HANDLE = os.environ.get("YT_CHANNEL_HANDLE", "@diceoffootball")
VOICE = "en-US-GuyNeural"
CLIENTS = set()
SPEECH_QUEUE = asyncio.Queue()
IS_SPEAKING = False
START_TIME = time.time()
HIGHLIGHTS = []
END_FLAG = "/tmp/match_ended.flag"
MATCH_ENDED = False

def save_highlight(kind, label):
    sec = max(0, int(time.time() - START_TIME))
    if kind == "winner" or not HIGHLIGHTS or (sec - HIGHLIGHTS[-1]["time"] > 60):
        HIGHLIGHTS.append({"time": sec, "kind": kind, "label": label})
        with open("/tmp/highlights.json", "w") as f:
            json.dump(HIGHLIGHTS, f)

def stop_stream_processes():
    # Graceful stop first, then force kill if still alive
    for cmd in [
        ["pkill", "-TERM", "-f", "ffmpeg"],
        ["pkill", "-TERM", "-f", "chromium"],
    ]:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(4)
    for cmd in [
        ["pkill", "-KILL", "-f", "ffmpeg"],
        ["pkill", "-KILL", "-f", "chromium"],
    ]:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def start_http():
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", 8000), handler) as httpd:
        httpd.serve_forever()

async def prepare_roll_clips():
    os.makedirs("/tmp/rolls", exist_ok=True)
    for player in ["messi", "ronaldo"]:
        for val in range(1, 7):
            path = f"/tmp/rolls/{player}_{val}.mp3"
            if not os.path.exists(path):
                text = f"{player.capitalize()} {val}"
                try:
                    communicate = edge_tts.Communicate(text, VOICE)
                    await asyncio.wait_for(communicate.save(path), timeout=15)
                except Exception as e:
                    print("Roll clip failed:", text, e)
                    if os.path.exists(path):
                        os.remove(path)

def get_live_video_id(handle):
    if os.path.exists("/tmp/video_id.txt"):
        with open("/tmp/video_id.txt") as f:
            vid = f.read().strip()
            if vid:
                return vid
    url = f"https://www.youtube.com/{handle}/live"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
        return match.group(1) if match else None
    except Exception:
        return None

async def broadcast(payload_dict):
    payload = json.dumps(payload_dict)
    for ws in list(CLIENTS):
        try:
            await ws.send(payload)
        except Exception:
            CLIENTS.discard(ws)

async def ws_handler(websocket):
    CLIENTS.add(websocket)
    try:
        async for message in websocket:
            if MATCH_ENDED:
                continue
            data = json.loads(message)
            ev = data.get("event")
            if ev == "winner":
                winner = data.get("player", "THE WINNER")
                save_highlight("winner", winner)
                await SPEECH_QUEUE.put(("winner", winner, ""))
            elif ev == "highlight":
                save_highlight(data.get("kind", "lead"), data.get("leader", "MATCH"))
            elif ev == "roll" and not IS_SPEAKING:
                p = data.get("player")
                v = data.get("val")
                clip = f"/tmp/rolls/{p}_{v}.mp3"
                if os.path.exists(clip):
                    subprocess.Popen(
                        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", clip],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
    finally:
        CLIENTS.discard(websocket)

async def speak(text):
    global IS_SPEAKING
    IS_SPEAKING = True
    try:
        communicate = edge_tts.Communicate(text, VOICE)
        await communicate.save("/tmp/voice.mp3")
        subprocess.run(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "/tmp/voice.mp3"],
            timeout=20,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as e:
        print("TTS error:", e)
    finally:
        IS_SPEAKING = False

async def tts_worker():
    global MATCH_ENDED
    while True:
        kind, user_or_winner, msg = await SPEECH_QUEUE.get()
        if kind == "winner":
            if MATCH_ENDED:
                continue
            MATCH_ENDED = True
            with open(END_FLAG, "w") as f:
                f.write(user_or_winner)
            await speak(f"Target 2000 completed! Congratulations, {user_or_winner} wins today's battle! Thanks for watching, see you tomorrow!")
            await asyncio.sleep(6)
            stop_stream_processes()
            os._exit(0)
        elif MATCH_ENDED:
            continue
        elif kind == "promo":
            await broadcast({"type": "promo"})
            await speak("Don't forget to hit the like button and subscribe to the channel! Comment Messi or Ronaldo right now!")
        elif kind == "comment":
            clean_name = re.sub(r"[^a-zA-Z0-9\s]", "", user_or_winner).strip()[:25] or "Friend"
            await broadcast({"type": "comment", "user": user_or_winner, "msg": msg[:80]})
            await speak(f"Thank you {clean_name} for commenting!")
        await asyncio.sleep(1.5)

async def promo_timer():
    while not MATCH_ENDED:
        await asyncio.sleep(240)
        if not MATCH_ENDED:
            await SPEECH_QUEUE.put(("promo", "", ""))

async def chat_reader():
    video_id = None
    for _ in range(30):
        if MATCH_ENDED:
            return
        video_id = get_live_video_id(CHANNEL_HANDLE)
        if video_id:
            print("Found Live Video ID:", video_id)
            break
        await asyncio.sleep(10)

    if not video_id or MATCH_ENDED:
        return

    # Chat band ho jaye ya shuru me na mile to dobara try karo; bot kabhi crash na ho
    seen = set()
    while not MATCH_ENDED:
        try:
            chat = pytchat.create(video_id=video_id)
            while chat.is_alive() and not MATCH_ENDED:
                for c in chat.get().sync_items():
                    if MATCH_ENDED:
                        break
                    key = getattr(c, "id", None)
                    if key and key in seen:
                        continue
                    seen.add(key)
                    if SPEECH_QUEUE.qsize() < 15:
                        await SPEECH_QUEUE.put(("comment", c.author.name, c.message))
                await asyncio.sleep(1)
        except Exception as e:
            print("Chat error:", e)
        await asyncio.sleep(15)

async def main():
    if os.path.exists(END_FLAG):
        os.remove(END_FLAG)
    # Server pehle chalu karo, taaki browser ko page turant mile
    threading.Thread(target=start_http, daemon=True).start()
    async with websockets.serve(ws_handler, "localhost", 8765):
        await asyncio.gather(prepare_roll_clips(), tts_worker(), promo_timer(), chat_reader())

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    asyncio.run(main())
