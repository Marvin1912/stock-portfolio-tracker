"""Pydantic schemas for the dashboard REST API endpoints."""

from __future__ import annotations

import datetime
from decimal import Decimal

from pydantic import BaseModel


class DashboardPortfolioValue(BaseModel):
    total_value: Decimal | None
    currency: str
    as_of: datetime.datetime


class DashboardBitcoinValue(BaseModel):
    ticker: str
    name: str
    quantity: Decimal
    current_price: Decimal | None
    current_value: Decimal | None
    percentage_of_portfolio: Decimal | None


class DashboardReportLine(BaseModel):
    ticker: str
    name: str
    quantity: Decimal
    price_start: Decimal | None
    price_end: Decimal | None
    delta_eur: Decimal | None
    delta_pct: Decimal | None


class DashboardReport(BaseModel):
    year: int
    month: int
    period_start: datetime.date
    period_end: datetime.date
    total_value_start: Decimal | None
    total_value_end: Decimal | None
    total_delta_eur: Decimal | None
    total_delta_pct: Decimal | None
    read: bool
    lines: list[DashboardReportLine]
