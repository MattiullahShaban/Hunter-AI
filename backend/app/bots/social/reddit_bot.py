"""Reddit official API via PRAW — last 30 days of product discussion."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from app.bots.social.price_extract import extract_prices
from app.core.config import Settings
from app.models.schemas import SocialMention, SourceResult


def _fetch_sync(
    settings: Settings,
    query: str,
    subreddits: list[str],
) -> list[SocialMention]:
    import praw

    if not settings.reddit_client_id or not settings.reddit_client_secret:
        raise RuntimeError(
            "REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET are required. "
            "Create an app at https://www.reddit.com/prefs/apps"
        )

    reddit = praw.Reddit(
        client_id=settings.reddit_client_id,
        client_secret=settings.reddit_client_secret,
        user_agent=settings.reddit_user_agent or "HunterAI/1.0",
    )
    reddit.read_only = True

    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.lookback_days)
    mentions: list[SocialMention] = []

    for sub_name in subreddits:
        sub_name = sub_name.strip().lstrip("r/")
        if not sub_name:
            continue
        try:
            subreddit = reddit.subreddit(sub_name)
            # search recent posts matching category query
            for submission in subreddit.search(query, sort="new", time_filter="month", limit=50):
                created = datetime.fromtimestamp(submission.created_utc, tz=timezone.utc)
                if created < cutoff:
                    continue
                text = f"{submission.title}\n{submission.selftext or ''}"
                prices, currency = extract_prices(text)
                mentions.append(
                    SocialMention(
                        source="reddit",
                        post_id=submission.id,
                        text=text[:2000],
                        url=f"https://www.reddit.com{submission.permalink}",
                        created_at=created,
                        engagement=int(submission.score or 0) + int(submission.num_comments or 0),
                        inferred_product=submission.title[:200],
                        price_mentions=prices,
                        currency_guess=currency,
                        raw={"subreddit": sub_name, "upvote_ratio": submission.upvote_ratio},
                    )
                )
        except Exception as exc:  # noqa: BLE001
            # continue other subs; surface via empty if all fail later
            mentions.append(
                SocialMention(
                    source="reddit",
                    post_id=f"error-{sub_name}",
                    text=f"Subreddit {sub_name} error: {exc}",
                    engagement=0,
                    inferred_product=None,
                    raw={"error": str(exc), "subreddit": sub_name},
                )
            )

    # Drop error placeholders from product pipeline but keep if nothing else
    real = [m for m in mentions if not str(m.post_id).startswith("error-")]
    if real:
        return real
    if mentions:
        raise RuntimeError(mentions[0].text)
    return []


async def fetch_reddit(
    settings: Settings,
    query: str,
    subreddits: list[str],
) -> tuple[list[SocialMention], SourceResult]:
    try:
        mentions = await asyncio.to_thread(_fetch_sync, settings, query, subreddits)
        return mentions, SourceResult(source="reddit", ok=True, item_count=len(mentions))
    except Exception as exc:  # noqa: BLE001
        return [], SourceResult(source="reddit", ok=False, error=str(exc))
