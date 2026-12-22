"""Social bot — Google News (no key) + YouTube (free Google API key)."""

from __future__ import annotations

import asyncio
from typing import Any

from app.bots.social.google_news import fetch_google_news
from app.bots.social.youtube_bot import fetch_youtube
from app.core.config import Settings, get_settings
from app.models.schemas import CATEGORY_QUERIES, Category, SocialMention, SourceResult


async def run_social_bot(
    category: Category,
    custom_query: str | None = None,
    settings: Settings | None = None,
) -> tuple[list[SocialMention], list[SourceResult]]:
    settings = settings or get_settings()
    meta: dict[str, Any] = CATEGORY_QUERIES[category]
    query = (custom_query or meta["query"]).strip()

    tasks = [
        fetch_google_news(settings, query),
        fetch_youtube(settings, query),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    mentions: list[SocialMention] = []
    sources: list[SourceResult] = []
    names = ["google_news", "youtube"]

    for name, result in zip(names, results, strict=True):
        if isinstance(result, Exception):
            sources.append(SourceResult(source=name, ok=False, error=str(result)))
            continue
        items, source = result
        mentions.extend(items)
        sources.append(source)

    return mentions, sources
