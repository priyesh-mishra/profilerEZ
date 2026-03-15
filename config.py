import os
from dotenv import load_dotenv

load_dotenv()

# Reddit credentials
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
REDDIT_USERNAME = os.getenv("REDDIT_USERNAME", "Acceptable_Repair811")
REDDIT_PASSWORD = os.getenv("REDDIT_PASSWORD")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", f"profilerEZ/1.0 by u/Acceptable_Repair811")

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Bot behaviour
MAX_POSTS_TO_FETCH = int(os.getenv("MAX_POSTS_TO_FETCH", 100))
MAX_COMMENTS_TO_FETCH = int(os.getenv("MAX_COMMENTS_TO_FETCH", 100))
REPLY_COOLDOWN_SECONDS = int(os.getenv("REPLY_COOLDOWN_SECONDS", 5))

BOT_NAME = REDDIT_USERNAME.lower()


def validate():
    missing = []
    for var in ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_PASSWORD", "ANTHROPIC_API_KEY"]:
        if not os.getenv(var):
            missing.append(var)
    if missing:
        raise EnvironmentError(f"Missing required env vars: {', '.join(missing)}\nCopy .env.example to .env and fill in the values.")
