"""Poll active flows for new keyword comments; public-reply + private-reply DM.

Each comment is locked in state BEFORE any API call, so a crash mid-send
can't cause a duplicate reply on the next cron run.
"""
import os
import random
import time

import yaml

import ig_client as ig
import rate_guard as guard
import store

ROOT = os.path.dirname(__file__)
IG_HANDLE = os.environ.get("IG_HANDLE", "").lstrip("@")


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

    flows = [f for f in load_yaml("flows.yaml").get("flows", []) if f.get("active")]
    if not flows:
        print("no active flows")
        return
    messages = load_yaml("messages.yaml")
    state = store.load()

    for flow in flows:
        post_id, keyword, link = str(flow["post_id"]), flow["keyword"].lower(), flow.get("link", "")
        try:
            comments = ig.list_comments(post_id)
        except ig.GraphAPIError as e:
            print(f"list_comments failed for {post_id}: {e}")
            continue

        for c in comments:
            cid = c["id"]
            if cid in state["seen_comments"] or c.get("parent_id"):
                continue
            if keyword not in (c.get("text") or "").lower():
                continue

            username = c.get("username", "there")
            if state["users"].get(username, {}).get("stage") in ("AWAITING_FOLLOW_CONFIRM", "AWAITING_YES"):
                state["seen_comments"][cid] = "duplicate_user"
                store.save(state)
                continue
            if guard.roll_random_skip():
                state["seen_comments"][cid] = "random_skip"
                store.save(state)
                continue
            if not guard.under_cap(state):
                print("hourly send cap reached — deferring rest to next run")
                break

            state["seen_comments"][cid] = "attempting"
            store.save(state)

            try:
                ig.reply_to_comment(cid, pick(messages, "comment_reply", username=username))
                guard.jitter_sleep()
                ig.send_private_reply(cid, pick(messages, "private_reply_first_dm", username=username))
                guard.record_send(state)
            except ig.GraphAPIError as e:
                print(f"send failed for @{username}: {e}")
                state["seen_comments"][cid] = f"failed: {e}"
                store.save(state)
                continue

            state["seen_comments"][cid] = "awaiting_yes"
            state["users"][username] = {
                "stage": "AWAITING_YES",
                "link": link,
                "follow_nudges": 0,
            }
            store.save(state)
            print(f"matched @{username} on post {post_id}")
            guard.jitter_sleep()

    store.save(state)


if __name__ == "__main__":
    main()
