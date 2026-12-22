"""Daraz catalog AJAX — same JSON the live storefront uses (real listings + sold counts)."""

from __future__ import annotations

import re

import httpx

from app.core.config import Settings
from app.models.schemas import MarketplaceProduct, SourceResult


def _parse_price(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value)
    # Daraz often encodes price as "Rs. 1,299" or "1299.00"
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


async def fetch_daraz_products(
    settings: Settings,
    query: str,
    category_path: str,
) -> tuple[list[MarketplaceProduct], SourceResult]:
    domain = settings.daraz_domain.strip().removeprefix("https://").removeprefix("http://")
    base = f"https://{domain}"
    # Prefer category browsing when path known; fall back to keyword search
    if category_path:
        url = f"{base}/{category_path.lstrip('/')}"
        params = {"ajax": "true", "sort": "popularity", "page": 1}
    else:
        url = f"{base}/catalog/"
        params = {"ajax": "true", "q": query, "sort": "popularity", "page": 1}

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": f"{base}/",
        "X-Requested-With": "XMLHttpRequest",
    }

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            resp = await client.get(url, params=params, headers=headers, timeout=45.0)
            if resp.status_code >= 400 or "application/json" not in resp.headers.get("content-type", ""):
                # Keyword search fallback
                resp = await client.get(
                    f"{base}/catalog/",
                    params={"ajax": "true", "q": query, "sort": "popularity", "page": 1},
                    headers=headers,
                    timeout=45.0,
                )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="daraz", ok=False, error=str(exc))

    list_items = (
        data.get("mods", {}).get("listItems")
        or data.get("listItems")
        or data.get("data", {}).get("products")
        or []
    )

    products: list[MarketplaceProduct] = []
    for item in list_items:
        item_id = str(item.get("itemId") or item.get("nid") or item.get("productId") or "")
        title = item.get("name") or item.get("title") or "Untitled"
        price = _parse_price(item.get("price") or item.get("priceShow") or item.get("actualPrice"))
        currency = None
        price_show = str(item.get("priceShow") or "")
        if "Rs" in price_show or "PKR" in price_show.upper():
            currency = "PKR"
        elif "$" in price_show:
            currency = "USD"

        sold_raw = item.get("itemSoldCntShow") or item.get("sold") or item.get("itemSold") or item.get("volume")
        sold_count = None
        if sold_raw is not None:
            text = str(sold_raw).lower().replace(",", "").replace("+", "")
            mult = 1
            if "k" in text:
                mult = 1000
                text = text.replace("k", "")
            digits = re.sub(r"[^\d.]", "", text)
            try:
                sold_count = int(float(digits) * mult) if digits else None
            except ValueError:
                sold_count = None

        # Daraz sold counts are cumulative; treat as demand signal for last-30d ranking
        item_url = item.get("itemUrl") or item.get("productUrl")
        if item_url and item_url.startswith("//"):
            item_url = "https:" + item_url
        elif item_url and item_url.startswith("/"):
            item_url = base + item_url

        image = item.get("image") or item.get("img") or item.get("thumbnail")
        if image and str(image).startswith("//"):
            image = "https:" + str(image)

        rating = item.get("ratingScore") or item.get("rating")
        try:
            rating_f = float(rating) if rating is not None else None
        except (TypeError, ValueError):
            rating_f = None

        review_count = item.get("review") or item.get("itemReviews") or item.get("reviewCount")
        try:
            review_i = int(float(str(review_count).replace(",", ""))) if review_count is not None else None
        except (TypeError, ValueError):
            review_i = None

        products.append(
            MarketplaceProduct(
                source="daraz",
                product_id=item_id or title[:40],
                title=str(title),
                price=price,
                currency=currency,
                url=item_url,
                image_url=str(image) if image else None,
                sold_count_30d=sold_count,
                rating=rating_f,
                review_count=review_i,
                raw={"brandName": item.get("brandName"), "location": item.get("location")},
            )
        )

    if not products:
        return [], SourceResult(
            source="daraz",
            ok=False,
            error="Daraz returned no products. Check DARAZ_DOMAIN or try another category.",
        )

    return products, SourceResult(source="daraz", ok=True, item_count=len(products))
