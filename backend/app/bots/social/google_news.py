"""Google News RSS — Pakistan product talk, no API key required."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import httpx

from app.bots.social.price_extract import extract_prices
from app.core.config import Settings
from app.models.schemas import SocialMention, SourceResult

RSS_URL = "https://news.google.com/rss/search"


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, IndexError):
        return None


async def fetch_google_news(
    settings: Settings,
    query: str,
) -> tuple[list[SocialMention], SourceResult]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.lookback_days)
    # Bias toward Pakistan market chatter
    search = f"{query} Pakistan OR Daraz OR PriceOye"
    params = {
        "q": search,
        "hl": "en-PK",
        "gl": "PK",
        "ceid": "PK:en",
    }
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
        "Accept-Language": "en-PK,en;q=0.9",
    }

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            resp = await client.get(RSS_URL, params=params, headers=headers, timeout=30.0)
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="google_news", ok=False, error=str(exc))

    channel = root.find("channel")
    if channel is None:
        return [], SourceResult(source="google_news", ok=False, error="Invalid Google News RSS")

    mentions: list[SocialMention] = []
    for item in channel.findall("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        description = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        description = re.sub(r"\s+", " ", description).strip()
        source_name = item.findtext("source") or "Google News"
        created = _parse_date(item.findtext("pubDate"))
        if created and created < cutoff:
            continue

        text = f"{title}\n{description}"
        prices, currency = extract_prices(text)
        # Engagement proxy: recency weight (newer = higher)
        engagement = 10
        if created:
            age_hours = max(1.0, (datetime.now(timezone.utc) - created).total_seconds() / 3600)
            engagement = int(max(5, 200 / age_hours))

        guid = (item.findtext("guid") or link or title)[:180]
        mentions.append(
            SocialMention(
                source="google_news",
                post_id=guid,
                text=text[:2000],
                url=link or None,
                created_at=created,
                engagement=engagement,
                inferred_product=title[:200],
                price_mentions=prices,
                currency_guess=currency or "PKR",
                raw={"publisher": source_name, "query": query},
            )
        )

    return mentions, SourceResult(source="google_news", ok=True, item_count=len(mentions))
