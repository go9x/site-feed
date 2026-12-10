"""Builds nine-feed.json: the public data the go9x.com navbar and 9x Pro hero read.

events  = sessions in the public 9x Live Circle space only (never client workshop spaces), from the 1st of
          this month (Berlin time) onwards: the 9x Pro hero shows the whole month, past sessions included.
          Tier from the Circle topic, Luma registration link matched by start time.
latest  = newest videos and articles for the navbar's Latest carousel.

thumb   = 16:9 slide / YouTube-style image per session, a file in thumbs/ named <Berlin date>-<kind>.jpg (e.g. 2026-12-17-live.jpg).
          Optional: the navbar falls back to the Circle cover when a session has none.

Usage: python3 build_feed.py --circle circle-events.json [--latest latest.json] [--out nine-feed.json] [--thumbs thumbs]
circle-events.json = a Circle list_events response (records[]).
"""
import argparse, json, os, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

LIVE_SPACE = "9x-live-d45ed9"              # the only Circle space allowed in the public feed
TOPIC_PRO, TOPIC_FREE = 556339, 556340     # "Pro workshops" / "Free workshops"
LUMA_CAL = "cal-VeJrmqwI5MyZGKH"           # luma.com/9x-live
THUMB_BASE = "https://go9x.github.io/site-feed/thumbs/"


def luma_links():
    url = f"https://api.lu.ma/calendar/get-items?calendar_api_id={LUMA_CAL}&period=future&pagination_limit=50"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    return {e["event"]["start_at"]: "https://luma.com/" + e["event"]["url"] for e in data.get("entries", [])}


def build_events(records, luma, thumbs=()):
    # keep everything from the 1st of this month, Berlin time
    month_start = datetime.now(ZoneInfo("Europe/Berlin")).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    out = []
    for e in sorted(records, key=lambda x: x["starts_at"]):
        if (e.get("space") or {}).get("slug") != LIVE_SPACE:
            continue
        start = datetime.fromisoformat(e["starts_at"].replace("Z", "+00:00"))
        if start < month_start:
            continue
        kind = "pro" if TOPIC_PRO in (e.get("topics") or []) else "live"
        ev = {"title": e["name"].strip(), "kind": kind, "start": e["starts_at"], "end": e["ends_at"],
              "cover": e.get("cover_image_url") or "", "circle": e["url"]}
        name = start.astimezone(ZoneInfo("Europe/Berlin")).strftime("%Y-%m-%d") + f"-{kind}.jpg"
        if name in thumbs:
            ev["thumb"] = THUMB_BASE + name
        if kind == "live" and e["starts_at"] in luma:
            ev["luma"] = luma[e["starts_at"]]
        out.append(ev)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--circle", required=True)
    ap.add_argument("--latest", default="latest.json")
    ap.add_argument("--out", default="nine-feed.json")
    ap.add_argument("--thumbs", default="thumbs")
    a = ap.parse_args()
    records = json.load(open(a.circle))["records"]
    feed = {
        "version": 1,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "events": build_events(records, luma_links(), set(os.listdir(a.thumbs)) if os.path.isdir(a.thumbs) else set()),
        "latest": json.load(open(a.latest)),
    }
    now = datetime.now(timezone.utc)
    assert any(datetime.fromisoformat(e["end"].replace("Z", "+00:00")) > now for e in feed["events"]), "no upcoming events: refusing to publish"
    assert len(feed["latest"]) >= 3, "latest needs at least 3 items"
    json.dump(feed, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(f"{a.out}: {len(feed['events'])} events, {len(feed['latest'])} latest")


if __name__ == "__main__":
    main()
