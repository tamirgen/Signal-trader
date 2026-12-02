"""Phone notifications through ntfy (https://ntfy.sh), a free push service with iPhone and Android apps.

Setup is in SETUP.md. The topic name is the only "password" on the free service, so it lives in the GitHub secret
NTFY_TOPIC and never in the repository. Without it every function here quietly does nothing. A notification problem
must never break a trading run, so failures are caught and only printed.

    python notify.py --test           # send a test message
    python notify.py --failure URL    # send "the daily run failed" with a link to the run
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request

TOPIC_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")        # long enough that it cannot be guessed
APP_URL = "https://tamirgen.github.io/Signal-trader/app/"
LAST_ID: str | None = None          # id the service gave to the last message we sent


def topic_problem(topic: str) -> str | None:
    """Why a topic is not acceptable, in words that do not reveal it. None if it is fine."""
    if len(topic) < 16:
        return "is too short (it needs at least 16 characters, so it cannot be guessed)"
    if len(topic) > 64:
        return "is too long (the limit is 64 characters)"
    if not TOPIC_RE.match(topic):
        return "contains a character that is not a letter, digit, underscore or hyphen (no spaces, dots or slashes, and not a web address)"
    return None


RETRY_WAIT = 4.0       # seconds between attempts


def send(title: str, message: str, *, priority: str = "default", tags: str = "", click: str | None = APP_URL) -> bool:
    """Returns True if the message was handed to the push service. Never raises."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("notifications: off (NTFY_TOPIC is not set)")
        return False
    problem = topic_problem(topic)
    if problem:
        print(f"notifications: NTFY_TOPIC {problem}; nothing sent")      # says what is wrong, never the value or its length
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
    global LAST_ID
    for attempt in range(3):                      # a rejected or timed-out message is tried again, 3 times in all
        try:
            req = urllib.request.Request(f"{server}/{topic}", data=message.encode("utf-8"), headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read(4000)
            try:
                LAST_ID = json.loads(raw).get("id")
            except Exception:
                LAST_ID = None
            print("notifications: sent" + (f" (message id {LAST_ID})" if LAST_ID else ""))
            return True
        except Exception as exc:                  # never print the topic or the URL
            code = getattr(exc, "code", None)     # an HTTP status such as 429 (too many requests) or 403
            print(f"notifications: failed ({type(exc).__name__}{f' {code}' if code else ''})" + (", trying again" if attempt < 2 else ""))
            if attempt < 2:
                time.sleep(RETRY_WAIT)
    return False


def server_has_message(message_id: str | None, attempts: int = 5, wait: float = 2.0) -> bool | None:
    """Ask the push service whether it is holding our last message for the topic. The service saves messages a moment
    after accepting them, so this retries for a few seconds. True / False, or None if the check could not be made.
    It separates "we never delivered it" from "your phone is not subscribed to this topic"."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not message_id or topic_problem(topic):
        return None
    server = (os.environ.get("NTFY_SERVER") or "https://ntfy.sh").strip().rstrip("/")
    events: list = []
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(f"{server}/{topic}/json?poll=1&since=all", headers={"User-Agent": "signal-trader/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                lines = resp.read(200000).decode("utf-8", "ignore").splitlines()
            events = [json.loads(l) for l in lines if l.strip()]
        except Exception as exc:
            print(f"notifications: server check could not run ({type(exc).__name__})")
            return None
        if any(e.get("id") == message_id for e in events):
            print(f"server check: found after {attempt + 1} try/tries; the topic holds {len(events)} message(s)")   # counts only
            return True
        time.sleep(wait)
    print(f"server check: not found after {attempts} tries; the topic holds {len(events)} message(s)")
    return False


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--test"]:
        if send("Signal Trader test", "If you can read this on your phone, notifications work.", tags="white_check_mark"):
            found = server_has_message(LAST_ID)
            if found:
                print("RESULT: the service is holding the message on your topic, so sending works. If your phone shows "
                      "nothing, the phone's app is not subscribed to this exact topic, or notifications are blocked on the phone.")
            elif found is False:
                print("RESULT: the service did not keep the message; the problem is on the sending side.")
    elif args[:1] == ["--failure"]:
        url = args[1] if len(args) > 1 else None
        send("Signal Trader: daily run FAILED", "The daily run failed. Tap to see why. No new orders from that run can be assumed.",
             priority="high", tags="warning", click=url or APP_URL)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
