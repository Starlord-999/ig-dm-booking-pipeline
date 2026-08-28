"""Print recent post IDs so you can fill flows.yaml. Usage: python list_media.py [limit]"""
import sys

import ig_client as ig

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 25
for post in ig.list_recent_media(limit):
    print(f"{post['id']}  {post.get('media_type')}  {(post.get('caption') or '')[:60]}")
