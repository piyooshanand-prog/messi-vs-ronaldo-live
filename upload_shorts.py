import json, os, random, subprocess
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import ImageFont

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

# Har list ki ginti odd hai, taaki text jaldi repeat na ho
WINNER_HOOKS = [
    "{label} WINS THE WAR!", "GAME OVER! {label} WINS", "{label} HITS 2000!",
    "THE FINAL ROLL!", "{label} TAKES THE CROWN", "IT IS OVER!",
    "{label} FANS, CELEBRATE!", "WHAT A FINISH!", "2000 REACHED!",
    "{label} SEALS IT!", "WATCH THE LAST ROLL", "{label} OWNS THIS ONE",
    "{label} GETS THERE FIRST",
]
TIE_HOOKS = [
    "DEAD EVEN!", "IT IS A TIE!", "NOBODY IS AHEAD!", "SAME SCORE?!",
    "LEVEL AGAIN!", "WHO BREAKS IT?", "NECK AND NECK!", "THE GAP IS ZERO!",
    "NEXT ROLL DECIDES?", "TOO CLOSE TO CALL", "ALL SQUARE NOW!",
    "PICK A SIDE NOW!", "CAN YOU CALL IT?",
]
LEAD_HOOKS = [
    "{label} TAKES THE LEAD!", "{label} IS AHEAD NOW!", "SCOREBOARD FLIPPED!",
    "WAIT, {label} LEADS?", "CAN {label} HOLD IT?", "{label} STRIKES BACK!",
    "NEW LEADER ALERT!", "{label} JUST PASSED!", "THE TABLES TURNED!",
    "{label} ON TOP!", "DID YOU SEE THAT?", "{label} MOVES IN FRONT",
    "ONE ROLL CHANGED IT", "{label} FANS, LOOK!", "MOMENTUM SHIFT!",
    "THE DICE PICK {label}", "WATCH {label} GO!",
]
CTA_LINES = [
    "SUBSCRIBE & LIKE!", "COMMENT YOUR GOAT!", "MESSI OR RONALDO?",
    "PICK YOUR SIDE BELOW", "SUBSCRIBE FOR MORE!", "WHO WINS NEXT TIME?",
    "DROP YOUR PICK!",
]
FOOTER_LINES = [
    "FULL BATTLE ON OUR CHANNEL", "NEW LIVE BATTLE DAILY", "JOIN THE NEXT LIVE",
    "SEE THE LIVE TAB", "WATCH US PLAY IT LIVE", "MORE ON OUR CHANNEL",
    "PLAY ALONG IN LIVE CHAT",
]
WINNER_TITLES = [
    "{label} Wins The Dice War", "The Final Roll Goes To {label}",
    "{label} Reaches 2000 First", "Game Over, {label} Takes It",
    "{label} Seals The Battle", "How {label} Finished It",
    "{label} Fans Will Love This Ending", "The Moment {label} Won",
    "Target 2000 Done By {label}", "{label} Claims The Crown",
    "Last Seconds Before {label} Won", "What A Finish From {label}",
    "{label} Ends The Fight",
]
TIE_TITLES = [
    "Messi And Ronaldo Are Dead Level", "A Tie In The Middle Of The War",
    "Same Score, Who Breaks It?", "Nobody Is Ahead Right Now",
    "The Gap Just Became Zero", "Neck And Neck Dice Battle",
    "Can You Guess Who Pulls Ahead?", "All Square Between The Legends",
    "This Tie Changes Everything", "The Closest Moment Of The Match",
    "Level Again In The GOAT Battle", "One Roll Could Decide It",
    "Too Close To Call",
]
LEAD_TITLES = [
    "{label} Flips The Scoreboard", "{label} Takes The Lead",
    "Did {label} Just Do That?", "The Comeback Of {label}",
    "{label} Moves In Front", "Can {label} Stay Ahead?",
    "One Roll Puts {label} On Top", "Big Swing Towards {label}",
    "{label} Grabs Control", "Momentum Is With {label}",
    "Watch {label} Overtake", "New Leader In The Dice War: {label}",
    "{label} Turns It Around", "Nobody Expected This From {label}",
    "{label} Is Not Done Yet", "The Dice Favour {label}",
    "Lead Change! {label} Is Ahead",
]
TITLE_TAILS = [
    "👀", "🔥", "⚽🎲", "| Who's Your GOAT?",
    "😱", "| Pick A Side ⚔️", "| Messi or Ronaldo?",
    "😳", "| Comment Your Pick", "👇", "🐐",
]


def pick(pool, n):
    """Random jaisa order, lekin poori list khatam hone tak repeat nahi."""
    order = pool[:]
    random.Random(7).shuffle(order)
    return order[n % len(order)]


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


def draw(name, text, size, color, box, pad, y):
    # Text screen se bahar na jaye, isliye font size apne aap chhota hota hai
    while size > 30 and ImageFont.truetype(FONT, size).getlength(text) > 1000:
        size -= 2
    path = f"/tmp/{name}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return (
        f"drawtext=fontfile={FONT}:textfile={path}:expansion=none:fontcolor={color}:"
        f"fontsize={size}:box=1:boxcolor={box}:boxborderw={pad}:x=(w-text_w)/2:y={y}"
    )


for idx, h in enumerate(selected, start=1):
    t = max(0, int(h.get("time", 0)))
    start = max(0, t - 20)
    duration = 35
    out_file = f"/tmp/short_{idx}.mp4"

    kind = h.get("kind", "lead")
    label = str(h.get("label", "MATCH")).upper()
    hooks, titles = {
        "winner": (WINNER_HOOKS, WINNER_TITLES),
        "tie": (TIE_HOOKS, TIE_TITLES),
    }.get(kind, (LEAD_HOOKS, LEAD_TITLES))

    # Live number se ginti banti hai, isliye har live me text badalta hai
    n = int(live_num) * 2 + idx if live_num else random.randrange(100000)
    top_text = pick(hooks, n).format(label=label)
    title = f"{pick(titles, n).format(label=label)} {pick(TITLE_TAILS, n)} #{n_tag} #shorts"

    vf = ",".join([
        draw("hook", top_text, 66, "yellow", "black@0.75", 18, "60"),
        draw("cta", pick(CTA_LINES, n), 54, "white", "red@0.85", 16, "h-290"),
        draw("footer", pick(FOOTER_LINES, n), 40, "yellow", "black@0.75", 12, "h-195"),
    ])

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
