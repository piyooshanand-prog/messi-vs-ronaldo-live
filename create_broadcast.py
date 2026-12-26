import json, os, random, glob
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# 1. Load & Increment Live Number
with open("state.json", "r") as f:
    state = json.load(f)
live_num = state.get("live_number", 1)

# 2. 225+ Unique Title Combinations
HOOKS = [
    "Messi vs Ronaldo Live Dice Battle",
    "WHO IS THE GOAT? Messi vs Ronaldo",
    "Messi vs Ronaldo Target 2000 Challenge",
    "Argentina vs Portugal Dice War",
    "CR7 vs LM10 Ultimate Live Match",
    "Messi vs Ronaldo Non-Stop Dice Fight",
    "Can Ronaldo Beat Messi Today?",
    "Can Messi Beat Ronaldo Today?",
    "Messi vs Ronaldo Epic Dice Showdown",
    "Football GOAT Battle: Messi vs Ronaldo",
    "Messi vs Ronaldo Live Scoreboard Game",
    "Ronaldo vs Messi Who Hits 2000 First?",
    "Messi vs Ronaldo 2026 Dice Championship",
    "LM10 vs CR7 Live Interactive Battle",
    "Messi vs Ronaldo Real Fan Voting & Dice"
]
ENDINGS = [
    "⚽🎲 Comment Your GOAT!",
    "🔥 Who Will Win?",
    "🏆 Target 2000 Live!",
    "⚡ Vote in Chat Now!",
    "😱 Intense Match Live!",
    "🎯 First to 2000 Wins!",
    "👑 King of Football Live!",
    "💥 Don't Miss The Ending!",
    "🙌 Support Messi or Ronaldo!",
    "🚀 Live Football Dice Game",
    "⚔️ Ultimate Rivalry Live!",
    "🎲 Roll & Win Live!",
    "🌟 Comment Your Name!",
    "❤️ Live Shoutout to Fans!",
    "🔥 Biggest Football Battle!"
]
title = f"🔴 LIVE {live_num} | {random.choice(HOOKS)} {random.choice(ENDINGS)}"[:99]

# 3. Shuffled Descriptions
DESC_INTROS = [
    f"Welcome to LIVE {live_num} of Messi vs Ronaldo Dice Battle!",
    f"LIVE {live_num} is ON! Who will reach Target 2000 first—Lionel Messi or Cristiano Ronaldo?",
    f"Watch LIVE {live_num}: The ultimate football GOAT dice battle between LM10 and CR7!",
    f"Join LIVE {live_num} and support your favorite football legend in chat!"
]
description = (
    f"{random.choice(DESC_INTROS)}\n\n"
    "🎯 Target: 2000 Points\n"
    "💬 Comment your favorite player (Messi or Ronaldo) to get a LIVE shoutout with your name on screen!\n"
    "👍 Hit LIKE and SUBSCRIBE for daily battles!\n\n"
    "#messi #ronaldo #messivsronaldo #football #live #cr7 #lm10 #shorts"
)

# 4. Shuffled Tags
TAG_POOL = [
    "messi vs ronaldo", "messi", "ronaldo", "cr7", "lm10", "football live",
    "messi vs ronaldo live", "dice battle", "football game", "goat debate",
    "argentina vs portugal", "live stream", "vertical live", "soccer live",
    "ronaldo fans", "messi fans", "football shorts", "live dice game"
]
tags = random.sample(TAG_POOL, 12) + [f"live {live_num}"]

# 5. Pick Random Thumbnail & Draw "LIVE X" Badge
thumbs = glob.glob("assets/thumbnails/*.jpg") + glob.glob("assets/thumbnails/*.png") + glob.glob("assets/thumbnails/*.jpeg")
thumb_output = "/tmp/final_thumb.jpg"
if thumbs:
    img = Image.open(random.choice(thumbs)).convert("RGB")
    draw = ImageDraw.Draw(img)
    w, h = img.size
    font_size = int(w * 0.09)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()

    badge_text = f"LIVE {live_num}"
    bbox = draw.textbbox((0, 0), badge_text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = int(w * 0.03)
    # Top-left Red Badge with White Border & Yellow Text
    draw.rounded_rectangle([pad, pad, pad + tw + pad*2, pad + th + pad*1.6], radius=20, fill=(220, 0, 0), outline=(255, 255, 255), width=6)
    draw.text((pad * 2, pad * 1.4), badge_text, font=font, fill=(255, 235, 0))
    img.save(thumb_output, "JPEG", quality=92)

# 6. YouTube API Auth
creds = Credentials(
    token=None,
    refresh_token=os.environ["YT_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YT_CLIENT_ID"],
    client_secret=os.environ["YT_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube"]
)
youtube = build("youtube", "v3", credentials=creds)

# 7. Create Live Broadcast (Auto-Start & Auto-Stop Enabled)
broadcast = youtube.liveBroadcasts().insert(
    part="snippet,status,contentDetails",
    body={
        "snippet": {
            "title": title,
            "description": description,
            "scheduledStartTime": (datetime.now(timezone.utc) + timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        "contentDetails": {
            "enableAutoStart": True,
            "enableAutoStop": True,
            "enableDvr": True
        }
    }
).execute()
video_id = broadcast["id"]

# Update Tags & Category (Sports = 17)
youtube.videos().update(
    part="snippet",
    body={
        "id": video_id,
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "17"
        }
    }
).execute()

# Upload Custom Thumbnail
if os.path.exists(thumb_output):
    youtube.thumbnails().set(
        videoId=video_id,
        media_body=MediaFileUpload(thumb_output, mimetype="image/jpeg")
    ).execute()

# Bind to Existing Default Stream
streams = youtube.liveStreams().list(part="id,cdn", mine=True).execute()
stream_id = streams["items"][0]["id"]
youtube.liveBroadcasts().bind(part="id,contentDetails", id=video_id, streamId=stream_id).execute()

# Save Video ID for bot.py & Increment state.json
with open("/tmp/video_id.txt", "w") as f:
    f.write(video_id)

state["live_number"] = live_num + 1
with open("state.json", "w") as f:
    json.dump(state, f, indent=2)

print(f"Created Broadcast: {title} | Video ID: {video_id}")
