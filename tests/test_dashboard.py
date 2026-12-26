"""Tests for GET /api/v1/portfolio/value and /api/v1/portfolio/bitcoin."""

from __future__ import annotations

import datetime
from collections.abc import Iterator
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.schemas.holdings import HoldingSummaryItem, PortfolioSummary
from app.services import chart_cache
from app.services.report_service import MonthlyReportData, StockReportLine


def _btc_holding() -> HoldingSummaryItem:
    return HoldingSummaryItem(
        id=1,
        ticker="BTC-EUR",
        name="Bitcoin",
        asset_type="CRYPTO",
        quantity=Decimal("0.5"),
        current_price=Decimal("45000.00"),
        current_value=Decimal("22500.00"),
    )


def _stock_holding() -> HoldingSummaryItem:
    return HoldingSummaryItem(
        id=2,
        ticker="AAPL",
        name="Apple Inc.",
        asset_type="STOCK",
        quantity=Decimal("10"),
        current_price=Decimal("180.00"),
        current_value=Decimal("1800.00"),
    )


def _seed_cache(holdings: list[HoldingSummaryItem], total_value: Decimal | None) -> None:
    chart_cache.set("summary", PortfolioSummary(holdings=holdings, total_value=total_value))


# ---------------------------------------------------------------------------
# /api/v1/portfolio/value
# ---------------------------------------------------------------------------


