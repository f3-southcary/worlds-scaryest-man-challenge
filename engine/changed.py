"""Has the attendance data changed since the live page was built?

Used by the scheduled run: it wakes up every 30 minutes, and only does the (slower) scoring + deploy when
the stats site published new attendance data, or once a day as a safety net.
Prints `changed=true|false` into $GITHUB_OUTPUT.
"""
import json
import os
import sys
import urllib.request

from .score import ATTENDANCE_URL, attendance_stamp


def live_stamp(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "scaryest-engine"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8")).get("attendance_stamp", "")
    except Exception as exc:  # noqa: BLE001
        print(f"NOTE: could not read the live results ({exc}).")
        return None


def decide(new, old, daily_due):
    if daily_due:
        return True, "daily safety-net run"
    if not new:
        return True, "could not read the attendance file's headers, so running to be safe"
    if old is None or not old:
        return True, "the live page has no attendance stamp yet"
    if new != old:
        return True, f"attendance data changed ({old} -> {new})"
    return False, "attendance data unchanged"


def main():
    src = os.environ.get("ATTENDANCE_URL") or ATTENDANCE_URL
    new = attendance_stamp(src)
    old = live_stamp(os.environ["PREV_RESULTS_URL"]) if os.environ.get("PREV_RESULTS_URL") else None
    daily = os.environ.get("DAILY_DUE") == "true"
    changed, why = decide(new, old, daily)
    print(("RUN: " if changed else "SKIP: ") + why)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
