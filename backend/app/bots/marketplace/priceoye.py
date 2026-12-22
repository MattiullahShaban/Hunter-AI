"""PriceOye.pk — Pakistan price comparison (public search API, no key required)."""

from __future__ import annotations

import re

import httpx

from app.core.config import Settings
from app.models.schemas import MarketplaceProduct, SourceResult

SUGGEST_URL = "https://api.priceoye.pk/api/search_suggest"
SEARCH_PAGE = "https://priceoye.pk/search"


def _parse_pkr(value: object) -> float | None:
    if value is None:
        return None
    text = re.sub(r"[^\d.]", "", str(value).replace(",", ""))
    try:
        return float(text) if text else None
    except ValueError:
        return None


async def fetch_priceoye_products(
    settings: Settings,
    query: str,
) -> tuple[list[MarketplaceProduct], SourceResult]:
    _ = settings
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/html, */*",
        "Referer": "https://priceoye.pk/",
        "Accept-Language": "en-PK,en;q=0.9",
    }

    products: list[MarketplaceProduct] = []
    seen: set[str] = set()

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            suggest = await client.get(
                SUGGEST_URL,
                params={"category": "", "widget": 0, "page": "", "query": query},
                headers=headers,
                timeout=30.0,
            )
            suggest.raise_for_status()
            for item in suggest.json().get("items") or []:
                pid = str(item.get("objectID") or item.get("slug") or "")
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                products.append(
                    MarketplaceProduct(
                        source="priceoye",
                        product_id=pid,
                        title=str(item.get("title") or "Untitled"),
                        price=_parse_pkr(item.get("lowest_price")),
                        currency="PKR",
                        url=item.get("prodcutUrl") or item.get("productUrl"),
                        image_url=item.get("image"),
                        sold_count_30d=None,
                        rating=None,
                        review_count=None,
                        raw={
                            "retail_price": item.get("retail_price"),
                            "category_name": item.get("category_name"),
                            "stock_status": item.get("stock_status"),
                        },
                    )
                )
        except Exception as exc:  # noqa: BLE001
            return [], SourceResult(source="priceoye", ok=False, error=str(exc))

        # Enrich with full search page cards (more listings + ratings)
        try:
            page = await client.get(
                SEARCH_PAGE,
                params={"q": query},
                headers={**headers, "Accept": "text/html"},
                timeout=45.0,
            )
            page.raise_for_status()
            html = page.text
            card_re = re.compile(
                r'data-product-id="(\d+)"\s+data-product-name="([^"]+)".{0,4000}?'
                r'<div class="price-box[^"]*">\s*<sup>Rs\s*</sup>\s*([\d,]+)',
                re.S,
            )
            rating_re = re.compile(
                r'data-product-id="(\d+)".{0,2500}?'
                r'<span class="h6 bold">\s*([0-9.]+)\s*</span>\s*'
                r'<span class="rating-h7 bold">\s*(\d+)\s*</span>',
                re.S,
            )
            ratings: dict[str, tuple[float, int]] = {}
            for pid, rating, reviews in rating_re.findall(html):
                try:
                    ratings[pid] = (float(rating), int(reviews))
                except ValueError:
                    continue

            img_re = re.compile(
                r'data-product-id="(\d+)".{0,800}?<amp-img src="(https://images\.priceoye\.pk/[^"]+)"',
                re.S,
            )
            images = {pid: img for pid, img in img_re.findall(html)}

            link_re = re.compile(
                r'href="(https://priceoye\.pk/[^"]+)"[^>]{0,200}?data-product-id="(\d+)"'
            )
            # href often wraps the card; also try reverse order
            links: dict[str, str] = {}
            for href, pid in link_re.findall(html):
                links[pid] = href
            for pid, href in re.findall(
                r'data-product-id="(\d+)"[\s\S]{0,200}?href="(https://priceoye\.pk/[^"]+)"',
                html,
            ):
                links.setdefault(pid, href)

            for pid, name, price_raw in card_re.findall(html):
                if pid in seen:
                    # update rating if missing
                    continue
                seen.add(pid)
                rating = reviews = None
                if pid in ratings:
                    rating, reviews = ratings[pid]
                products.append(
                    MarketplaceProduct(
                        source="priceoye",
                        product_id=pid,
                        title=name,
                        price=_parse_pkr(price_raw),
                        currency="PKR",
                        url=links.get(pid) or f"https://priceoye.pk/search?q={query}",
                        image_url=images.get(pid),
                        rating=rating,
                        review_count=reviews,
                        raw={"source_page": "search"},
                    )
                )
        except Exception:
            # suggest results alone are still useful
            pass

    if not products:
        return [], SourceResult(
            source="priceoye",
            ok=False,
            error="PriceOye returned no products for this query.",
        )
    return products, SourceResult(source="priceoye", ok=True, item_count=len(products))
