"""Lightweight JSON endpoints for the Raspberry Pi touch screen dashboard."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Path, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas.dashboard import (
    DashboardBitcoinValue,
    DashboardPortfolioValue,
    DashboardReport,
    DashboardReportLine,
)
from app.services.portfolio_service import PortfolioService
from app.services.report_service import ReportService, latest_ready_month

router = APIRouter(prefix="/api/v1/portfolio", tags=["dashboard"])

_DB = Depends(get_async_session)


def _now(request: Request) -> datetime.datetime:
    """Return the current time in the scheduler's timezone."""
    return datetime.datetime.now(ZoneInfo(request.app.state.settings.scheduler_timezone))


@router.get("/value", response_model=DashboardPortfolioValue)
async def get_portfolio_value(db: AsyncSession = _DB) -> DashboardPortfolioValue:
    """Return the current total portfolio value in EUR."""
    summary = await PortfolioService().get_summary(db)
    return DashboardPortfolioValue(
        total_value=summary.total_value,
        currency="EUR",
        as_of=datetime.datetime.now(datetime.timezone.utc),
    )


@router.get("/bitcoin", response_model=DashboardBitcoinValue)
async def get_bitcoin_value(db: AsyncSession = _DB) -> DashboardBitcoinValue:
    """Return the current BTC holding's price, value, and portfolio share."""
    summary = await PortfolioService().get_summary(db)
    btc = next(
        (
            h
            for h in summary.holdings
            if h.asset_type == "CRYPTO" and h.ticker.upper().startswith("BTC")
        ),
        None,
    )
    if btc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No Bitcoin holding found",
        )

    percentage: Decimal | None = None
    if btc.current_value is not None and summary.total_value:
        percentage = (btc.current_value / summary.total_value * 100).quantize(
            Decimal("0.01")
        )

    return DashboardBitcoinValue(
        ticker=btc.ticker,
        name=btc.name,
        quantity=btc.quantity,
        current_price=btc.current_price,
        current_value=btc.current_value,
        percentage_of_portfolio=percentage,
    )


@router.get("/report/latest", response_model=DashboardReport)
async def get_latest_report(request: Request, db: AsyncSession = _DB) -> DashboardReport:
    """Return the newest monthly report that is ready, and whether it was read."""
    year, month = latest_ready_month(_now(request))
    service = ReportService()
    report = await service.generate_report_for_month(db, year, month)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No report available",
        )

    return DashboardReport(
        year=year,
        month=month,
        period_start=report.period_start,
        period_end=report.period_end,
        total_value_start=report.total_value_1st,
        total_value_end=report.total_value_last,
        total_delta_eur=report.total_delta_eur,
        total_delta_pct=report.total_delta_pct,
        read=await service.is_read(db, year, month),
        lines=[
            DashboardReportLine(
                ticker=line.ticker,
                name=line.name,
                quantity=line.quantity,
                price_start=line.price_1st,
                price_end=line.price_last,
                delta_eur=line.delta_eur,
                delta_pct=line.delta_pct,
            )
            for line in report.lines
        ],
    )


@router.post("/report/{year}/{month}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_report_read(
    request: Request,
    year: Annotated[int, Path(ge=2000, le=9999)],
    month: Annotated[int, Path(ge=1, le=12)],
    db: AsyncSession = _DB,
) -> None:
    """Mark a monthly report as read, so the touch dashboard stops highlighting it."""
    if (year, month) > latest_ready_month(_now(request)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not ready",
        )
    await ReportService().mark_read(db, year, month)