async def test_portfolio_value_no_holdings(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _seed_cache([], None)

    response = await client.get("/api/v1/portfolio/value")
    assert response.status_code == 200
    data = response.json()
    assert data["total_value"] is None
    assert data["currency"] == "EUR"
    assert "as_of" in data


async def test_portfolio_value_with_holdings(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _seed_cache([_btc_holding(), _stock_holding()], Decimal("24300.00"))

    response = await client.get("/api/v1/portfolio/value")
    assert response.status_code == 200
    data = response.json()
    assert Decimal(data["total_value"]) == Decimal("24300.00")
    assert data["currency"] == "EUR"


# ---------------------------------------------------------------------------
# /api/v1/portfolio/bitcoin
# ---------------------------------------------------------------------------


async def test_bitcoin_not_found(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _seed_cache([_stock_holding()], Decimal("1800.00"))

    response = await client.get("/api/v1/portfolio/bitcoin")
    assert response.status_code == 404
    assert "Bitcoin" in response.json()["detail"]


async def test_bitcoin_returns_correct_fields(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _seed_cache([_btc_holding(), _stock_holding()], Decimal("24300.00"))

    response = await client.get("/api/v1/portfolio/bitcoin")
    assert response.status_code == 200
    data = response.json()
    assert data["ticker"] == "BTC-EUR"
    assert data["name"] == "Bitcoin"
    assert Decimal(data["quantity"]) == Decimal("0.5")
    assert Decimal(data["current_price"]) == Decimal("45000.00")
    assert Decimal(data["current_value"]) == Decimal("22500.00")


async def test_bitcoin_percentage_of_portfolio(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _seed_cache([_btc_holding(), _stock_holding()], Decimal("24300.00"))

    response = await client.get("/api/v1/portfolio/bitcoin")
    data = response.json()
    expected = (Decimal("22500.00") / Decimal("24300.00") * 100).quantize(Decimal("0.01"))
    assert Decimal(data["percentage_of_portfolio"]) == expected


async def test_bitcoin_no_price_no_percentage(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    unpriced_btc = HoldingSummaryItem(
        id=1,
        ticker="BTC-EUR",
        name="Bitcoin",
        asset_type="CRYPTO",
        quantity=Decimal("0.5"),
        current_price=None,
        current_value=None,
    )
    _seed_cache([unpriced_btc], None)

    response = await client.get("/api/v1/portfolio/bitcoin")
    assert response.status_code == 200
    data = response.json()
    assert data["current_price"] is None
    assert data["current_value"] is None
    assert data["percentage_of_portfolio"] is None


# ---------------------------------------------------------------------------
# /api/v1/portfolio/report
# ---------------------------------------------------------------------------


def _report() -> MonthlyReportData:
    return MonthlyReportData(
        month_label="November 2026",
        period_start=datetime.date(2026, 11, 1),
        period_end=datetime.date(2026, 11, 30),
        lines=[
            StockReportLine(
                ticker="AAPL",
                name="Apple Inc.",
                quantity=Decimal("10"),
                price_1st=Decimal("100.00"),
                price_last=Decimal("102.50"),
                value_1st=Decimal("1000.00"),
                value_last=Decimal("1025.00"),
                delta_eur=Decimal("25.00"),
                delta_pct=Decimal("2.50"),
            ),
            StockReportLine(
                ticker="NOPRICE",
                name="No Price",
                quantity=Decimal("1"),
                price_1st=None,
                price_last=None,
                value_1st=None,
                value_last=None,
                delta_eur=None,
                delta_pct=None,
            ),
        ],
        total_value_1st=Decimal("1000.00"),
        total_value_last=Decimal("1025.00"),
        total_delta_eur=Decimal("25.00"),
        total_delta_pct=Decimal("2.50"),
    )


@pytest.fixture
def december() -> Iterator[MagicMock]:
    """Freeze the dashboard clock on 26 December 2026."""
    with patch("app.routers.dashboard._now") as now:
        now.return_value = datetime.datetime(2026, 12, 26, 12, 0)
        yield now


@pytest.fixture
def report_service() -> Iterator[MagicMock]:
    with patch("app.routers.dashboard.ReportService") as service_class:
        service = service_class.return_value
        service.generate_report_for_month = AsyncMock(return_value=_report())
        service.is_read = AsyncMock(return_value=False)
        service.mark_read = AsyncMock()
        yield service


@pytest.mark.parametrize("read", [True, False])
async def test_latest_report(
    client: AsyncClient, december: MagicMock, report_service: MagicMock, read: bool
) -> None:
    report_service.is_read.return_value = read

    response = await client.get("/api/v1/portfolio/report/latest")

    assert response.status_code == 200
    data = response.json()
    assert (data["year"], data["month"]) == (2026, 11)
    assert (data["period_start"], data["period_end"]) == ("2026-11-01", "2026-11-30")
    assert Decimal(data["total_value_start"]) == Decimal("1000")
    assert Decimal(data["total_value_end"]) == Decimal("1025")
    assert Decimal(data["total_delta_eur"]) == Decimal("25")
    assert Decimal(data["total_delta_pct"]) == Decimal("2.5")
    assert data["read"] is read
    assert data["lines"][0]["ticker"] == "AAPL"
    assert Decimal(data["lines"][0]["price_end"]) == Decimal("102.5")
    assert data["lines"][1]["price_start"] is None
    assert data["lines"][1]["delta_eur"] is None
    assert report_service.generate_report_for_month.call_args.args[1:] == (2026, 11)


async def test_latest_report_without_holdings_returns_404(
    client: AsyncClient, december: MagicMock, report_service: MagicMock
) -> None:
    report_service.generate_report_for_month.return_value = None

    response = await client.get("/api/v1/portfolio/report/latest")

    assert response.status_code == 404


def test_now_uses_scheduler_timezone() -> None:
    from app.routers.dashboard import _now

    request = MagicMock()
    request.app.state.settings.scheduler_timezone = "Asia/Tokyo"

    assert _now(request).utcoffset() == datetime.timedelta(hours=9)


async def test_mark_report_read_can_be_repeated(
    client: AsyncClient, december: MagicMock, report_service: MagicMock
) -> None:
    for _ in range(2):
        response = await client.post("/api/v1/portfolio/report/2026/11/read")
        assert response.status_code == 204

    assert report_service.mark_read.call_args.args[1:] == (2026, 11)


async def test_mark_report_read_rejects_month_that_is_not_ready(
    client: AsyncClient, december: MagicMock, report_service: MagicMock
) -> None:
    for month in ("2026/12", "2027/1"):
        response = await client.post(f"/api/v1/portfolio/report/{month}/read")
        assert response.status_code == 404

    report_service.mark_read.assert_not_called()


async def test_mark_report_read_rejects_invalid_month(
    client: AsyncClient, december: MagicMock, report_service: MagicMock
) -> None:
    for month in ("2026/13", "2026/0", "-1/5"):
        response = await client.post(f"/api/v1/portfolio/report/{month}/read")
        assert response.status_code == 422

    report_service.mark_read.assert_not_called()
