"""YouTube Data API v3 — free Google API key; strong product-demand signal in Pakistan."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from app.bots.social.price_extract import extract_prices
from app.core.config import Settings
from app.models.schemas import SocialMention, SourceResult

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


async def fetch_youtube(
    settings: Settings,
    query: str,
) -> tuple[list[SocialMention], SourceResult]:
    if not settings.youtube_api_key:
        return [], SourceResult(
            source="youtube",
            ok=False,
            error=(
                "YOUTUBE_API_KEY required. Free key: Google Cloud Console → "
                "enable YouTube Data API v3 → Create API key. "
                "https://console.cloud.google.com/apis/library/youtube.googleapis.com"
            ),
        )

    published_after = (
        datetime.now(timezone.utc) - timedelta(days=settings.lookback_days)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    search_q = f"{query} Pakistan review OR unboxing OR price"

    params = {
        "part": "snippet",
        "q": search_q,
        "type": "video",
        "order": "viewCount",
        "publishedAfter": published_after,
        "maxResults": 25,
        "regionCode": "PK",
        "relevanceLanguage": "en",
        "key": settings.youtube_api_key,
    }

    async with httpx.AsyncClient() as client:
        try:
            search_resp = await client.get(SEARCH_URL, params=params, timeout=30.0)
            if search_resp.status_code >= 400:
                return [], SourceResult(
                    source="youtube",
                    ok=False,
                    error=f"YouTube search {search_resp.status_code}: {search_resp.text[:300]}",
                )
            search_data = search_resp.json()
            video_ids = [
                item["id"]["videoId"]
                for item in search_data.get("items") or []
                if item.get("id", {}).get("videoId")
            ]
            if not video_ids:
                return [], SourceResult(source="youtube", ok=True, item_count=0)

            videos_resp = await client.get(
                VIDEOS_URL,
                params={
                    "part": "snippet,statistics",
                    "id": ",".join(video_ids),
                    "key": settings.youtube_api_key,
                },
                timeout=30.0,
            )
            videos_resp.raise_for_status()
            videos = videos_resp.json().get("items") or []
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="youtube", ok=False, error=str(exc))

    mentions: list[SocialMention] = []
    for video in videos:
        snippet = video.get("snippet") or {}
        stats = video.get("statistics") or {}
        title = snippet.get("title") or ""
        description = snippet.get("description") or ""
        text = f"{title}\n{description}"
        prices, currency = extract_prices(text)
        views = int(stats.get("viewCount") or 0)
        likes = int(stats.get("likeCount") or 0)
        comments = int(stats.get("commentCount") or 0)
        created = None
        if snippet.get("publishedAt"):
            created = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
        vid = video.get("id")
        mentions.append(
            SocialMention(
                source="youtube",
                post_id=str(vid),
                text=text[:2000],
                url=f"https://www.youtube.com/watch?v={vid}" if vid else None,
                created_at=created,
                engagement=views + likes * 5 + comments * 10,
                inferred_product=title[:200],
                price_mentions=prices,
                currency_guess=currency or "PKR",
                raw={"channel": snippet.get("channelTitle"), "views": views},
            )
        )

    return mentions, SourceResult(source="youtube", ok=True, item_count=len(mentions))
