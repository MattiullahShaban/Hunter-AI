"""AliExpress Affiliate API — sourcing prices with ship-to Pakistan (easy free app keys)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import httpx

from app.core.config import Settings
from app.models.schemas import MarketplaceProduct, SourceResult

API_URL = "https://api-sg.aliexpress.com/sync"


def _sign(params: dict[str, str], app_secret: str) -> str:
    ordered = "".join(f"{k}{params[k]}" for k in sorted(params))
    raw = f"{app_secret}{ordered}{app_secret}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest().upper()


async def fetch_aliexpress_products(
    settings: Settings,
    query: str,
) -> tuple[list[MarketplaceProduct], SourceResult]:
    if not settings.aliexpress_app_key or not settings.aliexpress_app_secret:
        return [], SourceResult(
            source="aliexpress",
            ok=False,
            error=(
                "ALIEXPRESS_APP_KEY and ALIEXPRESS_APP_SECRET required. "
                "Free signup: https://portals.aliexpress.com/ then create Affiliates API app "
                "at https://open.aliexpress.com/"
            ),
        )

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    params = {
        "method": "aliexpress.affiliate.product.query",
        "app_key": settings.aliexpress_app_key,
        "timestamp": timestamp,
        "format": "json",
        "v": "2.0",
        "sign_method": "md5",
        "keywords": query,
        "page_no": "1",
        "page_size": "20",
        "sort": "LAST_VOLUME_DESC",
        "target_currency": settings.aliexpress_currency or "PKR",
        "target_language": "EN",
        "ship_to_country": settings.aliexpress_ship_to or "PK",
        "tracking_id": settings.aliexpress_tracking_id or "default",
    }
    params["sign"] = _sign(params, settings.aliexpress_app_secret)

    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                API_URL,
                data=params,
                headers={"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
                timeout=45.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="aliexpress", ok=False, error=str(exc))

    # Response nesting varies by gateway version
    root = (
        data.get("aliexpress_affiliate_product_query_response")
        or data.get("resp_result")
        or data
    )
    if isinstance(root, dict) and "resp_result" in root:
        root = root["resp_result"]
    result = root.get("result") if isinstance(root, dict) else None
    if result is None and isinstance(root, dict):
        result = root
    products_node = {}
    if isinstance(result, dict):
        products_node = result.get("products") or result.get("products_nodes") or {}
    items = []
    if isinstance(products_node, dict):
        items = products_node.get("product") or products_node.get("products") or []
    elif isinstance(products_node, list):
        items = products_node
    if isinstance(items, dict):
        items = [items]

    if not items:
        err = data.get("error_response") or data.get("message") or data
        return [], SourceResult(
            source="aliexpress",
            ok=False,
            error=f"AliExpress returned no products: {err}",
        )

    products: list[MarketplaceProduct] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        pid = str(item.get("product_id") or item.get("productId") or "")
        title = item.get("product_title") or item.get("productTitle") or "Untitled"
        price_raw = (
            item.get("target_sale_price")
            or item.get("targetSalePrice")
            or item.get("sale_price")
            or item.get("salePrice")
        )
        try:
            price = float(price_raw) if price_raw is not None else None
        except (TypeError, ValueError):
            price = None
        currency = (
            item.get("target_sale_price_currency")
            or item.get("targetSalePriceCurrency")
            or settings.aliexpress_currency
            or "PKR"
        )
        volume = item.get("lastest_volume") or item.get("lastestVolume") or item.get("volume")
        try:
            sold = int(volume) if volume is not None else None
        except (TypeError, ValueError):
            sold = None
        url = (
            item.get("promotion_link")
            or item.get("product_detail_url")
            or item.get("productDetailUrl")
        )
        image = item.get("product_main_image_url") or item.get("productMainImageUrl")
        products.append(
            MarketplaceProduct(
                source="aliexpress",
                product_id=pid or title[:40],
                title=str(title),
                price=price,
                currency=str(currency) if currency else "PKR",
                url=url,
                image_url=image,
                sold_count_30d=sold,
                raw={"evaluate_rate": item.get("evaluate_rate") or item.get("evaluateRate")},
            )
        )

    return products, SourceResult(source="aliexpress", ok=True, item_count=len(products))
