"""Tests for the portfolio overview HTML page."""

from __future__ import annotations

import datetime
from decimal import Decimal
from unittest.mock import MagicMock

from httpx import AsyncClient

from app.schemas.holdings import PortfolioSummary
from app.services import chart_cache


def _configure_empty_portfolio(mock_session: MagicMock) -> None:
    """Wire the session so get_summary returns no holdings and last_refresh is None.

    The route issues four db.execute() calls: holdings select, max(PriceCache.date),
    min(Transaction.date) for chart_years calculation, and the check for the balance table.
    """
    holdings_result = MagicMock()
    holdings_result.scalars.return_value.all.return_value = []

    last_refresh_result = MagicMock()
    last_refresh_result.scalar.return_value = None

    earliest_tx_result = MagicMock()
    earliest_tx_result.scalar_one_or_none.return_value = None

    no_balance_table = MagicMock()
    no_balance_table.scalar.return_value = None

    mock_session.execute.side_effect = [
        holdings_result,
        last_refresh_result,
        earliest_tx_result,
        no_balance_table,
    ]


def _configure_balance(
    mock_session: MagicMock, total_value: str | None, balance: str | None
) -> None:
    """Cache a portfolio summary and wire the queries which follow it."""
    chart_cache.set(
        "summary",
        PortfolioSummary(
            holdings=[], total_value=None if total_value is None else Decimal(total_value)
        ),
    )
    last_refresh_result = MagicMock()
    last_refresh_result.scalar.return_value = None
    earliest_tx_result = MagicMock()
    earliest_tx_result.scalar_one_or_none.return_value = None
    table_result = MagicMock()
    table_result.scalar.return_value = "finance.account_balance"
    balance_result = MagicMock()
    balance_result.all.return_value = (
        [] if balance is None else [(datetime.date(2026, 11, 30), Decimal(balance), "EUR")]
    )
    mock_session.execute.side_effect = [
        last_refresh_result,
        earliest_tx_result,
        table_result,
        balance_result,
    ]


async def test_portfolio_page_returns_html(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_empty_portfolio(mock_session)

    response = await client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


async def test_portfolio_page_contains_expected_elements(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_empty_portfolio(mock_session)

    response = await client.get("/")
    html = response.text
    assert "Portfolio" in html
    assert "Stock" in html
    assert "Quantity" in html
    assert "Current Value" in html
    assert "Total Portfolio Value" in html


async def test_portfolio_page_shows_bank_account_and_total_assets(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_balance(mock_session, "25000.00", "2500.00")

    html = (await client.get("/")).text

    assert "Bank Account" in html
    assert "2500.00" in html
    assert "as of 2026-11-30" in html
    assert "Total Assets" in html
    assert "27500.00" in html
    assert "25000.00" in html


async def test_overdrawn_account_lowers_the_total_assets(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_balance(mock_session, "25000.00", "-500.00")

    html = (await client.get("/")).text

    assert "-500.00" in html
    assert "24500.00" in html


async def test_portfolio_page_without_balance_looks_as_before(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_balance(mock_session, "25000.00", None)

    html = (await client.get("/")).text

    assert "25000.00" in html
    assert "Bank Account" not in html
    assert "Total Assets" not in html


async def test_no_total_assets_without_portfolio_value(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_balance(mock_session, None, "2500.00")

    html = (await client.get("/")).text

    assert "Bank Account" in html
    assert "Total Assets" not in html


async def test_balance_is_not_cached_with_the_summary(
    client: AsyncClient, mock_session: MagicMock
) -> None:
    _configure_balance(mock_session, "25000.00", "2500.00")
    await client.get("/")
    _configure_balance(mock_session, "25000.00", "2600.00")

    assert "27600.00" in (await client.get("/")).text
