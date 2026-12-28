"""Atke hue lives band karta hai aur kabhi start na hue schedules hatata hai.
Sirf is system ke banaye broadcasts (title '🔴 LIVE <number> |') ko chhuta hai."""
import os
import re

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

OURS = re.compile(r"^🔴 LIVE \d+ \|")


def client():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    return build("youtube", "v3", credentials=creds)


def our_broadcasts(youtube, status):
    items = youtube.liveBroadcasts().list(
        part="id,snippet", broadcastStatus=status, broadcastType="all", maxResults=50
    ).execute().get("items", [])
    return [b for b in items if OURS.match(b["snippet"]["title"])]


def cleanup(youtube):
    for b in our_broadcasts(youtube, "active"):
        try:
            youtube.liveBroadcasts().transition(
                broadcastStatus="complete", id=b["id"], part="status"
            ).execute()
            print("Ended:", b["snippet"]["title"])
        except Exception as e:
            print("Could not end", b["id"], e)
    for b in our_broadcasts(youtube, "upcoming"):
        try:
            youtube.liveBroadcasts().delete(id=b["id"]).execute()
            print("Deleted unused schedule:", b["snippet"]["title"])
        except Exception as e:
            print("Could not delete", b["id"], e)


if __name__ == "__main__":
    try:
        cleanup(client())
    except Exception as e:
        print("Cleanup skipped:", e)
