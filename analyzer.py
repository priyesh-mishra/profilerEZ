"""
Uses Claude to generate a user profile summary from Reddit activity data.
Streams the response so we get it fast even for large profiles.
"""

import anthropic
import config

client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _build_prompt(data: dict) -> str:
    username = data["username"]
    hidden = data["profile_hidden"]
    age = data.get("account_age_days")
    karma = data.get("total_karma")

    post_lines = "\n".join(
        f"  [{p['subreddit']}] {p['title']}" + (f" — {p['text'][:100]}" if p["text"] else "")
        for p in data["posts"][:40]
    )
    comment_lines = "\n".join(
        f"  [{c['subreddit']}] {c['body'][:150]}"
        for c in data["comments"][:60]
    )
    top_subs = ", ".join(data["active_subreddits"]) or "unknown"

    meta_lines = []
    if age is not None:
        meta_lines.append(f"Account age: {age} days")
    if karma is not None:
        meta_lines.append(f"Total karma: {karma:,}")
    if hidden:
        meta_lines.append("Note: profile was hidden – only public search results available (no comments)")

    meta_block = "\n".join(meta_lines) if meta_lines else "Metadata unavailable"

    return f"""You are profilerEZ, a Reddit user profiler bot.
Analyze the Reddit activity of u/{username} and produce a concise, structured summary.

--- METADATA ---
{meta_block}
Top subreddits: {top_subs}

--- RECENT POSTS (up to 40) ---
{post_lines or "(none found)"}

--- RECENT COMMENTS (up to 60) ---
{comment_lines or "(none found)"}

--- YOUR TASK ---
Write a Reddit comment (markdown, <400 words) summarising this user.
Include these sections (skip if data is insufficient):

**Interests & Hobbies** – topics they engage with most.
**Likely Location / Region** – clues from subreddits (city subs, sports teams, slang, etc.).
  Be careful: say "possibly" / "likely" – never assert location as fact.
**Personality & Tone** – how they come across (helpful, sarcastic, casual…).
**Active Communities** – top subreddits they frequent.
**Account Overview** – age, karma, posting habits.

End with a fun one-liner personality tag like: *"🎯 The Casual Tech Enthusiast from Probably-Canada"*

Keep it factual, light-hearted, and never insulting.
Do NOT make up information that isn't supported by the data.
If data is too sparse, say so honestly.
Start the reply directly (no preamble like "Sure!" or "Here is the profile").
"""


def analyze_user(data: dict) -> str:
    """
    Returns the full profile summary as a string.
    Uses streaming + adaptive thinking for best quality.
    """
    prompt = _build_prompt(data)

    full_text = ""
    with client.messages.stream(
        model="claude-opus-4-6",
        max_tokens=1024,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        for text in stream.text_stream:
            full_text += text

    return full_text.strip()
