"""Thin wrapper over the Instagram Graph API: comments, private replies, DMs, follow status."""
import os
from pathlib import Path

import requests

ENV_FILE = Path(__file__).parent / ".env"
if ENV_FILE.exists():
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

IG_USER_ID = os.environ["IG_USER_ID"]
ACCESS_TOKEN = os.environ["IG_ACCESS_TOKEN"]
API_VERSION = "v21.0"
GRAPH_URL = f"https://graph.facebook.com/{API_VERSION}"

_page_token_cache = None


class GraphAPIError(RuntimeError):
    pass


def _page_token() -> str:
    """Messaging endpoints need a Page-scoped token, not the user token."""
    global _page_token_cache
    if _page_token_cache:
        return _page_token_cache
    resp = requests.get(
        f"{GRAPH_URL}/me/accounts",
        params={"access_token": ACCESS_TOKEN, "fields": "access_token,instagram_business_account"},
        timeout=30,
    )
    _raise_if_error(resp)
    for page in resp.json().get("data", []):
        if (page.get("instagram_business_account") or {}).get("id") == IG_USER_ID:
            _page_token_cache = page["access_token"]
            return _page_token_cache
    raise GraphAPIError(f"No Page linked to IG_USER_ID={IG_USER_ID}")


def _raise_if_error(resp: requests.Response) -> None:
    if not resp.ok:
        raise GraphAPIError(f"{resp.request.method} {resp.url} -> {resp.status_code} {resp.text[:300]}")


def _request(method: str, path: str, messaging: bool = False, **kwargs) -> dict:
    token = _page_token() if messaging else ACCESS_TOKEN
    kwargs.setdefault("params", {})["access_token"] = token
    resp = requests.request(method, f"{GRAPH_URL}/{path}", timeout=30, **kwargs)
    _raise_if_error(resp)
    return resp.json()


def list_recent_media(limit: int = 25) -> list[dict]:
    data = _request("GET", f"{IG_USER_ID}/media", params={"fields": "id,permalink,caption,media_type"})
    return data.get("data", [])[:limit]


def list_comments(media_id: str, limit: int = 50) -> list[dict]:
    data = _request(
        "GET", f"{media_id}/comments",
        params={"fields": "id,text,username,parent_id", "limit": limit},
    )
    return data.get("data", [])


def reply_to_comment(comment_id: str, text: str) -> None:
    _request("POST", f"{comment_id}/replies", data={"message": text})


def send_private_reply(comment_id: str, text: str) -> None:
    """First DM to a commenter. Only valid within 7 days of the comment."""
    _request(
        "POST", f"{IG_USER_ID}/messages", messaging=True,
        json={"recipient": {"comment_id": comment_id}, "message": {"text": text}},
    )


def send_dm(recipient_id: str, text: str) -> None:
    """Reply in an existing thread. Only valid within 24h of their last message."""
    _request(
        "POST", f"{IG_USER_ID}/messages", messaging=True,
        json={"recipient": {"id": recipient_id}, "message": {"text": text}},
    )


def list_conversations(limit: int = 50) -> list[dict]:
    data = _request(
        "GET", f"{IG_USER_ID}/conversations", messaging=True,
        params={"platform": "instagram", "fields": "id,participants{id,username}", "limit": limit},
    )
    return data.get("data", [])


def list_thread_messages(conversation_id: str, limit: int = 10) -> list[dict]:
    data = _request(
        "GET", conversation_id, messaging=True,
        params={"fields": f"messages.limit({limit}){{id,from,created_time}}"},
    )
    return (data.get("messages") or {}).get("data", [])


def is_following(user_id: str) -> bool:
    """Only readable once a message thread with this user exists."""
    data = _request("GET", user_id, messaging=True, params={"fields": "is_user_follow_business"})
    return bool(data.get("is_user_follow_business"))
