"""Tests for the bank balance read from the backend's table."""

from __future__ import annotations

import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.services.bank_balance_service import BankBalance, get_bank_balance

TODAY = datetime.date(2026, 12, 27)


def _configure(
    mock_session: MagicMock, rows: list[tuple[datetime.date, Decimal, str]], table: bool = True
) -> None:
    table_result = MagicMock()
    table_result.scalar.return_value = "finance.account_balance" if table else None
    rows_result = MagicMock()
    rows_result.all.return_value = rows
    mock_session.execute.side_effect = [table_result, rows_result]


async def test_missing_table_gives_none(mock_session: MagicMock) -> None:
    _configure(mock_session, [], table=False)

    assert await get_bank_balance(mock_session, TODAY) is None
    assert mock_session.execute.await_count == 1


async def test_no_balance_gives_none(mock_session: MagicMock) -> None:
    _configure(mock_session, [])

    assert await get_bank_balance(mock_session, TODAY) is None


async def test_accounts_are_added_up_with_the_oldest_date(mock_session: MagicMock) -> None:
    _configure(
        mock_session,
        [
            (datetime.date(2026, 12, 20), Decimal("2500.00000"), "EUR"),
            (datetime.date(2026, 11, 30), Decimal("-100.00000"), "EUR"),
        ],
    )

    assert await get_bank_balance(mock_session, TODAY) == BankBalance(
        value=Decimal("2400"), as_of=datetime.date(2026, 11, 30), is_stale=False
    )


async def test_foreign_currency_is_converted(mock_session: MagicMock) -> None:
    _configure(mock_session, [(TODAY, Decimal("110"), "USD")])

    with patch.dict("app.services.fx_service._fx_cache", {"USD": Decimal("1.10")}):
        balance = await get_bank_balance(mock_session, TODAY)

    assert balance is not None
    assert balance.value == Decimal("100")


@pytest.mark.parametrize(("age", "stale"), [(35, False), (36, True)])
async def test_balance_is_stale_after_35_days(
    mock_session: MagicMock, age: int, stale: bool
) -> None:
    _configure(mock_session, [(TODAY - datetime.timedelta(days=age), Decimal("1"), "EUR")])

    balance = await get_bank_balance(mock_session, TODAY)

    assert balance is not None
    assert balance.is_stale is stale
