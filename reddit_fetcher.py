"""
Fetches a Reddit user's post and comment history.

Normal profiles  → use redditor.submissions / redditor.comments directly.
Hidden profiles  → Reddit hides the profile page, but public posts/comments
                   still appear in search results.  We fall back to:
                     reddit.subreddit("all").search("author:USERNAME")
                   which bypasses the profile-privacy setting.
"""

import logging
import prawcore
import praw

import config

logger = logging.getLogger(__name__)


def _profile_hidden(redditor) -> bool:
    """Return True if the user has hidden their profile."""
    try:
        # Accessing .created_utc forces a network round-trip;
        # a Forbidden error means the profile is private.
        _ = redditor.created_utc
        return False
    except prawcore.exceptions.Forbidden:
        return True
    except prawcore.exceptions.NotFound:
        return False  # suspended / deleted – not hidden


def _fetch_via_search(reddit: praw.Reddit, username: str) -> dict:
    """
    Fallback for hidden profiles.
    Reddit search with 'author:<username>' returns public posts even when
    the profile page itself is locked.  Comments cannot be retrieved this way,
    so we return an empty list for comments.
    """
    logger.info(f"Profile is hidden – falling back to search for u/{username}")
    posts = []
    try:
        results = reddit.subreddit("all").search(
            f"author:{username}",
            sort="new",
            limit=config.MAX_POSTS_TO_FETCH,
        )
        for submission in results:
            posts.append({
                "title": submission.title,
                "subreddit": str(submission.subreddit),
                "score": submission.score,
                "text": submission.selftext[:500] if submission.selftext else "",
                "url": submission.url,
                "is_self": submission.is_self,
            })
    except Exception as e:
        logger.warning(f"Search fallback error for u/{username}: {e}")

    return {
        "username": username,
        "profile_hidden": True,
        "account_age_days": None,
        "total_karma": None,
        "posts": posts,
        "comments": [],   # not available for hidden profiles via search
        "active_subreddits": _top_subreddits(posts, []),
    }


def fetch_user_data(reddit: praw.Reddit, username: str) -> dict:
    """
    Main entry point.  Returns a dict with all profile data we could collect.
    """
    redditor = reddit.redditor(username)

    if _profile_hidden(redditor):
        return _fetch_via_search(reddit, username)

    # ── Normal (public) profile ──────────────────────────────────────────────
    posts = []
    comments = []

    try:
        for submission in redditor.submissions.new(limit=config.MAX_POSTS_TO_FETCH):
            posts.append({
                "title": submission.title,
                "subreddit": str(submission.subreddit),
                "score": submission.score,
                "text": submission.selftext[:500] if submission.selftext else "",
                "url": submission.url,
                "is_self": submission.is_self,
            })
    except Exception as e:
        logger.warning(f"Could not fetch posts for u/{username}: {e}")

    try:
        for comment in redditor.comments.new(limit=config.MAX_COMMENTS_TO_FETCH):
            comments.append({
                "subreddit": str(comment.subreddit),
                "body": comment.body[:300],
                "score": comment.score,
            })
    except Exception as e:
        logger.warning(f"Could not fetch comments for u/{username}: {e}")

    # Account metadata
    account_age_days = None
    total_karma = None
    try:
        import datetime
        created = datetime.datetime.utcfromtimestamp(redditor.created_utc)
        account_age_days = (datetime.datetime.utcnow() - created).days
        total_karma = redditor.link_karma + redditor.comment_karma
    except Exception:
        pass

    return {
        "username": username,
        "profile_hidden": False,
        "account_age_days": account_age_days,
        "total_karma": total_karma,
        "posts": posts,
        "comments": comments,
        "active_subreddits": _top_subreddits(posts, comments),
    }


def _top_subreddits(posts: list, comments: list) -> list[str]:
    from collections import Counter
    subs = [p["subreddit"] for p in posts] + [c["subreddit"] for c in comments]
    return [sub for sub, _ in Counter(subs).most_common(10)]
