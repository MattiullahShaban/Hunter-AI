"""Amazon Product Advertising API 5.0 — real catalog search + sales rank."""

from __future__ import annotations

import asyncio

from app.core.config import Settings
from app.models.schemas import MarketplaceProduct, SourceResult

# python-amazon-paapi country codes
_COUNTRY_MAP = {
    "US": "US",
    "UK": "UK",
    "DE": "DE",
    "FR": "FR",
    "IT": "IT",
    "ES": "ES",
    "IN": "IN",
    "JP": "JP",
    "CA": "CA",
    "AU": "AU",
}


def _search_sync(settings: Settings, query: str, search_index: str) -> list[MarketplaceProduct]:
    from amazon_paapi import AmazonApi
    from amazon_paapi.errors.exceptions import AmazonError
    from amazon_paapi.sdk.models.sort_by import SortBy

    if not (settings.amazon_access_key and settings.amazon_secret_key and settings.amazon_partner_tag):
        raise RuntimeError(
            "AMAZON_ACCESS_KEY, AMAZON_SECRET_KEY, and AMAZON_PARTNER_TAG are required. "
            "Apply at https://affiliate-program.amazon.com/ and enable PA-API."
        )

    country = _COUNTRY_MAP.get(settings.amazon_country.upper(), "US")
    api = AmazonApi(
        settings.amazon_access_key,
        settings.amazon_secret_key,
        settings.amazon_partner_tag,
        country,
        throttling=1,
    )

    try:
        result = api.search_items(
            keywords=query,
            search_index=search_index or "All",
            item_count=10,
            sort_by=SortBy.FEATURED,
        )
    except AmazonError as exc:
        raise RuntimeError(f"Amazon PA-API error: {exc}") from exc

    products: list[MarketplaceProduct] = []
    items = getattr(result, "items", None) or []
    for item in items:
        asin = getattr(item, "asin", None) or ""
        title = None
        if getattr(item, "item_info", None) and getattr(item.item_info, "title", None):
            title = getattr(item.item_info.title, "display_value", None)
        title = title or asin or "Untitled"

        price = None
        currency = None
        if getattr(item, "offers", None) and item.offers.listings:
            listing = item.offers.listings[0]
            if listing.price:
                price = getattr(listing.price, "amount", None)
                currency = getattr(listing.price, "currency", None)

        sales_rank = None
        if getattr(item, "browse_node_info", None) and item.browse_node_info.website_sales_ranks:
            ranks = item.browse_node_info.website_sales_ranks
            if ranks:
                sales_rank = getattr(ranks[0], "sales_rank", None)

        rating = None
        review_count = None
        if getattr(item, "customer_reviews", None):
            rating = getattr(item.customer_reviews, "star_rating", None)
            if rating is not None:
                rating = getattr(rating, "value", rating)
            review_count = getattr(item.customer_reviews, "count", None)

        image_url = None
        if getattr(item, "images", None) and item.images.primary:
            large = getattr(item.images.primary, "large", None)
            medium = getattr(item.images.primary, "medium", None)
            image_url = getattr(large, "url", None) or getattr(medium, "url", None)

        # Invert sales rank into a demand proxy (lower rank = more sold)
        sold_proxy = None
        if isinstance(sales_rank, int) and sales_rank > 0:
            sold_proxy = max(1, int(100_000 / sales_rank))

        products.append(
            MarketplaceProduct(
                source="amazon",
                product_id=str(asin),
                title=str(title),
                price=float(price) if price is not None else None,
                currency=currency,
                url=getattr(item, "detail_page_url", None),
                image_url=image_url,
                sold_count_30d=sold_proxy,
                sales_rank=sales_rank if isinstance(sales_rank, int) else None,
                rating=float(rating) if rating is not None else None,
                review_count=int(review_count) if review_count is not None else None,
                raw={"asin": asin, "search_index": search_index},
            )
        )
    return products


async def fetch_amazon_products(
    settings: Settings,
    query: str,
    search_index: str,
) -> tuple[list[MarketplaceProduct], SourceResult]:
    try:
        products = await asyncio.to_thread(_search_sync, settings, query, search_index)
        return products, SourceResult(source="amazon", ok=True, item_count=len(products))
    except Exception as exc:  # noqa: BLE001
        return [], SourceResult(source="amazon", ok=False, error=str(exc))
