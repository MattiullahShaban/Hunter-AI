from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class HuntStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class Category(str, Enum):
    electronics = "electronics"
    fashion = "fashion"
    home_garden = "home_garden"
    beauty = "beauty"
    sports = "sports"
    toys = "toys"
    automotive = "automotive"
    health = "health"
    kitchen = "kitchen"
    pets = "pets"


CATEGORY_QUERIES: dict[Category, dict[str, Any]] = {
    Category.electronics: {
        "query": "wireless earbuds",
        "daraz_path": "electronics/",
        "reddit_subs": ["pakistan", "PakGamers", "gadgets", "Android"],
    },
    Category.fashion: {
        "query": "mens fashion shoes",
        "daraz_path": "fashion/",
        "reddit_subs": ["pakistan", "streetwear", "malefashionadvice"],
    },
    Category.home_garden: {
        "query": "home decor",
        "daraz_path": "home-living/",
        "reddit_subs": ["pakistan", "HomeDecorating", "OrganizationPorn"],
    },
    Category.beauty: {
        "query": "skincare",
        "daraz_path": "beauty/",
        "reddit_subs": ["pakistan", "AsianBeauty", "SkincareAddiction"],
    },
    Category.sports: {
        "query": "fitness equipment",
        "daraz_path": "sports-outdoor/",
        "reddit_subs": ["pakistan", "fitness", "homegym"],
    },
    Category.toys: {
        "query": "kids toys",
        "daraz_path": "toys-games/",
        "reddit_subs": ["pakistan", "toys", "lego"],
    },
    Category.automotive: {
        "query": "car accessories",
        "daraz_path": "automotive/",
        "reddit_subs": ["pakistan", "PakWheels", "cars"],
    },
    Category.health: {
        "query": "vitamins supplements",
        "daraz_path": "health/",
        "reddit_subs": ["pakistan", "Supplements", "nutrition"],
    },
    Category.kitchen: {
        "query": "kitchen gadgets",
        "daraz_path": "kitchen-dining/",
        "reddit_subs": ["pakistan", "Cooking", "BuyItForLife"],
    },
    Category.pets: {
        "query": "pet supplies",
        "daraz_path": "pet-supplies/",
        "reddit_subs": ["pakistan", "dogs", "cats"],
    },
}


class MarketplaceProduct(BaseModel):
    source: str
    product_id: str
    title: str
    price: float | None = None
    currency: str | None = None
    url: str | None = None
    image_url: str | None = None
    sold_count_30d: int | None = None
    sales_rank: int | None = None
    rating: float | None = None
    review_count: int | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class SocialMention(BaseModel):
    source: str
    post_id: str
    text: str
    url: str | None = None
    created_at: datetime | None = None
    engagement: int = 0
    inferred_product: str | None = None
    price_mentions: list[float] = Field(default_factory=list)
    currency_guess: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class SourceResult(BaseModel):
    source: str
    ok: bool
    error: str | None = None
    item_count: int = 0


class AnalyzedProduct(BaseModel):
    rank: int
    product_name: str
    category: str
    marketplace_sources: list[str]
    social_sources: list[str]
    avg_marketplace_price: float | None = None
    min_marketplace_price: float | None = None
    max_marketplace_price: float | None = None
    currency: str | None = None
    estimated_sold_30d: int | None = None
    social_mentions_30d: int = 0
    social_engagement: int = 0
    willingness_to_pay_avg: float | None = None
    willingness_to_pay_samples: list[float] = Field(default_factory=list)
    opportunity_score: float
    recommendation: str
    product_urls: list[str] = Field(default_factory=list)


class HuntRequest(BaseModel):
    category: Category
    custom_query: str | None = None


class HuntSummary(BaseModel):
    id: str
    category: Category
    status: HuntStatus
    created_at: datetime
    completed_at: datetime | None = None
    error: str | None = None
    marketplace_sources: list[SourceResult] = Field(default_factory=list)
    social_sources: list[SourceResult] = Field(default_factory=list)
    product_count: int = 0


class HuntDetail(HuntSummary):
    products: list[AnalyzedProduct] = Field(default_factory=list)
