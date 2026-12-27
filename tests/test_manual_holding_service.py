"""Tests for booking manual holding changes as transactions (issue #153)."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.stock import Stock
from app.models.transaction import Transaction
from app.services import chart_cache
from app.services.manual_holding_service import set_holding_quantity

_MODULE = "app.services.manual_holding_service"


@pytest.fixture
def recompute() -> Iterator[AsyncMock]:
    with patch(f"{_MODULE}.recompute_holdings", AsyncMock()) as mock:
        yield mock


async def _set_quantity(
    db: MagicMock, *, net: str, target: str, close: str | None = "200", currency: str = "EUR"
) -> list[Transaction]:
    """Run the service on a stock with *net* booked shares; return added rows."""
    stock = Stock(id=1, ticker="AAPL", name="Apple", currency=currency)
    price = Decimal(close) if close is not None else None
    with (
        patch(f"{_MODULE}.net_shares_by_stock", AsyncMock(return_value={1: Decimal(net)})),
        patch(f"{_MODULE}.ensure_prices_cached", AsyncMock()),
        patch(f"{_MODULE}.get_latest_close", AsyncMock(return_value=price)),
        patch(f"{_MODULE}.to_eur", lambda amount, ccy: amount / 2 if ccy == "USD" else amount),
    ):
        await set_holding_quantity(db, stock, Decimal(target))
    return [call.args[0] for call in db.add.call_args_list]


@pytest.mark.parametrize(
    ("net", "target", "tx_type", "shares", "amount"),
    [
        ("0", "10", "BUY", "10", "2000"),
        ("10", "12.5", "BUY", "2.5", "500"),
        ("10", "4", "SELL", "6", "1200"),
        ("10", "0", "SELL", "10", "2000"),
    ],
)
async def test_books_difference_at_latest_price(
    mock_session: MagicMock,
    recompute: AsyncMock,
    net: str,
    target: str,
    tx_type: str,
    shares: str,
    amount: str,
) -> None:
    [tx] = await _set_quantity(mock_session, net=net, target=target)

    assert (tx.type, tx.shares, tx.amount) == (tx_type, Decimal(shares), Decimal(amount))
    assert (tx.stock_id, tx.source, tx.currency) == (1, "MANUAL", "EUR")
    recompute.assert_awaited_once_with(mock_session, [1])


async def test_books_amount_in_eur(mock_session: MagicMock, recompute: AsyncMock) -> None:
    [tx] = await _set_quantity(mock_session, net="0", target="10", currency="USD")

    assert (tx.amount, tx.currency) == (Decimal("1000"), "EUR")


async def test_unchanged_quantity_books_nothing(
    mock_session: MagicMock, recompute: AsyncMock
) -> None:
    assert await _set_quantity(mock_session, net="10", target="10") == []


async def test_unknown_price_still_keeps_the_shares(
    mock_session: MagicMock, recompute: AsyncMock
) -> None:
    [tx] = await _set_quantity(mock_session, net="0", target="10", close=None)

    assert (tx.shares, tx.amount) == (Decimal("10"), Decimal("0"))


async def test_invalidates_cached_charts(mock_session: MagicMock, recompute: AsyncMock) -> None:
    chart_cache.set("summary", "stale")

    await _set_quantity(mock_session, net="0", target="10")

    assert chart_cache.get("summary") is None
