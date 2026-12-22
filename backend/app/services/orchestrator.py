"""Coordinates marketplace + social bots, then runs the analyzer bot."""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bots.analyzer.engine import analyze_and_rank
from app.bots.marketplace.runner import run_marketplace_bot
from app.bots.social.runner import run_social_bot
from app.db.models import HuntRun
from app.models.schemas import (
    AnalyzedProduct,
    Category,
    HuntDetail,
    HuntStatus,
    HuntSummary,
    MarketplaceProduct,
    SocialMention,
    SourceResult,
)


def _dump(model_list: list) -> str:
    return json.dumps([m.model_dump(mode="json") for m in model_list])


def _load_list(raw: str, model):
    data = json.loads(raw or "[]")
    return [model.model_validate(item) for item in data]


async def create_hunt(
    session: AsyncSession,
    category: Category,
    custom_query: str | None = None,
) -> HuntRun:
    hunt = HuntRun(
        id=str(uuid.uuid4()),
        category=category.value,
        custom_query=custom_query,
        status=HuntStatus.pending.value,
    )
    session.add(hunt)
    await session.commit()
    await session.refresh(hunt)
    return hunt


async def execute_hunt(session: AsyncSession, hunt_id: str) -> HuntRun:
    result = await session.execute(select(HuntRun).where(HuntRun.id == hunt_id))
    hunt = result.scalar_one()
    hunt.status = HuntStatus.running.value
    hunt.error = None
    await session.commit()

    category = Category(hunt.category)
    try:
        marketplace, m_sources = await run_marketplace_bot(category, hunt.custom_query)
        social, s_sources = await run_social_bot(category, hunt.custom_query)

        if not any(s.ok for s in m_sources) and not any(s.ok for s in s_sources):
            raise RuntimeError(
                "All marketplace and social sources failed. "
                "Add API credentials in .env (see .env.example)."
            )

        analyzed = analyze_and_rank(category, marketplace, social)

        hunt.marketplace_json = _dump(marketplace)
        hunt.social_json = _dump(social)
        hunt.marketplace_sources_json = _dump(m_sources)
        hunt.social_sources_json = _dump(s_sources)
        hunt.analysis_json = _dump(analyzed)
        hunt.product_count = len(analyzed)
        hunt.status = HuntStatus.completed.value
        hunt.completed_at = datetime.utcnow()
        await session.commit()
        await session.refresh(hunt)
        return hunt
    except Exception as exc:  # noqa: BLE001
        hunt.status = HuntStatus.failed.value
        hunt.error = str(exc)
        hunt.completed_at = datetime.utcnow()
        await session.commit()
        await session.refresh(hunt)
        return hunt


def hunt_to_summary(hunt: HuntRun) -> HuntSummary:
    return HuntSummary(
        id=hunt.id,
        category=Category(hunt.category),
        status=HuntStatus(hunt.status),
        created_at=hunt.created_at,
        completed_at=hunt.completed_at,
        error=hunt.error,
        marketplace_sources=_load_list(hunt.marketplace_sources_json, SourceResult),
        social_sources=_load_list(hunt.social_sources_json, SourceResult),
        product_count=hunt.product_count or 0,
    )


def hunt_to_detail(hunt: HuntRun) -> HuntDetail:
    summary = hunt_to_summary(hunt)
    products = _load_list(hunt.analysis_json, AnalyzedProduct)
    return HuntDetail(**summary.model_dump(), products=products)


def hunt_marketplace(hunt: HuntRun) -> list[MarketplaceProduct]:
    return _load_list(hunt.marketplace_json, MarketplaceProduct)


def hunt_social(hunt: HuntRun) -> list[SocialMention]:
    return _load_list(hunt.social_json, SocialMention)
