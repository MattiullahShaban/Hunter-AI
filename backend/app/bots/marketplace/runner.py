"""Marketplace bot — Pakistan-focused: Daraz + PriceOye (no API accounts needed)."""

from __future__ import annotations

import asyncio
from typing import Any

from app.bots.marketplace.daraz import fetch_daraz_products
from app.bots.marketplace.priceoye import fetch_priceoye_products
from app.core.config import Settings, get_settings
from app.models.schemas import CATEGORY_QUERIES, Category, MarketplaceProduct, SourceResult


async def run_marketplace_bot(
    category: Category,
    custom_query: str | None = None,
    settings: Settings | None = None,
) -> tuple[list[MarketplaceProduct], list[SourceResult]]:
    settings = settings or get_settings()
    meta: dict[str, Any] = CATEGORY_QUERIES[category]
    query = (custom_query or meta["query"]).strip()

    tasks = [
        fetch_daraz_products(settings, query, meta.get("daraz_path", "")),
        fetch_priceoye_products(settings, query),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    products: list[MarketplaceProduct] = []
    sources: list[SourceResult] = []
    names = ["daraz", "priceoye"]

    for name, result in zip(names, results, strict=True):
        if isinstance(result, Exception):
            sources.append(SourceResult(source=name, ok=False, error=str(result)))
            continue
        items, source = result
        products.extend(items)
        sources.append(source)

    return products, sources
