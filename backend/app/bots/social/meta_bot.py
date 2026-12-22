"""Meta Graph API — Instagram hashtag recent media + Facebook page search mentions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from app.bots.social.price_extract import extract_prices
from app.core.config import Settings
from app.models.schemas import SocialMention, SourceResult

GRAPH = "https://graph.facebook.com/v21.0"


async def fetch_meta(
    settings: Settings,
    query: str,
    hashtags: list[str],
) -> tuple[list[SocialMention], SourceResult]:
    if not settings.meta_access_token:
        return [], SourceResult(
            source="meta",
            ok=False,
            error=(
                "META_ACCESS_TOKEN is required for Facebook/Instagram. "
                "Create an app at https://developers.facebook.com/ and grant "
                "instagram_basic, instagram_manage_insights, pages_read_engagement."
            ),
        )

    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.lookback_days)
    mentions: list[SocialMention] = []
    errors: list[str] = []

    async with httpx.AsyncClient() as client:
        # Instagram Hashtag Search requires a Business/Creator IG account id
        if settings.meta_ig_business_account_id and hashtags:
            for tag in hashtags[:3]:
                tag = tag.lstrip("#")
                try:
                    ig_mentions = await _instagram_hashtag(
                        client, settings, tag, cutoff
                    )
                    mentions.extend(ig_mentions)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"instagram/#{tag}: {exc}")

        # Facebook pages search for product discussion
        try:
            fb_mentions = await _facebook_pages_search(client, settings, query, cutoff)
            mentions.extend(fb_mentions)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"facebook: {exc}")

    if mentions:
        return mentions, SourceResult(source="meta", ok=True, item_count=len(mentions))

    err = "; ".join(errors) if errors else "No Meta results. Ensure IG business account + permissions."
    return [], SourceResult(source="meta", ok=False, error=err)


async def _instagram_hashtag(
    client: httpx.AsyncClient,
    settings: Settings,
    tag: str,
    cutoff: datetime,
) -> list[SocialMention]:
    # 1) resolve hashtag id
    resp = await client.get(
        f"{GRAPH}/ig_hashtag_search",
        params={
            "user_id": settings.meta_ig_business_account_id,
            "q": tag,
            "access_token": settings.meta_access_token,
        },
        timeout=30.0,
    )
    resp.raise_for_status()
    data = resp.json().get("data") or []
    if not data:
        return []
    hashtag_id = data[0]["id"]

    # 2) recent media
    media_resp = await client.get(
        f"{GRAPH}/{hashtag_id}/recent_media",
        params={
            "user_id": settings.meta_ig_business_account_id,
            "fields": "id,caption,media_type,permalink,timestamp,like_count,comments_count",
            "access_token": settings.meta_access_token,
        },
        timeout=45.0,
    )
    media_resp.raise_for_status()
    media = media_resp.json().get("data") or []

    out: list[SocialMention] = []
    for item in media:
        ts = item.get("timestamp")
        created = datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
        if created and created < cutoff:
            continue
        caption = item.get("caption") or ""
        prices, currency = extract_prices(caption)
        engagement = int(item.get("like_count") or 0) + int(item.get("comments_count") or 0)
        out.append(
            SocialMention(
                source="instagram",
                post_id=str(item.get("id")),
                text=caption[:2000],
                url=item.get("permalink"),
                created_at=created,
                engagement=engagement,
                inferred_product=(caption.split("\n")[0][:120] if caption else f"#{tag}"),
                price_mentions=prices,
                currency_guess=currency,
                raw={"hashtag": tag, "media_type": item.get("media_type")},
            )
        )
    return out


async def _facebook_pages_search(
    client: httpx.AsyncClient,
    settings: Settings,
    query: str,
    cutoff: datetime,
) -> list[SocialMention]:
    resp = await client.get(
        f"{GRAPH}/pages/search",
        params={
            "q": query,
            "fields": "id,name,fan_count,link,about",
            "limit": 25,
            "access_token": settings.meta_access_token,
        },
        timeout=45.0,
    )
    # pages/search requires App Review in many cases
    if resp.status_code >= 400:
        raise RuntimeError(f"Facebook pages/search {resp.status_code}: {resp.text[:250]}")

    out: list[SocialMention] = []
    for page in resp.json().get("data") or []:
        about = page.get("about") or ""
        name = page.get("name") or ""
        text = f"{name}\n{about}"
        prices, currency = extract_prices(text)
        out.append(
            SocialMention(
                source="facebook",
                post_id=str(page.get("id")),
                text=text[:2000],
                url=page.get("link"),
                created_at=datetime.now(timezone.utc),
                engagement=int(page.get("fan_count") or 0),
                inferred_product=name[:200],
                price_mentions=prices,
                currency_guess=currency,
                raw={"type": "page"},
            )
        )
    # Facebook page objects are not time-filtered the same way; keep as demand signal
    _ = cutoff
    return out
