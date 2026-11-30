"""Phone notifications through ntfy (https://ntfy.sh), a free push service with iPhone and Android apps.

Setup is in SETUP.md. The topic name is the only "password" on the free service, so it lives in the GitHub secret
NTFY_TOPIC and never in the repository. Without it every function here quietly does nothing. A notification problem
must never break a trading run, so failures are caught and only printed.

    python notify.py --test           # send a test message
    python notify.py --failure URL    # send "the daily run failed" with a link to the run
"""
from __future__ import annotations

import os
import re
import sys
import urllib.request

TOPIC_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")        # long enough that it cannot be guessed
APP_URL = "https://tamirgen.github.io/Signal-trader/app/"


def send(title: str, message: str, *, priority: str = "default", tags: str = "", click: str | None = APP_URL) -> bool:
    """Returns True if the message was handed to the push service. Never raises."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("notifications: off (NTFY_TOPIC is not set)")
        return False
    if not TOPIC_RE.match(topic):
        print("notifications: NTFY_TOPIC must be 16-64 letters, digits, _ or -; nothing sent")
        return False
    server = (os.environ.get("NTFY_SERVER") or "https://ntfy.sh").strip().rstrip("/")
    if not server.startswith("https://"):
        print("notifications: the server must use https; nothing sent")
        return False
    headers = {"Title": title.encode("ascii", "replace").decode(), "Priority": priority,
               "User-Agent": "signal-trader/1.0", "Content-Type": "text/plain; charset=utf-8"}
    if tags:
        headers["Tags"] = tags
    if click:
        headers["Click"] = click
    try:
        req = urllib.request.Request(f"{server}/{topic}", data=message.encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10):
            pass
        print("notifications: sent")
        return True
    except Exception as exc:                      # never print the topic or the URL
        print(f"notifications: failed ({type(exc).__name__})")
        return False


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--test"]:
        send("Signal Trader test", "If you can read this on your phone, notifications work.", tags="white_check_mark")
    elif args[:1] == ["--failure"]:
        url = args[1] if len(args) > 1 else None
        send("Signal Trader: daily run FAILED", "The daily run failed. Tap to see why. No new orders from that run can be assumed.",
             priority="high", tags="warning", click=url or APP_URL)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
