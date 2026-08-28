"""Send-rate guard: hourly cap, quiet hours, random skip.

Keeps the bot inside Meta's rate limits and stops it from replying to
literally every match instantly, which reads as automated.
"""
import os
import random
import time
from datetime import datetime, timedelta, timezone

HOURLY_SEND_CAP = int(os.environ.get("HOURLY_SEND_CAP", 25))
QUIET_HOUR_START = int(os.environ.get("QUIET_HOUR_START", 1))
QUIET_HOUR_END = int(os.environ.get("QUIET_HOUR_END", 7))
AUDIENCE_UTC_OFFSET = int(os.environ.get("AUDIENCE_UTC_OFFSET", 5))
RANDOM_SKIP_RATE = float(os.environ.get("RANDOM_SKIP_RATE", 0.10))


def in_quiet_hours() -> bool:
    if QUIET_HOUR_START == QUIET_HOUR_END:
        return False
    hour = (datetime.now(timezone.utc) + timedelta(hours=AUDIENCE_UTC_OFFSET)).hour
    if QUIET_HOUR_START < QUIET_HOUR_END:
        return QUIET_HOUR_START <= hour < QUIET_HOUR_END
    return hour >= QUIET_HOUR_START or hour < QUIET_HOUR_END  # wraps midnight


def sends_this_hour(state: dict) -> int:
    cutoff = time.time() - 3600
    state["send_log"] = [t for t in state.get("send_log", []) if t >= cutoff]
    return len(state["send_log"])


def under_cap(state: dict) -> bool:
    return sends_this_hour(state) < HOURLY_SEND_CAP


def record_send(state: dict) -> None:
    state.setdefault("send_log", []).append(time.time())


def roll_random_skip() -> bool:
    return random.random() < RANDOM_SKIP_RATE


def jitter_sleep(min_s: float = 5, max_s: float = 15) -> None:
    time.sleep(random.uniform(min_s, max_s))
