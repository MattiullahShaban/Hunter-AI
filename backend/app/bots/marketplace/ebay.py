"""eBay Browse API — sold/active listings with real marketplace pricing."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import Settings
from app.models.schemas import MarketplaceProduct, SourceResult

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
BROWSE_SEARCH = "https://api.ebay.com/buy/browse/v1/item_summary/search"


async def _get_app_token(settings: Settings, client: httpx.AsyncClient) -> str:
    if not settings.ebay_client_id or not settings.ebay_client_secret:
        raise RuntimeError(
            "EBAY_CLIENT_ID and EBAY_CLIENT_SECRET are required. "
            "Create an app at https://developer.ebay.com/"
        )
    basic = base64.b64encode(
        f"{settings.ebay_client_id}:{settings.ebay_client_secret}".encode()
    ).decode()
    resp = await client.post(
        TOKEN_URL,
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope",
        },
        timeout=30.0,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


async def fetch_ebay_products(
    settings: Settings,
    query: str,
    category_ids: list[str],
) -> tuple[list[MarketplaceProduct], SourceResult]:
    since = datetime.now(timezone.utc) - timedelta(days=settings.lookback_days)
    # ISO-8601 filter for items listed/sold activity window used by Browse API
    filter_parts = [
        f"listingDate:[{since.strftime('%Y-%m-%dT%H:%M:%S.000Z')}..]",
        "conditions:{NEW}",
        "buyingOptions:{FIXED_PRICE|AUCTION}",
    ]
    params: dict[str, str | int] = {
        "q": query,
        "limit": 50,
        "sort": "newlyListed",
        "filter": ",".join(filter_parts),
        "fieldgroups": "MATCHING_ITEMS,EXTENDED",
    }
    if category_ids:
        params["category_ids"] = ",".join(category_ids)

    async with httpx.AsyncClient() as client:
        try:
            token = await _get_app_token(settings, client)
            resp = await client.get(
                BROWSE_SEARCH,
                params=params,
                headers={
                    "Authorization": f"Bearer {token}",
                    "X-EBAY-C-MARKETPLACE-ID": settings.ebay_marketplace_id,
                    "Accept": "application/json",
                },
                timeout=45.0,
            )
            if resp.status_code == 400:
                # Retry without listingDate filter if marketplace rejects it
                params.pop("filter", None)
                params["filter"] = "conditions:{NEW}"
                resp = await client.get(
                    BROWSE_SEARCH,
                    params=params,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "X-EBAY-C-MARKETPLACE-ID": settings.ebay_marketplace_id,
                        "Accept": "application/json",
                    },
                    timeout=45.0,
                )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="ebay", ok=False, error=str(exc))

    products: list[MarketplaceProduct] = []
    for item in data.get("itemSummaries", []):
        price_info = item.get("price") or {}
        marketing = item.get("marketingPrice") or {}
        current = price_info.get("value")
        try:
            price = float(current) if current is not None else None
        except (TypeError, ValueError):
            price = None

        sold = None
        for key in ("estimatedAvailabilities",):
            for avail in item.get(key, []) or []:
                if avail.get("estimatedSoldQuantity") is not None:
                    try:
                        sold = int(avail["estimatedSoldQuantity"])
                    except (TypeError, ValueError):
                        pass

        # Proxy for recent demand when sold qty missing: watch count + bid count
        if sold is None:
            watch = item.get("watchCount") or 0
            bids = (item.get("bidCount") or 0)
            try:
                sold = int(watch) + int(bids)
            except (TypeError, ValueError):
                sold = None

        products.append(
            MarketplaceProduct(
                source="ebay",
                product_id=str(item.get("itemId") or item.get("epid") or ""),
                title=item.get("title") or "Untitled",
                price=price,
                currency=price_info.get("currency") or marketing.get("discountPrice", {}).get("currency"),
                url=item.get("itemWebUrl") or item.get("itemAffiliateWebUrl"),
                image_url=(item.get("image") or {}).get("imageUrl"),
                sold_count_30d=sold,
                rating=None,
                review_count=None,
                raw={
                    "condition": item.get("condition"),
                    "seller": (item.get("seller") or {}).get("username"),
                    "itemLocation": item.get("itemLocation"),
                },
            )
        )

    return products, SourceResult(source="ebay", ok=True, item_count=len(products))
