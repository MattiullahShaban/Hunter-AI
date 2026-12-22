"""Extract willingness-to-pay amounts from social text."""

from __future__ import annotations

import re

PRICE_PATTERNS = [
    re.compile(
        r"(?i)(?:paid|pay|paying|costs?|priced?|worth|budget|spent|for)\s*"
        r"(?:about|around|almost|over|under|~)?\s*"
        r"([€£$₹]|rs\.?|pkr|usd|eur|gbp)?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
    ),
    re.compile(
        r"(?i)([€£$₹]|rs\.?|pkr|usd|eur|gbp)\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
    ),
]

CURRENCY_MAP = {
    "$": "USD",
    "usd": "USD",
    "£": "GBP",
    "gbp": "GBP",
    "€": "EUR",
    "eur": "EUR",
    "₹": "INR",
    "rs": "PKR",
    "rs.": "PKR",
    "pkr": "PKR",
}


def extract_prices(text: str) -> tuple[list[float], str | None]:
    amounts: list[float] = []
    currency: str | None = None
    for pattern in PRICE_PATTERNS:
        for match in pattern.finditer(text or ""):
            cur_raw = (match.group(1) or "").strip().lower()
            num_raw = match.group(2).replace(",", "")
            try:
                value = float(num_raw)
            except ValueError:
                continue
            if value <= 0 or value > 1_000_000:
                continue
            amounts.append(value)
            if cur_raw and currency is None:
                currency = CURRENCY_MAP.get(cur_raw, cur_raw.upper())
    # de-dupe while preserving order
    seen: set[float] = set()
    unique: list[float] = []
    for a in amounts:
        if a not in seen:
            seen.add(a)
            unique.append(a)
    return unique, currency
