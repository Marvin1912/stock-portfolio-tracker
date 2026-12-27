"""Balance of the bank accounts, as stored by the backend's CAMT import.

``finance.account_balance`` belongs to the backend, which shares the database.
It is deliberately no ORM model, so that Alembic does not manage it.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.fx_service import to_eur

# Statements are imported about once a month
_STALE_AFTER = datetime.timedelta(days=35)

_TABLE_EXISTS = text("SELECT to_regclass('finance.account_balance')::text")

_LATEST_BALANCES = text(
    """
    SELECT DISTINCT ON (account_id) balance_date, amount, currency
    FROM finance.account_balance
    ORDER BY account_id, balance_date DESC
    """
)


@dataclass(frozen=True)
class BankBalance:
    """Sum of the latest balances of all accounts in EUR.

    ``as_of`` is the oldest of their dates: the sum is only as current as that.
    """

    value: Decimal
    as_of: datetime.date
    is_stale: bool


async def get_bank_balance(db: AsyncSession, today: datetime.date) -> BankBalance | None:
    """Return the current bank balance, or None if no statement contained one."""
    if (await db.execute(_TABLE_EXISTS)).scalar() is None:
        return None

    rows = (await db.execute(_LATEST_BALANCES)).all()
    if not rows:
        return None

    as_of = min(balance_date for balance_date, _, _ in rows)
    return BankBalance(
        value=sum((to_eur(amount, currency) for _, amount, currency in rows), Decimal("0")),
        as_of=as_of,
        is_stale=today - as_of > _STALE_AFTER,
    )
