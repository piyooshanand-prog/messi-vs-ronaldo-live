import json, os, random, subprocess
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

VIDEO_FILE = "/tmp/live_record.flv"
HIGHLIGHTS_FILE = "/tmp/highlights.json"
VIDEO_ID_FILE = "/tmp/video_id.txt"
DONE_MARKER = "/tmp/shorts_uploaded.done"

if os.path.exists(DONE_MARKER):
    print("Shorts already uploaded for this run, skipping.")
    exit(0)

if not os.path.exists(VIDEO_FILE):
    print("Recording not found, skipping shorts.")
    exit(0)

live_id = ""
if os.path.exists(VIDEO_ID_FILE):
    with open(VIDEO_ID_FILE) as f:
        live_id = f.read().strip()

live_num = ""
if os.path.exists("state.json"):
    try:
        with open("state.json") as f:
            st = json.load(f)
            # state.json already incremented in create_broadcast.py
            live_num = max(1, int(st.get("live_number", 2)) - 1)
    except Exception:
        live_num = ""

highlights = []
if os.path.exists(HIGHLIGHTS_FILE):
    with open(HIGHLIGHTS_FILE) as f:
        highlights = json.load(f)

if not highlights:
    print("No highlights recorded.")
    exit(0)

priority = {"winner": 3, "tie": 2, "lead": 1}
ranked = sorted(highlights, key=lambda h: (priority.get(h.get("kind"), 0), h.get("time", 0)), reverse=True)

selected = []
for h in ranked:
    if len(selected) >= 2:
        break
    if all(abs(h.get("time", 0) - s.get("time", 0)) >= 120 for s in selected):
        selected.append(h)

for h in ranked:
    if len(selected) >= 2:
        break
    if h not in selected:
        selected.append(h)

selected = selected[:2]

WINNER_TITLES = [
    "🏆 {label} Finishes Target 2000 in Style! #{n} #shorts",
    "🔥 {label} Wins the Dice War! Wait for End #{n} #shorts",
    "👑 GOAT Moment: {label} Seals 2000 Points #{n} #shorts",
    "⚡ Last-Stretch Drama! {label} Takes Crown #{n} #shorts",
]
TIE_TITLES = [
    "😱 Scores Locked! Crazy Messi vs Ronaldo Tie #{n} #shorts",
    "🤯 Neck-and-Neck Dice Tension! #{n} #shorts #football",
    "🎲 Zero Gap! Insane Tie Moment #{n} #shorts",
]
LEAD_TITLES = [
    "🚀 {label} Flips the Scoreboard! #{n} #shorts",
    "⚽ Big Swing! {label} Grabs Control #{n} #shorts",
    "💥 Comeback Alert: {label} Moves Ahead #{n} #shorts",
    "👀 Can They Hold It? {label} Leads #{n} #shorts",
]

TAG_POOL = [
    "shorts", "messi vs ronaldo", "messi", "ronaldo", "cr7", "lm10",
    "football shorts", "dice battle", "goat debate", "live highlights", "soccer"
]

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
n_tag = f"L{live_num}" if live_num else "LIVE"

for idx, h in enumerate(selected, start=1):
    t = max(0, int(h.get("time", 0)))
    start = max(0, t - 20)
    duration = 35
    out_file = f"/tmp/short_{idx}.mp4"

    kind = h.get("kind", "lead")
    label = str(h.get("label", "MATCH")).upper()

    if kind == "winner":
        top_text = f"{label} WINS AT 2000!"
        title = random.choice(WINNER_TITLES).format(label=label, n=n_tag)
    elif kind == "tie":
        top_text = "INSANE TIE MOMENT!"
        title = random.choice(TIE_TITLES).format(label=label, n=n_tag)
    else:
        top_text = f"{label} TAKES THE LEAD!"
        title = random.choice(LEAD_TITLES).format(label=label, n=n_tag)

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
        f"{top_text} (Live #{live_num or 'Today'})\n\n"
        f"🔴 Watch Full Live Match Here:\nhttps://youtu.be/{live_id}\n\n"
        "👍 LIKE & SUBSCRIBE for daily Messi vs Ronaldo battles!\n"
        "#shorts #messi #ronaldo #messivsronaldo #football #live"
    )

    body = {
        "snippet": {
            "title": title[:99],
            "description": desc,
            "tags": random.sample(TAG_POOL, 6) + ([f"live {live_num}"] if live_num else []),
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

with open(DONE_MARKER, "w") as f:
    f.write("ok")
