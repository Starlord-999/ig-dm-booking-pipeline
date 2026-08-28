# ig-dm-booking-pipeline

Self-hosted Instagram comment-to-DM automation, no SaaS subscription. Comment a keyword on a post → public reply + private DM → follow-gate → deliver a link (a Google Calendar appointment link, or anything else).

Runs on a GitHub Actions cron. No server to host.

## How it works

`watch_comments.py` polls each active post in `flows.yaml` for new comments matching its keyword, public-replies, and sends a Private Reply DM asking the commenter to follow + reply YES.

`watch_dms.py` polls DM threads for replies from users waiting on that DM. If they follow the account, it sends the link. If not, it nudges up to `FOLLOW_NUDGE_LIMIT` times, then gives up gracefully.

Both scripts read/write `state.json` so a comment or message is never double-handled, even if a run crashes mid-send.

## Setup

1. **Instagram Business/Creator account** linked to a Facebook Page, plus a Meta Developer App with `instagram_manage_messages` and `instagram_manage_comments` permissions. Until Meta approves the app, this only works against accounts added as testers on the app.
2. Generate a long-lived Page/User token via the Graph API Explorer.
3. `cp .env.example .env` and fill in `IG_USER_ID`, `IG_ACCESS_TOKEN`, `IG_HANDLE`.
4. `pip install -r requirements.txt`
5. `python check_token.py` — must print OK before continuing.
6. `python list_media.py` to find the `post_id` for the post you want to automate.
7. Fill in `flows.yaml`: `post_id`, `keyword`, `link` (your Google Calendar appointment schedule URL), `active: true`.
8. Test locally: `python watch_comments.py` then `python watch_dms.py`.
9. Push to GitHub, add `IG_USER_ID`, `IG_ACCESS_TOKEN`, `IG_HANDLE` as repo **Secrets** (Settings → Secrets → Actions). The `poll.yml` workflow runs both scripts every 5 minutes and commits `state.json` back.

## Limits to know

- **Private Reply window:** 7 days from the comment.
- **DM reply window:** 24 hours from the user's last message — you can't DM cold.
- **Comment reply:** ≤300 chars, ≤4 hashtags, ≤1 URL, no all-caps.
- Public repos get unlimited GitHub Actions minutes; private repos get 2,000 free minutes/month, which a 5-minute cron will exceed.

## Booking

This bot only delivers a link. Point `link` in `flows.yaml` at a Google Calendar **appointment schedule** (calendar.google.com → Create → Appointment schedule → copy the public booking page link). No hosting, no database, no Docker or Vercel needed for the booking side.

Free scheduling only for now — Google Calendar appointment pages don't support built-in paid checkout. If you add paid offers later, a Stripe Payment Link sent as a second message is the lazy option before building anything custom.
