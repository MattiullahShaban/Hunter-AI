"""Analyzer bot — merges marketplace + social signals into ranked sell opportunities."""

from __future__ import annotations

import math
import re
from collections import defaultdict

from app.models.schemas import AnalyzedProduct, Category, MarketplaceProduct, SocialMention

STOP = {
    "the", "a", "an", "and", "or", "for", "with", "to", "of", "in", "on", "new",
    "sale", "free", "shipping", "best", "top", "buy", "get", "this", "that",
}


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 2 and w not in STOP}


def _normalize_name(title: str) -> str:
    toks = [t for t in re.findall(r"[a-z0-9]+", (title or "").lower()) if t not in STOP]
    return " ".join(toks[:8]) or (title or "unknown")[:80]


def analyze_and_rank(
    category: Category,
    marketplace: list[MarketplaceProduct],
    social: list[SocialMention],
) -> list[AnalyzedProduct]:
    # Group marketplace items by normalized name
    groups: dict[str, list[MarketplaceProduct]] = defaultdict(list)
    for p in marketplace:
        key = _normalize_name(p.title)
        groups[key].append(p)

    social_index: list[tuple[set[str], SocialMention]] = [
        (_tokens(m.inferred_product or m.text), m) for m in social
    ]

    analyzed: list[AnalyzedProduct] = []

    for key, items in groups.items():
        key_tokens = _tokens(key)
        prices = [p.price for p in items if p.price is not None]
        sold_vals = [p.sold_count_30d for p in items if p.sold_count_30d is not None]
        sources = sorted({p.source for p in items})
        urls = [p.url for p in items if p.url][:5]
        currency = next((p.currency for p in items if p.currency), None)

        matched: list[SocialMention] = []
        for toks, mention in social_index:
            if not key_tokens or not toks:
                continue
            overlap = len(key_tokens & toks) / max(1, len(key_tokens))
            if overlap >= 0.25 or len(key_tokens & toks) >= 2:
                matched.append(mention)

        # Also attach high-engagement category chatter as soft demand if few direct matches
        if len(matched) < 3:
            extras = sorted(social, key=lambda m: m.engagement, reverse=True)[:5]
            for m in extras:
                if m not in matched:
                    matched.append(m)

        wtp_samples: list[float] = []
        for m in matched:
            wtp_samples.extend(m.price_mentions)
        wtp_avg = sum(wtp_samples) / len(wtp_samples) if wtp_samples else None

        social_mentions = len(matched)
        social_engagement = sum(m.engagement for m in matched)
        avg_price = sum(prices) / len(prices) if prices else None
        min_price = min(prices) if prices else None
        max_price = max(prices) if prices else None
        est_sold = int(sum(sold_vals) / len(sold_vals)) if sold_vals else None

        # Opportunity score (0-100): demand vs price friction + multi-source confirmation
        demand = 0.0
        if est_sold is not None:
            demand += min(40.0, math.log10(est_sold + 1) * 12)
        demand += min(25.0, social_mentions * 2.5)
        demand += min(20.0, math.log10(social_engagement + 1) * 6)
        demand += min(10.0, len(sources) * 3.5)

        margin_signal = 0.0
        if wtp_avg is not None and avg_price is not None and avg_price > 0:
            ratio = wtp_avg / avg_price
            if ratio >= 1.1:
                margin_signal = min(15.0, (ratio - 1) * 20)
            elif ratio < 0.7:
                margin_signal = -10.0
        elif avg_price is not None:
            # mid-ticket sweet spot often easier to sell online
            if 15 <= avg_price <= 80:
                margin_signal = 8.0
            elif avg_price < 10:
                margin_signal = 3.0

        score = max(0.0, min(100.0, demand + margin_signal))

        if score >= 70:
            rec = "Strong candidate — high demand signals across marketplaces/social"
        elif score >= 50:
            rec = "Promising — validate supplier cost and shipping before listing"
        elif score >= 30:
            rec = "Moderate — niche or early signal; test with small inventory"
        else:
            rec = "Weak — low recent demand; skip unless you have a unique angle"

        display_name = max((p.title for p in items), key=len)
        analyzed.append(
            AnalyzedProduct(
                rank=0,
                product_name=display_name[:180],
                category=category.value,
                marketplace_sources=sources,
                social_sources=sorted({m.source for m in matched}),
                avg_marketplace_price=round(avg_price, 2) if avg_price is not None else None,
                min_marketplace_price=round(min_price, 2) if min_price is not None else None,
                max_marketplace_price=round(max_price, 2) if max_price is not None else None,
                currency=currency,
                estimated_sold_30d=est_sold,
                social_mentions_30d=social_mentions,
                social_engagement=social_engagement,
                willingness_to_pay_avg=round(wtp_avg, 2) if wtp_avg is not None else None,
                willingness_to_pay_samples=wtp_samples[:20],
                opportunity_score=round(score, 1),
                recommendation=rec,
                product_urls=urls,
            )
        )

    analyzed.sort(key=lambda p: p.opportunity_score, reverse=True)
    for i, product in enumerate(analyzed, start=1):
        product.rank = i

    return analyzed[:75]
