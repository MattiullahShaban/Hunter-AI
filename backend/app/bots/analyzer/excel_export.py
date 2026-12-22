"""Generate Excel workbook from analyzed hunt results."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.models.schemas import AnalyzedProduct, HuntSummary


def build_excel_bytes(summary: HuntSummary, products: list[AnalyzedProduct]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Opportunities"

    headers = [
        "Rank",
        "Product",
        "Category",
        "Opportunity Score",
        "Recommendation",
        "Avg Price",
        "Min Price",
        "Max Price",
        "Currency",
        "Est. Sold (30d)",
        "Social Mentions (30d)",
        "Social Engagement",
        "Willingness to Pay Avg",
        "Marketplace Sources",
        "Social Sources",
        "Product URLs",
    ]
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F4E79")
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(1, col, header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(wrap_text=True, vertical="center")

    for row, p in enumerate(products, start=2):
        values = [
            p.rank,
            p.product_name,
            p.category,
            p.opportunity_score,
            p.recommendation,
            p.avg_marketplace_price,
            p.min_marketplace_price,
            p.max_marketplace_price,
            p.currency,
            p.estimated_sold_30d,
            p.social_mentions_30d,
            p.social_engagement,
            p.willingness_to_pay_avg,
            ", ".join(p.marketplace_sources),
            ", ".join(p.social_sources),
            " | ".join(p.product_urls),
        ]
        for col, value in enumerate(values, start=1):
            ws.cell(row, col, value)

    widths = [8, 42, 14, 14, 48, 12, 12, 12, 10, 14, 16, 14, 16, 18, 16, 40]
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    meta = wb.create_sheet("Hunt Meta")
    meta["A1"] = "Hunt ID"
    meta["B1"] = summary.id
    meta["A2"] = "Category"
    meta["B2"] = summary.category.value
    meta["A3"] = "Status"
    meta["B3"] = summary.status.value
    meta["A4"] = "Created"
    meta["B4"] = summary.created_at.isoformat()
    meta["A5"] = "Completed"
    meta["B5"] = summary.completed_at.isoformat() if summary.completed_at else ""
    meta["A6"] = "Product Count"
    meta["B6"] = summary.product_count

    meta["A8"] = "Marketplace Sources"
    row = 9
    for s in summary.marketplace_sources:
        meta.cell(row, 1, s.source)
        meta.cell(row, 2, "OK" if s.ok else "FAILED")
        meta.cell(row, 3, s.item_count)
        meta.cell(row, 4, s.error or "")
        row += 1

    row += 1
    meta.cell(row, 1, "Social Sources")
    row += 1
    for s in summary.social_sources:
        meta.cell(row, 1, s.source)
        meta.cell(row, 2, "OK" if s.ok else "FAILED")
        meta.cell(row, 3, s.item_count)
        meta.cell(row, 4, s.error or "")
        row += 1

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
