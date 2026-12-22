from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class HuntRun(Base):
    __tablename__ = "hunt_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    custom_query: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    marketplace_json: Mapped[str] = mapped_column(Text, default="[]")
    social_json: Mapped[str] = mapped_column(Text, default="[]")
    marketplace_sources_json: Mapped[str] = mapped_column(Text, default="[]")
    social_sources_json: Mapped[str] = mapped_column(Text, default="[]")
    analysis_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    product_count: Mapped[int] = mapped_column(Integer, default=0)
