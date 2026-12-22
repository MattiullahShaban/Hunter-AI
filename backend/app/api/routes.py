from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bots.analyzer.excel_export import build_excel_bytes
from app.db.models import HuntRun
from app.db.session import SessionLocal, get_db
from app.models.schemas import CATEGORY_QUERIES, Category, HuntDetail, HuntRequest, HuntSummary
from app.services.orchestrator import create_hunt, execute_hunt, hunt_to_detail, hunt_to_summary

router = APIRouter()


async def _run_hunt_job(hunt_id: str) -> None:
    async with SessionLocal() as session:
        await execute_hunt(session, hunt_id)


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "hunter-ai"}


@router.get("/categories")
async def list_categories() -> list[dict]:
    return [
        {
            "id": c.value,
            "label": c.value.replace("_", " ").title(),
            "default_query": CATEGORY_QUERIES[c]["query"],
        }
        for c in Category
    ]


@router.post("/hunts", response_model=HuntSummary)
async def start_hunt(
    body: HuntRequest,
    background: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> HuntSummary:
    hunt = await create_hunt(db, body.category, body.custom_query)
    background.add_task(_run_hunt_job, hunt.id)
    return hunt_to_summary(hunt)


@router.get("/hunts", response_model=list[HuntSummary])
async def list_hunts(db: AsyncSession = Depends(get_db)) -> list[HuntSummary]:
    result = await db.execute(select(HuntRun).order_by(HuntRun.created_at.desc()).limit(50))
    return [hunt_to_summary(h) for h in result.scalars().all()]


@router.get("/hunts/{hunt_id}", response_model=HuntDetail)
async def get_hunt(hunt_id: str, db: AsyncSession = Depends(get_db)) -> HuntDetail:
    result = await db.execute(select(HuntRun).where(HuntRun.id == hunt_id))
    hunt = result.scalar_one_or_none()
    if not hunt:
        raise HTTPException(404, "Hunt not found")
    return hunt_to_detail(hunt)


@router.get("/hunts/{hunt_id}/excel")
async def download_excel(hunt_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    result = await db.execute(select(HuntRun).where(HuntRun.id == hunt_id))
    hunt = result.scalar_one_or_none()
    if not hunt:
        raise HTTPException(404, "Hunt not found")
    if hunt.status != "completed":
        raise HTTPException(400, f"Hunt is {hunt.status}; Excel is available after completion")

    detail = hunt_to_detail(hunt)
    content = build_excel_bytes(detail, detail.products)
    filename = f"hunter-ai-{hunt.category}-{hunt.id[:8]}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
