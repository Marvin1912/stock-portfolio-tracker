"""Every manual holding change has to go through the transactions (issue #153)."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.models.holding import Holding
from app.models.stock import Stock

_ROUTERS = ("app.routers.htmx", "app.routers.holdings")


@pytest.fixture
def stock(mock_session: MagicMock) -> Stock:
    """A stock of which 10 shares are held."""
    stock = Stock(id=1, ticker="AAPL", name="Apple", currency="EUR", asset_type="STOCK")
    mock_session.get.return_value = Holding(id=5, stock_id=1, quantity=Decimal("10"), stock=stock)
    result = MagicMock()
    result.scalar_one_or_none.return_value = stock
    mock_session.execute.return_value = result
    return stock


@pytest.fixture
def set_quantity(stock: Stock) -> Iterator[AsyncMock]:
    async def _set(db: MagicMock, stock: Stock, quantity: Decimal) -> Holding:
        return Holding(id=5, stock_id=stock.id, quantity=quantity)

    mock = AsyncMock(side_effect=_set)
    held = AsyncMock(return_value=Decimal("10"))
    with (
        patch(f"{_ROUTERS[0]}.set_holding_quantity", mock),
        patch(f"{_ROUTERS[1]}.set_holding_quantity", mock),
        patch(f"{_ROUTERS[0]}.held_quantity", held),
        patch(f"{_ROUTERS[1]}.held_quantity", held),
        patch(f"{_ROUTERS[0]}.get_latest_close", AsyncMock(return_value=Decimal("2"))),
    ):
        yield mock


@pytest.mark.parametrize(
    ("method", "url", "body", "expected"),
    [
        ("POST", "/htmx/holdings", {"data": {"ticker": "AAPL", "quantity": "1"}}, "11"),
        ("PUT", "/htmx/holdings/5", {"data": {"quantity": "7"}}, "7"),
        ("DELETE", "/htmx/holdings/5", {}, "0"),
        ("POST", "/api/v1/holdings", {"json": {"ticker": "AAPL", "quantity": "1"}}, "11"),
        ("PUT", "/api/v1/holdings/5", {"json": {"quantity": "7"}}, "7"),
        ("DELETE", "/api/v1/holdings/5", {}, "0"),
    ],
)
async def test_change_is_booked(
    client: AsyncClient,
    mock_session: MagicMock,
    stock: Stock,
    set_quantity: AsyncMock,
    method: str,
    url: str,
    body: dict[str, dict[str, str]],
    expected: str,
) -> None:
    response = await client.request(method, url, **body)  # type: ignore[arg-type]

    assert response.is_success
    set_quantity.assert_awaited_once_with(mock_session, stock, Decimal(expected))


async def test_adding_to_held_stock_replaces_its_row(
    client: AsyncClient, set_quantity: AsyncMock
) -> None:
    response = await client.post("/htmx/holdings", data={"ticker": "AAPL", "quantity": "1"})

    row = '<tr id="holding-row-5" class="ui-table-row anim-flash" hx-swap-oob="true">'
    assert row in response.text
    assert "22.00" in response.text  # 11 shares at 2 EUR


async def test_adding_new_stock_appends_a_whole_row(
    client: AsyncClient, set_quantity: AsyncMock
) -> None:
    """htmx appends the children of the element with the attribute, so it can't be the row."""
    with patch("app.routers.htmx.held_quantity", AsyncMock(return_value=Decimal("0"))):
        response = await client.post("/htmx/holdings", data={"ticker": "AAPL", "quantity": "1"})

    assert response.text.startswith('<tbody hx-swap-oob="beforeend:#holdings-tbody">')
    assert '<tr id="holding-row-5" class="ui-table-row anim-flash">' in response.text
