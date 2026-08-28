"""Confirm the token in .env can list media before you deploy. Run this first."""
import ig_client as ig

try:
    posts = ig.list_recent_media(limit=1)
    print(f"OK — token works, IG_USER_ID={ig.IG_USER_ID}, {len(posts)} post(s) visible")
except ig.GraphAPIError as e:
    print(f"FAILED: {e}")
