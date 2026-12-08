"""Injury backup feed (2026-12-07): ESPN refuses the site's server (403 on every sync since Dec 2) but answers this Mac.
Fetch ESPN's injury feed here and POST it to the site, which syncs it exactly like its own fetch
(POST /nba/admin/injuries/push → injuries.sync("mac", payload)).

Skips when the site's list synced in the last 30 minutes (the server got through itself). Run by launchd every 15
minutes (~/Library/LaunchAgents/net.lbrt.injury-relay.plist), whenever the Mac is awake.

    python3 scripts/injury_relay.py           # relay if the site's list is stale
    python3 scripts/injury_relay.py --force   # relay now
"""
import json
import os
import pathlib
import ssl
import sys
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://lbrt.net"
FEED_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/126.0 Safari/537.36"}
FRESH_MIN = 30


def _ctx():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _key() -> str:
    if os.environ.get("INTERNAL_API_KEY"):
        return os.environ["INTERNAL_API_KEY"]
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("INTERNAL_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("INTERNAL_API_KEY not found")


def _get(url: str, headers: dict | None = None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30, context=_ctx()) as r:
        return json.load(r)


def main() -> None:
    now = datetime.now(timezone.utc)
    stamp = now.astimezone().strftime("%Y-%m-%d %H:%M")
    if "--force" not in sys.argv:
        rows = _get(f"{SITE}/nba/injuries")
        last = max((datetime.fromisoformat(r["synced_at"]) for r in rows), default=None)
        if last and (now - last).total_seconds() < FRESH_MIN * 60:
            print(f"{stamp} site list fresh ({last.astimezone():%H:%M}), skipped", flush=True)
            return
    feed = _get(FEED_URL, HEADERS)
    listed = sum(len(t.get("injuries") or []) for t in feed.get("injuries") or [])
    req = urllib.request.Request(f"{SITE}/nba/admin/injuries/push", data=json.dumps(feed).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Internal-Key": _key()})
    with urllib.request.urlopen(req, timeout=300, context=_ctx()) as r:
        out = json.load(r)
    print(f"{stamp} relayed {listed} listed → ok={out.get('ok')} matched={out.get('matched')} "
          f"error={out.get('error')} schedule={out.get('schedule')}", flush=True)
    if not out.get("ok"):
        sys.exit(1)


if __name__ == "__main__":
    main()
