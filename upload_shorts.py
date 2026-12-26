import json, os, random, subprocess
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

VIDEO_FILE = "/tmp/live_record.flv"
HIGHLIGHTS_FILE = "/tmp/highlights.json"
VIDEO_ID_FILE = "/tmp/video_id.txt"

if not os.path.exists(VIDEO_FILE):
    print("Recording not found, skipping shorts.")
    exit(0)

live_id = ""
if os.path.exists(VIDEO_ID_FILE):
    with open(VIDEO_ID_FILE) as f:
        live_id = f.read().strip()

highlights = []
if os.path.exists(HIGHLIGHTS_FILE):
    with open(HIGHLIGHTS_FILE) as f:
        highlights = json.load(f)

selected = []
winners = [h for h in highlights if h["kind"] == "winner"]
others = [h for h in highlights if h["kind"] != "winner"]

if others:
    selected.extend(random.sample(others, min(2, len(others))))
if winners:
    selected.append(winners[-1])

if not selected:
    print("No highlights recorded.")
    exit(0)

creds = Credentials(
    token=None,
    refresh_token=os.environ["YT_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YT_CLIENT_ID"],
    client_secret=os.environ["YT_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube"]
)
youtube = build("youtube", "v3", credentials=creds)

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

for idx, h in enumerate(selected, start=1):
    t = h["time"]
    start = max(0, t - 20)
    duration = 35
    out_file = f"/tmp/short_{idx}.mp4"

    if h["kind"] == "winner":
        top_text = f"{h['label']} WINS AT 2000!"
        title = f"🏆 {h['label']} Wins Messi vs Ronaldo Dice Battle! #shorts #messivsronaldo"
    elif h["kind"] == "tie":
        top_text = "INSANE TIE MOMENT!"
        title = "😱 Crazy Tie! Messi vs Ronaldo Close Battle #shorts #football"
    else:
        top_text = f"{h['label']} TAKES THE LEAD!"
        title = f"🔥 {h['label']} Comeback! Messi vs Ronaldo #shorts #cr7 #lm10"

    vf = (
        f"drawtext=fontfile={FONT}:text='{top_text}':fontcolor=yellow:fontsize=62:"
        f"box=1:boxcolor=black@0.75:boxborderw=18:x=(w-text_w)/2:y=120,"
        f"drawtext=fontfile={FONT}:text='SUBSCRIBE & LIKE!':fontcolor=white:fontsize=54:"
        f"box=1:boxcolor=red@0.85:boxborderw=16:x=(w-text_w)/2:y=h-290,"
        f"drawtext=fontfile={FONT}:text='FULL LIVE LINK IN DESCRIPTION':fontcolor=yellow:fontsize=40:"
        f"box=1:boxcolor=black@0.75:boxborderw=12:x=(w-text_w)/2:y=h-195"
    )

    cmd = [
        "ffmpeg", "-y", "-ss", str(start), "-i", VIDEO_FILE, "-t", str(duration),
        "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "128k",
        out_file
    ]
    subprocess.run(cmd, check=True)

    desc = (
        f"{top_text}\n\n"
        f"🔴 Watch Full Live Match Here:\nhttps://youtu.be/{live_id}\n\n"
        "👍 LIKE & SUBSCRIBE for daily Messi vs Ronaldo battles!\n"
        "#shorts #messi #ronaldo #messivsronaldo #football #live"
    )

    body = {
        "snippet": {
            "title": title[:99],
            "description": desc,
            "tags": ["shorts", "messi vs ronaldo", "messi", "ronaldo", "football shorts", "cr7", "lm10"],
            "categoryId": "17"
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
    }
    youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(out_file, mimetype="video/mp4", resumable=True)
    ).execute()
    print(f"Uploaded Short {idx}: {title}")
