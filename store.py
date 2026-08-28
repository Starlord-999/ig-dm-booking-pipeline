"""JSON state file, shared by both watchers so the cron can commit one file back to git."""
import json
from pathlib import Path

STATE_FILE = Path(__file__).parent / "state.json"

_DEFAULTS = {"seen_comments": {}, "seen_messages": {}, "users": {}, "send_log": []}


def load() -> dict:
    if not STATE_FILE.exists():
        return dict(_DEFAULTS)
    state = json.loads(STATE_FILE.read_text())
    for key, default in _DEFAULTS.items():
        state.setdefault(key, default)
    return state


def save(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2))
