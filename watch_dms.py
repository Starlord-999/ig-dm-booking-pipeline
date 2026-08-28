"""Poll DM threads for replies from users in an active flow; follow-gate, deliver link.

Each message id is locked in state BEFORE the follow-check + send, same
at-most-once guarantee as watch_comments.py.
"""
import os
import random

import yaml

import ig_client as ig
import rate_guard as guard
import store

ROOT = os.path.dirname(__file__)
IG_HANDLE = os.environ.get("IG_HANDLE", "").lstrip("@").lower()
FOLLOW_NUDGE_LIMIT = int(os.environ.get("FOLLOW_NUDGE_LIMIT", 2))


def load_yaml(name: str) -> dict:
    with open(os.path.join(ROOT, name)) as f:
        return yaml.safe_load(f) or {}


def pick(templates: dict, key: str, **fmt) -> str:
    fmt.setdefault("handle", IG_HANDLE)
    return random.choice(templates[key]).format(**fmt)


def main() -> None:
    if guard.in_quiet_hours():
        print("quiet hours — skipping")
        return

    messages = load_yaml("messages.yaml")
    state = store.load()
    active_users = {u: d for u, d in state["users"].items() if d["stage"] in ("AWAITING_YES", "AWAITING_FOLLOW_CONFIRM")}
    if not active_users:
        print("no users awaiting a reply")
        return

    try:
        conversations = ig.list_conversations()
    except ig.GraphAPIError as e:
        print(f"list_conversations failed: {e}")
        return

    for conv in conversations:
        if not guard.under_cap(state):
            print("hourly send cap reached — deferring rest to next run")
            break

        participants = (conv.get("participants") or {}).get("data", [])
        other = next((p for p in participants if p.get("username", "").lower() != IG_HANDLE), None)
        if not other or other["username"] not in active_users:
            continue
        username, user_id = other["username"], other["id"]

        try:
            thread_messages = ig.list_thread_messages(conv["id"])
        except ig.GraphAPIError as e:
            print(f"list_thread_messages failed for @{username}: {e}")
            continue

        new_from_them = [m for m in thread_messages if m.get("from", {}).get("id") == user_id and m["id"] not in state["seen_messages"]]
        if not new_from_them:
            continue

        for m in new_from_them:
            state["seen_messages"][m["id"]] = "attempting"
        store.save(state)

        try:
            following = ig.is_following(user_id)
        except ig.GraphAPIError as e:
            print(f"is_following failed for @{username}: {e}")
            continue

        user_state = active_users[username]
        try:
            if following:
                ig.send_dm(user_id, pick(messages, "link_delivery", username=username, link=user_state["link"]))
                user_state["stage"] = "DONE"
            elif user_state["follow_nudges"] < FOLLOW_NUDGE_LIMIT:
                ig.send_dm(user_id, pick(messages, "follow_required", username=username))
                user_state["follow_nudges"] += 1
                user_state["stage"] = "AWAITING_FOLLOW_CONFIRM"
            else:
                ig.send_dm(user_id, pick(messages, "follow_limit_reached", username=username))
                user_state["stage"] = "GAVE_UP"
            guard.record_send(state)
        except ig.GraphAPIError as e:
            print(f"send_dm failed for @{username}: {e}")
            continue

        state["users"][username] = user_state
        store.save(state)
        print(f"@{username} -> {user_state['stage']}")
        guard.jitter_sleep()

    store.save(state)


if __name__ == "__main__":
    main()
