"""
Core bot loop.

How it works:
1. Stream the Reddit inbox for unread items.
2. For every username-mention, grab the *parent* comment (the one that
   mentioned the bot) and find its author.
3. Fetch that author's Reddit history (with hidden-profile fallback).
4. Pass the data to Claude for analysis.
5. Reply to the mentioning comment with the profile summary.
"""

import logging
import time
import praw
import prawcore

import config
from reddit_fetcher import fetch_user_data
from analyzer import analyze_user

logger = logging.getLogger(__name__)


def create_reddit_client() -> praw.Reddit:
    return praw.Reddit(
        client_id=config.REDDIT_CLIENT_ID,
        client_secret=config.REDDIT_CLIENT_SECRET,
        username=config.REDDIT_USERNAME,
        password=config.REDDIT_PASSWORD,
        user_agent=config.REDDIT_USER_AGENT,
    )


def get_target_author(mention) -> str | None:
    """
    The person who mentioned u/profilerEZ is not the target –
    the *parent* of that comment is the target.

    Comment tree:
      [u/SomeUser]  "I disagree with you"          ← target
        [u/AnotherPerson]  "u/profilerEZ profile this guy"  ← mention
    """
    try:
        parent = mention.parent()
        # parent can be a Comment or a Submission
        if hasattr(parent, "author") and parent.author:
            return str(parent.author)
    except Exception as e:
        logger.warning(f"Could not resolve parent of mention {mention.id}: {e}")
    return None


def format_reply(username: str, summary: str, profile_hidden: bool) -> str:
    hidden_note = (
        "\n\n> ⚠️ *This user's profile is set to private. "
        "Analysis is based on publicly searchable posts only — comments unavailable.*"
        if profile_hidden else ""
    )
    return (
        f"## 🔍 Profile: u/{username}\n\n"
        f"{summary}"
        f"{hidden_note}\n\n"
        "---\n"
        "*I am profilerEZ · mention me on any comment to profile its author*"
    )


def run():
    logger.info(f"profilerEZ starting as u/{config.REDDIT_USERNAME} …")
    reddit = create_reddit_client()

    # Verify login
    try:
        me = reddit.user.me()
        logger.info(f"Logged in as u/{me.name}")
    except Exception as e:
        logger.error(f"Login failed: {e}")
        raise

    logger.info("Listening for mentions in inbox …")

    while True:
        try:
            for mention in reddit.inbox.mentions(limit=10):
                if mention.new:
                    _handle_mention(reddit, mention)
                    mention.mark_read()
                    time.sleep(config.REPLY_COOLDOWN_SECONDS)

        except prawcore.exceptions.ResponseException as e:
            logger.warning(f"Reddit API error: {e}. Sleeping 60s …")
            time.sleep(60)
        except prawcore.exceptions.RequestException as e:
            logger.warning(f"Network error: {e}. Sleeping 30s …")
            time.sleep(30)
        except Exception as e:
            logger.exception(f"Unexpected error: {e}")
            time.sleep(30)

        # Poll every 30 seconds
        time.sleep(30)


def _handle_mention(reddit, mention):
    logger.info(f"New mention by u/{mention.author} in r/{mention.subreddit}")

    target_username = get_target_author(mention)
    if not target_username:
        logger.info("Could not find a target author – skipping.")
        return

    # Don't profile the bot itself or deleted accounts
    if target_username.lower() in (config.BOT_NAME, "[deleted]", "automoderator"):
        logger.info(f"Skipping self-profile or system account: {target_username}")
        return

    logger.info(f"Profiling u/{target_username} …")

    try:
        data = fetch_user_data(reddit, target_username)
    except prawcore.exceptions.NotFound:
        _safe_reply(mention, f"u/{target_username} doesn't seem to exist (deleted or suspended).")
        return
    except Exception as e:
        logger.error(f"Error fetching data for u/{target_username}: {e}")
        _safe_reply(mention, f"Sorry, I hit an error fetching data for u/{target_username}.")
        return

    if not data["posts"] and not data["comments"]:
        _safe_reply(
            mention,
            f"u/{target_username} has no public post/comment history I can analyze. "
            "Their account may be brand new or fully private.",
        )
        return

    logger.info("Sending data to Claude for analysis …")
    try:
        summary = analyze_user(data)
    except Exception as e:
        logger.error(f"Claude analysis error: {e}")
        _safe_reply(mention, "Sorry, I had trouble generating the profile. Try again later.")
        return

    reply_text = format_reply(target_username, summary, data["profile_hidden"])
    _safe_reply(mention, reply_text)
    logger.info(f"Replied with profile of u/{target_username}")


def _safe_reply(comment, text: str):
    try:
        comment.reply(text)
    except Exception as e:
        logger.error(f"Failed to post reply: {e}")
