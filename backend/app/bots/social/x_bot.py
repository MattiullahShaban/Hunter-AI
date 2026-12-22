"""X (Twitter) API v2 recent search — real posts from the last ~30 days (plan-dependent)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from app.bots.social.price_extract import extract_prices
from app.core.config import Settings
from app.models.schemas import SocialMention, SourceResult

SEARCH_URL = "https://api.twitter.com/2/tweets/search/recent"


async def fetch_x(
    settings: Settings,
    query: str,
    hashtags: list[str],
) -> tuple[list[SocialMention], SourceResult]:
    if not settings.x_bearer_token:
        return [], SourceResult(
            source="x",
            ok=False,
            error="X_BEARER_TOKEN is required. Create an app at https://developer.x.com/",
        )

    tag_q = " OR ".join(f"#{h.lstrip('#')}" for h in hashtags[:3] if h)
    search_q = f"({query}) ({tag_q})" if tag_q else query
    search_q = f"({search_q}) -is:retweet lang:en"

    # Recent search window is typically 7 days on Essential/Basic; we still request max available.
    start = datetime.now(timezone.utc) - timedelta(days=min(settings.lookback_days, 7))
    params = {
        "query": search_q[:512],
        "max_results": 50,
        "start_time": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tweet.fields": "created_at,public_metrics,lang",
        "expansions": "author_id",
    }
    headers = {"Authorization": f"Bearer {settings.x_bearer_token}"}

    mentions: list[SocialMention] = []
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(SEARCH_URL, params=params, headers=headers, timeout=45.0)
            if resp.status_code == 402 or resp.status_code == 403:
                return [], SourceResult(
                    source="x",
                    ok=False,
                    error=f"X API denied ({resp.status_code}): {resp.text[:300]}. A paid X API plan may be required.",
                )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="x", ok=False, error=str(exc))

    for tweet in data.get("data", []) or []:
        text = tweet.get("text") or ""
        metrics = tweet.get("public_metrics") or {}
        engagement = int(metrics.get("like_count") or 0) + int(metrics.get("retweet_count") or 0) + int(
            metrics.get("reply_count") or 0
        )
        prices, currency = extract_prices(text)
        created = None
        if tweet.get("created_at"):
            created = datetime.fromisoformat(tweet["created_at"].replace("Z", "+00:00"))
        tid = tweet.get("id")
        mentions.append(
            SocialMention(
                source="x",
                post_id=str(tid),
                text=text,
                url=f"https://x.com/i/web/status/{tid}" if tid else None,
                created_at=created,
                engagement=engagement,
                inferred_product=text[:120],
                price_mentions=prices,
                currency_guess=currency,
                raw={"metrics": metrics},
            )
        )

    return mentions, SourceResult(source="x", ok=True, item_count=len(mentions))
